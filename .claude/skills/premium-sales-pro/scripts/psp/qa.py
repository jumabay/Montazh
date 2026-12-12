"""qa — автоматическая проверка готового ролика (15 пунктов) + контрольный лист кадров."""
import json
import os
import re

import numpy as np

from . import core as C

IGNORE_OVERLAP = {"particles", "sparkle", "confetti", "lines", "burst", "light_sweep", "shine", "glass_card", "cursor",
                  "tap", "arrow", "floating_icons"}


def ffprobe(path):
    return json.loads(C.run(["ffprobe", "-v", "error", "-show_entries",
                             "stream=codec_type,codec_name,width,height,r_frame_rate,pix_fmt,duration,sample_rate:format=duration",
                             "-of", "json", path]))


def inter(a, b):
    x0, y0, x1, y1 = max(a[0], b[0]), max(a[1], b[1]), min(a[2], b[2]), min(a[3], b[3])
    return max(0, x1 - x0) * max(0, y1 - y0)


def area(a):
    return max(1, (a[2] - a[0]) * (a[3] - a[1]))


def run_qa(video, plan, tl, wd, style, person=None, frames_path=None, whisper_check=True):
    R = []

    def add(name, ok, detail=""):
        R.append({"check": name, "ok": bool(ok), "detail": detail})

    # 1–2. формат и воспроизводимость
    pr = ffprobe(video)
    vs = [s for s in pr["streams"] if s["codec_type"] == "video"]
    au = [s for s in pr["streams"] if s["codec_type"] == "audio"]
    v = vs[0] if vs else {}
    fps = eval(v.get("r_frame_rate", "0/1")) if v else 0
    fmt_ok = v.get("codec_name") == "h264" and v.get("width") == C.W and v.get("height") == C.H and \
        v.get("pix_fmt") == "yuv420p" and abs(fps - C.FPS) < 0.01 and au and au[0]["codec_name"] == "aac"
    add("Формат: MP4 H.264 1080×1920 30 fps + AAC", fmt_ok,
        "%s %sx%s %.2f fps %s, аудио %s" % (v.get("codec_name"), v.get("width"), v.get("height"), fps, v.get("pix_fmt"),
                                            au[0]["codec_name"] if au else "НЕТ"))
    err = C.run(["ffmpeg", "-v", "error", "-i", video, "-f", "null", "-"], check=False).strip()
    add("Видео воспроизводится (полное декодирование без ошибок)", not err, err[:200] or "0 ошибок")
    vd, ad = float(v.get("duration", 0)), float(au[0].get("duration", 0)) if au else 0
    add("Звук и изображение одной длины (синхронность)", abs(vd - ad) < 0.1, "видео %.2f с, звук %.2f с" % (vd, ad))
    # 3. чёрные/замёрзшие кадры
    bd = C.run(["ffmpeg", "-v", "info", "-i", video, "-vf", "blackdetect=d=0.2:pix_th=0.04", "-an", "-f", "null", "-"], check=False)
    blacks = re.findall(r"black_start:([\d.]+)", bd)
    add("Нет пустых/чёрных кадров", not blacks, "чёрные участки: %s" % (blacks or "нет"))
    fz = C.run(["ffmpeg", "-v", "info", "-i", video, "-vf", "freezedetect=n=0.0008:d=2.5", "-an", "-f", "null", "-"], check=False)
    freezes = re.findall(r"freeze_start: ([\d.]+)", fz)
    add("Нет «замёрзших» участков > 2.5 с", not freezes, "замирания: %s" % (freezes or "нет"))
    # 4. громкость и голос над музыкой
    eb = C.run(["ffmpeg", "-v", "info", "-i", video, "-af", "ebur128", "-f", "null", "-"], check=False)
    m = re.findall(r"I:\s+(-?[\d.]+) LUFS", eb)
    lufs = float(m[-1]) if m else None
    add("Громкость под Reels (−16…−12 LUFS)", lufs is not None and -16.5 <= lufs <= -11.5, "%s LUFS" % lufs)
    mixs = C.jload(os.path.join(wd, "mix_stats.json")) if os.path.exists(os.path.join(wd, "mix_stats.json")) else {}
    vom = mixs.get("voice_over_music_db")
    add("Голос слышен на фоне музыки (≥ 12 дБ над музыкой)", vom is None or vom >= 12,
        "голос громче музыки на %s дБ (медиана), 5-й перцентиль %s дБ" % (vom, mixs.get("min_db")))
    # 5. синхронность субтитров (Whisper по готовому звуку)
    words = [w for sc in tl["scenes"] for w in sc["words"]]
    if whisper_check:
        from . import voice as V
        heard = V.whisper(video, plan.get("lang", "kk")) or []
        if heard:
            al, q = V.align([{"w": w["w"], "a": w.get("a", False)} for w in words], heard)
            offs = [abs(a["s"] - w["s"]) for a, w in zip(al, words)]
            med = float(np.median(offs)) if offs else 9
            add("Субтитры синхронны с голосом (медиана |Δ| ≤ 0.15 с)", med <= 0.15 and q >= 0.5,
                "медиана сдвига %.3f с, распознано и сопоставлено %d%% слов" % (med, q * 100))
        else:
            add("Субтитры синхронны с голосом", False, "Whisper недоступен")
    # 6–9. раскладка
    lay = C.jload(os.path.join(wd, "layout.json"))
    items = lay["items"]
    by_t = {}
    for it in items:
        by_t.setdefault(it["t"], []).append(it)
    clipped, outside, overlaps, face_hits = set(), set(), [], set()
    for t, its in by_t.items():
        for it in its:
            b = it["box"]
            if it["role"] in ("headline", "subtitle", "behind") and it["kind"] not in IGNORE_OVERLAP:
                if b[0] <= 0 or b[2] >= C.W or b[1] <= 0 or b[3] >= C.H:
                    clipped.add(it["id"])
                if b[0] < C.SAFE_L - 40 or b[2] > C.SAFE_R + 40 or b[1] < C.SAFE_T - 60 or b[3] > C.SAFE_B + 30:
                    outside.add(it["id"])
        main = [it for it in its if it["kind"] not in IGNORE_OVERLAP and it["role"] != "behind"]
        for i in range(len(main)):
            for j in range(i + 1, len(main)):
                a, b = main[i], main[j]
                if {a["kind"], b["kind"]} <= {"button", "cursor"}:
                    continue
                ov = inter(a["box"], b["box"]) / min(area(a["box"]), area(b["box"]))
                if ov > 0.06:
                    overlaps.append((t, a["id"], b["id"], round(ov, 2)))
        if person is not None:
            f = person.face(t)
            core = [f[0] + (f[2] - f[0]) * 0.12, f[1] + (f[3] - f[1]) * 0.25, f[2] - (f[2] - f[0]) * 0.12, f[3] - (f[3] - f[1]) * 0.05]
            for it in its:
                if it["role"] in ("headline", "graphic", "subtitle") and it["kind"] not in IGNORE_OVERLAP:
                    if inter(core, it["box"]) > 0.02 * area(core):
                        face_hits.add(it["id"])
    add("Нет обрезанного текста (края кадра)", not clipped, ", ".join(sorted(clipped)) or "всё в кадре")
    add("Текст и графика внутри safe zone Reels", not outside, ", ".join(sorted(outside)) or "ок")
    ov_ids = sorted(set((a, b) for _, a, b, _ in overlaps))
    add("Элементы не накладываются друг на друга", not overlaps,
        ("%d кадров с наложением: %s" % (len(overlaps), ov_ids[:6])) if overlaps else "наложений нет")
    if person is not None:
        add("Лицо (глаза, рот) не перекрыто", not face_hits, ", ".join(sorted(face_hits)) or "лицо свободно")
    els = lay["elements"]
    dead = [e["id"] for e in els if lay["active"].get(e["id"], 0) == 0 and e["e"] - e["s"] > 0.15]
    add("Все анимации отработали (каждый элемент появился в кадре)", not dead,
        "%d элементов, не показались: %s" % (len(els), dead[:8] or "0"))
    crs = [it["cr"] for it in items if it.get("cr") and it["role"] in ("headline", "behind")]
    low = [c for c in crs if c < 3.0]
    add("Заголовки читаются (контраст ≥ 3:1 к фону)", len(low) <= max(1, len(crs) // 20),
        "медиана контраста %.1f:1, ниже 3:1 — %d из %d замеров" % (float(np.median(crs)) if crs else 0, len(low), len(crs)))
    # 10. казахские буквы
    texts = [sc.get("head", "") for sc in plan["scenes"]] + [sc["text"] for sc in plan["scenes"]] + \
        [plan.get("cta", {}).get("button", "")]
    chars = set("".join(texts).replace("*", "")) - set(" \n")
    miss = {}
    for fname in {style["head_font"], style["sub_font"], "black", "xbold"}:
        cm = C.font_cmap(fname)
        mm = [c for c in chars if ord(c) not in cm]
        if mm:
            miss[fname] = "".join(mm)
    kz_used = "".join(sorted(set(C.KAZ_LETTERS) & chars))
    add("Казахские буквы отображаются (есть в шрифтах)", not miss, "использованы: %s; нет глифов: %s" % (kz_used, miss or "—"))
    # 11. CTA
    last = tl["scenes"][-1]
    role_last = plan["scenes"][last["i"]].get("role")
    btn = [e for e in els if e["name"] == "button"]
    hold = last["e"] - last["speech_e"]
    add("Есть продающий призыв (кнопка + CTA в конце, финал держится ≥ 2.5 с)",
        role_last == "cta" and btn and hold >= 2.4, "роль последней сцены: %s, кнопок: %d, финал держится %.1f с после речи" % (
            role_last, len(btn), hold))
    # 12. стиль
    fr = grab(video, [vd * k for k in (0.2, 0.4, 0.6, 0.8)])
    acc = np.array(C.hex_rgb(style["accent"]), np.float32)
    shares = [float((np.abs(f.astype(np.float32) - acc).sum(2) < 90).mean()) for f in fr]
    add("Соответствие стилю (акцентный цвет стиля присутствует)", sum(s > 0.0015 for s in shares) >= 2,
        "%s; доля акцента в кадрах: %s" % (style["name"], [round(s * 100, 2) for s in shares]))
    # 13. контрольные кадры
    if frames_path:
        times = [vd * (k + 0.5) / 12 for k in range(12)]
        imgs = grab(video, times)
        sheet(imgs, ["%.1f с" % t for t in times], frames_path)
        add("Контрольные кадры извлечены для визуальной проверки", os.path.exists(frames_path), frames_path)
    ok = all(r["ok"] for r in R)
    rep = {"video": video, "ok": ok, "checks": R}
    C.jsave(os.path.join(wd, "qa.json"), rep)
    return rep


def grab(video, times):
    out = []
    for t in times:
        raw = __import__("subprocess").run(["ffmpeg", "-v", "error", "-ss", "%.3f" % t, "-i", video, "-frames:v", "1",
                                            "-f", "rawvideo", "-pix_fmt", "rgb24", "-"], stdout=-1).stdout
        if len(raw) == C.W * C.H * 3:
            out.append(np.frombuffer(raw, np.uint8).reshape(C.H, C.W, 3).copy())
    return out


def sheet(frames, labels, path, cols=4, tw=270, th=480):
    from PIL import Image, ImageDraw
    rows = (len(frames) + cols - 1) // cols
    out = Image.new("RGB", (cols * tw + (cols + 1) * 10, rows * (th + 44) + 10), (22, 22, 24))
    d = ImageDraw.Draw(out)
    f = C.font("bold", 22)
    for i, (fr, lb) in enumerate(zip(frames, labels)):
        im = Image.fromarray(fr).resize((tw, th), Image.LANCZOS)
        x = 10 + (i % cols) * (tw + 10)
        y = 10 + (i // cols) * (th + 44)
        out.paste(im, (x, y))
        d.text((x + 4, y + th + 8), lb[:30], font=f, fill=(235, 235, 235))
    os.makedirs(os.path.dirname(path) or ".", exist_ok=True)
    out.save(path, quality=90)
    return path


def guides(fr):
    """safe zone (жёлтая), зоны заголовка/субтитров (голубые) — только для раскадровки"""
    import cv2
    o = fr.copy()
    cv2.rectangle(o, (0, 0), (C.W, C.SAFE_T), (230, 60, 60), -1)
    cv2.rectangle(o, (0, C.SAFE_B), (C.W, C.H), (230, 60, 60), -1)
    cv2.rectangle(o, (C.LOW_R, C.LOW_Y), (C.W, C.H), (230, 60, 60), -1)
    fr[:] = (fr * 0.88 + o * 0.12).astype(np.uint8)
    pts = np.array([(C.SAFE_L, C.SAFE_T), (C.SAFE_R, C.SAFE_T), (C.SAFE_R, C.LOW_Y), (C.LOW_R, C.LOW_Y), (C.LOW_R, C.SAFE_B),
                    (C.SAFE_L, C.SAFE_B)], np.int32)
    cv2.polylines(fr, [pts], True, (255, 214, 0), 4)
    for y in (C.HEAD_Y0, C.HEAD_Y1, C.SUB_Y0, C.SUB_Y1):
        cv2.line(fr, (C.SAFE_L, y), (C.SAFE_L + 40, y), (90, 200, 255), 4)
        cv2.line(fr, (C.SAFE_R - 40, y), (C.SAFE_R, y), (90, 200, 255), 4)


def print_report(rep):
    for r in rep["checks"]:
        print(("  ✅ " if r["ok"] else "  ❌ ") + r["check"] + " — " + str(r["detail"]))
    print("ИТОГ QA: " + ("ВСЁ ОК" if rep["ok"] else "ЕСТЬ ЗАМЕЧАНИЯ"))
