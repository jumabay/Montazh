"""voice — озвучка и анализ речи.

- TTS: Piper (локально, бесплатно, казахские голоса ISSAI) или ElevenLabs (только если есть ключ и просьба).
- Автовыбор голоса: каждый голос читает фрагмент, Whisper распознаёт — берём самый разборчивый.
- Тайминги слов: Whisper word timestamps + выравнивание с точным текстом пользователя.
- Видео/аудио пользователя: распознавание, удаление лишних пауз и неудачных дублей (EDL).
"""
import difflib
import json
import os
import re
import subprocess
import sys
import wave

import numpy as np

from . import core as C

sys.path.insert(0, os.path.join(C.SKILLS, "montazh-kz", "scripts"))
PIPER_DIR = os.path.expanduser("~/.cache/matin-piper")
PIPER_MODEL = "kk_KZ-issai-high"
PIPER_URL = "https://huggingface.co/rhasspy/piper-voices/resolve/main/kk/kk_KZ/issai/high/"
SPEAKERS = {0: ("ер", "ISSAI M2"), 1: ("ер", "ISSAI M1 Iseke"), 2: ("әйел", "ISSAI F3"),
            3: ("әйел", "ISSAI F1 Raya"), 4: ("әйел", "ISSAI F1"), 5: ("әйел", "ISSAI F2")}
GAP, LEAD = 0.28, 0.35


def parse_words(text):
    out = []
    for m in re.finditer(r"\*([^*]+)\*|(\S+)", text):
        if m.group(1):
            for w in m.group(1).split():
                out.append({"w": w, "a": True})
        else:
            tok = m.group(2)
            if out and not re.search(r"\w", tok):
                out[-1]["w"] += tok
            else:
                out.append({"w": tok, "a": False})
    return out


def norm(w):
    return re.sub(r"[^\w]", "", w.lower())


# ---------------------------------------------------------------- Piper
_PV = {}


def piper():
    if "v" not in _PV:
        import urllib.request
        from piper import PiperVoice
        os.makedirs(PIPER_DIR, exist_ok=True)
        m = os.path.join(PIPER_DIR, PIPER_MODEL + ".onnx")
        for path, url in ((m, PIPER_URL + PIPER_MODEL + ".onnx"), (m + ".json", PIPER_URL + PIPER_MODEL + ".onnx.json")):
            if not os.path.exists(path) or os.path.getsize(path) < 1000:
                print("скачиваю голосовую модель %s…" % os.path.basename(path))
                urllib.request.urlretrieve(url, path)
        _PV["v"] = PiperVoice.load(m, config_path=m + ".json")
    return _PV["v"]


def tts_piper(text, out_wav, speaker=0, speed=1.0):
    from piper import SynthesisConfig
    cfg = SynthesisConfig(speaker_id=int(speaker), length_scale=1.0 / float(speed or 1.0))
    with wave.open(out_wav, "wb") as wf:
        piper().synthesize_wav(text, wf, syn_config=cfg)


def tts_eleven(text, out_wav, voice_id, model="eleven_multilingual_v2"):
    import base64
    import urllib.request
    key = os.environ.get("ELEVENLABS_API_KEY")
    if not key:
        C.die("нет ELEVENLABS_API_KEY — используем Piper (бесплатно)")
    body = json.dumps({"text": text, "model_id": model}).encode()
    req = urllib.request.Request("https://api.elevenlabs.io/v1/text-to-speech/%s" % voice_id, data=body,
                                 headers={"xi-api-key": key, "Content-Type": "application/json"})
    mp3 = out_wav + ".mp3"
    open(mp3, "wb").write(urllib.request.urlopen(req, timeout=180).read())
    C.run(["ffmpeg", "-v", "error", "-y", "-i", mp3, "-ac", "1", "-ar", "24000", out_wav])


def wav_dur(p):
    with wave.open(p) as w:
        return w.getnframes() / float(w.getframerate())


# ---------------------------------------------------------------- Whisper
_WM = {}


def whisper(path, lang="kk", model="small", start=None, end=None):
    try:
        from faster_whisper import WhisperModel
    except Exception:
        return None
    if model not in _WM:
        _WM[model] = WhisperModel(model, device="cpu", compute_type="int8")
    cmd = ["ffmpeg", "-v", "error"]
    if start is not None:
        cmd += ["-ss", str(start)]
    cmd += ["-i", path]
    if end is not None:
        cmd += ["-t", str(end - (start or 0))]
    cmd += ["-vn", "-ac", "1", "-ar", "16000", "-f", "f32le", "-"]
    audio = np.frombuffer(subprocess.run(cmd, stdout=subprocess.PIPE).stdout, np.float32)
    if len(audio) < 1600:
        return []
    # окнами по 10 с без опоры на предыдущий текст: на казахском Whisper иначе
    # зацикливается («-ғығығы…») или «проглатывает» куски (приём из montazh-pro)
    sr, win, pos, ws = 16000, 10.0, 0.0, []
    dur = len(audio) / float(sr)
    off = start or 0
    while pos < dur - 0.3:
        seg = audio[int(pos * sr):int(min(dur, pos + win) * sr)]
        segs, _ = _WM[model].transcribe(seg, language=lang or None, word_timestamps=True, vad_filter=False,
                                       condition_on_previous_text=False, beam_size=5)
        got = [(w.word.strip(), w.start + pos, w.end + pos, w.probability) for sg in segs for w in (sg.words or [])]
        last = pos + win >= dur
        keep = [g for g in got if g[0] and (g[1] < pos + win - 1.0 or last)]
        for g in keep:
            if not ws or g[1] + off > ws[-1]["s"] + 0.02:
                ws.append({"w": g[0], "s": round(g[1] + off, 3), "e": round(g[2] + off, 3), "p": g[3]})
        if last:
            break
        pos = keep[-1][2] if keep and keep[-1][2] > pos + 1.0 else pos + win - 1.0
    return ws


def detect_lang(path, model="small", allowed=("kk", "ru")):
    """язык речи в видео/аудио (по первым 30 с): ничего не переводим, только узнаём"""
    try:
        from faster_whisper import WhisperModel
    except Exception:
        return "kk"
    if model not in _WM:
        _WM[model] = WhisperModel(model, device="cpu", compute_type="int8")
    pcm = subprocess.run(["ffmpeg", "-v", "error", "-t", "30", "-i", path, "-vn", "-ac", "1", "-ar", "16000",
                          "-f", "f32le", "-"], stdout=subprocess.PIPE).stdout
    audio = np.frombuffer(pcm, np.float32)
    if len(audio) < 16000:
        return "kk"
    _, info = _WM[model].transcribe(audio, language=None, beam_size=1)
    probs = dict(info.all_language_probs or [(info.language, info.language_probability)])
    best = max(allowed, key=lambda l: probs.get(l, 0))
    print("язык речи: %s (%s)" % (best, ", ".join("%s %.2f" % (l, probs.get(l, 0)) for l in allowed)))
    return best


def align(user, heard):
    import montazh as M
    return M.align(user, heard)


def spread(user, t0, t1):
    chars = [len(w["w"]) + 1 for w in user]
    tot = float(sum(chars)) or 1
    out, acc = [], 0
    for w, c in zip(user, chars):
        a = t0 + (t1 - t0) * acc / tot
        acc += c
        b = t0 + (t1 - t0) * acc / tot
        out.append(dict(w, s=round(a, 3), e=round(b - 0.02, 3)))
    return out


def intelligibility(text, heard):
    a = " ".join(norm(w) for w in text.split())
    b = " ".join(norm(w["w"]) for w in heard or [])
    return difflib.SequenceMatcher(None, a, b).ratio()


def auto_speaker(sample, wd, speed=1.05, gender=None):
    """каждый голос Piper читает фрагмент → Whisper → берём самый разборчивый"""
    res = []
    for sp, (g, nm) in SPEAKERS.items():
        if gender and g != gender:
            continue
        p = os.path.join(wd, "probe_%d.wav" % sp)
        tts_piper(sample, p, sp, speed)
        heard = whisper(p)
        sc = intelligibility(sample, heard) if heard is not None else 0
        res.append((sc, sp))
        print("  голос %d (%s, %s): разборчивость %d%%" % (sp, g, nm, sc * 100))
    res.sort(reverse=True)
    return res[0][1], res


# ---------------------------------------------------------------- TTS → таймлайн
def synthesize(plan, wd):
    vc = plan.get("voice", {})
    os.makedirs(wd, exist_ok=True)
    speed = float(vc.get("speed", 1.05))
    sp = vc.get("speaker", "auto")
    if vc.get("engine", "piper") == "piper" and sp in ("auto", None):
        sample = " ".join(re.sub(r"\*", "", s["text"]) for s in plan["scenes"][:2])
        g = {"female": "әйел", "әйел": "әйел", "male": "ер", "ер": "ер"}.get(vc.get("gender"))
        sp, table = auto_speaker(sample, wd, speed, g)
        vc["speaker"] = sp
        vc["auto_scores"] = {str(s): round(v, 3) for v, s in table}
        print("выбран голос %d — %s (%s)" % (sp, SPEAKERS[sp][1], SPEAKERS[sp][0]))
    t = LEAD
    scenes, parts = [], []
    for i, sc in enumerate(plan["scenes"]):
        wp = os.path.join(wd, "scene%02d.wav" % i)
        say = re.sub(r"\*", "", sc.get("speak") or sc["text"])
        if vc.get("engine") == "elevenlabs":
            tts_eleven(say, wp, vc["voice_id"], vc.get("model", "eleven_multilingual_v2"))
        else:
            tts_piper(say, wp, sp, speed)
        d = wav_dur(wp)
        user = parse_words(sc["text"])
        heard = whisper(wp, plan.get("lang", "kk"))
        if heard:
            ws, q = align(user, heard)
            if q < 0.4:
                ws = spread(user, 0.05, d - 0.08)
        else:
            ws, q = spread(user, 0.05, d - 0.08), 0
        hold = 2.6 if sc.get("role") == "cta" else 0.0
        scenes.append({"i": i, "s": round(t, 3), "speech_e": round(t + d, 3), "e": round(t + d + hold, 3), "match": round(q, 2),
                       "words": [dict(w, s=round(w["s"] + t, 3), e=round(w["e"] + t, 3)) for w in ws]})
        parts.append((wp, t))
        t += d + hold + GAP
    total = t - GAP + 0.3
    sr = 48000
    track = np.zeros(int(total * sr) + sr, np.float32)
    for wp, st in parts:
        x = np.frombuffer(subprocess.run(["ffmpeg", "-v", "error", "-i", wp, "-ac", "1", "-ar", str(sr), "-f", "f32le", "-"],
                                         stdout=subprocess.PIPE).stdout, np.float32)
        i0 = int(st * sr)
        track[i0:i0 + len(x)] += x[:len(track) - i0]
    raw = os.path.join(wd, "voice_raw.wav")
    with wave.open(raw, "wb") as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(sr)
        w.writeframes((np.clip(track[:int(total * sr)], -1, 1) * 32767).astype(np.int16).tobytes())
    tl = {"dur": round(total, 3), "scenes": scenes, "voice_raw": raw, "speaker": sp}
    C.jsave(os.path.join(wd, "timeline.json"), tl)
    return tl


# ---------------------------------------------------------------- речь из видео/аудио: паузы и дубли
def edit_list(words, dur, max_gap=0.45, keep_gap=0.18, lead=0.15):
    """сегменты исходника, которые оставляем: без длинных пауз и без неудачных дублей"""
    if not words:
        return [[0.0, dur]], []
    drop = set()
    toks = [norm(w["w"]) for w in words]
    n = len(words)
    for i in range(n):                         # дубль: те же ≥3 слова повторяются в пределах 10 с
        for j in range(i + 3, min(n, i + 40)):
            if words[j]["s"] - words[i]["s"] > 10:
                break
            k = 0
            while j + k < n and i + k < j and toks[i + k] == toks[j + k] and toks[i + k]:
                k += 1
            if k >= 3:
                for x in range(i, j):          # всё от начала неудачного дубля до повтора
                    drop.add(x)
                break
    kept = [w for i, w in enumerate(words) if i not in drop]
    segs = []
    cur = [max(0.0, kept[0]["s"] - lead), kept[0]["e"]]
    for w in kept[1:]:
        if w["s"] - cur[1] > max_gap:
            cur[1] = min(cur[1] + keep_gap / 2, w["s"])
            segs.append(cur)
            cur = [max(cur[1], w["s"] - keep_gap / 2), w["e"]]
        else:
            cur[1] = w["e"]
    cur[1] = min(dur, cur[1] + 0.35)
    segs.append(cur)
    return [[round(a, 3), round(b, 3)] for a, b in segs], sorted(drop)


def remap(t, segs):
    """время исходника → время после монтажа"""
    acc = 0.0
    for a, b in segs:
        if t < a:
            return acc
        if t <= b:
            return acc + t - a
        acc += b - a
    return acc


def from_media(plan, wd, media, text=None):
    """видео/аудио пользователя: Whisper, выравнивание с текстом, EDL без пауз и дублей"""
    os.makedirs(wd, exist_ok=True)
    info = json.loads(C.run(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "json", media]))
    dur = float(info["format"]["duration"])
    lang = plan.get("lang", "auto")
    if lang in ("auto", None, ""):
        lang = plan["lang"] = detect_lang(media)
    heard = whisper(media, lang) or []
    print("распознано слов: %d" % len(heard))
    segs, dropped = edit_list(heard, dur, plan.get("max_gap", 0.45)) if plan.get("cut_pauses", True) else ([[0, dur]], [])
    kept = [w for i, w in enumerate(heard) if i not in set(dropped)]
    out_words = [dict(w, s=round(remap(w["s"], segs), 3), e=round(remap(w["e"], segs), 3)) for w in kept]
    total = sum(b - a for a, b in segs)
    # сцены: из текста пользователя (точный) или из распознанного
    if plan.get("scenes"):
        user, owner = [], []
        for i, sc in enumerate(plan["scenes"]):
            ws = parse_words(sc["text"])
            user += ws
            owner += [i] * len(ws)
        al, q = align(user, out_words) if out_words else (spread(user, 0.2, total - 0.2), 0)
    else:
        from . import scriptgen as S
        txt = " ".join(w["w"] for w in out_words)
        sub = S.plan_from_text(txt, plan["name"], plan.get("style", "auto"), plan.get("level", 5))
        plan["scenes"] = sub["scenes"]
        plan.setdefault("analysis", sub["analysis"])
        user, owner = [], []
        for i, sc in enumerate(plan["scenes"]):
            ws = parse_words(sc["text"])
            user += ws
            owner += [i] * len(ws)
        al, q = align(user, out_words)
    scenes = []
    for i in range(len(plan["scenes"])):
        ws = [w for w, o in zip(al, owner) if o == i]
        if not ws:
            continue
        scenes.append({"i": i, "s": ws[0]["s"], "speech_e": ws[-1]["e"], "words": ws})
    for i, sc in enumerate(scenes):
        sc["e"] = round(scenes[i + 1]["s"] - 0.02, 3) if i + 1 < len(scenes) else round(total, 3)
        sc["s"] = 0.0 if i == 0 else sc["s"]
    # нет призыва в речи → финальный CTA-экран 2.8 с (кадр держится, поверх — телефон, кнопка, курсор).
    # Текст кнопки — только тот, что дал пользователь (--cta), иначе нейтральный «Direct-ке жазыңыз».
    cta = plan.setdefault("cta", {})
    if lang == "ru" and cta.get("button") in (None, "Direct-ке жазыңыз"):
        cta["button"] = "Напишите в Direct"
    if scenes and plan["scenes"][scenes[-1]["i"]].get("role") != "cta" and plan.get("cta_tail", True):
        plan["scenes"] = [p for p in plan["scenes"] if not p.get("tail")]
        plan["scenes"].append({"role": "cta", "text": "", "head": cta.get("button", "Direct-ке жазыңыз").upper(),
                               "tail": True})
        t0 = round(total, 3)
        scenes[-1]["e"] = t0
        scenes.append({"i": len(plan["scenes"]) - 1, "s": t0, "speech_e": t0, "e": round(t0 + 2.8, 3), "words": []})
        total = t0 + 2.8
    tl = {"dur": round(total, 3), "scenes": scenes, "segments": segs, "dropped_words": len(dropped),
          "match": round(q, 2), "source_dur": round(dur, 3)}
    C.jsave(os.path.join(wd, "timeline.json"), tl)
    print("монтаж речи: %.1f с → %.1f с (паузы/дубли убраны), совпадение с текстом %d%%" % (dur, total, q * 100))
    return tl
