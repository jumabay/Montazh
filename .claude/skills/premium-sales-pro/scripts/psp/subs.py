"""subs — караоке-субтитры (58–65 % высоты, ≤ 2 строк, акценты цветом, пословная синхронизация) и SRT."""
import re

from . import core as C
from .motion import rrect, glass_panel

SUB_SIZE = 62
SUB_MAXW = 690          # центр 540 → правый край ≤ 885 (кнопки Instagram справа внизу)


def wrap_sp(words, fname, size):
    """перенос с учётом увеличенных пробелов (1.75 пробела между словами)"""
    while True:
        lines, sz = C.wrap(words, fname, size, SUB_MAXW - 12 * len(words), 2)
        if sz >= size or size <= 40:
            return lines, sz
        size = sz


def chunks(words, max_words=5, max_chars=24):
    out, cur = [], []
    for i, w in enumerate(words):
        cur.append(w)
        txt = " ".join(x["w"] for x in cur)
        end = re.search(r"[.!?…]$", w["w"])
        comma = re.search(r"[,;:—]$", w["w"])
        nxt = words[i + 1] if i + 1 < len(words) else None
        gap = (nxt["s"] - w["e"]) if nxt else 9
        if end or gap > 0.5 or len(cur) >= max_words or len(txt) >= max_chars or (comma and len(cur) >= 2):
            out.append(cur)
            cur = []
    if cur:
        if out and len(cur) == 1 and len(" ".join(x["w"] for x in out[-1])) < 22:
            out[-1] += cur                 # без «сирот»
        else:
            out.append(cur)
    res = []
    for i, ch in enumerate(out):
        s = ch[0]["s"]
        e = out[i + 1][0]["s"] if i + 1 < len(out) else ch[-1]["e"] + 0.6
        e = min(e, ch[-1]["e"] + 1.2)
        res.append({"s": round(s, 3), "e": round(max(e, s + 0.8), 3), "words": ch})
    for i in range(len(res) - 1):        # без наложений
        res[i]["e"] = min(res[i]["e"], res[i + 1]["s"])
    return res


def disp(w):
    return w.rstrip(",.;:…").lstrip("«\"(").rstrip("»\")") or w


class Subs:
    def __init__(self, all_words, style, cy=C.SUB_CY, size=SUB_SIZE):
        self.ch = chunks(all_words)
        self.st = style
        self.cy = cy
        self.size = size
        self.layouts = {}
        self.clear = None        # fn(t0, t1) → ниже какой y должен начинаться субтитр (подбородок человека)
        self._cy = {}

    def layout(self, i):
        if i in self.layouts:
            return self.layouts[i]
        ch = self.ch[i]
        words = [disp(w["w"]) for w in ch["words"]]
        lines, size = wrap_sp(words, self.st["sub_font"], self.size)
        f = C.font(self.st["sub_font"], size)
        sp = f.getlength(" ") * 1.75
        lh = int(size * 1.22)
        items = []
        k = 0
        for li, ln in enumerate(lines):
            widths = [C.measure(w, self.st["sub_font"], size) for w in ln]
            tot = sum(widths) + sp * (len(ln) - 1)
            x = 540 - tot / 2
            for w, wd in zip(ln, widths):
                items.append((ch["words"][k], w, x + wd / 2, li, wd))
                x += wd + sp
                k += 1
        self.layouts[i] = (items, size, lh, len(lines))
        return self.layouts[i]

    def draw(self, frame, t, log=None, cy=None):
        cy = cy or self.cy
        for i, ch in enumerate(self.ch):
            if ch["s"] - 0.05 <= t <= ch["e"]:
                return self._draw(frame, i, t, cy, log)
        return None

    def _draw(self, frame, i, t, cy, log):
        ch = self.ch[i]
        items, size, lh, nl = self.layout(i)
        st = self.st
        if self.clear is not None:          # человек наклонился — субтитр уходит ниже подбородка, не на рот
            if i not in self._cy:
                top = cy - (nl * lh) / 2 - 16
                need = self.clear(ch["s"] - 0.05, ch["e"])
                self._cy[i] = min(1340, cy + max(0, need - top))
            cy = self._cy[i]
        a = C.out_cubic((t - ch["s"] + 0.05) / 0.18) * C.clamp((ch["e"] - t) / 0.12, 0, 1)
        dy = (1 - C.out_cubic((t - ch["s"] + 0.05) / 0.22)) * 22
        y0 = cy - (nl * lh) / 2 + lh / 2 + dy
        box = None
        mode = st.get("sub_box", "shadow")
        if mode == "glass":
            xs = [x - wd / 2 for _, _, x, _, wd in items] + [x + wd / 2 for _, _, x, _, wd in items]
            pad = 34
            box = glass_panel(frame, min(xs) - pad, y0 - lh / 2 - 14, max(xs) + pad, y0 + (nl - 1) * lh + lh / 2 + 10,
                              rad=30, tint="#0B1220", strength=1.4, alpha=a * 0.95)
        for w, txt, x, li, wd in items:
            spoken = t >= w["s"] - 0.03
            cur = w["s"] - 0.03 <= t <= w["e"] + 0.05
            col = st["accent"] if w.get("a") else st["text"]
            stroke = 5 if mode == "outline" else 0
            shadow = 0 if mode == "outline" else 8
            if mode == "bar" and cur:
                bar = rrect(int(wd + 28), int(size * 1.15), 14, st["accent"])
                C.blend_c(frame, bar, x, y0 + li * lh, a)
                col = "#0B0B0B"
            spr = C.text_sprite(txt, st["sub_font"], size, col, stroke, "#000000", shadow)
            if cur and mode != "bar":
                spr = C.transform(spr, 1.07)
            bb = C.blend_c(frame, spr, x, y0 + li * lh, a * (1.0 if spoken else 0.42))
            if bb:
                box = bb if box is None else (min(box[0], bb[0]), min(box[1], bb[1]), max(box[2], bb[2]), max(box[3], bb[3]))
        if log is not None and box:
            log.add(t, "sub%d" % i, "subtitle", box, "subtitle")
        return box


def fmt_ts(t):
    t = max(0, t)
    h, m = int(t // 3600), int(t % 3600 // 60)
    s = t % 60
    return "%02d:%02d:%06.3f" % (h, m, s)


def write_srt(all_words, path):
    lines = []
    for i, ch in enumerate(chunks(all_words)):
        txt = " ".join(w["w"].replace("*", "") for w in ch["words"])
        lines.append("%d\n%s --> %s\n%s\n" % (i + 1, fmt_ts(ch["s"]).replace(".", ","), fmt_ts(ch["e"]).replace(".", ","), txt))
    with open(path, "w", encoding="utf-8") as f:
        f.write("\n".join(lines))
    return path
