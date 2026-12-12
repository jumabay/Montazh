"""deliver — пакет к ролику: обложка PNG, описание (kk), хэштеги, SRT, 3 альтернативных хука,
текст для Stories, ссылки для скачивания. Только формулировки из сценария и шаблоны-вопросы — без выдуманных фактов.
"""
import os
import re
import subprocess
import urllib.parse

import numpy as np

from . import core as C
from . import scriptgen as S
from . import motion as Mo


def clean(t):
    return re.sub(r"\*", "", t).strip()


def caption(plan):
    sc = plan["scenes"]
    nk = plan.get("analysis", {}).get("niche", "consult")
    if plan.get("caption"):           # описание, написанное Claude (например, казахское к русской речи)
        return plan["caption"], plan.get("tags") or S.NICHES[nk]["tags"][:8]
    hook = clean(sc[0]["text"])
    body = [clean(s["text"]) for s in sc[1:-1]]
    if sc[-1].get("tail"):
        body = [clean(s["text"]) for s in sc[1:-1]]
    cta = (clean(sc[-1]["text"]) if sc[-1].get("role") == "cta" else "") or plan.get("cta", {}).get("button", "")
    lines = ["❓ " + hook, ""]
    for b in body:
        lines.append(("✅ " if re.search(S.SOLUTION_RE, b.lower()) else "▪️ ") + b)
    lines += ["", "👉 " + cta]
    if plan.get("cta", {}).get("insta"):
        lines.append(plan["cta"]["insta"])
    tags = S.NICHES[nk]["tags"][:8]
    return "\n".join(lines), tags


def hooks(plan):
    nk = plan.get("analysis", {}).get("niche", "consult")
    first = clean(plan["scenes"][0]["text"]).lower()
    return [h for h in S.NICHES[nk]["hooks"] if h.lower() != first][:3]


def stories(plan):
    sc = plan["scenes"]
    cw = plan.get("cta", {}).get("word")
    if plan.get("stories"):
        return plan["stories"]
    sol = next((clean(s["text"]) for s in sc if s.get("role") == "solution"), "")
    hook = clean(sc[0]["text"])
    prob = next((clean(s["text"]) for s in sc if s.get("role") in ("problem", "agitate")), None)
    if prob is None:     # нет «боли» в тексте — второй тезис, без повтора хука и 3-го слайда
        prob = next((clean(s["text"]) for s in sc[1:] if s.get("text") and clean(s["text"]) not in (hook, sol)
                     and s.get("role") in ("solution", "benefit")), hook)
    return [
        "1-слайд: «%s» + сауалнама стикері: «Иә» / «Әлі жоқ»" % clean(sc[0]["text"]),
        "2-слайд: «%s» + «Сұрақ қою» стикері" % prob,
        "3-слайд: «%s»" % sol if sol else "3-слайд: жаңа Reels-ке сілтеме стикері",
        "4-слайд: «%s» + Direct-ке жазу батырмасы%s" % (plan.get("cta", {}).get("button", ""), (" (кодтық сөз: %s)" % cw) if cw else ""),
    ]


def cover(rend, plan, path, t=None):
    """обложка: кадр хука (или лучший кадр с лицом) + крупный заголовок в зоне 3:4"""
    from PIL import Image
    tl = rend.tl
    sc0 = tl["scenes"][0]
    t = t if t is not None else plan.get("cover_t", min(sc0["speech_e"], sc0["s"] + 1.6))
    person = getattr(rend, "person", None)
    if person is not None:
        # чистый кадр человека без надписей; затемняем только фон, лицо остаётся как есть
        i = person.idx(t)
        fr = person._read(i).copy()
        a = __import__("cv2").resize(person.alpha[i].astype(np.float32) / 255.0, (C.W, C.H))[:, :, None]
        fr = (fr.astype(np.float32) * (0.5 + 0.5 * a)).astype(np.uint8)
        f = person.face(t)
    else:
        fr = rend.frame(t).copy()
        fr = (fr.astype(np.float32) * 0.55).astype(np.uint8)
        f = None
    title = plan.get("cover_title") or plan["scenes"][0].get("head") or clean(plan["scenes"][0]["text"])
    from .text_fx import Block
    st = rend.st
    words = title.upper().split()
    if len(words) >= 2 and "*" not in title:
        words[-1] = "*%s*" % words[-1]
    b = Block(" ".join(words), "black", 120, 900, 3, "#FFFFFF", st["accent"], 0, 16, True)
    y = 760
    if f is not None:                  # заголовок над головой, никогда на лице
        head_top = person.head_top(f)
        y = int(C.clamp(head_top - 40 - b.h / 2 - 40, C.SAFE_T + b.h / 2 + 60, 760))
    Mo.glass_panel(fr, 540 - b.w / 2 - 50, y - b.h / 2 - 40, 540 + b.w / 2 + 50, y + b.h / 2 + 40, 44, "#0B1220", 1.2)
    C.blend_c(fr, b.sprite(), 540, y)
    sub = plan.get("cover_sub") or plan.get("analysis", {}).get("niche_name", "")
    if sub:
        s2 = C.text_sprite(sub.upper(), "xbold", 46, st["accent"], 0, "#000000", 8, tracking=4)
        C.blend_c(fr, s2, 540, (y - b.h / 2 - 90) if f is not None else (y + b.h / 2 + 110))
    Image.fromarray(fr).save(path)
    return path


def repo_links(paths):
    try:
        url = subprocess.run(["git", "remote", "get-url", "origin"], stdout=-1, stderr=-1).stdout.decode().strip()
        br = subprocess.run(["git", "rev-parse", "--abbrev-ref", "HEAD"], stdout=-1, stderr=-1).stdout.decode().strip()
    except Exception:
        return {}
    m = re.search(r"github\.com[:/]+([^/]+/[^/.]+)", url) or re.search(r"/git/([^/]+/[^/.]+)", url)
    if not m:
        return {}
    repo = m.group(1)
    return {p: "https://github.com/%s/blob/%s/%s" % (repo, br, urllib.parse.quote(p)) for p in paths}


def package(rend, plan, video, words, storyboard=None):
    from .subs import write_srt
    base = os.path.splitext(video)[0]
    cov = cover(rend, plan, base + "_обложка.png")
    srt = write_srt(words, base + ".srt")
    cap, tags = caption(plan)
    hk = hooks(plan)
    stt = stories(plan)
    files = [video, cov, srt] + ([storyboard] if storyboard else [])
    md = base + "_пакет.md"
    files.append(md)
    links = repo_links(files)
    a = plan.get("analysis", {})
    out = ["# %s — пакет публикации" % os.path.basename(base), "",
           "## Сипаттама (caption)", "", cap, "", " ".join(tags), "",
           "## Хэштегтер", "", " ".join(tags), "",
           "## 3 балама хук", ""] + ["%d. %s" % (i + 1, h) for i, h in enumerate(hk)] + [
           "", "## Stories мәтіні", ""] + ["- " + s for s in stt] + [
           "", "## Талдау", "",
           "- Ниша: %s" % a.get("niche_name", ""), "- Аудитория: %s" % a.get("audience", ""),
           "- Болжамды «ауырсынулар»: %s" % "; ".join(a.get("pains", [])),
           "- Құрылым: %s — %s" % (a.get("framework", ""), " → ".join(a.get("structure", []))),
           "- Мәтінде жоқ (ойдан қосылмады): %s" % ("; ".join(a.get("missing", [])) or "—"), "",
           "## Файлдар", ""] + ["- %s%s" % (p, (" — " + links[p]) if p in links else "") for p in files]
    with open(md, "w", encoding="utf-8") as f:
        f.write("\n".join(out) + "\n")
    return {"cover": cov, "srt": srt, "md": md, "caption": cap, "tags": tags, "hooks": hk, "stories": stt, "links": links}
