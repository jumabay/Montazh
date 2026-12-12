"""transitions — 22 кинематографических перехода. T(A, B, p, seed) → кадр. p: 0 → 1.

A — последний кадр уходящей сцены (живой, сцена продолжает рендериться), B — кадр новой сцены.
"""
import math

import numpy as np

from . import core as C

TRANS = {}
DUR = {}       # рекомендованная длительность, сек
SFX = {}       # звук перехода


def trans(name, dur=0.45, sfx="whoosh"):
    def deco(fn):
        TRANS[name] = fn
        DUR[name] = dur
        SFX[name] = sfx
        return fn
    return deco


def _zoom(img, s, cx=None, cy=None):
    import cv2
    if abs(s - 1) < 1e-3:
        return img
    h, w = img.shape[:2]
    cx = w / 2 if cx is None else cx
    cy = h / 2 if cy is None else cy
    M = np.float32([[s, 0, cx - s * cx], [0, s, cy - s * cy]])
    return cv2.warpAffine(img, M, (w, h), borderMode=cv2.BORDER_REFLECT)


def _shift(img, dx, dy=0):
    import cv2
    M = np.float32([[1, 0, dx], [0, 1, dy]])
    return cv2.warpAffine(img, M, (img.shape[1], img.shape[0]), borderMode=cv2.BORDER_REFLECT)


def _xfade(a, b, k):
    import cv2
    return cv2.addWeighted(a, 1 - k, b, k, 0)


def _dblur(img, dx, dy):
    """направленное размытие (motion blur) кадра; считаем в 1/2 разрешения"""
    import cv2
    L = int(min(80, math.hypot(dx, dy)) / 2)
    if L < 2:
        return img
    h, w = img.shape[:2]
    sm = cv2.resize(img, (w // 2, h // 2), interpolation=cv2.INTER_AREA)
    k = np.zeros((L, L), np.float32)
    ang = math.atan2(dy, dx)
    c = (L - 1) / 2
    for i in range(L):
        t = i - c
        k[int(round(c + t * math.sin(ang))), int(round(c + t * math.cos(ang)))] = 1
    sm = cv2.filter2D(sm, -1, k / k.sum())
    return cv2.resize(sm, (w, h), interpolation=cv2.INTER_LINEAR)


def _gblur(img, r):
    import cv2
    if r < 0.5:
        return img
    h, w = img.shape[:2]
    sm = cv2.resize(img, (w // 4, h // 4), interpolation=cv2.INTER_AREA)
    sm = cv2.GaussianBlur(sm, (0, 0), r / 4)
    return cv2.resize(sm, (w, h), interpolation=cv2.INTER_LINEAR)


def _radial_blur(img, amount):
    """zoom blur: среднее нескольких масштабов"""
    if amount < 0.005:
        return img
    acc = img.astype(np.float32)
    n = 5
    for i in range(1, n):
        acc += _zoom(img, 1 + amount * i / n).astype(np.float32)
    return (acc / n).astype(np.uint8)


# ---------------------------------------------------------------- переходы
@trans("smooth_zoom", 0.5, "whoosh")
def t_smooth_zoom(A, B, p, seed=0):
    k = C.in_out(p)
    a = _zoom(A, 1 + 0.35 * C.in_cubic(p))
    b = _zoom(B, 1.25 - 0.25 * C.out_cubic(p))
    return _xfade(a, b, k)


@trans("whip_pan", 0.35, "whoosh")
def t_whip(A, B, p, seed=0):
    k = C.in_out_expo(p)
    off = k * C.W
    v = math.sin(p * math.pi) * 90
    a = _dblur(_shift(A, -off), v, 0)
    b = _dblur(_shift(B, C.W - off), v, 0)
    m = np.zeros((C.H, C.W, 1), np.float32)
    m[:, max(0, int(C.W - off)):] = 1
    return (a * (1 - m) + b * m).astype(np.uint8)


@trans("motion_blur", 0.4, "swipe")
def t_mblur(A, B, p, seed=0):
    v = math.sin(p * math.pi) * 70
    k = C.in_out(p)
    return _xfade(_dblur(_shift(A, 0, -k * 160), 0, v), _dblur(_shift(B, 0, (1 - k) * 160), 0, v), k)


@trans("flash", 0.35, "impact")
def t_flash(A, B, p, seed=0):
    base = A if p < 0.5 else B
    w = 1 - abs(p - 0.5) * 2
    w = w ** 1.5
    return np.clip(base.astype(np.float32) + (255 - base) * w, 0, 255).astype(np.uint8)


def _leak_layer(p, seed, hue=(255, 140, 40)):
    import cv2
    rng = np.random.default_rng(seed)
    sw, sh = 135, 240
    lay = np.zeros((sh, sw, 3), np.float32)
    for i in range(3):
        cx = rng.random() * sw + (p - 0.5) * sw * 0.8
        cy = rng.random() * sh
        r = sw * (0.3 + rng.random() * 0.4)
        col = np.array(hue) * (0.6 + 0.4 * rng.random()) if i != 1 else np.array((255, 60, 90))
        cv2.circle(lay, (int(cx), int(cy)), int(r), col.tolist(), -1)
    lay = cv2.GaussianBlur(lay, (0, 0), 30)
    return cv2.resize(lay, (C.W, C.H))


@trans("light_leak", 0.7, "rise")
def t_leak(A, B, p, seed=0):
    k = C.in_out(p)
    base = _xfade(A, B, C.in_out((p - 0.3) / 0.4)).astype(np.float32)
    lay = _leak_layer(p, seed) * math.sin(p * math.pi) * 1.1
    return np.clip(base + lay * (1 - base / 255.0) * 1.2 + lay * 0.25 * k * 0, 0, 255).astype(np.uint8)


@trans("film_burn", 0.7, "rise")
def t_burn(A, B, p, seed=0):
    import cv2
    rng = np.random.default_rng(seed + 11)
    noise = cv2.resize(rng.random((24, 14)).astype(np.float32), (C.W, C.H), interpolation=cv2.INTER_CUBIC)
    th = p * 1.4 - 0.2
    m = np.clip((th - noise) * 6, 0, 1)[:, :, None]
    edge = np.clip(1 - np.abs(th - noise) * 8, 0, 1)[:, :, None]
    out = A * (1 - m) + B * m
    burn = np.array((255, 150, 40), np.float32)
    out = out + edge * burn * 1.2 + edge * 80
    return np.clip(out, 0, 255).astype(np.uint8)


@trans("swipe", 0.4, "swipe")
def t_swipe(A, B, p, seed=0):
    k = C.out_expo(p)
    x = int(C.W * (1 - k))
    out = A.copy()
    out[:, x:] = B[:, :C.W - x]
    if 0 < x < C.W:      # тень на краю
        s0 = max(0, x - 40)
        g = np.linspace(1, 0.55, x - s0)[None, :, None]
        out[:, s0:x] = (out[:, s0:x] * g).astype(np.uint8)
    return out


@trans("mask", 0.5, "whoosh")
def t_mask(A, B, p, seed=0):
    import cv2
    k = C.in_out(p)
    r = int(k * math.hypot(C.W, C.H) / 2 * 1.05)
    m = np.zeros((C.H // 4, C.W // 4), np.float32)
    cv2.circle(m, (C.W // 8, int(C.H * 0.42 / 4)), max(1, r // 4), 1.0, -1, cv2.LINE_AA)
    m = cv2.resize(cv2.GaussianBlur(m, (0, 0), 2), (C.W, C.H))[:, :, None]
    return (A * (1 - m) + B * m).astype(np.uint8)


@trans("match_cut", 0.2, "digital_click")
def t_match(A, B, p, seed=0):
    return _zoom(A, 1 + 0.06 * p) if p < 0.5 else _zoom(B, 1.06 - 0.06 * p)


@trans("push", 0.45, "swipe")
def t_push(A, B, p, seed=0):
    k = C.in_out_expo(p)
    off = int(k * C.H)
    out = np.empty_like(A)
    out[:C.H - off] = A[off:]
    out[C.H - off:] = B[:off]
    v = math.sin(p * math.pi) * 60
    return _dblur(out, 0, v)


@trans("camera_shake", 0.35, "bass_hit")
def t_shake(A, B, p, seed=0):
    rng = np.random.default_rng(int(p * 100) + seed)
    amp = 40 * (1 - p)
    base = A if p < 0.4 else B
    return _zoom(_shift(base, rng.normal() * amp, rng.normal() * amp), 1.05)


@trans("speed_ramp", 0.5, "rise")
def t_ramp(A, B, p, seed=0):
    if p < 0.6:
        k = C.in_cubic(p / 0.6)
        return _radial_blur(_zoom(A, 1 + 0.5 * k), 0.12 * k)
    k = (p - 0.6) / 0.4
    return _radial_blur(_zoom(B, 1.3 - 0.3 * C.out_cubic(k)), 0.12 * (1 - k))


@trans("freeze_frame", 0.6, "camera_shutter")
def t_freeze(A, B, p, seed=0):
    import cv2
    if p < 0.65:
        fr = (A.astype(np.float32) * 0.85 + 255 * 0.15 * (p < 0.08)).astype(np.uint8)
        out = _gblur(B, 14) // 2
        s = 0.88 - 0.04 * C.out_cubic(p / 0.65)
        small = cv2.resize(fr, (int(C.W * s), int(C.H * s)))
        y0, x0 = (C.H - small.shape[0]) // 2, (C.W - small.shape[1]) // 2
        out[y0 - 12:y0 + small.shape[0] + 12, x0 - 12:x0 + small.shape[1] + 12] = 255
        out[y0:y0 + small.shape[0], x0:x0 + small.shape[1]] = small
        return cv2.warpAffine(out, cv2.getRotationMatrix2D((C.W / 2, C.H / 2), -3 * C.out_cubic(p / 0.65), 1), (C.W, C.H),
                              borderMode=cv2.BORDER_REFLECT)
    return t_smooth_zoom(A, B, (p - 0.65) / 0.35 * 0.6 + 0.4)


@trans("parallax", 0.55, "swipe")
def t_parallax(A, B, p, seed=0):
    k = C.in_out(p)
    a = _shift(_zoom(A, 1.1), -k * C.W * 0.35)        # фон уходящей сцены медленнее
    b = _shift(B, (1 - k) * C.W)
    m = np.zeros((C.H, C.W, 1), np.float32)
    m[:, int((1 - k) * C.W):] = 1
    return (a * (1 - m) * (1 - 0.4 * k) + b * m).astype(np.uint8)


def _persp(img, pts_dst):
    import cv2
    src = np.float32([[0, 0], [C.W, 0], [C.W, C.H], [0, C.H]])
    M = cv2.getPerspectiveTransform(src, np.float32(pts_dst))
    return cv2.warpPerspective(img, M, (C.W, C.H), borderValue=(0, 0, 0))


@trans("rotation3d", 0.55, "whoosh")
def t_cube(A, B, p, seed=0):
    k = C.in_out(p)
    ang = k * math.pi / 2
    wa = C.W * math.cos(ang)
    wb = C.W * math.sin(ang)
    d = 0.12
    a = _persp(A, [[0, 0], [wa, C.H * d * k], [wa, C.H * (1 - d * k)], [0, C.H]]) if wa > 2 else np.zeros_like(A)
    b = _persp(B, [[wa, C.H * d * (1 - k)], [C.W, 0], [C.W, C.H], [wa, C.H * (1 - d * (1 - k))]]) if wb > 2 else np.zeros_like(B)
    m = np.zeros((C.H, C.W, 1), np.float32)
    m[:, int(wa):] = 1
    return (a * (1 - m) + b * m).astype(np.uint8)


@trans("page_flip", 0.6, "swipe")
def t_page(A, B, p, seed=0):
    k = C.in_out(p)
    out = B.copy()
    if k < 1:
        wa = C.W * (1 - k)
        lift = C.H * 0.08 * math.sin(k * math.pi)
        a = _persp(A, [[0, 0], [wa, -lift], [wa, C.H + lift], [0, C.H]])
        m = np.zeros((C.H, C.W, 1), np.float32)
        m[:, :max(1, int(wa))] = 1
        shade = np.linspace(1, 0.6, C.W)[None, :, None] if k > 0 else 1
        out = (a * m * shade + out * (1 - m) * (0.7 + 0.3 * k)).astype(np.uint8)
    return out


@trans("blur", 0.45, "soft_pop")
def t_blur(A, B, p, seed=0):
    r = math.sin(p * math.pi) * 40
    return _gblur(_xfade(A, B, C.in_out(p)), r)


@trans("luma_fade", 0.6, "soft_pop")
def t_luma(A, B, p, seed=0):
    la = (A.astype(np.float32).mean(2) / 255.0)[:, :, None]
    th = p * 1.3 - 0.15
    m = np.clip((th - la) * 5, 0, 1)
    return (A * (1 - m) + B * m).astype(np.uint8)


@trans("spin", 0.45, "whoosh")
def t_spin(A, B, p, seed=0):
    import cv2
    k = C.in_out_expo(p)
    base = A if p < 0.5 else B
    ang = (k * 180) if p < 0.5 else (k * 180 - 180)
    sc = 1 + 0.5 * math.sin(p * math.pi)
    M = cv2.getRotationMatrix2D((C.W / 2, C.H / 2), ang, sc)
    out = cv2.warpAffine(base, M, (C.W, C.H), borderMode=cv2.BORDER_REFLECT)
    return _radial_blur(out, 0.08 * math.sin(p * math.pi))


@trans("split_screen", 0.55, "swipe")
def t_split(A, B, p, seed=0):
    k = C.out_expo(p)
    out = A.copy()
    n = 3
    hh = C.H // n
    for i in range(n):
        kk = C.out_expo(C.clamp((p - i * 0.12) / 0.7, 0, 1))
        off = int((1 - kk) * C.W) * (1 if i % 2 else -1)
        seg = B[i * hh:(i + 1) * hh]
        if off >= 0:
            out[i * hh:(i + 1) * hh, off:] = seg[:, :C.W - off]
        else:
            out[i * hh:(i + 1) * hh, :C.W + off] = seg[:, -off:]
    return out if k < 1 else B


@trans("dynamic_crop", 0.45, "digital_click")
def t_dcrop(A, B, p, seed=0):
    import cv2
    k = C.in_out(p)
    out = (A.astype(np.float32) * 0.35).astype(np.uint8)
    w, h = int(C.W * (0.35 + 0.65 * k)), int(C.H * (0.35 + 0.65 * k))
    x0, y0 = (C.W - w) // 2, int((C.H - h) * 0.42)
    out[y0:y0 + h, x0:x0 + w] = cv2.resize(B, (w, h))
    if k < 1:
        cv2.rectangle(out, (x0, y0), (x0 + w, y0 + h), (255, 255, 255), 4)
    return out


@trans("seamless", 0.5, "whoosh")
def t_seamless(A, B, p, seed=0):
    """zoom-through: камера «влетает» в центр A и вылетает из B"""
    if p < 0.5:
        k = C.in_cubic(p / 0.5)
        return _radial_blur(_zoom(A, 1 + 1.6 * k, C.W / 2, C.H * 0.42), 0.1 * k)
    k = C.out_cubic((p - 0.5) / 0.5)
    return _radial_blur(_zoom(B, 2.0 - k, C.W / 2, C.H * 0.42), 0.1 * (1 - k))


@trans("glitch_cut", 0.3, "digital_click")
def t_glitch(A, B, p, seed=0):
    rng = np.random.default_rng(int(p * 60) + seed)
    base = (A if p < 0.5 else B).copy()
    for _ in range(8):
        y = rng.integers(0, C.H - 60)
        h = rng.integers(8, 60)
        base[y:y + h] = np.roll(base[y:y + h], rng.integers(-80, 80), axis=1)
    off = int(18 * math.sin(p * math.pi))
    base[:, :, 0] = np.roll(base[:, :, 0], off, axis=1)
    base[:, :, 2] = np.roll(base[:, :, 2], -off, axis=1)
    return base


@trans("cut", 0.0, None)
def t_cut(A, B, p, seed=0):
    return B


ALL = sorted(TRANS)
