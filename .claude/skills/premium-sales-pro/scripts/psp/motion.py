"""motion — библиотека motion graphics.

Каждый элемент — функция render(lt, spec, ctx) → RGBA-спрайт (центр = x, y спеки) или None,
или frame-level функция (стекло, блики, частицы), рисующая прямо в кадр.
Вход/выход элемента (enter: pop | slide_up | slide_left | slide_right | fade | from_behind | drop | zoom)
и «покачивание» (float) делает общий draw().
"""
import functools
import math

import numpy as np

from . import core as C

GRAPHICS = {}       # имя → (render, frame_level)


def graphic(*names, frame=False):
    def deco(fn):
        for n in names:
            GRAPHICS[n] = (fn, frame)
        return fn
    return deco


# ---------------------------------------------------------------- примитивы рисования
def rgba(c, a=255):
    return tuple(int(x) for x in C.hex_rgb(c)) + (int(a),)


@functools.lru_cache(maxsize=512)
def rrect(w, h, rad, fill, a=255, border=None, bw=0, grad=None):
    """скруглённый прямоугольник со сглаживанием (рисуем ×3 и уменьшаем)"""
    from PIL import Image, ImageDraw
    S = 3
    w, h = int(C.clamp(w, 2, 2400)), int(C.clamp(h, 2, 2400))
    rad = min(rad, w // 2, h // 2)
    im = Image.new("RGBA", (int(w) * S, int(h) * S), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    d.rounded_rectangle((0, 0, w * S - 1, h * S - 1), rad * S, fill=rgba(fill, a),
                        outline=rgba(border, 255) if border else None, width=int(bw * S))
    im = im.resize((int(w), int(h)), Image.LANCZOS)
    arr = np.asarray(im).copy()
    if grad:     # вертикальный градиент заливки
        c1, c2 = np.array(C.hex_rgb(grad[0])), np.array(C.hex_rgb(grad[1]))
        k = np.linspace(0, 1, arr.shape[0])[:, None, None]
        g = (c1 * (1 - k) + c2 * k)
        inner = arr[:, :, 3] > 0
        arr[:, :, :3] = np.where(inner[:, :, None], g, arr[:, :, :3]).astype(np.uint8)
        if border:
            pass
    arr.setflags(write=False)
    return arr


@functools.lru_cache(maxsize=256)
def disc(d, fill, a=255):
    return rrect(int(d), int(d), int(d) // 2, fill, a)


def canvas(w, h, color="#FFFFFF"):
    c = np.zeros((int(h), int(w), 4), np.uint8)
    c[:, :, :3] = C.hex_rgb(color)       # трюк: AA-края без тёмной каймы
    return c


def cv_line(cv, pts, color, th, a=255):
    import cv2
    p = np.array([[int(x), int(y)] for x, y in pts], np.int32)
    cv2.polylines(cv, [p], False, rgba(color, a), int(th), cv2.LINE_AA)


def cv_poly(cv, pts, color, a=255):
    import cv2
    p = np.array([[int(x), int(y)] for x, y in pts], np.int32)
    cv2.fillPoly(cv, [p], rgba(color, a), cv2.LINE_AA)


def cv_circle(cv, c, r, color, th=-1, a=255):
    import cv2
    cv2.circle(cv, (int(c[0]), int(c[1])), int(r), rgba(color, a), int(th), cv2.LINE_AA)


def cv_arc(cv, c, r, a0, a1, color, th, a=255):
    import cv2
    cv2.ellipse(cv, (int(c[0]), int(c[1])), (int(r), int(r)), 0, a0, a1, rgba(color, a), int(th), cv2.LINE_AA)


def paste(dst, spr, cx, cy):
    from .text_fx import _paste
    if spr is not None:
        _paste(dst, spr, cx - spr.shape[1] / 2, cy - spr.shape[0] / 2)


def path_part(pts, k):
    """первые k (0..1) длины ломаной — для «рисования» линий"""
    seg = [math.dist(pts[i], pts[i + 1]) for i in range(len(pts) - 1)]
    L = sum(seg) * C.clamp(k, 0, 1)
    out = [pts[0]]
    for i, s in enumerate(seg):
        if L >= s:
            out.append(pts[i + 1])
            L -= s
        else:
            f = L / s if s else 0
            out.append((pts[i][0] + (pts[i + 1][0] - pts[i][0]) * f, pts[i][1] + (pts[i + 1][1] - pts[i][1]) * f))
            break
    return out


def shadow_of(spr, blur=18, a=0.55, dy=14):
    import cv2
    pad = blur * 2
    al = cv2.copyMakeBorder(spr[:, :, 3], pad, pad, pad, pad, cv2.BORDER_CONSTANT, value=0)
    al = cv2.GaussianBlur(al, (0, 0), blur)
    out = np.zeros(al.shape + (4,), np.uint8)
    out[:, :, 3] = (al * a).astype(np.uint8)
    return out, pad, dy


def label(text, size=40, color="#FFFFFF", fname="xbold", shadow=0):
    return C.text_sprite(text, fname, int(size), color, 0, "#000000", shadow)


# ---------------------------------------------------------------- общий draw
def draw(frame, spec, t, ctx):
    s, e = spec["s"], spec["e"]
    if t < s or t > e:
        return None
    name = spec["g"]
    if name not in GRAPHICS:
        from . import niche  # noqa: F401  (регистрирует тематические элементы)
    fn, frame_level = GRAPHICS[name]
    lt = t - s
    if frame_level:
        return fn(frame, lt, spec, ctx)
    spr = fn(lt, spec, ctx)
    if spr is None:
        return None
    if spec.get("fit"):          # вписать в зону (авто-контроль композиции)
        mw, mh = spec["fit"]
        k = min(1.0, mw / max(1, spr.shape[1]), mh / max(1, spr.shape[0]))
        if k < 0.999:
            spr = C.transform(spr, k)
    enter = spec.get("enter", "pop")
    di = spec.get("enter_dur", 0.5)
    p = lt / di
    q = C.clamp((e - t) / spec.get("out_dur", 0.3), 0, 1)
    x, y = spec.get("x", C.W / 2), spec.get("y", 800)
    sc, a, rot = 1.0, 1.0, spec.get("rot", 0.0)
    prev_x, prev_y = x, y
    if enter == "pop":
        sc = C.clamp(C.spring(lt, 2.6, 6.0), 0.01, 1.2 if not spec.get("fit") else 1.06)
        a = C.clamp(p * 4, 0, 1)
    elif enter == "zoom":
        sc = 0.3 + 0.7 * C.out_expo(p)
        a = C.out_cubic(p)
    elif enter == "drop":
        # в зоне героя падаем коротко, чтобы не пролетать через заголовок
        y -= (1 - C.out_bounce(p)) * (120 if spec.get("fit") else 500)
        a = C.clamp(p * 4, 0, 1)
    elif enter in ("slide_up", "slide_left", "slide_right", "from_behind"):
        k = C.out_expo(p)
        k0 = C.out_expo(p - 1.0 / C.FPS / di)
        d = {"slide_up": (0, 140 if spec.get("fit") else 260), "slide_left": (-700, 0), "slide_right": (700, 0), "from_behind": (0, 0)}[enter]
        x += d[0] * (1 - k)
        y += d[1] * (1 - k)
        prev_x, prev_y = spec.get("x", C.W / 2) + d[0] * (1 - k0), spec.get("y", 800) + d[1] * (1 - k0)
        a = C.clamp(p * 3, 0, 1)
        if enter == "from_behind":        # выезжает из-за объекта/человека: компоновщик рисует сверху маску
            y += (1 - k) * spr.shape[0] * 0.9
            sc = 0.85 + 0.15 * k
    else:
        a = C.out_cubic(p)
    if spec.get("float", True):
        y += 8 * math.sin(lt * 1.8 + x * 0.01)
        rot += 1.2 * math.sin(lt * 1.3)
    out_mode = spec.get("out", "fade")
    if out_mode == "scale_out":
        sc *= 0.6 + 0.4 * C.out_cubic(q)
    elif out_mode == "slide_out":
        x -= (1 - C.out_cubic(q)) * 800
    a *= q if out_mode != "none" else 1.0
    spr = C.transform(spr, sc, rot)
    if spr is None:
        return None
    if spec.get("mblur", True) and (abs(x - prev_x) > 3 or abs(y - prev_y) > 3):
        spr = C.motion_blur(spr, x - prev_x, y - prev_y)
    if spec.get("shadow", True):
        sh, pad, dy = shadow_of(spr, 16, 0.45, 16)
        C.blend_c(frame, sh, x, y + dy, a)
    if spec.get("reflect"):
        ref = spr[::-1].copy()
        k = np.linspace(0.35, 0, ref.shape[0])[:, None]
        ref[:, :, 3] = (ref[:, :, 3] * k).astype(np.uint8)
        C.blend(frame, ref, x - ref.shape[1] / 2, y + spr.shape[0] / 2 + 6, a)
    if spec.get("glow"):
        gl, _ = C.glow(spr, spec.get("glow_color", ctx.style["accent"]), 24, 0.9)
        C.blend_c(frame, gl, x, y, a * 0.7, "screen")
    box = C.blend_c(frame, spr, x, y, a)
    if spec.get("sweep", ctx.style.get("light_sweep")) and lt > 0.4:
        sweep(frame, spr, x, y, lt, a)
    return box


def sweep(frame, spr, x, y, lt, a=1.0):
    ph = ((lt - 0.4) * 0.55) % 1.8
    if ph > 1:
        return
    h, w = spr.shape[:2]
    xs = np.arange(w)[None, :] - (ph * (w + 300) - 150) + np.arange(h)[:, None] * 0.5
    band = np.clip(1 - np.abs(xs) / 55, 0, 1) ** 1.5
    o = np.zeros_like(spr)
    o[:, :, :3] = 255
    o[:, :, 3] = (spr[:, :, 3] * band * 0.45).astype(np.uint8)
    C.blend_c(frame, o, x, y, a, "screen")


# ---------------------------------------------------------------- иконки (векторные)
def icon_shape(name, s, color, bg=None):
    """векторная иконка s×s"""
    cv = canvas(s, s, color)
    c = s / 2
    th = max(3, int(s * 0.07))
    if name == "check":
        cv_line(cv, [(s * .22, s * .52), (s * .42, s * .72), (s * .78, s * .3)], color, th * 1.6)
    elif name == "cross":
        cv_line(cv, [(s * .25, s * .25), (s * .75, s * .75)], color, th * 1.6)
        cv_line(cv, [(s * .75, s * .25), (s * .25, s * .75)], color, th * 1.6)
    elif name == "exclaim":
        cv_poly(cv, [(c - s * .07, s * .15), (c + s * .07, s * .15), (c + s * .04, s * .62), (c - s * .04, s * .62)], color)
        cv_circle(cv, (c, s * .8), s * .065, color)
    elif name == "question":
        cv_arc(cv, (c, s * .36), s * .18, 180, 400, color, th * 1.4)
        cv_line(cv, [(c + s * .05, s * .52), (c, s * .58), (c, s * .65)], color, th * 1.4)
        cv_circle(cv, (c, s * .82), s * .06, color)
    elif name == "arrow_right":
        cv_line(cv, [(s * .15, c), (s * .8, c)], color, th * 1.5)
        cv_poly(cv, [(s * .9, c), (s * .62, c - s * .2), (s * .62, c + s * .2)], color)
    elif name == "arrow_down":
        cv_line(cv, [(c, s * .12), (c, s * .78)], color, th * 1.5)
        cv_poly(cv, [(c, s * .9), (c - s * .2, s * .62), (c + s * .2, s * .62)], color)
    elif name == "arrow_up":
        cv_line(cv, [(c, s * .88), (c, s * .22)], color, th * 1.5)
        cv_poly(cv, [(c, s * .1), (c - s * .2, s * .38), (c + s * .2, s * .38)], color)
    elif name == "star":
        pts = []
        for i in range(10):
            r = s * (.42 if i % 2 == 0 else .18)
            ang = math.radians(-90 + i * 36)
            pts.append((c + r * math.cos(ang), c + r * math.sin(ang)))
        cv_poly(cv, pts, color)
    elif name == "bell":
        cv_poly(cv, [(c - s * .3, s * .7), (c - s * .24, s * .35), (c, s * .2), (c + s * .24, s * .35), (c + s * .3, s * .7)], color)
        cv_line(cv, [(c - s * .36, s * .72), (c + s * .36, s * .72)], color, th)
        cv_circle(cv, (c, s * .8), s * .07, color)
    elif name == "clock":
        cv_circle(cv, (c, c), s * .4, color, th)
        cv_line(cv, [(c, c), (c, s * .25)], color, th)
        cv_line(cv, [(c, c), (s * .68, s * .6)], color, th)
    elif name == "user":
        cv_circle(cv, (c, s * .34), s * .16, color)
        cv_arc(cv, (c, s * .9), s * .32, 180, 360, color, -1)
    elif name == "shield":
        cv_poly(cv, [(c, s * .1), (s * .82, s * .24), (s * .76, s * .62), (c, s * .9), (s * .24, s * .62), (s * .18, s * .24)], color)
    elif name == "lightning":
        cv_poly(cv, [(s * .58, s * .08), (s * .25, s * .55), (s * .48, s * .55), (s * .4, s * .92), (s * .76, s * .42), (s * .52, s * .42)], color)
    elif name == "target":
        for r in (.42, .28, .14):
            cv_circle(cv, (c, c), s * r, color, th)
    elif name == "percent":
        cv_circle(cv, (s * .3, s * .3), s * .12, color, th)
        cv_circle(cv, (s * .7, s * .7), s * .12, color, th)
        cv_line(cv, [(s * .75, s * .2), (s * .25, s * .8)], color, th * 1.3)
    elif name == "lock":
        paste(cv, rrect(int(s * .6), int(s * .45), int(s * .08), color), c, s * .65)
        cv_arc(cv, (c, s * .42), s * .18, 180, 360, color, th * 1.3)
    elif name == "chat":
        paste(cv, rrect(int(s * .8), int(s * .55), int(s * .14), color), c, s * .42)
        cv_poly(cv, [(s * .25, s * .62), (s * .2, s * .85), (s * .45, s * .66)], color)
    elif name == "phone":
        paste(cv, rrect(int(s * .5), int(s * .86), int(s * .1), color), c, c)
        paste(cv, rrect(int(s * .42), int(s * .66), int(s * .05), "#0B1220"), c, c - s * .02)
    elif name == "doc":
        cv_poly(cv, [(s * .22, s * .1), (s * .6, s * .1), (s * .78, s * .28), (s * .78, s * .9), (s * .22, s * .9)], color)
        for i in range(4):
            cv_line(cv, [(s * .32, s * (.42 + i * .12)), (s * .68, s * (.42 + i * .12))], "#0B1220", th * .7)
    elif name == "gift":
        paste(cv, rrect(int(s * .7), int(s * .5), int(s * .05), color), c, s * .62)
        cv_line(cv, [(c, s * .35), (c, s * .88)], "#0B1220", th)
    elif name == "chart":
        for i, hh in enumerate((.3, .5, .72)):
            paste(cv, rrect(int(s * .18), int(s * hh), int(s * .04), color), s * (.25 + i * .25), s * (.88 - hh / 2))
    elif name == "pointer":     # курсор-стрелка
        cv_poly(cv, [(s * .25, s * .1), (s * .25, s * .82), (s * .42, s * .66), (s * .55, s * .92), (s * .66, s * .87),
                     (s * .53, s * .62), (s * .76, s * .62)], color)
    else:  # круг-заглушка
        cv_circle(cv, (c, c), s * .4, color)
    return cv


@graphic("icon")
def g_icon(lt, spec, ctx):
    s = int(spec.get("size", 220))
    col = spec.get("color", ctx.style["accent"])
    bg = spec.get("bg", "circle")
    out = canvas(s, s, col)
    if bg == "circle":
        paste(out, disc(s, col, 255), s / 2, s / 2)
        ic = icon_shape(spec.get("name", "check"), int(s * 0.62), spec.get("fg", "#FFFFFF"))
    else:
        ic = icon_shape(spec.get("name", "check"), s, col)
    paste(out, ic, s / 2, s / 2)
    return out


@graphic("icon3d")
def g_icon3d(lt, spec, ctx):
    """объёмная иконка: выдавливание + градиент + блик"""
    s = int(spec.get("size", 240))
    col = spec.get("color", ctx.style["accent"])
    dark = C.mix(col, "#000000", 0.5)
    pad = 30
    out = canvas(s + pad, s + pad, col)
    face = rrect(s, s, int(s * 0.26), col, 255, grad=(C.mix(col, "#FFFFFF", 0.35), C.mix(col, "#000000", 0.15)))
    side = rrect(s, s, int(s * 0.26), dark)
    tilt = 10 * math.sin(lt * 1.4)
    for d in range(16, 0, -2):
        paste(out, side, (s + pad) / 2 + d * 0.6 + tilt * 0.3, (s + pad) / 2 + d)
    paste(out, face, (s + pad) / 2 + tilt * 0.3, (s + pad) / 2)
    ic = icon_shape(spec.get("name", "check"), int(s * 0.6), "#FFFFFF")
    paste(out, ic, (s + pad) / 2 + tilt * 0.3, (s + pad) / 2)
    # блик сверху
    hl = canvas(int(s * 0.8), int(s * 0.3), "#FFFFFF")
    hl[:, :, 3] = (np.linspace(90, 0, hl.shape[0])[:, None] * np.ones(hl.shape[1])).astype(np.uint8)
    paste(out, C.with_alpha(rrect(int(s * 0.8), int(s * 0.3), int(s * 0.14), "#FFFFFF", 70), 1), (s + pad) / 2, pad / 2 + s * 0.2)
    return out


# ---------------------------------------------------------------- анимированные знаки
@graphic("check", "galochka")
def g_check(lt, spec, ctx):
    s = int(spec.get("size", 240))
    col = spec.get("color", ctx.style["success"])
    cv = canvas(s, s, col)
    k = C.out_cubic(lt / 0.45)
    cv_arc(cv, (s / 2, s / 2), s * 0.44, -90, -90 + 360 * k, col, s * 0.06)
    if lt > 0.25:
        paste(cv, disc(int(s * 0.8), col, int(255 * C.clamp((lt - .25) / .2, 0, 1))), s / 2, s / 2)
    k2 = C.out_cubic((lt - 0.35) / 0.35)
    if k2 > 0:
        cv_line(cv, path_part([(s * .3, s * .52), (s * .45, s * .67), (s * .72, s * .36)], k2), "#FFFFFF", s * 0.08)
    return cv


@graphic("cross", "krestik")
def g_cross(lt, spec, ctx):
    s = int(spec.get("size", 240))
    col = spec.get("color", ctx.style["danger"])
    cv = canvas(s, s, col)
    paste(cv, disc(int(s * 0.86), col), s / 2, s / 2)
    k1, k2 = C.out_cubic(lt / 0.25), C.out_cubic((lt - 0.15) / 0.25)
    cv_line(cv, path_part([(s * .32, s * .32), (s * .68, s * .68)], k1), "#FFFFFF", s * 0.09)
    if k2 > 0:
        cv_line(cv, path_part([(s * .68, s * .32), (s * .32, s * .68)], k2), "#FFFFFF", s * 0.09)
    return cv


@graphic("exclaim", "warning")
def g_exclaim(lt, spec, ctx):
    s = int(spec.get("size", 260))
    col = spec.get("color", ctx.style["danger"])
    cv = canvas(s, s, col)
    cv_poly(cv, [(s / 2, s * .06), (s * .96, s * .88), (s * .04, s * .88)], col)
    ic = icon_shape("exclaim", int(s * 0.55), "#FFFFFF")
    paste(cv, ic, s / 2, s * 0.6)
    shake = math.sin(lt * 40) * 8 * math.exp(-lt * 3)
    return C.transform(cv, 1 + 0.05 * math.sin(lt * 6), shake)


@graphic("arrow")
def g_arrow(lt, spec, ctx):
    """рисующаяся изогнутая стрелка; dir: down | right | left | up"""
    s = int(spec.get("size", 260))
    col = spec.get("color", ctx.style["accent"])
    cv = canvas(s, s, col)
    pts = [(s * (.2 + .6 * i / 20) + math.sin(i / 20 * math.pi) * s * .12, s * (.1 + .72 * i / 20)) for i in range(21)]
    k = C.out_cubic(lt / 0.5)
    part = path_part(pts, k)
    cv_line(cv, part, col, s * 0.06)
    if k > 0.95:
        ex, ey = pts[-1]
        cv_poly(cv, [(ex, ey + s * .1), (ex - s * .12, ey - s * .06), (ex + s * .12, ey - s * .06)], col)
    rot = {"down": 0, "right": -90, "left": 90, "up": 180}.get(spec.get("dir", "down"), 0)
    bob = 10 * math.sin(lt * 5) if lt > 0.6 else 0
    out = C.transform(cv, 1, rot)
    if bob:
        out = np.roll(out, int(bob), axis=0 if rot in (0, 180) else 1)
    return out


@graphic("circle", "ring")
def g_ring(lt, spec, ctx):
    """кольцо, обводящее объект (рисуется по кругу, как маркером)"""
    w, h = int(spec.get("w", 420)), int(spec.get("h", 200))
    col = spec.get("color", ctx.style["accent"])
    cv = canvas(w + 40, h + 40, col)
    k = C.in_out(lt / 0.6)
    pts = [((w + 40) / 2 + w / 2 * math.cos(a), (h + 40) / 2 + h / 2 * math.sin(a) + 6 * math.sin(a * 3))
           for a in np.linspace(math.radians(200), math.radians(200 + 380), 60)]
    cv_line(cv, path_part(pts, k), col, 9)
    return cv


@graphic("frame", "brackets")
def g_frame(lt, spec, ctx):
    w, h = int(spec.get("w", 600)), int(spec.get("h", 400))
    col = spec.get("color", ctx.style["accent"])
    cv = canvas(w, h, col)
    k = C.out_expo(lt / 0.5)
    L = int(min(w, h) * 0.22 * k) + 2
    th = 8
    inset = (1 - k) * 40
    for (x, y, dx, dy) in ((0, 0, 1, 1), (w, 0, -1, 1), (0, h, 1, -1), (w, h, -1, -1)):
        x0, y0 = x + dx * (inset + th), y + dy * (inset + th)
        cv_line(cv, [(x0, y0 + dy * L), (x0, y0), (x0 + dx * L, y0)], col, th)
    return cv


@graphic("lines", "burst")
def g_burst(lt, spec, ctx):
    s = int(spec.get("size", 420))
    col = spec.get("color", ctx.style["accent"])
    cv = canvas(s, s, col)
    k = C.out_expo(lt / 0.45)
    fade = 1 - C.clamp((lt - 0.4) / 0.4, 0, 1)
    for i in range(12):
        a = math.radians(i * 30 + 15)
        r0, r1 = s * (0.18 + 0.2 * k), s * (0.25 + 0.24 * k)
        cv_line(cv, [(s / 2 + r0 * math.cos(a), s / 2 + r0 * math.sin(a)), (s / 2 + r1 * math.cos(a), s / 2 + r1 * math.sin(a))],
                col, 8, int(255 * fade))
    return cv


# ---------------------------------------------------------------- инфографика
@graphic("bar_chart")
def g_bars(lt, spec, ctx):
    """растущие столбцы. values — только подтверждённые данные; без values — иллюстрация без цифр"""
    w, h = int(spec.get("w", 520)), int(spec.get("h", 380))
    vals = spec.get("values") or [0.35, 0.5, 0.62, 0.8, 1.0]
    labels = spec.get("labels")
    col, col2 = spec.get("color", ctx.style["accent2"]), spec.get("color2", ctx.style["accent"])
    cv = canvas(w, h, col)
    n = len(vals)
    mx = max(vals) or 1
    bw = w / (n * 1.5)
    base = h - (50 if labels else 10)
    cv_line(cv, [(0, base + 4), (w, base + 4)], "#FFFFFF", 3, 120)
    for i, v in enumerate(vals):
        k = C.out_back((lt - i * 0.08) / 0.5)
        bh = max(2, (base - 20) * v / mx * C.clamp(k, 0, 1.1))
        c = col2 if i == n - 1 else col
        bar = rrect(int(bw), int(bh), int(min(bw / 3, bh / 2)), c, 255, grad=(C.mix(c, "#FFFFFF", .3), c))
        paste(cv, bar, bw * 0.75 + i * bw * 1.5, base - bh / 2)
        if labels and i < len(labels):
            paste(cv, label(str(labels[i]), 30, "#FFFFFF"), bw * 0.75 + i * bw * 1.5, h - 22)
    return cv


@graphic("line_chart", "growth")
def g_growth(lt, spec, ctx):
    w, h = int(spec.get("w", 560)), int(spec.get("h", 360))
    col = spec.get("color", ctx.style["accent2"])
    vals = spec.get("values") or [0.2, 0.28, 0.25, 0.42, 0.5, 0.62, 0.58, 0.8, 0.95]
    cv = canvas(w, h, col)
    for i in range(4):
        cv_line(cv, [(0, h * (i + 1) / 5), (w, h * (i + 1) / 5)], "#FFFFFF", 2, 40)
    pts = [(20 + (w - 60) * i / (len(vals) - 1), h - 20 - (h - 60) * v) for i, v in enumerate(vals)]
    k = C.in_out(lt / 1.0)
    part = path_part(pts, k)
    if len(part) > 1:     # заливка под линией
        poly = part + [(part[-1][0], h - 10), (part[0][0], h - 10)]
        cv_poly(cv, poly, col, 60)
        cv_line(cv, part, col, 9)
        cv_circle(cv, part[-1], 14, "#FFFFFF")
        cv_circle(cv, part[-1], 8, col)
    if k >= 1:
        ar = icon_shape("arrow_up", 90, col)
        paste(cv, C.transform(ar, 1, -40), pts[-1][0] - 10, pts[-1][1] + 40)
    return cv


@graphic("donut", "pie")
def g_donut(lt, spec, ctx):
    s = int(spec.get("size", 300))
    col = spec.get("color", ctx.style["accent2"])
    frac = spec.get("value", 0.75)
    cv = canvas(s, s, col)
    cv_circle(cv, (s / 2, s / 2), s * 0.38, "#FFFFFF", int(s * 0.12), 40)
    k = C.out_cubic(lt / 0.9)
    cv_arc(cv, (s / 2, s / 2), s * 0.38, -90, -90 + 360 * frac * k, col, int(s * 0.12))
    if spec.get("show_value"):
        paste(cv, label("%d%%" % round(frac * 100 * k), s * 0.2), s / 2, s / 2)
    return cv


@graphic("timer")
def g_timer(lt, spec, ctx):
    s = int(spec.get("size", 260))
    col = spec.get("color", ctx.style["accent"])
    total = spec.get("seconds", 3)
    cv = canvas(s, s, col)
    paste(cv, disc(int(s * 0.9), "#0B1220", 200), s / 2, s / 2)
    k = C.clamp(lt / total, 0, 1)
    cv_arc(cv, (s / 2, s / 2), s * 0.4, -90, -90 + 360 * (1 - k), col, int(s * 0.07))
    left = max(0, int(math.ceil(total - lt)))
    paste(cv, label(str(left), s * 0.36), s / 2, s / 2)
    return cv


@graphic("progress")
def g_progress(lt, spec, ctx):
    w = int(spec.get("w", 600))
    col = spec.get("color", ctx.style["accent2"])
    val = C.clamp(float(spec.get("progress", 1.0)), 0, 1)
    cv = canvas(w, 110, col)
    paste(cv, rrect(w, 34, 17, "#FFFFFF", 50), w / 2, 75)
    k = C.out_cubic(lt / 1.0) * val
    if k > 0.02:
        paste(cv, rrect(max(34, int(w * k)), 34, 17, col, 255, grad=(C.mix(col, "#FFFFFF", .3), col)), max(34, w * k) / 2, 75)
    if spec.get("label"):
        paste(cv, label(spec["label"], 36), w / 2, 24)
    return cv


@graphic("list", "checklist")
def g_list(lt, spec, ctx):
    """анимированный список: items — строки (из сценария, без выдумок)"""
    items = spec.get("items", [])
    w = int(spec.get("w", 820))
    size = int(spec.get("font_size", 50))
    row = int(size * 1.9)
    col = spec.get("color", ctx.style["success"])
    cv = canvas(w, row * len(items) + 20, col)
    glass_card_sprite(cv, ctx)
    for i, it in enumerate(items):
        k = C.out_back((lt - 0.15 - i * spec.get("stagger", 0.45)) / 0.4)
        if k <= 0:
            continue
        y = 10 + row * i + row / 2
        ic = g_check(max(0, lt - 0.15 - i * spec.get("stagger", 0.45)), {"size": int(size * 1.25), "color": col}, ctx)
        paste(cv, ic, 30 + size * 0.7, y)
        tx = label(it, C.fit_size(it, "xbold", size, w - size * 2.6), "#FFFFFF")
        xx = size * 1.5 + 30 + tx.shape[1] / 2 - (1 - min(k, 1)) * 80
        paste(cv, C.with_alpha(tx, C.clamp(k, 0, 1)), xx, y)
    return cv


def glass_card_sprite(cv, ctx, a=90):
    """полупрозрачная «стеклянная» подложка в спрайте (без размытия фона)"""
    h, w = cv.shape[:2]
    base = rrect(w, h, 36, "#FFFFFF", int(a * ctx.style.get("glass", 0.6)) + 20, "#FFFFFF", 2)
    paste(cv, base, w / 2, h / 2)


@graphic("card", "benefit_card", "service_card")
def g_card(lt, spec, ctx):
    """карточка: icon + title + text. Для стоимости — price_card (цена только из данных пользователя)"""
    w, h = int(spec.get("w", 760)), int(spec.get("h", 230))
    col = spec.get("color", ctx.style["accent"])
    cv = canvas(w, h, "#FFFFFF")
    glass_card_sprite(cv, ctx, 110)
    stripe = rrect(12, h - 50, 6, col)
    paste(cv, stripe, 28, h / 2)
    x0 = 60
    if spec.get("icon"):
        ic = g_icon(lt, {"size": int(h * 0.55), "name": spec["icon"], "color": col}, ctx)
        paste(cv, ic, x0 + h * 0.3, h / 2)
        x0 += int(h * 0.6) + 20
    tt = spec.get("title", "")
    sz = C.fit_size(tt, "black", spec.get("title_size", 56), w - x0 - 30)
    t1 = label(tt, sz, "#FFFFFF", "black")
    paste(cv, t1, x0 + t1.shape[1] / 2 - 10, h * (0.36 if spec.get("text") else 0.5))
    if spec.get("text"):
        tx = spec["text"]
        t2 = label(tx, C.fit_size(tx, "medium", 38, w - x0 - 30), ctx.style["muted"], "medium")
        k = C.clamp((lt - 0.3) / 0.3, 0, 1)
        paste(cv, C.with_alpha(t2, k), x0 + t2.shape[1] / 2 - 10, h * 0.7)
    return cv


@graphic("price_card")
def g_price(lt, spec, ctx):
    if not spec.get("price"):
        return None          # цену не придумываем
    sp = dict(spec, title=spec["price"], text=spec.get("title", ""))
    return g_card(lt, sp, ctx)


@graphic("before_after", "compare")
def g_before_after(lt, spec, ctx):
    """сравнение «до/после»: две панели и бегунок"""
    w, h = int(spec.get("w", 820)), int(spec.get("h", 420))
    cv = canvas(w, h, "#FFFFFF")
    left = rrect(w // 2 - 10, h, 30, ctx.style["danger"], 70, ctx.style["danger"], 3)
    right = rrect(w // 2 - 10, h, 30, ctx.style["success"], 70, ctx.style["success"], 3)
    paste(cv, left, w / 4 - 5, h / 2)
    k = C.in_out((lt - 0.4) / 0.6)
    paste(cv, C.with_alpha(right, k), w * 3 / 4 + 5, h / 2)
    a, b = spec.get("before", "БҰРЫН"), spec.get("after", "КЕЙІН")
    paste(cv, label(a, C.fit_size(a, "black", 50, w / 2 - 50), "#FFFFFF", "black"), w / 4, h * 0.2)
    paste(cv, C.with_alpha(label(b, C.fit_size(b, "black", 50, w / 2 - 50), "#FFFFFF", "black"), k), w * 3 / 4, h * 0.2)
    paste(cv, icon_shape("cross", int(h * 0.42), ctx.style["danger"]), w / 4, h * 0.6)
    if k > 0.3:
        paste(cv, g_check(lt - 0.6, {"size": int(h * 0.45), "color": ctx.style["success"]}, ctx), w * 3 / 4, h * 0.6)
    sx = w / 2
    cv_line(cv, [(sx, 10), (sx, h - 10)], "#FFFFFF", 5)
    paste(cv, disc(46, "#FFFFFF"), sx, h / 2)
    return cv


@graphic("sticker")
def g_sticker(lt, spec, ctx):
    tx = spec.get("text", "ЖАҢА!")
    col = spec.get("color", ctx.style["accent"])
    t = label(tx, spec.get("font_size", 56), spec.get("fg", "#0B0B0B"), "black")
    w, h = t.shape[1] + 50, t.shape[0] + 20
    cv = canvas(w + 16, h + 16, "#FFFFFF")
    paste(cv, rrect(w + 16, h + 16, 26, "#FFFFFF"), (w + 16) / 2, (h + 16) / 2)
    paste(cv, rrect(w, h, 20, col), (w + 16) / 2, (h + 16) / 2)
    paste(cv, t, (w + 16) / 2, (h + 16) / 2)
    return C.transform(cv, 1, spec.get("tilt", -6) + 3 * math.sin(lt * 5) * math.exp(-lt * 1.5))


# ---------------------------------------------------------------- UI
def phone_body(w, h, screen="#0F172A"):
    cv = canvas(w, h, "#111827")
    paste(cv, rrect(w, h, int(w * 0.16), "#1F2937", 255, "#9CA3AF", 4), w / 2, h / 2)
    paste(cv, rrect(w - 28, h - 28, int(w * 0.13), screen), w / 2, h / 2)
    paste(cv, rrect(int(w * 0.3), 26, 13, "#000000"), w / 2, 34)
    return cv


@graphic("phone", "smartphone")
def g_phone(lt, spec, ctx):
    """смартфон; screen: chat | notification | search | dm | blank"""
    w, h = int(spec.get("w", 380)), int(spec.get("h", 720))
    cv = phone_body(w, h)
    scr = spec.get("screen", "blank")
    inner = None
    if scr == "chat":
        inner = g_chat(lt, dict(spec, w=w - 60), ctx)
    elif scr in ("dm", "direct"):
        inner = g_dm(lt, dict(spec, w=w - 50), ctx)
    elif scr == "search":
        inner = g_search(lt, dict(spec, w=w - 60), ctx)
    elif scr == "notification":
        inner = g_notification(lt, dict(spec, w=w - 50), ctx)
    if inner is not None:
        paste(cv, inner, w / 2, min(h - inner.shape[0] / 2 - 40, h * 0.5))
    return cv


@graphic("notification")
def g_notification(lt, spec, ctx):
    w = int(spec.get("w", 760))
    title, text = spec.get("title", "Жаңа хабарлама"), spec.get("text", "")
    h = 150
    cv = canvas(w, h, "#FFFFFF")
    paste(cv, rrect(w, h, 34, "#F8FAFC", 235), w / 2, h / 2)
    paste(cv, g_icon(0, {"size": 90, "name": spec.get("icon", "bell"), "color": spec.get("color", ctx.style["accent2"])}, ctx), 70, h / 2)
    t1 = label(title, C.fit_size(title, "black", 38, w - 160), "#0F172A", "black")
    paste(cv, t1, 135 + t1.shape[1] / 2 - 10, 50 if text else h / 2)
    if text:
        t2 = label(text, C.fit_size(text, "medium", 32, w - 160), "#334155", "medium")
        paste(cv, t2, 135 + t2.shape[1] / 2 - 10, 100)
    drop = C.out_back(lt / 0.5)
    out = canvas(w, h + 120, "#FFFFFF")
    paste(out, cv, w / 2, (h + 120) / 2 - (1 - drop) * 120)
    return out


@graphic("chat")
def g_chat(lt, spec, ctx):
    """переписка: msgs = [["in"|"out", "текст"], ...], сообщения появляются по очереди, «печатает…»"""
    msgs = spec.get("msgs", [["in", "Сәлеметсіз бе!"], ["out", "Кеңес алғым келеді"]])
    w = int(spec.get("w", 640))
    fs = int(spec.get("font_size", 34))
    rows = []
    for i, (side, tx) in enumerate(msgs):
        t0 = 0.2 + i * spec.get("gap", 0.8)
        if lt < t0:
            if lt > t0 - 0.6 and side == "in":
                rows.append(("typing", None, lt))
            break
        k = C.out_back((lt - t0) / 0.35)
        rows.append((side, tx, k))
    rh = int(fs * 2.4)
    cv = canvas(w, rh * max(1, len(msgs)) + 20, "#FFFFFF")
    for i, (side, tx, k) in enumerate(rows):
        y = 10 + i * rh + rh / 2
        if side == "typing":
            b = rrect(140, int(fs * 1.8), int(fs * 0.9), "#334155")
            paste(cv, b, 90, y)
            for d in range(3):
                paste(cv, disc(14, "#FFFFFF", int(120 + 135 * abs(math.sin(k * 6 + d)))), 55 + d * 32, y)
            continue
        col = ctx.style["accent2"] if side == "out" else "#334155"
        t = label(tx, C.fit_size(tx, "bold", fs, w - 90), "#FFFFFF", "bold")
        b = rrect(t.shape[1] + 30, int(fs * 1.9), int(fs * 0.9), col)
        bub = canvas(b.shape[1], b.shape[0], col)
        paste(bub, b, b.shape[1] / 2, b.shape[0] / 2)
        paste(bub, t, b.shape[1] / 2, b.shape[0] / 2)
        bub = C.transform(bub, C.clamp(k, 0.05, 1.1))
        x = w - bub.shape[1] / 2 - 6 if side == "out" else bub.shape[1] / 2 + 6
        paste(cv, bub, x, y)
    return cv


@graphic("dm", "direct")
def g_dm(lt, spec, ctx):
    """экран личных сообщений: поле ввода печатает слово-код, нажатие «отправить», пузырь сообщения"""
    w = int(spec.get("w", 640))
    word = spec.get("word", "ПЕНСИЯ")
    h = 360
    cv = canvas(w, h, "#FFFFFF")
    n = int(C.clamp((lt - 0.3) / 0.12, 0, len(word)))
    sent = lt > 0.3 + len(word) * 0.12 + 0.5
    if sent:
        k = C.out_back((lt - (0.3 + len(word) * 0.12 + 0.5)) / 0.35)
        t = label(word, 46, "#FFFFFF", "black")
        bub = canvas(t.shape[1] + 50, 86, ctx.style["accent2"])
        paste(bub, rrect(t.shape[1] + 50, 86, 43, ctx.style["accent2"]), bub.shape[1] / 2, 43)
        paste(bub, t, bub.shape[1] / 2, 43)
        paste(cv, C.transform(bub, C.clamp(k, 0.05, 1.1)), w - bub.shape[1] / 2 - 10, 80)
    field = rrect(w - 120, 90, 45, "#1E293B", 255, "#475569", 2)
    paste(cv, field, (w - 120) / 2 + 5, h - 60)
    if not sent and n > 0:
        t = label(word[:n], 42, "#FFFFFF", "bold")
        paste(cv, t, 40 + t.shape[1] / 2, h - 60)
    elif not sent:
        t = label(spec.get("placeholder", "Хабарлама..."), 34, "#94A3B8", "medium")
        paste(cv, t, 40 + t.shape[1] / 2, h - 60)
    press = 0.3 + len(word) * 0.12 + 0.25
    sc = 0.82 if press < lt < press + 0.15 else 1.0
    btn = canvas(90, 90, ctx.style["accent2"])
    paste(btn, disc(90, ctx.style["accent2"]), 45, 45)
    paste(btn, icon_shape("arrow_up", 60, "#FFFFFF"), 45, 45)
    paste(cv, C.transform(btn, sc), w - 52, h - 60)
    if press < lt < press + 0.6:
        rr = (lt - press) / 0.6
        cv_circle(cv, (w - 52, h - 60), 45 + rr * 60, "#FFFFFF", 4, int(200 * (1 - rr)))
    return cv


@graphic("search", "search_bar")
def g_search(lt, spec, ctx):
    w = int(spec.get("w", 760))
    q = spec.get("query", "зейнетақы есептеу")
    h = 120
    cv = canvas(w, h, "#FFFFFF")
    paste(cv, rrect(w, h - 10, 55, "#FFFFFF", 245), w / 2, h / 2)
    paste(cv, icon_shape("target", 60, "#64748B"), 60, h / 2)
    n = int(C.clamp((lt - 0.3) / 0.07, 0, len(q)))
    t = label(q[:n] + ("|" if (lt * 2) % 1 < 0.5 else ""), C.fit_size(q, "bold", 42, w - 140), "#0F172A", "bold")
    paste(cv, t, 110 + t.shape[1] / 2, h / 2)
    return cv


@graphic("button", "cta_button")
def g_button(lt, spec, ctx):
    """CTA-кнопка: появление, пульс, подсветка, нажатие (press_at) с волной"""
    tx = spec.get("text", "Direct-ке жазыңыз")
    col = spec.get("color", ctx.style["accent"])
    fs = C.fit_size(tx, "black", spec.get("font_size", 54), spec.get("w", 640) - 80)
    t = label(tx, fs, spec.get("fg", "#0B0B0B"), "black")
    w, h = t.shape[1] + 90, int(fs * 2.1)
    pad = 60
    cv = canvas(w + pad * 2, h + pad * 2, col)
    glow_a = int(110 + 80 * math.sin(lt * 4))
    gl = rrect(w + 40, h + 40, (h + 40) // 2, col, max(0, glow_a // 2))
    paste(cv, C.blur_spr(gl, 12), (w + pad * 2) / 2, (h + pad * 2) / 2)
    paste(cv, rrect(w, h, h // 2, col, 255, grad=(C.mix(col, "#FFFFFF", .35), col)), (w + pad * 2) / 2, (h + pad * 2) / 2)
    paste(cv, t, (w + pad * 2) / 2, (h + pad * 2) / 2)
    press = spec.get("press_at", 1.2)
    sc = 1 + 0.04 * math.sin(lt * 5)
    if press <= lt < press + 0.18:
        sc = 0.9
    if press <= lt < press + 0.7:
        rr = (lt - press) / 0.7
        cv_circle(cv, ((w + pad * 2) / 2 + 80, (h + pad * 2) / 2 + 10), 20 + rr * 140, "#FFFFFF", 5, int(220 * (1 - rr)))
    return C.transform(cv, sc)


@graphic("cursor", "tap")
def g_cursor(lt, spec, ctx):
    """курсор/палец: подлетает к точке и «кликает» (волна)"""
    s = 200
    cv = canvas(s, s, "#FFFFFF")
    k = C.out_cubic(lt / 0.6)
    ox, oy = (1 - k) * 90, (1 - k) * 120
    click = 0.6 < lt < 1.2
    if click:
        rr = (lt - 0.6) / 0.6
        cv_circle(cv, (s / 2, s / 2), 15 + rr * 70, "#FFFFFF", 5, int(230 * (1 - rr)))
    ic = icon_shape("pointer", 110, "#FFFFFF")
    sh = icon_shape("pointer", 110, "#000000")
    sc = 0.88 if 0.6 < lt < 0.75 else 1.0
    paste(cv, C.with_alpha(sh, 0.5), s / 2 + 30 + ox + 6, s / 2 + 50 + oy + 8)
    paste(cv, C.transform(ic, sc), s / 2 + 30 + ox, s / 2 + 50 + oy)
    return cv


# ---------------------------------------------------------------- frame-level эффекты
def glass_panel(frame, x0, y0, x1, y1, rad=36, tint="#FFFFFF", strength=0.6, alpha=1.0, border=True):
    """настоящее стекло: размытие того, что под карточкой + тонировка + кант + блик"""
    import cv2
    x0, y0, x1, y1 = [int(v) for v in (max(0, x0), max(0, y0), min(C.W, x1), min(C.H, y1))]
    if x1 - x0 < 10 or y1 - y0 < 10 or alpha <= 0:
        return None
    reg = frame[y0:y1, x0:x1]
    small = cv2.resize(reg, ((x1 - x0) // 4 or 1, (y1 - y0) // 4 or 1), interpolation=cv2.INTER_AREA)
    small = cv2.GaussianBlur(small, (0, 0), 6)
    bl = cv2.resize(small, (x1 - x0, y1 - y0), interpolation=cv2.INTER_LINEAR).astype(np.float32)
    t = np.array(C.hex_rgb(tint), np.float32)
    bl = bl * (1 - 0.16 * strength) + t * 0.16 * strength
    gy = np.linspace(1.12, 0.96, y1 - y0)[:, None, None]
    bl = np.clip(bl * gy, 0, 255)
    m = rrect(x1 - x0, y1 - y0, rad, "#FFFFFF")[:, :, 3:4].astype(np.float32) / 255.0 * alpha
    frame[y0:y1, x0:x1] = (reg * (1 - m) + bl * m).astype(np.uint8)
    if border:
        b = rrect(x1 - x0, y1 - y0, rad, "#FFFFFF", 0, "#FFFFFF", 2)
        C.blend(frame, b, x0, y0, 0.55 * alpha)
    return (x0, y0, x1, y1)


@graphic("glass_card", frame=True)
def g_glass(frame, lt, spec, ctx):
    k = C.out_cubic(lt / 0.4) * C.clamp((spec["e"] - spec["s"] - lt) / 0.3, 0, 1)
    w, h = spec.get("w", 820), spec.get("h", 300)
    x, y = spec.get("x", C.W / 2), spec.get("y", 800) + (1 - k) * 40
    return glass_panel(frame, x - w / 2, y - h / 2, x + w / 2, y + h / 2, spec.get("radius", 40), alpha=k,
                       strength=ctx.style.get("glass", 0.6))


@graphic("light_sweep", "shine", frame=True)
def g_shine(frame, lt, spec, ctx):
    """диагональный световой блик по всему кадру"""
    ph = lt / spec.get("dur", 0.9)
    if ph > 1:
        return None
    import cv2
    w = 260
    xs = np.arange(C.W, dtype=np.float32)
    cx = -400 + ph * (C.W + 800)
    rows = slice(0, C.H, 4)
    ys = np.arange(0, C.H, 4, dtype=np.float32)[:, None]
    band = np.clip(1 - np.abs(xs[None, :] - cx + ys * 0.35) / w, 0, 1) ** 2 * 0.18
    band = cv2.resize(band, (C.W, C.H))[:, :, None]
    frame[:] = np.clip(frame + (255 - frame) * band, 0, 255).astype(np.uint8)
    return (0, 0, C.W, C.H)


class Particles:
    """боке/искры: детерминированные (одинаковые при многопроцессном рендере)"""

    def __init__(self, n=40, seed=7, color="#FFFFFF"):
        rng = np.random.default_rng(seed)
        self.p = rng.random((n, 5))
        self.color = color
        self.sprites = {}

    def draw(self, frame, t, density=1.0, color=None, speed=1.0):
        col = color or self.color
        n = int(len(self.p) * C.clamp(density, 0, 1))
        for i in range(n):
            x0, y0, sz, sp, ph = self.p[i]
            d = int(6 + sz * 22)
            key = (d, col)
            if key not in self.sprites:
                spr = disc(d, col, 255)
                self.sprites[key] = C.blur_spr(np.array(spr), d / 5)
            x = x0 * C.W + 30 * math.sin(t * 0.6 * speed + ph * 6)
            y = (y0 * (C.H + 200) - t * (20 + sp * 50) * speed) % (C.H + 200) - 100
            a = 0.12 + 0.3 * sz * (0.6 + 0.4 * math.sin(t * 2 + ph * 9))
            C.blend_c(frame, self.sprites[key], x, y, a, "screen")


@graphic("particles", frame=True)
def g_particles(frame, lt, spec, ctx):
    ctx.particles.draw(frame, ctx.t, spec.get("density", 1.0), spec.get("color"), 2.0)
    return (0, 0, C.W, C.H)


@graphic("confetti", "sparkle", frame=True)
def g_sparkle(frame, lt, spec, ctx):
    rng = np.random.default_rng(int(spec["s"] * 100))
    x, y = spec.get("x", C.W / 2), spec.get("y", 800)
    n = 22
    for i in range(n):
        ang = rng.random() * 2 * math.pi
        sp = 300 + rng.random() * 500
        r = sp * C.out_cubic(lt / 0.9)
        a = 1 - C.clamp(lt / 1.0, 0, 1)
        col = ctx.style["accent"] if i % 2 else "#FFFFFF"
        star = icon_shape("star", int(18 + rng.random() * 22), col)
        C.blend_c(frame, star, x + r * math.cos(ang), y + r * math.sin(ang) + 200 * lt * lt, a)
    return (int(x - 100), int(y - 100), int(x + 100), int(y + 100))


@graphic("floating_icons", frame=True)
def g_floating(frame, lt, spec, ctx):
    names = spec.get("names", ["star", "check", "doc"])
    a = C.out_cubic(lt / 0.5) * C.clamp((spec["e"] - spec["s"] - lt) / 0.3, 0, 1)
    for i, nm in enumerate(names):
        ang = i * 2 * math.pi / len(names) + lt * 0.4
        x = spec.get("x", C.W / 2) + math.cos(ang) * spec.get("r", 360)
        y = spec.get("y", 800) + math.sin(ang) * spec.get("r", 360) * 0.45 + 14 * math.sin(lt * 2 + i)
        ic = g_icon(lt, {"size": 110, "name": nm, "color": ctx.style["accent2"] if i % 2 else ctx.style["accent"]}, ctx)
        C.blend_c(frame, ic, x, y, a * 0.9)
    return (int(spec.get("x", C.W / 2) - spec.get("r", 360)), 0, int(spec.get("x", C.W / 2) + spec.get("r", 360)), C.H)


def all_names():
    from . import niche  # noqa: F401
    return sorted(GRAPHICS)
