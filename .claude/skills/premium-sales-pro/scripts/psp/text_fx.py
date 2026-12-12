"""text_fx — библиотека анимаций текста (34 эффекта).

Каждая анимация настраивается: длительность (dur), позиция (x, y — центр блока), размер (size),
цвет (color, accent), плавность (ease), задержка между словами (stagger), выход (out).
Слова в *звёздочках* — акцент (цвет accent).

draw(frame, spec, t, ctx) → bbox или None
"""
import math
import re

import numpy as np

from . import core as C

ANIMS = {}


def anim(*names):
    def deco(fn):
        for n in names:
            ANIMS[n] = fn
        return fn
    return deco


# ---------------------------------------------------------------- раскладка слов
def parse(text):
    out = []
    for m in re.finditer(r"\*([^*]+)\*|(\S+)", text):
        if m.group(1):
            for w in m.group(1).split():
                out.append((w, True))
        else:
            tok = m.group(2)
            if out and re.fullmatch(r"[,.!?:;…»)]+", tok[0]) and m.start() > 0 and text[m.start() - 1] == "*":
                # «*3 ВЕЩИ*, КОТОРЫЕ»: запятая прилипает к выделенному слову, без лишнего пробела
                head = re.match(r"[,.!?:;…»)]+", tok).group(0)
                w, acc = out[-1]
                out[-1] = (w + head, acc)
                tok = tok[len(head):]
                if not tok:
                    continue
            out.append((tok, False))
    return out


class Block:
    """слова, разложенные по строкам; позиции относительно левого верхнего угла блока"""

    def __init__(self, text, fname, size, maxw, max_lines, color, accent, stroke, shadow, upper=False, gradient=None,
                 stroke_fill="#000000"):
        words = parse(text.upper() if upper else text)
        lines, size = C.wrap([w for w, _ in words], fname, size, maxw, max_lines)
        if len(lines) > max_lines:                 # не влезло — ужимаем
            size = C.fit_size(" ".join(w for w, _ in words), fname, size, maxw)
            lines = [[w for w, _ in words]]
        self.size, self.fname = size, fname
        f = C.font(fname, size)
        asc, desc = f.getmetrics()
        self.lh = int((asc + desc) * 1.02)
        sp = f.getlength(" ")
        self.words = []          # (text, accent, x, y, sprite)
        k = 0
        widths = []
        for li, ln in enumerate(lines):
            x = 0.0
            row = []
            for w in ln:
                acc = words[k][1]
                k += 1
                spr = C.text_sprite(w, fname, size, accent if acc else color, stroke, stroke_fill, shadow,
                                    gradient=gradient if not acc else None)
                row.append([w, acc, x, li * self.lh, spr])
                x += C.measure(w, fname, size) + sp
            widths.append(x - sp)
            self.words.append(row)
        self.w = int(max(widths) if widths else 0)
        self.h = self.lh * len(lines)
        for li, row in enumerate(self.words):       # центрирование строк
            off = (self.w - widths[li]) / 2
            for r in row:
                r[2] += off
        self.flat = [r for row in self.words for r in row]
        self.pad = int((self.flat[0][4].shape[1] - C.measure(self.flat[0][0], fname, size)) / 2) if self.flat else 0
        self._sprite = None

    def sprite(self):
        if self._sprite is None:
            p = self.pad
            out = C.blank(self.w + 2 * p, self.h + 2 * p)
            for w, acc, x, y, spr in self.flat:
                _paste(out, spr, x, y)
            self._sprite = out
        return self._sprite


def _paste(dst, spr, x, y):
    """альфа-композит RGBA на RGBA"""
    x, y = int(round(x)), int(round(y))
    h, w = spr.shape[:2]
    X0, Y0 = max(0, x), max(0, y)
    X1, Y1 = min(dst.shape[1], x + w), min(dst.shape[0], y + h)
    if X1 <= X0 or Y1 <= Y0:
        return
    s = spr[Y0 - y:Y1 - y, X0 - x:X1 - x].astype(np.float32)
    d = dst[Y0:Y1, X0:X1].astype(np.float32)
    sa = s[:, :, 3:4] / 255.0
    da = d[:, :, 3:4] / 255.0
    oa = sa + da * (1 - sa)
    rgb = (s[:, :, :3] * sa + d[:, :, :3] * da * (1 - sa)) / np.maximum(oa, 1e-3)
    dst[Y0:Y1, X0:X1] = np.concatenate([rgb, oa * 255], 2).clip(0, 255).astype(np.uint8)


_BLOCKS = {}


def block_for(spec, st):
    key = (spec["text"], spec.get("font", st["head_font"]), spec.get("size", 96), spec.get("maxw", 860),
           spec.get("lines", 2), spec.get("color", st["text"]), spec.get("accent", st["accent"]),
           spec.get("stroke", 0), spec.get("shadow", 10), spec.get("upper", True), tuple(spec.get("gradient") or ()))
    b = _BLOCKS.get(key)
    if b is None:
        if len(_BLOCKS) > 300:
            _BLOCKS.clear()
        b = Block(spec["text"], key[1], key[2], key[3], key[4], key[5], key[6], key[7], key[8], key[9],
                  gradient=spec.get("gradient"))
        _BLOCKS[key] = b
    return b


# ---------------------------------------------------------------- общий вход
def draw(frame, spec, t, ctx):
    s, e = spec["s"], spec["e"]
    if t < s - 0.001 or t > e + 0.001:
        return None
    st = ctx.style
    b = block_for(spec, st)
    dur = spec.get("dur", 0.6)
    p = (t - s) / max(0.05, dur)
    od = spec.get("out_dur", 0.3)
    q = C.clamp((e - t) / od, 0, 1) if od > 0 else 1.0
    fn = ANIMS.get(spec.get("anim", "pop"), ANIMS["pop"])
    cx, cy = spec.get("x", C.W / 2), spec.get("y", (C.HEAD_Y0 + C.HEAD_Y1) / 2)
    out = spec.get("out", "fade")
    a_out, dx_out, sc_out = q, 0.0, 1.0
    if out == "scale_out":
        sc_out = 0.6 + 0.4 * C.out_cubic(q)
    elif out == "slide_out":
        dx_out = -(1 - C.in_cubic(q)) * 700
    elif out == "none":
        a_out = 1.0
    r = Ctx(frame, ctx, spec, b, p, t - s, a_out, dx_out, sc_out, cx, cy, q)
    fn(r)
    return r.box


class Ctx:
    def __init__(self, frame, ctx, spec, block, p, lt, a_out, dx_out, sc_out, cx, cy, q):
        self.frame, self.g, self.spec, self.b, self.p, self.lt = frame, ctx, spec, block, p, lt
        self.a_out, self.dx, self.sc, self.cx, self.cy, self.q = a_out, dx_out, sc_out, cx, cy, q
        self.box = None
        self.ease = spec.get("ease")

    def e(self, x, default="out_cubic"):
        return C.ease(self.ease or default, x)

    def put(self, spr, cx, cy, alpha=1.0, mode="normal"):
        if spr is None:
            return
        if self.sc != 1.0:
            spr = C.transform(spr, self.sc)
        if self.g.measure and self.g.log is not None:
            x0, y0 = int(cx + self.dx - spr.shape[1] / 2), int(cy - spr.shape[0] / 2)
            reg = self.frame[max(0, y0):max(0, y0 + spr.shape[0]), max(0, x0):max(0, x0 + spr.shape[1])]
            if reg.size:
                self.g.bg_samples.append(reg.reshape(-1, 3).mean(0))
        bb = C.blend_c(self.frame, spr, cx + self.dx, cy, alpha * self.a_out, mode)
        if bb:
            self.box = bb if self.box is None else (min(self.box[0], bb[0]), min(self.box[1], bb[1]),
                                                     max(self.box[2], bb[2]), max(self.box[3], bb[3]))

    def word_center(self, w):
        b = self.b
        spr = w[4]
        x = self.cx - b.w / 2 + w[2] + spr.shape[1] / 2 - b.pad
        y = self.cy - b.h / 2 + w[3] + spr.shape[0] / 2 - b.pad
        return x, y

    def stagger(self):
        n = max(1, len(self.b.flat))
        return self.spec.get("stagger", min(0.12, 0.7 / n))


# ---------------------------------------------------------------- анимации
@anim("pop")
def a_pop(r):
    k = C.spring(r.lt * 1.0, 3.2, 6.5)
    r.put(C.transform(r.b.sprite(), max(0.01, k)), r.cx, r.cy, C.clamp(r.lt / 0.12, 0, 1))


@anim("scale_in")
def a_scale_in(r):
    k = r.e(r.p, "out_expo")
    r.put(C.transform(r.b.sprite(), 0.55 + 0.45 * k), r.cx, r.cy, k)


@anim("scale_out")
def a_scale_out(r):
    k = C.out_cubic(r.q)
    r.put(C.transform(r.b.sprite(), 1.25 - 0.25 * k), r.cx, r.cy, k)


@anim("bounce")
def a_bounce(r):
    k = C.out_bounce(r.p)
    r.put(r.b.sprite(), r.cx, r.cy - (1 - k) * 420, C.clamp(r.p * 4, 0, 1))


@anim("elastic")
def a_elastic(r):
    k = C.out_elastic(r.p)
    r.put(C.transform(r.b.sprite(), 1, 0, sx=max(0.02, k), sy=max(0.02, 0.6 + 0.4 * k)), r.cx, r.cy, C.clamp(r.p * 5, 0, 1))


@anim("slide_in")
def a_slide_in(r):
    d = r.spec.get("dir", "left")
    k = r.e(r.p, "out_expo")
    k2 = r.e(r.p - 1 / 30 / max(0.05, r.spec.get("dur", 0.6)), "out_expo")
    dist = 760
    vx = {"left": -1, "right": 1}.get(d, 0) * dist
    vy = {"up": -1, "down": 1}.get(d, 0) * dist * 0.6
    spr = C.motion_blur(r.b.sprite(), (k - k2) * vx, (k - k2) * vy)
    r.put(spr, r.cx + vx * (1 - k), r.cy + vy * (1 - k), C.clamp(r.p * 3, 0, 1))


@anim("slide_out")
def a_slide_out(r):
    k = C.in_cubic(1 - r.q)
    r.put(C.motion_blur(r.b.sprite(), -40 * k, 0), r.cx - 760 * k, r.cy, 1)


@anim("kinetic", "kinetic_typography")
def a_kinetic(r):
    stg = r.stagger()
    for i, w in enumerate(r.b.flat):
        lt = r.lt - i * stg
        if lt <= 0:
            continue
        k = C.spring(lt, 3.0, 7.0)
        rot = (8 if i % 2 else -8) * (1 - C.out_cubic(lt / 0.35))
        sc = (1.0 + 0.3 * (1 - C.out_cubic(lt / 0.3))) * (1.08 if w[1] else 1.0) * C.clamp(k, 0.01, 1.15)
        x, y = r.word_center(w)
        r.put(C.transform(w[4], sc, rot), x, y, C.clamp(lt / 0.1, 0, 1))


@anim("word_by_word")
def a_wbw(r):
    stg = r.stagger()
    for i, w in enumerate(r.b.flat):
        lt = r.lt - i * stg
        if lt <= 0:
            continue
        k = C.out_cubic(lt / 0.35)
        x, y = r.word_center(w)
        r.put(w[4], x, y + (1 - k) * 40, k)


@anim("letter_by_letter")
def a_lbl(r):
    b = r.b
    stg = r.spec.get("stagger", 0.035)
    idx = 0
    for w in b.flat:
        x0, y0 = r.word_center(w)
        x0 -= w[4].shape[1] / 2 - b.pad
        f = C.font(b.fname, b.size)
        col = r.spec.get("accent", r.g.style["accent"]) if w[1] else r.spec.get("color", r.g.style["text"])
        cx = x0
        for ch in w[0]:
            lt = r.lt - idx * stg
            idx += 1
            cw = f.getlength(ch)
            if lt > 0:
                k = C.out_back(lt / 0.3)
                spr = C.text_sprite(ch, b.fname, b.size, col, r.spec.get("stroke", 0), "#000000", r.spec.get("shadow", 10))
                r.put(spr, cx + cw / 2, y0 + (1 - k) * 50, C.clamp(lt / 0.15, 0, 1))
            cx += cw
        idx += 1


@anim("typewriter", "typewriter_machine")
def a_type(r):
    b = r.b
    text = " ".join(w[0] for w in b.flat)
    cps = r.spec.get("cps", 22)
    n = int(r.lt * cps)
    paper = r.spec.get("anim") == "typewriter_machine"
    if paper:
        pw, ph = b.w + 90, b.h + 60
        r.put(_round_rect(pw, ph, 22, (250, 246, 236), 245), r.cx, r.cy, 1)
    k = 0
    for w in b.flat:
        if k >= n:
            break
        take = w[0][:max(0, n - k)]
        k += len(w[0]) + 1
        col = r.spec.get("accent", r.g.style["accent"]) if w[1] else (
            "#222222" if paper else r.spec.get("color", r.g.style["text"]))
        spr = C.text_sprite(take, b.fname, b.size, col, 0, "#000000", 0 if paper else r.spec.get("shadow", 10))
        x, y = r.word_center(w)
        full = w[4].shape[1]
        r.put(spr, x - (full - spr.shape[1]) / 2, y)
    if n < len(text) or (r.lt * 2) % 1 < 0.5:      # мигающий курсор
        last = None
        k = 0
        for w in b.flat:
            if k + len(w[0]) >= n:
                last = (w, n - k)
                break
            k += len(w[0]) + 1
        if last is None and b.flat:
            last = (b.flat[-1], len(b.flat[-1][0]))
        if last:
            w, m = last
            x, y = r.word_center(w)
            off = C.measure(w[0][:max(0, m)], b.fname, b.size) - C.measure(w[0], b.fname, b.size) / 2
            car = C.blank(8, int(b.size * 0.9))
            car[:, :, :3] = C.hex_rgb(r.g.style["accent"])
            car[:, :, 3] = 255
            r.put(car, x + off + 8, y)


@anim("reveal", "text_reveal")
def a_reveal(r):
    k = r.e(r.p, "in_out")
    r.put(C.crop_x(r.b.sprite(), k * 1.1, soft=60), r.cx, r.cy, 1)


@anim("mask_reveal", "from_behind")
def a_mask(r):
    """строки выезжают снизу из-за невидимой маски (или из-за объекта: mask_y)"""
    b = r.b
    for li, row in enumerate(b.words):
        lt = r.lt - li * 0.12
        k = C.out_expo(lt / max(0.1, r.spec.get("dur", 0.6)))
        for w in row:
            x, y = r.word_center(w)
            spr = w[4]
            hh = spr.shape[0]
            off = (1 - k) * hh
            vis = spr
            # видна только часть выше линии маски: сдвигаем вниз и отрезаем низ
            if off > 0.5:
                vis = spr.copy()
                cut = int(hh - off)
                vis[cut:, :, 3] = 0
                vis = np.roll(vis, int(off), axis=0)
                vis[:int(off), :, 3] = 0
            r.put(vis, x, y)


@anim("blur_reveal")
def a_blur(r):
    k = r.e(r.p, "out_cubic")
    spr = C.blur_spr(r.b.sprite(), (1 - k) * 16)
    r.put(C.transform(spr, 1.08 - 0.08 * k), r.cx, r.cy, k)


@anim("glow", "glow_text")
def a_glow(r):
    k = C.out_cubic(r.p)
    spr = r.b.sprite()
    gl, pad = C.glow(spr, r.spec.get("glow_color", r.g.style["accent"]), 22, 1.2 + 0.4 * math.sin(r.lt * 4))
    r.put(gl, r.cx, r.cy, 0.75 * k, "screen")
    r.put(spr, r.cx, r.cy, k)


@anim("neon")
def a_neon(r):
    flick = [1, 0, 1, 1, 0, 0, 1, 0, 1, 1, 1]
    i = int(r.lt * 22)
    on = 1.0 if i >= len(flick) else flick[i]
    if r.lt > 1.2 and (int(r.lt * 7) % 23 == 0):
        on = 0.55
    col = r.spec.get("accent", r.g.style["accent"])
    txt = r.spec["text"].replace("*", "").upper()
    spr = C.text_sprite(txt, r.b.fname, C.fit_size(txt, r.b.fname, r.b.size, r.spec.get("maxw", 860)), "#FFFFFF", 3, col, 0)
    gl, _ = C.glow(spr, col, 26, 2.0)
    r.put(gl, r.cx, r.cy, 0.9 * on, "screen")
    r.put(spr, r.cx, r.cy, 0.25 + 0.75 * on)


@anim("gradient", "gradient_text")
def a_grad(r):
    st = r.g.style
    spr = r.b.sprite()
    h, w = spr.shape[:2]
    c1, c2, c3 = C.hex_rgb(st["accent"]), C.hex_rgb("#FFFFFF"), C.hex_rgb(st["accent2"])
    xs = (np.arange(w) / max(1, w) + r.lt * 0.35) % 1.0
    k = np.abs(xs * 2 - 1)[None, :, None]
    row = np.array(c1)[None, None] * k + np.array(c3)[None, None] * (1 - k)
    row = row * 0.8 + np.array(c2)[None, None] * 0.2
    out = spr.copy()
    out[:, :, :3] = np.broadcast_to(row, (h, w, 3)).astype(np.uint8)
    k2 = C.out_cubic(r.p)
    r.put(C.transform(out, 0.9 + 0.1 * k2), r.cx, r.cy, k2)


@anim("text3d", "3d")
def a_3d(r):
    spr = r.b.sprite()
    k = C.out_back(r.p)
    depth = 14
    dark = spr.copy()
    base = np.array(C.hex_rgb(r.spec.get("extrude", C.mix(r.g.style["accent"], "#000000", 0.55))))
    dark[:, :, :3] = base
    ang = (1 - C.out_cubic(r.p)) * 50 + 6 * math.sin(r.lt * 1.3)
    sx = max(0.05, math.cos(math.radians(ang)))
    for d in range(depth, 0, -1):
        r.put(C.transform(dark, max(0.01, k), sx=max(0.01, k * sx), sy=max(0.01, k)), r.cx + d * 1.6, r.cy + d * 1.6,
              C.clamp(r.p * 3, 0, 1))
    top = C.transform(spr, max(0.01, k), sx=max(0.01, k * sx), sy=max(0.01, k))
    r.put(top, r.cx, r.cy, C.clamp(r.p * 3, 0, 1))
    _sweep(r, top, r.cx, r.cy)


@anim("floating", "float")
def a_float(r):
    k = C.out_cubic(r.p)
    for i, w in enumerate(r.b.flat):
        x, y = r.word_center(w)
        r.put(w[4], x + 4 * math.sin(r.lt * 1.3 + i), y + 12 * math.sin(r.lt * 2.0 + i * 0.9) + (1 - k) * 60, k)


@anim("tracking", "text_tracking")
def a_track(r):
    k = r.e(r.p, "out_expo")
    tr = int((1 - k) * 46)
    b = r.b
    for li, row in enumerate(b.words):
        line = " ".join(w[0] for w in row)
        acc = any(w[1] for w in row)
        col = r.spec.get("accent", r.g.style["accent"]) if acc and all(w[1] for w in row) else r.spec.get("color", r.g.style["text"])
        spr = C.text_sprite(line, b.fname, b.size, col, r.spec.get("stroke", 0), "#000000", r.spec.get("shadow", 10), tracking=tr)
        y = r.cy - b.h / 2 + li * b.lh + b.lh / 2
        if tr == 0:
            for w in row:
                x, yy = r.word_center(w)
                r.put(w[4], x, yy, k)
        else:
            r.put(spr, r.cx, y, k)


def _mark_rects(r):
    rects = []
    for w in r.b.flat:
        if w[1] or r.spec.get("mark_all"):
            x, y = r.word_center(w)
            ww = C.measure(w[0], r.b.fname, r.b.size)
            rects.append((x - ww / 2, y - r.b.size * 0.42, ww, r.b.size * 0.95))
    return rects


@anim("highlight")
def a_highlight(r):
    r.put(r.b.sprite(), r.cx, r.cy, C.clamp(r.p * 4, 0, 1))
    k = C.in_out((r.lt - 0.25) / 0.45)
    col = C.hex_rgb(r.spec.get("mark_color", r.g.style["accent"]))
    for (x, y, w, h) in _mark_rects(r):
        bar = C.blank(w + 30, h)
        bar[:, :int((w + 30) * k), :3] = col
        bar[:, :int((w + 30) * k), 3] = 255
        r.put(bar, x + w / 2, y + h / 2, 1)
    for w in r.b.flat:                         # текст поверх плашки — тёмным
        if w[1] or r.spec.get("mark_all"):
            x, y = r.word_center(w)
            spr = C.text_sprite(w[0], r.b.fname, r.b.size, "#0B0B0B", 0, "#000000", 0)
            r.put(spr, x, y, C.clamp((k - 0.3) * 3, 0, 1))


@anim("marker")
def a_marker(r):
    k = C.in_out((r.lt - 0.2) / 0.5)
    col = C.hex_rgb(r.spec.get("mark_color", r.g.style["accent"]))
    rng = np.random.default_rng(3)
    for (x, y, w, h) in _mark_rects(r):
        bw = int(w + 40)
        bh = int(h * 0.62)
        bar = C.blank(bw, bh + 16)
        edge = (rng.random(bw) * 10).astype(int)
        upto = int(bw * k)
        for xx in range(upto):
            bar[8 - edge[xx] // 2: bh + 8 - edge[(xx * 7) % bw] // 3, xx, :3] = col
            bar[8 - edge[xx] // 2: bh + 8 - edge[(xx * 7) % bw] // 3, xx, 3] = 200
        r.put(C.transform(bar, 1, -2), x + w / 2, y + h * 0.62, 1)
    r.put(r.b.sprite(), r.cx, r.cy, C.clamp(r.p * 4, 0, 1))


@anim("underline", "animated_underline")
def a_underline(r):
    r.put(r.b.sprite(), r.cx, r.cy, C.clamp(r.p * 4, 0, 1))
    k = C.out_expo((r.lt - 0.3) / 0.5)
    rects = _mark_rects(r) or [(r.cx - r.b.w / 2, r.cy - r.b.h / 2, r.b.w, r.b.h)]
    col = C.hex_rgb(r.spec.get("mark_color", r.g.style["accent"]))
    for (x, y, w, h) in rects:
        ln = C.blank(max(2, int(w * k)), 10)
        ln[:, :, :3] = col
        ln[:, :, 3] = 255
        r.put(ln, x + ln.shape[1] / 2, y + h + 6, 1)


@anim("strike", "strikethrough")
def a_strike(r):
    r.put(r.b.sprite(), r.cx, r.cy, C.clamp(r.p * 4, 0, 1))
    k = C.out_cubic((r.lt - 0.35) / 0.4)
    rects = _mark_rects(r) or [(r.cx - r.b.w / 2, r.cy - r.b.h / 2, r.b.w, r.b.h)]
    for (x, y, w, h) in rects:
        ln = C.blank(max(2, int((w + 20) * k)), 12)
        ln[:, :, :3] = C.hex_rgb(r.g.style["danger"])
        ln[:, :, 3] = 255
        r.put(C.transform(ln, 1, -4), x - 10 + ln.shape[1] / 2, y + h * 0.45, 1)


@anim("handwritten")
def a_hand(r):
    b = block_for(dict(r.spec, font="hand", upper=False, size=int(r.spec.get("size", 96) * 1.15), shadow=6), r.g.style)
    spr = b.sprite()
    k = C.in_out(r.p)
    r.put(C.crop_x(spr, k, soft=24), r.cx, r.cy)
    if 0.02 < k < 0.98:                         # «перо»
        dot = _circle(14, C.hex_rgb(r.g.style["accent"]))
        r.put(dot, r.cx - spr.shape[1] / 2 + spr.shape[1] * k, r.cy + 18 * math.sin(r.lt * 30))


@anim("glitch", "glitch_text")
def a_glitch(r):
    spr = r.b.sprite()
    active = r.lt < 0.45 or (int(r.lt * 10) % 17 == 0)
    a = C.clamp(r.p * 5, 0, 1)
    if active:
        rng = np.random.default_rng(int(r.lt * 30))
        red, blue = spr.copy(), spr.copy()
        red[:, :, 1:3] = 0
        red[:, :, 0] = 255
        blue[:, :, 0:2] = 0
        blue[:, :, 2] = 255
        off = rng.integers(6, 18)
        r.put(red, r.cx - off, r.cy, 0.7 * a, "screen")
        r.put(blue, r.cx + off, r.cy, 0.7 * a, "screen")
        sl = spr.copy()
        for _ in range(4):
            y0 = rng.integers(0, sl.shape[0] - 8)
            hh = rng.integers(4, 16)
            sl[y0:y0 + hh] = np.roll(sl[y0:y0 + hh], rng.integers(-30, 30), axis=1)
        r.put(sl, r.cx, r.cy, a)
    else:
        r.put(spr, r.cx, r.cy, a)


@anim("perspective", "perspective_text")
def a_persp(r):
    import cv2
    spr = r.b.sprite()
    h, w = spr.shape[:2]
    k = C.out_cubic(r.p)
    tilt = (1 - k) * 0.35 + 0.04 * math.sin(r.lt * 1.5)
    src = np.float32([[0, 0], [w, 0], [w, h], [0, h]])
    dx = w * tilt / 2
    dst = np.float32([[dx, h * tilt * 0.8], [w - dx, h * tilt * 0.8], [w, h], [0, h]])
    M = cv2.getPerspectiveTransform(src, dst)
    out = cv2.warpPerspective(spr, M, (w, h), borderValue=(0, 0, 0, 0))
    r.put(out, r.cx, r.cy + (1 - k) * 80, k)


@anim("behind_person", "text_behind_person")
def a_behind(r):
    """рисуется как mask_reveal; компоновщик кладёт сверху человека по альфа-маске"""
    a_mask(r)


@anim("around_person", "text_around_person")
def a_around(r):
    """слова по дуге вокруг головы (центр — лицо из ctx.face или x/y спеки)"""
    face = r.g.face
    if face:
        fx, fy = (face[0] + face[2]) / 2, (face[1] + face[3]) / 2
        rad = max(face[2] - face[0], face[3] - face[1]) * 0.95
    else:
        fx, fy, rad = r.cx, r.cy + 220, 330
    words = r.b.flat
    n = len(words)
    k = C.out_cubic(r.p)
    for i, w in enumerate(words):
        ang = math.radians(-150 + (120 * (i + 0.5) / max(1, n)) + r.lt * 4)
        x = fx + math.cos(ang) * rad * (1.4 - 0.4 * k)
        y = fy + math.sin(ang) * rad * (1.4 - 0.4 * k)
        rot = -math.degrees(ang) - 90
        r.put(C.transform(w[4], 0.8, rot), x, y, k)


@anim("karaoke")
def a_karaoke(r):
    times = r.spec.get("word_times")
    for i, w in enumerate(r.b.flat):
        x, y = r.word_center(w)
        on = times[i] <= r.g.t if times and i < len(times) else (r.lt > i * r.stagger())
        spr = w[4] if on else C.with_alpha(w[4], 0.45)
        r.put(spr, x, y)


@anim("counter", "animated_number")
def a_counter(r):
    val = float(r.spec.get("value", 0))
    k = C.out_expo(r.p)
    cur = val * k
    txt = fmt_money(cur, val) + r.spec.get("suffix", " ₸")
    spr = C.text_sprite(txt, r.b.fname, r.b.size, r.spec.get("accent", r.g.style["accent"]), 0, "#000000", 10)
    pulse = 1 + 0.06 * math.exp(-max(0, r.lt - r.spec.get("dur", 0.6)) * 6) * (r.p >= 1)
    r.put(C.transform(spr, pulse), r.cx, r.cy, C.clamp(r.p * 5, 0, 1))


@anim("flip_digits", "flip")
def a_flip(r):
    val = str(r.spec.get("value_text", r.spec.get("value", "0")))
    b = r.b
    f = C.font(b.fname, b.size)
    cw = max(f.getlength(d) for d in "0123456789") + 22
    total = cw * len(val)
    x = r.cx - total / 2 + cw / 2
    for i, ch in enumerate(val):
        lt = r.lt - i * 0.08
        card = _round_rect(int(cw - 8), int(b.size * 1.3), 14, (24, 30, 44), 240)
        r.put(card, x, r.cy)
        if ch.isdigit():
            target = int(ch)
            steps = int(C.clamp(lt / 0.06, 0, 10 + target))
            d = str(steps % 10) if steps < 10 + target else ch
            ph = (lt / 0.06) % 1 if steps < 10 + target else 1
        else:
            d, ph = ch, 1
        spr = C.text_sprite(d, b.fname, b.size, "#FFFFFF", 0, "#000000", 0)
        sq = abs(math.cos(ph * math.pi)) if ph < 1 else 1
        r.put(C.transform(spr, 1, 0, sx=1, sy=max(0.05, sq)), x, r.cy)
        line = C.blank(int(cw - 8), 3)
        line[:, :, 3] = 160
        r.put(line, x, r.cy)
        x += cw


def fmt_money(cur, final):
    if abs(final - round(final)) < 1e-6:
        s = "{:,}".format(int(round(cur))).replace(",", " ")
    else:
        s = ("{:,.1f}".format(cur)).replace(",", " ")
    return s


# ---------------------------------------------------------------- мелочи
def _circle(d, rgb, a=255):
    import cv2
    s = C.blank(d, d)
    cv2.circle(s, (d // 2, d // 2), d // 2 - 1, tuple(int(c) for c in rgb) + (a,), -1, cv2.LINE_AA)
    return s


def _round_rect(w, h, rad, rgb, a=255):
    from PIL import ImageDraw
    im = C.pil_rgba(w, h)
    ImageDraw.Draw(im).rounded_rectangle((0, 0, w - 1, h - 1), rad, fill=tuple(rgb) + (a,))
    return C.to_np(im)


def _sweep(r, spr, cx, cy):
    """световой блик, пробегающий по тексту"""
    if spr is None:
        return
    ph = (r.lt * 0.6) % 1.6
    if ph > 1:
        return
    h, w = spr.shape[:2]
    xs = np.arange(w)[None, :] - (ph * (w + 200) - 100) - np.arange(h)[:, None] * 0.4
    band = np.clip(1 - np.abs(xs) / 40, 0, 1)
    out = spr.copy()
    out[:, :, :3] = 255
    out[:, :, 3] = (spr[:, :, 3] * band * 0.6).astype(np.uint8)
    r.put(out, cx, cy, 1, "screen")


ALL = sorted(set(ANIMS))
