#!/usr/bin/env python3
"""PREMIUM SALES PRO — продающие Reels с максимумом анимации (казахский — основной, русский — дополнительный).

Команды (из корня проекта):
  check | setup                         — окружение (ffmpeg, mediapipe, whisper, piper)
  styles                                — 10 стилей
  new  --name N (--text "…" | --text-file F | --video V | --audio A | --photos a,b | --videos a,b |
        --product "…" --benefits "…;…") [--style auto] [--level 5] [--cta "…"] [--insta @acc] [--gender female|male]
                                        — анализ + продающий план → Мәтін/<N>.psp.json
  voice       PLAN                      — озвучка/распознавание, тайминги слов, (видео: паузы, дубли, кадрирование)
  storyboard  PLAN                      — Раскадровка/<N>_раскадровка.jpg
  render      PLAN [--max-mb 90] [--workers 4] [--no-qa]
                                        — Дайын/<N>_vK.mp4 + звук + QA + обложка, SRT, описание, хуки, Stories
  qa          PLAN VIDEO                — повторная проверка
  catalog                               — визуальный каталог всех анимаций/графики/переходов (тест)
"""
import argparse
import warnings
warnings.filterwarnings("ignore", category=DeprecationWarning)
import os
import shutil
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
VENV = "/opt/mzpro" if (os.path.isdir("/opt/mzpro") or os.access("/opt", os.W_OK)) else os.path.expanduser("~/.mzpro")
NEED = ("numpy", "cv2", "PIL", "mediapipe", "fontTools", "piper", "faster_whisper")


def missing():
    out = []
    for m in NEED:
        try:
            __import__(m)
        except Exception:
            out.append(m)
    return out


def maybe_reexec():
    if not missing():
        return
    py = os.path.join(VENV, "bin", "python")
    if os.path.isfile(py) and os.path.realpath(py) != os.path.realpath(sys.executable) and "PSP_REEXEC" not in os.environ:
        os.environ["PSP_REEXEC"] = "1"
        os.execv(py, [py] + sys.argv)


def cmd_setup(a):
    pro = os.path.join(HERE, "..", "..", "montazh-pro", "scripts", "pro.py")
    subprocess.run([sys.executable, pro, "setup"])
    if not egl_ok() and shutil.which("apt-get"):
        # MediaPipe (лицо/сегментация) требует системную libEGL
        subprocess.run("apt-get install -y -q libegl1 libgles2 || (apt-get update -q && apt-get install -y -q libegl1 libgles2)",
                       shell=True)
    py = os.path.join(VENV, "bin", "python")
    if shutil.which("uv") and os.path.isfile(py):
        r = subprocess.run(["uv", "pip", "install", "-q", "--python", py, "piper-tts", "fonttools"])
    else:
        r = subprocess.run([py if os.path.isfile(py) else sys.executable, "-m", "pip", "install", "-q", "piper-tts", "fonttools"])
    subprocess.run([py if os.path.isfile(py) else sys.executable, "-c",
                    "import sys; sys.path.insert(0, %r); from psp import voice; voice.piper()" % HERE])
    print("ГОТОВО" if r.returncode == 0 else "ОШИБКА установки")


def egl_ok():
    import ctypes.util
    return bool(ctypes.util.find_library("EGL"))


def cmd_check(a):
    miss = missing()
    if not egl_ok():
        miss = miss + ["libEGL (системная, для режима с человеком)"]
    ok = not miss and shutil.which("ffmpeg")
    print("Python", sys.version.split()[0], sys.executable)
    print("нет модулей: %s → `python3 %s setup`" % (", ".join(miss), __file__) if miss else "модули: ок")
    if not shutil.which("ffmpeg"):
        print("нет ffmpeg: apt-get install -y ffmpeg")
    from psp import core as C
    for f in C.FONT_FILES:
        if not os.path.exists(C.font_path(f)):
            print("нет шрифта", f)
            ok = False
    print("ГОТОВО" if ok else "НЕ ГОТОВО")


def plan_paths(path):
    from psp import core as C
    plan = C.jload(path)
    wd = os.path.join(C.DIRS["work"], plan["name"])
    os.makedirs(wd, exist_ok=True)
    return plan, wd


def cmd_styles(a):
    from psp import styles
    for k, n, d in styles.listing():
        print("  %-16s %-16s %s" % (k, n, d))
    print("  по умолчанию для экспертных видео: %s" % styles.DEFAULT_EXPERT)


def cmd_new(a):
    from psp import core as C, scriptgen as S
    src = {"type": "text"}
    text = a.text
    if a.text_file:
        text = open(a.text_file, encoding="utf-8").read()
    if a.product:
        text = S.draft_from_brief(a.product, [b for b in (a.benefits or "").split(";") if b.strip()], a.cta or "Direct-ке жазыңыз!")
        print("ЧЕРНОВИК сценария из описания (нужно одобрение):\n  " + text)
    if a.video:
        src = {"type": "video", "path": a.video}
    elif a.audio:
        src = {"type": "audio", "path": a.audio}
    elif a.photos:
        src = {"type": "photos", "paths": a.photos.split(",")}
    elif a.videos:
        src = {"type": "videos", "paths": a.videos.split(",")}
    voice = {"engine": "piper", "speaker": "auto", "speed": a.speed}
    if a.gender:
        voice["gender"] = a.gender
    if text:
        plan = S.plan_from_text(text, a.name, a.style, a.level, a.cta, a.insta, voice, src, a.speed)
    elif src["type"] in ("video", "audio"):
        plan = {"engine": "premium-sales-pro", "name": a.name, "lang": a.lang, "style": a.style, "level": a.level,
                "source": src, "music": "auto", "cta": {"button": a.cta or "Direct-ке жазыңыз", "insta": a.insta}, "scenes": []}
    else:
        C.die("нужен текст (--text/--text-file) или видео/аудио")
    # язык: для текста — по буквам (Ә Ғ Қ Ң Ө Ұ Ү Һ І → kk), для видео/аудио — определит Whisper
    if a.lang != "auto":
        plan["lang"] = a.lang
    elif text:
        plan["lang"] = "kk" if any(ch in text.lower() for ch in "әғқңөұүһі") or not any(
            "а" <= ch <= "я" for ch in text.lower()) else "ru"
    else:
        plan["lang"] = "auto"
    out = os.path.join(C.DIRS["plans"], a.name + ".psp.json")
    C.jsave(out, plan)
    an = plan.get("analysis", {})
    print("ПЛАН: " + out)
    if an:
        print("  ниша: %s | ЦА: %s" % (an["niche_name"], an["audience"]))
        print("  боли: " + "; ".join(an["pains"]))
        print("  структура: %s → %s" % (an["framework"], " · ".join(an["structure"])))
        for sc in plan["scenes"]:
            print("  [%-8s] %-30s | %s" % (sc["role"], sc["head"], sc["text"]))
        if an.get("missing"):
            print("  нет в тексте (не выдумываем): " + "; ".join(an["missing"]))


def cmd_voice(a):
    from psp import core as C, voice as V
    plan, wd = plan_paths(a.plan)
    src = plan.get("source", {"type": "text"})
    if src["type"] in ("video", "audio"):
        tl = V.from_media(plan, wd, src["path"])
        if src["type"] == "video":
            from psp import person
            person.prepare(src["path"], tl["segments"], wd)
            tl["voice_raw"] = os.path.join(wd, "voice_raw.wav")
            tl["denoise"] = True
        else:
            cut_audio(src["path"], tl["segments"], os.path.join(wd, "voice_raw.wav"))
            tl["voice_raw"] = os.path.join(wd, "voice_raw.wav")
            tl["denoise"] = True
        C.jsave(os.path.join(wd, "timeline.json"), tl)
        C.jsave(a.plan, plan)
    else:
        tl = V.synthesize(plan, wd)
        C.jsave(a.plan, plan)
    print("таймлайн: %.1f с" % tl["dur"])
    for sc in tl["scenes"]:
        ps = plan["scenes"][sc["i"]]
        print("  %5.1f–%5.1f [%s] %s" % (sc["s"], sc["e"], ps.get("role"), ps["text"][:70]))
    if tl["dur"] > 60:
        print("ВНИМАНИЕ: ролик длиннее 60 с")


def cut_audio(src, segs, dst):
    from psp import core as C
    parts = ";".join("[0:a]atrim=start=%.3f:end=%.3f,asetpts=PTS-STARTPTS[a%d]" % (a, b, i) for i, (a, b) in enumerate(segs))
    fc = parts + ";" + "".join("[a%d]" % i for i in range(len(segs))) + "concat=n=%d:v=0:a=1[a]" % len(segs)
    C.run(["ffmpeg", "-v", "error", "-y", "-i", src, "-filter_complex", fc, "-map", "[a]", "-ac", "1", "-ar", "48000", dst])


def build(plan, wd):
    from psp import core as C, styles, compose
    tlp = os.path.join(wd, "timeline.json")
    if not os.path.exists(tlp):
        C.die("сначала: psp.py voice <план>")
    tl = C.jload(tlp)
    st = styles.resolve(plan.get("style", "auto"))
    src = plan.get("source", {"type": "text"})
    person = None
    if src["type"] == "video":
        from psp.person import Person
        person = Person(wd, st, int(plan.get("level", 5)))
    d = compose.Director(plan, tl, st, person)
    media = {}
    paths = src.get("paths") or []
    for k, ts in enumerate(tl["scenes"]):
        ps = plan["scenes"][ts["i"]]
        m = ps.get("media") or (paths[k % len(paths)] if paths else None)
        if m:
            media[k] = compose.FrameSource(m, ts["s"])
    rend = compose.Renderer(plan, tl, st, d, person, media)
    return rend, tl, st, person


def cmd_storyboard(a):
    from psp import core as C, qa
    plan, wd = plan_paths(a.plan)
    rend, tl, st, person = build(plan, wd)
    times, labels = [], []
    for k, ts in enumerate(tl["scenes"]):
        ps = plan["scenes"][ts["i"]]
        els = sorted({round(e["s"], 2) for e in rend.d.els if e["scene"] == k and e["type"] == "graphic"
                      and e["spec"].get("g") not in qa.IGNORE_OVERLAP})
        pts = [min(ts["e"] - 0.1, t0 + 0.9) for t0 in els] or [ts["s"] + (ts["e"] - ts["s"]) * 0.6]
        if ps.get("role") == "cta":
            pts = [ts["s"] + 1.0, ts["e"] - 0.3]
        for t in pts[:3]:
            times.append(t)
            labels.append("%.1fс %s" % (t, ps.get("role")))
    frames = []
    for t in times[:16]:
        fr = rend.frame(t, log=True)
        qa.guides(fr)
        frames.append(fr)
    out = os.path.join(C.DIRS["sketch"], plan["name"] + "_раскадровка.jpg")
    qa.sheet(frames, labels[:16], out)
    print("РАСКАДРОВКА: %s (%d кадров)" % (out, len(frames)))
    print("стиль: %s | уровень анимации: %s | переходы: %s" % (st["name"], plan.get("level", 5),
                                                             ", ".join(t[2] for t in rend.d.trans)))
    print("элементов: %d, звуков: %d" % (len(rend.d.els), len(rend.d.sfx)))


def next_version(name):
    from psp import core as C
    os.makedirs(C.DIRS["out"], exist_ok=True)
    v = 1
    while os.path.exists(os.path.join(C.DIRS["out"], "%s_v%d.mp4" % (name, v))):
        v += 1
    return os.path.join(C.DIRS["out"], "%s_v%d.mp4" % (name, v)), v


def cmd_render(a):
    import time
    from psp import core as C, audio as A, compose, qa, deliver
    t0 = time.time()
    plan, wd = plan_paths(a.plan)
    rend, tl, st, person = build(plan, wd)
    dur = tl["dur"]
    # --- звук
    vraw = tl.get("voice_raw") or os.path.join(wd, "voice_raw.wav")
    vproc = A.process_voice(vraw, os.path.join(wd, "voice_proc.wav"), denoise=tl.get("denoise", False))
    voice = A.read_audio(vproc)
    n = int(round(dur * A.SR))
    voice = voice[:n] if len(voice) >= n else __import__("numpy").pad(voice, (0, n - len(voice)))
    sfx = A.sfx_track([(t, nm, v) for t, nm, v in rend.d.sfx], dur, os.path.join(wd, "sfx.wav"))[:n]
    mus = plan.get("music", "auto")
    music = None
    if mus == "auto":
        music, beats = A.music_bed(dur + 0.5, st["music"]["bpm"], st["music"]["mood"])
        A.write_wav(os.path.join(wd, "music.wav"), music)
    elif mus and mus != "none":
        music = A.read_audio(mus)
    lvl = int(plan.get("level", 5))
    mixed, mstem, stats = A.mix(voice, sfx, music, music_db=plan.get("music_db", -15.0),
                                sfx_gain={1: 0.25, 2: 0.32, 3: 0.4, 4: 0.45, 5: 0.5}[lvl])
    A.write_wav(os.path.join(wd, "mix.wav"), mixed)
    C.jsave(os.path.join(wd, "mix_stats.json"), stats)
    print("звук: голос над музыкой %s дБ, SFX: %d" % (stats.get("voice_over_music_db"), len(rend.d.sfx)))
    # --- видео
    print("рендер %.1f с (%d кадров) в %d процессах…" % (dur, int(dur * C.FPS), a.workers), flush=True)
    vid, nfr = compose.render_video(rend, wd, a.workers)
    out, ver = next_version(plan["name"])
    C.run(["ffmpeg", "-v", "error", "-y", "-i", vid, "-i", os.path.join(wd, "mix.wav"),
           "-af", "loudnorm=I=-14:TP=-1.5:LRA=11", "-map", "0:v", "-map", "1:a", "-c:v", "copy", "-c:a", "aac", "-b:a", "192k",
           "-ar", "48000", "-t", "%.3f" % (nfr / C.FPS), "-movflags", "+faststart", out])
    mb = os.path.getsize(out) / 1e6
    if a.max_mb and mb > a.max_mb:
        br = int(a.max_mb * 8e6 * 0.92 / max(1, dur)) - 192000
        tmp = out + ".tmp.mp4"
        C.run(["ffmpeg", "-v", "error", "-y", "-i", out, "-c:v", "libx264", "-preset", "medium", "-b:v", str(br),
               "-maxrate", str(br), "-bufsize", str(br * 2), "-pix_fmt", "yuv420p", "-c:a", "copy", "-movflags", "+faststart", tmp])
        os.replace(tmp, out)
        mb = os.path.getsize(out) / 1e6
    print("ВИДЕО: %s (%.1f с, %.1f МБ, %.0f с рендера)" % (out, dur, mb, time.time() - t0))
    words = [w for sc in tl["scenes"] for w in sc["words"]]
    sb = os.path.join(C.DIRS["sketch"], plan["name"] + "_раскадровка.jpg")
    pk = deliver.package(rend, plan, out, words, sb if os.path.exists(sb) else None)
    if not a.no_qa:
        fp = os.path.join(C.DIRS["sketch"], "%s_v%d_тексеру.jpg" % (plan["name"], ver))
        rep = qa.run_qa(out, plan, tl, wd, st, person, fp)
        qa.print_report(rep)
        C.jsave(os.path.splitext(out)[0] + "_qa.json", rep)
    print("ПАКЕТ: обложка %s | SRT %s | описание/хуки/Stories %s" % (pk["cover"], pk["srt"], pk["md"]))


def cmd_package(a):
    """пересобрать обложку, SRT и пакет описания к готовому видео (без рендера)"""
    from psp import core as C, deliver
    plan, wd = plan_paths(a.plan)
    rend, tl, st, person = build(plan, wd)
    words = [w for sc in tl["scenes"] for w in sc["words"]]
    sb = os.path.join(C.DIRS["sketch"], plan["name"] + "_раскадровка.jpg")
    pk = deliver.package(rend, plan, a.video, words, sb if os.path.exists(sb) else None)
    print("ПАКЕТ: обложка %s | SRT %s | описание/хуки/Stories %s" % (pk["cover"], pk["srt"], pk["md"]))


def cmd_qa(a):
    from psp import core as C, qa
    plan, wd = plan_paths(a.plan)
    rend, tl, st, person = build(plan, wd)
    rep = qa.run_qa(a.video, plan, tl, wd, st, person,
                    os.path.join(C.DIRS["sketch"], os.path.splitext(os.path.basename(a.video))[0] + "_тексеру.jpg"))
    qa.print_report(rep)


def cmd_catalog(a):
    """визуальный каталог: каждая анимация/элемент/переход отрисован на кадре"""
    import numpy as np
    from psp import core as C, styles, text_fx as T, motion as Mo, transitions as TR, compose, qa
    st = styles.resolve(a.style)
    ctx = compose.Ctx(st)
    bg = compose.Background(st)
    out_dir = a.out
    os.makedirs(out_dir, exist_ok=True)
    frames, labels = [], []
    for name in T.ALL:
        fr = bg.frame(1.0)
        for t in (1.2,):
            T.draw(fr, {"anim": name, "text": "Зейнетақы *ҚҰЖАТ* 250000", "s": 0, "e": 3, "y": 900, "size": 88, "value": 250000}, t, ctx)
        frames.append(fr)
        labels.append(name)
    p1 = qa.sheet(frames, labels, os.path.join(out_dir, "каталог_текст.jpg"), cols=8, tw=180, th=320)
    frames, labels = [], []
    spec_extra = {"items": ["Жеке есеп", "Қажетті құжаттар"], "value": 250000, "title": "Жеке есеп", "text": "Құжаттарды тексеру",
                  "price": None, "msgs": [["in", "Сәлеметсіз бе!"], ["out", "ПЕНСИЯ"]]}
    for name in Mo.all_names():
        fr = bg.frame(1.0)
        ctx.t = 1.5
        Mo.draw(fr, dict(spec_extra, g=name, s=0, e=4, x=540, y=900, fit=(900, 900)), 1.5, ctx)
        frames.append(fr)
        labels.append(name)
    p2 = qa.sheet(frames, labels, os.path.join(out_dir, "каталог_графика.jpg"), cols=10, tw=150, th=266)
    A = bg.frame(0.5)
    T.draw(A, {"anim": "pop", "text": "A СЦЕНА", "s": 0, "e": 3, "y": 900, "size": 120}, 1.0, ctx)
    B = np.ascontiguousarray(compose.Background(styles.resolve("luxury_gold")).frame(2.0))
    T.draw(B, {"anim": "pop", "text": "B СЦЕНА", "s": 0, "e": 3, "y": 900, "size": 120}, 1.0, ctx)
    frames, labels = [], []
    for name in TR.ALL:
        frames.append(np.ascontiguousarray(TR.TRANS[name](A, B, 0.45, 1)))
        labels.append(name)
    p3 = qa.sheet(frames, labels, os.path.join(out_dir, "каталог_переходы.jpg"), cols=8, tw=180, th=320)
    print("каталог:\n  %s\n  %s\n  %s" % (p1, p2, p3))


def main():
    maybe_reexec()
    ap = argparse.ArgumentParser(description="PREMIUM SALES PRO")
    sp = ap.add_subparsers(dest="cmd", required=True)
    sp.add_parser("check")
    sp.add_parser("setup")
    sp.add_parser("styles")
    p = sp.add_parser("new")
    p.add_argument("--name", required=True)
    for k in ("text", "text-file", "video", "audio", "photos", "videos", "product", "benefits", "cta", "insta", "gender"):
        p.add_argument("--" + k)
    p.add_argument("--style", default="auto")
    p.add_argument("--level", type=int, default=5, choices=[1, 2, 3, 4, 5])
    p.add_argument("--lang", default="auto", help="kk | ru | auto (по умолчанию: текст — по буквам, видео — Whisper)")
    p.add_argument("--speed", type=float, default=1.07)
    for c in ("voice", "storyboard"):
        p = sp.add_parser(c)
        p.add_argument("plan")
    p = sp.add_parser("render")
    p.add_argument("plan")
    p.add_argument("--max-mb", type=float, default=90)
    p.add_argument("--workers", type=int, default=4)
    p.add_argument("--no-qa", action="store_true")
    p = sp.add_parser("qa")
    p.add_argument("plan")
    p.add_argument("video")
    p = sp.add_parser("package")
    p.add_argument("plan")
    p.add_argument("video")
    p = sp.add_parser("catalog")
    p.add_argument("--style", default="auto")
    p.add_argument("--out", default="Раскадровка/каталог")
    a = ap.parse_args()
    {"check": cmd_check, "setup": cmd_setup, "styles": cmd_styles, "new": cmd_new, "voice": cmd_voice,
     "storyboard": cmd_storyboard, "render": cmd_render, "qa": cmd_qa, "package": cmd_package, "catalog": cmd_catalog}[a.cmd](a)


if __name__ == "__main__":
    main()
