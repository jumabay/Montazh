"""core — общие примитивы: кадр 1080×1920, safe zone, шрифты, easing, спрайты, смешивание."""
import functools
import json
import math
import os
import subprocess
import sys

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
SKILL = os.path.dirname(os.path.dirname(HERE))
SKILLS = os.path.dirname(SKILL)
W, H, FPS = 1080, 1920, 30

# Safe zone Instagram Reels (совпадает с montazh-pro): весь текст и графика внутри
SAFE_L, SAFE_T, SAFE_R, SAFE_B = 78, 222, 999, 1543
LOW_Y, LOW_R = 1194, 887            # ниже этой линии справа кнопки лайк/коммент
# Предпочтения пользователя
HEAD_Y0, HEAD_Y1 = int(0.18 * H), int(0.28 * H)    # заголовки 18–28 % высоты
SUB_Y0, SUB_Y1 = int(0.58 * H), int(0.65 * H)      # субтитры 58–65 % высоты
SUB_CY = int(0.605 * H)
SUB_L, SUB_R = 150, 930

DIRS = {"src": "Бастапқы", "sketch": "Раскадровка", "out": "Дайын", "plans": "Мәтін", "work": ".psp"}

FONT_FILES = {
    "black": ("montazh-pro", "Montserrat-Black.ttf"),
    "xbold": ("montazh-pro", "Montserrat-ExtraBold.ttf"),
    "bold": ("montazh-pro", "Montserrat-Bold.ttf"),
    "medium": ("montazh-pro", "Montserrat-Medium.ttf"),
    "oswald": ("matin-video", "Oswald.ttf"),
    "hand": ("matin-video", "Caveat.ttf"),
    "rubik": ("matin-video", "Rubik.ttf"),
}
KAZ_LETTERS = "ӘҒҚҢӨҰҮҺІәғқңөұүһі"


def font_path(name):
    sk, f = FONT_FILES.get(name, FONT_FILES["xbold"])
    return os.path.join(SKILLS, sk, "fonts", f)


@functools.lru_cache(maxsize=256)
def font(name, size):
    from PIL import ImageFont
    f = ImageFont.truetype(font_path(name), int(size))
    if name in ("oswald", "rubik"):           # вариативные шрифты → жирное начертание
        try:
            f.set_variation_by_axes([700])
        except Exception:
            pass
    return f


@functools.lru_cache(maxsize=16)
def font_cmap(name):
    from fontTools.ttLib import TTFont
    return set(TTFont(font_path(name)).getBestCmap().keys())


# ---------------------------------------------------------------- утилиты
def die(msg):
    print("ОШИБКА: " + msg)
    sys.exit(1)


def run(cmd, check=True):
    r = subprocess.run(cmd, stdout=subprocess.PIPE, stderr=subprocess.PIPE)
    if check and r.returncode != 0:
        die("команда не удалась: %s\n%s" % (" ".join(map(str, cmd[:8])), r.stderr.decode("utf-8", "ignore")[-1500:]))
    return r.stdout.decode("utf-8", "ignore") + r.stderr.decode("utf-8", "ignore")


def jload(p):
    with open(p, encoding="utf-8") as f:
        return json.load(f)


def jsave(p, obj):
    os.makedirs(os.path.dirname(p) or ".", exist_ok=True)
    with open(p, "w", encoding="utf-8") as f:
        json.dump(obj, f, ensure_ascii=False, indent=1)


def hex_rgb(h):
    if isinstance(h, (tuple, list)):
        return tuple(int(x) for x in h[:3])
    h = h.lstrip("#")
    return tuple(int(h[i:i + 2], 16) for i in (0, 2, 4))


def mix(c1, c2, k):
    a, b = hex_rgb(c1), hex_rgb(c2)
    return tuple(int(a[i] + (b[i] - a[i]) * k) for i in range(3))


def luminance(c):
    def ch(v):
        v /= 255.0
        return v / 12.92 if v <= 0.03928 else ((v + 0.055) / 1.055) ** 2.4
    r, g, b = hex_rgb(c)
    return 0.2126 * ch(r) + 0.7152 * ch(g) + 0.0722 * ch(b)


def contrast(c1, c2):
    a, b = sorted((luminance(c1), luminance(c2)), reverse=True)
    return (a + 0.05) / (b + 0.05)


def clamp(v, a, b):
    return a if v < a else b if v > b else v


# ---------------------------------------------------------------- easing / spring
def lin(x):
    return clamp(x, 0.0, 1.0)


def in_out(x):
    x = lin(x)
    return x * x * (3 - 2 * x)


def out_cubic(x):
    x = lin(x)
    return 1 - (1 - x) ** 3


def in_cubic(x):
    x = lin(x)
    return x ** 3


def out_expo(x):
    x = lin(x)
    return 1.0 if x >= 1 else 1 - 2 ** (-10 * x)


def in_out_expo(x):
    x = lin(x)
    if x in (0.0, 1.0):
        return x
    return 2 ** (20 * x - 10) / 2 if x < 0.5 else (2 - 2 ** (-20 * x + 10)) / 2


def out_back(x, s=1.70158):
    x = lin(x) - 1
    return 1 + (s + 1) * x ** 3 + s * x ** 2


def in_back(x, s=1.70158):
    x = lin(x)
    return (s + 1) * x ** 3 - s * x ** 2


def out_elastic(x):
    x = lin(x)
    if x in (0.0, 1.0):
        return x
    return 2 ** (-10 * x) * math.sin((x * 10 - 0.75) * (2 * math.pi) / 3) + 1


def out_bounce(x):
    x = lin(x)
    n, d = 7.5625, 2.75
    if x < 1 / d:
        return n * x * x
    if x < 2 / d:
        x -= 1.5 / d
        return n * x * x + 0.75
    if x < 2.5 / d:
        x -= 2.25 / d
        return n * x * x + 0.9375
    x -= 2.625 / d
    return n * x * x + 0.984375


def spring(t, freq=4.5, damp=7.0):
    """Затухающая пружина: 0 → 1 с перелётом. t в секундах."""
    if t <= 0:
        return 0.0
    return 1 - math.exp(-damp * t) * math.cos(2 * math.pi * freq * t)


EASE = {"linear": lin, "in_out": in_out, "out_cubic": out_cubic, "in_cubic": in_cubic, "out_expo": out_expo,
        "in_out_expo": in_out_expo, "out_back": out_back, "in_back": in_back, "out_elastic": out_elastic,
        "out_bounce": out_bounce}


def ease(name, x):
    if name == "spring":
        return spring(x * 0.9)
    return EASE.get(name, out_cubic)(x)


def env(t, s, e, fin=0.35, fout=0.3):
    """огибающая видимости элемента: 0 до s, плавно 1, плавно 0 к e"""
    if t < s or t > e:
        return 0.0
    a = in_out((t - s) / fin) if fin > 0 else 1.0
    b = in_out((e - t) / fout) if fout > 0 else 1.0
    return min(a, b)


# ---------------------------------------------------------------- спрайты (RGBA uint8)
def blank(w, h):
    return np.zeros((int(h), int(w), 4), np.uint8)


def pil_rgba(w, h):
    from PIL import Image
    return Image.new("RGBA", (int(w), int(h)), (0, 0, 0, 0))


def to_np(im):
    return np.asarray(im.convert("RGBA")).copy()


TIGHT = [False]


def blend(dst, spr, x, y, alpha=1.0, mode="normal"):
    """Наложить RGBA-спрайт на RGB-кадр (in-place). Возвращает фактический bbox или None."""
    if spr is None or alpha <= 0.003:
        return None
    x, y = int(round(x)), int(round(y))
    h, w = spr.shape[:2]
    X0, Y0 = max(0, x), max(0, y)
    X1, Y1 = min(dst.shape[1], x + w), min(dst.shape[0], y + h)
    if X1 <= X0 or Y1 <= Y0:
        return None
    s = spr[Y0 - y:Y1 - y, X0 - x:X1 - x]
    if TIGHT[0]:                         # точные границы по видимым пикселям (для QA)
        m = s[:, :, 3] > 60
        if m.any():
            ys, xs = np.nonzero(m.any(1))[0], np.nonzero(m.any(0))[0]
            tb = (X0 + int(xs[0]), Y0 + int(ys[0]), X0 + int(xs[-1]) + 1, Y0 + int(ys[-1]) + 1)
        else:
            tb = None
    a = s[:, :, 3:4].astype(np.float32) * (alpha / 255.0)
    region = dst[Y0:Y1, X0:X1].astype(np.float32)
    src = s[:, :, :3].astype(np.float32)
    if mode == "add":
        out = region + src * a
    elif mode == "screen":
        out = region + (255 - region) * (src / 255.0) * a
    else:
        out = region + (src - region) * a
    dst[Y0:Y1, X0:X1] = np.clip(out, 0, 255).astype(np.uint8)
    if TIGHT[0]:
        return tb
    return (X0, Y0, X1, Y1)


def blend_c(dst, spr, cx, cy, alpha=1.0, mode="normal"):
    return blend(dst, spr, cx - spr.shape[1] / 2, cy - spr.shape[0] / 2, alpha, mode)


def transform(spr, scale=1.0, rot=0.0, sx=None, sy=None):
    """масштаб/поворот вокруг центра; холст расширяется, центр сохраняется"""
    import cv2
    if spr is None:
        return None
    sx = scale if sx is None else sx
    sy = scale if sy is None else sy
    if abs(sx - 1) < 1e-3 and abs(sy - 1) < 1e-3 and abs(rot) < 0.05:
        return spr
    h, w = spr.shape[:2]
    if sx <= 0.01 or sy <= 0.01:
        return None
    c, s = math.cos(math.radians(rot)), math.sin(math.radians(rot))
    nw = int(abs(w * sx * c) + abs(h * sy * s)) + 2
    nh = int(abs(w * sx * s) + abs(h * sy * c)) + 2
    M = np.array([[sx * c, -sy * s, 0], [sx * s, sy * c, 0]], np.float32)
    M[0, 2] = nw / 2 - (M[0, 0] * w / 2 + M[0, 1] * h / 2)
    M[1, 2] = nh / 2 - (M[1, 0] * w / 2 + M[1, 1] * h / 2)
    return cv2.warpAffine(spr, M, (nw, nh), flags=cv2.INTER_LINEAR, borderMode=cv2.BORDER_CONSTANT, borderValue=(0, 0, 0, 0))


def motion_blur(spr, dx, dy):
    """направленный motion blur по вектору скорости (px за кадр)"""
    import cv2
    L = int(min(60, math.hypot(dx, dy)))
    if spr is None or L < 3:
        return spr
    k = np.zeros((L, L), np.float32)
    ang = math.atan2(dy, dx)
    c = (L - 1) / 2
    for i in range(L):
        t = i - c
        xx, yy = int(round(c + t * math.cos(ang))), int(round(c + t * math.sin(ang)))
        k[yy, xx] = 1
    k /= k.sum()
    pad = L
    big = cv2.copyMakeBorder(spr, pad, pad, pad, pad, cv2.BORDER_CONSTANT, value=(0, 0, 0, 0))
    f = big.astype(np.float32)
    a = f[:, :, 3:4] / 255.0
    pre = np.concatenate([f[:, :, :3] * a, f[:, :, 3:4]], 2)
    out = cv2.filter2D(pre, -1, k)
    aa = np.maximum(out[:, :, 3:4], 1e-3) / 255.0
    rgb = np.clip(out[:, :, :3] / aa, 0, 255)
    return np.concatenate([rgb, out[:, :, 3:4]], 2).astype(np.uint8)


def blur_spr(spr, r):
    import cv2
    if spr is None or r < 0.6:
        return spr
    k = int(r * 3) | 1
    pad = k
    big = cv2.copyMakeBorder(spr, pad, pad, pad, pad, cv2.BORDER_CONSTANT, value=(0, 0, 0, 0))
    f = big.astype(np.float32)
    a = f[:, :, 3:4] / 255.0
    pre = np.concatenate([f[:, :, :3] * a, f[:, :, 3:4]], 2)
    out = cv2.GaussianBlur(pre, (k, k), r)
    aa = np.maximum(out[:, :, 3:4], 1e-3) / 255.0
    return np.concatenate([np.clip(out[:, :, :3] / aa, 0, 255), out[:, :, 3:4]], 2).astype(np.uint8)


def glow(spr, color, radius=18, strength=1.4):
    """мягкое свечение вокруг альфы спрайта (возвращает спрайт свечения больше исходного)"""
    import cv2
    pad = radius * 2
    a = cv2.copyMakeBorder(spr[:, :, 3], pad, pad, pad, pad, cv2.BORDER_CONSTANT, value=0).astype(np.float32)
    k = int(radius * 2) | 1
    g = cv2.GaussianBlur(a, (k * 2 + 1, k * 2 + 1), radius) * strength
    out = np.zeros(a.shape + (4,), np.uint8)
    out[:, :, :3] = hex_rgb(color)
    out[:, :, 3] = np.clip(g, 0, 255).astype(np.uint8)
    return out, pad


def with_alpha(spr, k):
    if spr is None:
        return None
    o = spr.copy()
    o[:, :, 3] = (o[:, :, 3].astype(np.float32) * clamp(k, 0, 1)).astype(np.uint8)
    return o


def crop_x(spr, frac, soft=0):
    """оставить левую часть спрайта (reveal-маска), soft — ширина мягкого края в px"""
    if spr is None:
        return None
    w = spr.shape[1]
    cut = int(w * clamp(frac, 0, 1))
    o = spr.copy()
    if soft > 0:
        ramp = np.clip((cut - np.arange(w)) / float(soft), 0, 1)
        o[:, :, 3] = (o[:, :, 3] * ramp[None, :]).astype(np.uint8)
    else:
        o[:, cut:, 3] = 0
    return o


def crop_y(spr, frac, from_bottom=True):
    if spr is None:
        return None
    h = spr.shape[0]
    cut = int(h * clamp(frac, 0, 1))
    o = spr.copy()
    if from_bottom:
        o[:h - cut, :, 3] = 0
    else:
        o[cut:, :, 3] = 0
    return o


# ---------------------------------------------------------------- текст
def measure(text, fname, size, tracking=0):
    f = font(fname, size)
    if tracking:
        return int(sum(f.getlength(c) for c in text) + tracking * max(0, len(text) - 1))
    return int(f.getlength(text))


@functools.lru_cache(maxsize=1024)
def text_sprite(text, fname="xbold", size=80, fill="#FFFFFF", stroke=0, stroke_fill="#000000", shadow=0,
                shadow_color="#000000", gradient=None, tracking=0):
    """Растр текста одной строки (RGBA). gradient=(c1,c2) — вертикальный градиент заливки."""
    from PIL import Image, ImageDraw, ImageFilter
    f = font(fname, size)
    asc, desc = f.getmetrics()
    tw = measure(text, fname, size, tracking)
    pad = int(stroke + shadow * 2 + size * 0.12) + 4
    w, h = tw + pad * 2, asc + desc + pad * 2
    im = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)

    def draw_text(dr, xy, fillc, strokew=0, strokec=None):
        if tracking:
            x = xy[0]
            for c in text:
                dr.text((x, xy[1]), c, font=f, fill=fillc, stroke_width=strokew, stroke_fill=strokec)
                x += f.getlength(c) + tracking
        else:
            dr.text(xy, text, font=f, fill=fillc, stroke_width=strokew, stroke_fill=strokec)
    if shadow:
        sh = Image.new("RGBA", (w, h), (0, 0, 0, 0))
        draw_text(ImageDraw.Draw(sh), (pad + shadow * 0.4, pad + shadow * 0.8), hex_rgb(shadow_color) + (170,),
                  stroke, hex_rgb(shadow_color) + (170,))
        sh = sh.filter(ImageFilter.GaussianBlur(shadow))
        im = Image.alpha_composite(im, sh)
        d = ImageDraw.Draw(im)
    if gradient:
        mask = Image.new("L", (w, h), 0)
        draw_text(ImageDraw.Draw(mask), (pad, pad), 255, stroke, 255)
        c1, c2 = hex_rgb(gradient[0]), hex_rgb(gradient[1])
        g = np.zeros((h, w, 4), np.uint8)
        k = np.linspace(0, 1, h)[:, None]
        for i in range(3):
            g[:, :, i] = (c1[i] + (c2[i] - c1[i]) * k).astype(np.uint8)
        g[:, :, 3] = np.asarray(mask)
        if stroke:
            st = Image.new("RGBA", (w, h), (0, 0, 0, 0))
            draw_text(ImageDraw.Draw(st), (pad, pad), hex_rgb(stroke_fill) + (255,), stroke, hex_rgb(stroke_fill) + (255,))
            im = Image.alpha_composite(im, st)
            inner = Image.new("L", (w, h), 0)
            draw_text(ImageDraw.Draw(inner), (pad, pad), 255)
            g[:, :, 3] = np.asarray(inner)
        im = Image.alpha_composite(im, Image.fromarray(g, "RGBA"))
    else:
        draw_text(d, (pad, pad), hex_rgb(fill) + (255,), stroke, hex_rgb(stroke_fill) + (255,) if stroke else None)
    arr = np.asarray(im).copy()
    arr.setflags(write=False)
    return arr


def fit_size(text, fname, size, maxw, tracking=0, min_size=28):
    while size > min_size and measure(text, fname, size, tracking) > maxw:
        size -= 2
    return size


def wrap(words, fname, size, maxw, max_lines=2):
    """разбить слова на ≤ max_lines сбалансированных строк; уменьшает кегль при нехватке места"""
    text = " ".join(words)
    while True:
        if measure(text, fname, size) <= maxw:
            return [words], size
        if max_lines >= 2 and len(words) >= 2:
            best = None
            for i in range(1, len(words)):
                a, b = " ".join(words[:i]), " ".join(words[i:])
                wa, wb = measure(a, fname, size), measure(b, fname, size)
                if max(wa, wb) <= maxw:
                    sc = abs(wa - wb) + (400 if i == 1 or i == len(words) - 1 else 0)
                    if best is None or sc < best[0]:
                        best = (sc, i)
            if best:
                return [words[:best[1]], words[best[1]:]], size
        size -= 3
        if size < 30:
            return [words], size


# ---------------------------------------------------------------- журнал раскладки (для QA)
class LayoutLog:
    """каждый кадр: какие элементы где нарисованы — для проверки наложений и safe zone"""

    def __init__(self):
        self.items = []
        self.active = {}

    def add(self, t, eid, kind, box, role="graphic", contrast_ratio=None):
        if box is None:
            return
        self.items.append({"t": round(t, 3), "id": eid, "kind": kind, "role": role,
                           "box": [int(b) for b in box], "cr": None if contrast_ratio is None else round(contrast_ratio, 2)})
        self.active[eid] = self.active.get(eid, 0) + 1
