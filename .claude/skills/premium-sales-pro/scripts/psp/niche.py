"""niche — тематическая библиотека: пенсия, бухгалтерия, налоги, ИП, обучение, консультации.

Все элементы — иллюстрации без конкретных цифр. Числа (суммы, проценты) показываются
только если они есть в сценарии пользователя (spec["value"]). Документы — обобщённые,
без гербов, логотипов и реквизитов госорганов.

TRIGGERS: слово/корень → тематический элемент (+ звук). Используется scriptgen.auto_visuals().
"""
import math
import re

import numpy as np

from . import core as C
from .motion import (graphic, canvas, rrect, disc, paste, label, icon_shape, cv_line, cv_circle, cv_poly,
                     cv_arc, path_part, g_check, g_icon, g_growth, g_bars)

GREEN_NOTE = ("#2F8F6B", "#145A44")
GOLD = "#E8B04B"


# ---------------------------------------------------------------- деньги
def banknote(w=420, h=200, cols=GREEN_NOTE):
    cv = canvas(w, h, cols[0])
    paste(cv, rrect(w, h, 18, cols[0], 255, "#D9F3E8", 3, grad=(cols[0], cols[1])), w / 2, h / 2)
    for i in range(6):
        cv_circle(cv, (w * 0.78, h / 2), 20 + i * 12, "#D9F3E8", 2, 60)
    cv_line(cv, [(20, 28), (w - 20, 28)], "#D9F3E8", 2, 80)
    cv_line(cv, [(20, h - 28), (w - 20, h - 28)], "#D9F3E8", 2, 80)
    paste(cv, label("₸", int(h * 0.62), "#F3FFF9", "black"), w * 0.26, h / 2)
    paste(cv, label("ТЕҢГЕ", int(h * 0.15), "#D9F3E8", "bold"), w * 0.62, h * 0.5)
    return cv


@graphic("banknotes", "money", "tenge")
def g_banknotes(lt, spec, ctx):
    s = int(spec.get("size", 560))
    cv = canvas(s, s, GREEN_NOTE[0])
    n = spec.get("count", 5)
    note = banknote(int(s * 0.72), int(s * 0.34))
    for i in range(n):
        k = C.out_back((lt - i * 0.1) / 0.5)
        if k <= 0:
            continue
        ang = (i - (n - 1) / 2) * 11 * C.clamp(k, 0, 1.1) + 2 * math.sin(lt * 2 + i)
        spr = C.transform(note, 1, ang)
        paste(cv, spr, s / 2 + (i - (n - 1) / 2) * 18, s * 0.55 - i * 6 + (1 - k) * 120)
    return cv


def coin(d=120, col=GOLD):
    cv = canvas(d, d, col)
    paste(cv, disc(d, C.mix(col, "#000000", 0.3)), d / 2, d / 2 + 4)
    paste(cv, rrect(d - 8, d - 8, (d - 8) // 2, col, 255, grad=(C.mix(col, "#FFFFFF", 0.45), col)), d / 2, d / 2)
    cv_circle(cv, (d / 2, d / 2), d * 0.36, C.mix(col, "#000000", 0.25), 3)
    paste(cv, label("₸", int(d * 0.45), C.mix(col, "#000000", 0.45), "black"), d / 2, d / 2)
    return cv


@graphic("coins")
def g_coins(lt, spec, ctx):
    """монеты падают и складываются в стопки"""
    s = int(spec.get("size", 520))
    cv = canvas(s, s, GOLD)
    c = coin(int(s * 0.24))
    stacks = [5, 8, 11]
    for si, n in enumerate(stacks):
        x = s * (0.22 + si * 0.28)
        for i in range(n):
            t0 = 0.05 * i + si * 0.15
            k = C.out_bounce((lt - t0) / 0.45)
            if k <= 0:
                break
            y = s * 0.9 - i * c.shape[0] * 0.16 - (1 - k) * s * 0.7
            flat = C.transform(c, 1, 0, sx=1, sy=0.42)
            paste(cv, flat, x, y)
    return cv


@graphic("calculator")
def g_calculator(lt, spec, ctx):
    """калькулятор: кнопки «нажимаются», на дисплее — spec.display (по умолчанию без чисел: «≈ ? ₸»)"""
    w, h = int(spec.get("w", 360)), int(spec.get("h", 520))
    cv = canvas(w, h, "#1E293B")
    paste(cv, rrect(w, h, 40, "#1E293B", 255, "#475569", 3, grad=("#334155", "#0F172A")), w / 2, h / 2)
    paste(cv, rrect(w - 50, 120, 20, "#0B1220", 255, ctx.style["accent2"], 2), w / 2, 95)
    disp = spec.get("display", "≈ ? ₸")
    n = int(C.clamp((lt - 0.2) / 0.12, 0, len(disp)))
    t = label(disp[:n] or " ", 56, "#E2FFF4", "black")
    paste(cv, t, w - 45 - t.shape[1] / 2, 95)
    keys = "789÷456×123−0.=+"
    bw = (w - 70) / 4
    active = int(lt / 0.16) % 16
    for i, kc in enumerate(keys):
        cx = 35 + bw * (i % 4) + bw / 2
        cy = 200 + (bw * 0.86) * (i // 4) + bw * 0.4
        on = i == active and lt < 2.5
        col = ctx.style["accent"] if kc in "÷×−+=" else "#475569"
        if on:
            col = "#FFFFFF"
        b = rrect(int(bw - 12), int(bw * 0.72), 18, col)
        paste(cv, C.transform(b, 0.9 if on else 1.0), cx, cy)
        paste(cv, label(kc, 40, "#0B1220" if on else "#FFFFFF", "black"), cx, cy)
    return cv


@graphic("calc_steps", "calculation")
def g_calc_steps(lt, spec, ctx):
    """анимированный расчёт по шагам: items — строки, последняя строка — итог (без выдуманных чисел)"""
    items = spec.get("items", ["Еңбек өтілі", "Жарналар", "Болжам ≈ ? ₸"])
    w = int(spec.get("w", 760))
    row = 96
    cv = canvas(w, row * len(items) + 40, "#FFFFFF")
    paste(cv, rrect(w, cv.shape[0], 34, "#FFFFFF", 40, "#FFFFFF", 2), w / 2, cv.shape[0] / 2)
    for i, it in enumerate(items):
        t0 = 0.15 + i * 0.5
        k = C.out_cubic((lt - t0) / 0.35)
        if k <= 0:
            continue
        y = 20 + row * i + row / 2
        last = i == len(items) - 1
        if last:
            cv_line(cv, [(40, y - row / 2 + 4), (40 + (w - 80) * k, y - row / 2 + 4)], "#FFFFFF", 3, 160)
        col = ctx.style["accent"] if last else "#FFFFFF"
        t = label(it, C.fit_size(it, "black" if last else "bold", 50 if last else 44, w - 140), col, "black" if last else "bold")
        paste(cv, C.with_alpha(t, k), 50 + t.shape[1] / 2 + (1 - k) * 60, y)
        if not last:
            paste(cv, g_check(lt - t0 - 0.2, {"size": 70, "color": ctx.style["success"]}, ctx), w - 60, y)
    return cv


# ---------------------------------------------------------------- пенсия
@graphic("pension", "pension_savings")
def g_pension(lt, spec, ctx):
    """пенсионные накопления: банка/сейф наполняется монетами, уровень растёт"""
    s = int(spec.get("size", 560))
    cv = canvas(s, s, GOLD)
    jw, jh = int(s * 0.56), int(s * 0.62)
    jx, jy = s / 2, s * 0.6
    level = C.out_cubic(lt / 2.2) * 0.78
    lh = int(jh * level)
    if lh > 4:
        liquid = rrect(jw - 24, lh, 26 if lh > 52 else lh // 2, GOLD, 230, grad=(C.mix(GOLD, "#FFFFFF", .35), C.mix(GOLD, "#000000", .2)))
        paste(cv, liquid, jx, jy + jh / 2 - lh / 2 - 12)
    paste(cv, rrect(jw, jh, 46, "#FFFFFF", 38, "#FFFFFF", 5), jx, jy)
    paste(cv, rrect(int(jw * 0.7), 40, 16, "#CBD5E1", 255, grad=("#F1F5F9", "#94A3B8")), jx, jy - jh / 2 - 12)
    c = coin(int(s * 0.17))
    for i in range(4):
        t0 = 0.2 + i * 0.45
        k = C.in_cubic(C.clamp((lt - t0) / 0.45, 0, 1))
        if 0 < k < 1:
            paste(cv, C.transform(c, 1, lt * 200 + i * 40), jx + (i - 1.5) * 30, s * 0.05 + k * (jy + jh / 2 - lh - s * 0.05))
    tx = spec.get("label", "ЗЕЙНЕТАҚЫ")
    paste(cv, label(tx, C.fit_size(tx, "black", 46, jw - 30), "#FFFFFF", "black", 4), jx, jy)
    return cv


@graphic("contributions", "pension_contributions")
def g_contrib(lt, spec, ctx):
    """ай сайынғы жарналар: 12 ұяшық, әр айға монета түседі"""
    w = int(spec.get("w", 760))
    cols, rows = 4, 3
    cw = (w - 40) / cols
    ch = cw * 0.62
    cv = canvas(w, int(ch * rows + 120), GOLD)
    months = spec.get("months", ["ҚАҢ", "АҚП", "НАУ", "СӘУ", "МАМ", "МАУ", "ШІЛ", "ТАМ", "ҚЫР", "ҚАЗ", "ҚАР", "ЖЕЛ"])
    c = coin(int(ch * 0.55))
    for i in range(12):
        x = 20 + cw * (i % cols) + cw / 2
        y = 100 + ch * (i // cols) + ch / 2
        paste(cv, rrect(int(cw - 14), int(ch - 14), 18, "#FFFFFF", 30, "#FFFFFF", 2), x, y)
        paste(cv, label(months[i], 26, ctx.style["muted"], "bold"), x - cw * 0.22, y - ch * 0.26)
        k = C.out_bounce((lt - 0.1 - i * 0.12) / 0.4)
        if k > 0:
            paste(cv, c, x + cw * 0.12, y + 8 - (1 - k) * 80)
    tx = spec.get("label", "ЖАРНАЛАР")
    paste(cv, label(tx, 48, "#FFFFFF", "black"), w / 2, 40)
    return cv


@graphic("calendar", "stazh")
def g_calendar(lt, spec, ctx):
    """календарь: листы перелистываются (стаж/сроки), подсвечивается день"""
    s = int(spec.get("size", 460))
    cv = canvas(s, s, "#FFFFFF")
    flips = int(C.clamp(lt / 0.28, 0, spec.get("flips", 5)))
    ph = (lt / 0.28) % 1 if flips < spec.get("flips", 5) else 1.0
    body = rrect(int(s * 0.86), int(s * 0.8), 30, "#F8FAFC")
    paste(cv, body, s / 2, s * 0.55)
    head = rrect(int(s * 0.86), int(s * 0.2), 30, ctx.style["danger"] if spec.get("alert") else ctx.style["accent2"])
    paste(cv, head, s / 2, s * 0.25)
    for i in (-1, 1):
        paste(cv, rrect(18, 60, 9, "#64748B"), s / 2 + i * s * 0.25, s * 0.16)
    big = spec.get("text", str(2026 - 4 + flips) if spec.get("years") else "")
    gx0, gy0 = s * 0.16, s * 0.42
    cell = s * 0.68 / 7
    for d in range(28):
        x, y = gx0 + (d % 7) * cell + cell / 2, gy0 + (d // 7) * cell * 0.95 + cell / 2
        on = d == (flips * 5 + 3) % 28
        if on:
            cv_circle(cv, (x, y), cell * 0.45, ctx.style["accent"])
        paste(cv, disc(int(cell * 0.24), "#0F172A" if not on else "#FFFFFF", 200), x, y)
    if big:
        paste(cv, label(big, int(s * 0.12), "#FFFFFF", "black"), s / 2, s * 0.25)
    if ph < 1:   # переворачивающийся лист
        sh = max(0.02, abs(math.cos(ph * math.pi)))
        leaf = rrect(int(s * 0.86), int(s * 0.62), 26, "#E2E8F0")
        leaf = C.transform(leaf, 1, 0, sx=1, sy=sh)
        paste(cv, leaf, s / 2, s * 0.35 + (s * 0.31 * sh if ph < 0.5 else s * 0.31 * sh))
    return cv


# ---------------------------------------------------------------- документы
def paper(w, h, title=None, lines=5, fill="#F8FAFC"):
    cv = canvas(w, h, fill)
    paste(cv, rrect(w, h, 18, fill, 255, "#CBD5E1", 2), w / 2, h / 2)
    y = 40
    if title:
        t = label(title, C.fit_size(title, "black", int(w * 0.11), w - 60), "#0F172A", "black")
        paste(cv, t, w / 2, y + t.shape[0] / 2 - 10)
        y += t.shape[0] + 10
    for i in range(lines):
        L = w * (0.75 if i % 3 else 0.55)
        cv_line(cv, [(40, y + i * h * 0.09), (40 + L - 40, y + i * h * 0.09)], "#94A3B8", 6)
    return cv


@graphic("documents", "docs")
def g_documents(lt, spec, ctx):
    s = int(spec.get("size", 520))
    cv = canvas(s, s, "#F8FAFC")
    p = paper(int(s * 0.55), int(s * 0.72), spec.get("title"))
    for i in range(3):
        k = C.out_back((lt - i * 0.15) / 0.45)
        if k <= 0:
            continue
        ang = (i - 1) * 9 * C.clamp(k, 0, 1)
        paste(cv, C.transform(p, 1, ang), s / 2 + (i - 1) * s * 0.14 * k, s / 2 + (1 - k) * 100)
    return cv


@graphic("declaration", "tax_declaration")
def g_declaration(lt, spec, ctx):
    """обобщённая форма декларации: поля заполняются и отмечаются галочками (без реквизитов госорганов)"""
    w, h = int(spec.get("w", 520)), int(spec.get("h", 660))
    cv = canvas(w, h, "#F8FAFC")
    paste(cv, rrect(w, h, 20, "#F8FAFC", 255, "#CBD5E1", 2), w / 2, h / 2)
    tt = spec.get("title", "ДЕКЛАРАЦИЯ")
    paste(cv, label(tt, C.fit_size(tt, "black", 52, w - 60), "#0F172A", "black"), w / 2, 60)
    for i in range(6):
        y = 150 + i * 82
        paste(cv, rrect(int(w * 0.62), 50, 10, "#E2E8F0"), 40 + w * 0.31, y)
        k = C.clamp((lt - 0.2 - i * 0.25) / 0.25, 0, 1)
        if k > 0:
            cv_line(cv, [(56, y), (56 + (w * 0.62 - 40) * k, y)], "#334155", 6)
            paste(cv, g_check(lt - 0.2 - i * 0.25, {"size": 54, "color": ctx.style["success"]}, ctx), w - 60, y)
    return cv


@graphic("contract")
def g_contract(lt, spec, ctx):
    w, h = int(spec.get("w", 500)), int(spec.get("h", 640))
    cv = paper(w, h, spec.get("title", "ШАРТ"), 6)
    k = C.in_out((lt - 0.5) / 0.9)
    cv_line(cv, [(w * 0.5, h * 0.86), (w * 0.92, h * 0.86)], "#334155", 3)
    pts = [(w * 0.52 + i * w * 0.38 / 30, h * 0.82 + 18 * math.sin(i * 0.9) * math.exp(-i / 40)) for i in range(31)]
    if k > 0:
        cv_line(cv, path_part(pts, k), "#1D4ED8", 5)
    return cv


@graphic("stamp")
def g_stamp(lt, spec, ctx):
    """печать: удар с «прессом», надпись spec.text (по умолчанию «ТЕКСЕРІЛДІ»)"""
    tx = spec.get("text", "ТЕКСЕРІЛДІ")
    col = spec.get("color", ctx.style["success"])
    t = label(tx, 54, col, "black")
    w, h = t.shape[1] + 70, t.shape[0] + 50
    cv = canvas(w, h, col)
    paste(cv, rrect(w, h, 22, col, 0, col, 8), w / 2, h / 2)
    paste(cv, rrect(w - 26, h - 26, 14, col, 0, col, 3), w / 2, h / 2)
    paste(cv, t, w / 2, h / 2)
    k = C.clamp(lt / 0.22, 0, 1)
    sc = 2.2 - 1.2 * C.in_cubic(k)
    if k >= 1:
        sc = 1 - 0.06 * math.exp(-(lt - 0.22) * 14) * math.cos((lt - 0.22) * 40)
    return C.transform(C.with_alpha(cv, 0.4 + 0.6 * k), sc, -12)


@graphic("esign", "e_signature")
def g_esign(lt, spec, ctx):
    """электронная подпись: ключ-токен + линия подписи + галочка"""
    w, h = int(spec.get("w", 640)), int(spec.get("h", 300))
    cv = canvas(w, h, "#FFFFFF")
    paste(cv, rrect(w, h, 30, "#FFFFFF", 36, "#FFFFFF", 2), w / 2, h / 2)
    key = canvas(170, 90, ctx.style["accent2"])
    paste(key, rrect(130, 80, 18, ctx.style["accent2"]), 65, 45)
    paste(key, rrect(44, 40, 6, "#CBD5E1"), 148, 45)
    paste(key, label("ЭЦҚ", 34, "#FFFFFF", "black"), 65, 45)
    paste(cv, key, 120, h * 0.42)
    k = C.in_out((lt - 0.3) / 0.8)
    pts = [(240 + i * 12, h * 0.45 + 30 * math.sin(i * 0.7) * (1 - i / 40)) for i in range(30)]
    cv_line(cv, path_part(pts, k), "#FFFFFF", 5)
    cv_line(cv, [(230, h * 0.7), (w - 50, h * 0.7)], "#FFFFFF", 2, 140)
    if lt > 1.1:
        paste(cv, g_check(lt - 1.1, {"size": 90, "color": ctx.style["success"]}, ctx), w - 80, h * 0.4)
    return cv


@graphic("folder", "ip_docs")
def g_folder(lt, spec, ctx):
    """папка открывается, из неё выезжают документы (ИП: открытие/закрытие)"""
    s = int(spec.get("size", 520))
    col = spec.get("color", "#F5B942")
    cv = canvas(s, s, col)
    back = rrect(int(s * 0.8), int(s * 0.56), 26, C.mix(col, "#000000", 0.2))
    paste(cv, back, s / 2, s * 0.6)
    paste(cv, rrect(int(s * 0.3), 50, 16, C.mix(col, "#000000", 0.2)), s * 0.28, s * 0.32)
    for i in range(3):
        k = C.out_back((lt - 0.3 - i * 0.15) / 0.5)
        if k > 0:
            p = paper(int(s * 0.5), int(s * 0.56), spec.get("title") if i == 2 else None, 3)
            paste(cv, C.transform(p, 0.9, (i - 1) * 8), s / 2 + (i - 1) * 40, s * 0.62 - k * s * 0.2)
    op = C.out_cubic(lt / 0.4)
    front = rrect(int(s * 0.84), int(s * 0.44), 26, col, 255, grad=(C.mix(col, "#FFFFFF", .25), col))
    front = C.transform(front, 1, 0, sx=1, sy=max(0.5, 1 - 0.25 * op))
    paste(cv, front, s / 2, s * 0.72 + 10 * op)
    if spec.get("label"):
        paste(cv, label(spec["label"], 64, "#0B1220", "black"), s / 2, s * 0.74 + 10 * op)
    return cv


# ---------------------------------------------------------------- устройства
@graphic("bank_card")
def g_bank_card(lt, spec, ctx):
    w, h = int(spec.get("w", 560)), int(spec.get("h", 350))
    cv = canvas(w, h, ctx.style["accent2"])
    paste(cv, rrect(w, h, 34, ctx.style["accent2"], 255, None, 0, grad=(C.mix(ctx.style["accent2"], "#FFFFFF", .2), C.mix(ctx.style["accent2"], "#000000", .45))), w / 2, h / 2)
    paste(cv, rrect(90, 70, 14, GOLD, 255, None, 0, grad=("#F8E3A3", GOLD)), 90, h * 0.42)
    for i in range(3):
        cv_arc(cv, (w - 90, h * 0.42), 16 + i * 14, -50, 50, "#FFFFFF", 5)
    paste(cv, label("••••  ••••  ••••", 40, "#FFFFFF", "bold"), w / 2, h * 0.72)
    ph = (lt * 0.5) % 1.5
    if ph < 1:
        band = canvas(w, h, "#FFFFFF")
        xs = np.arange(w)[None, :] - ph * (w + 200) + 100 + np.arange(h)[:, None] * 0.5
        band[:, :, 3] = (np.clip(1 - np.abs(xs) / 60, 0, 1) * 90).astype(np.uint8) * (cv[:, :, 3] > 0)
        paste(cv, band, w / 2, h / 2)
    return C.transform(cv, 1, 0, sx=max(0.1, abs(math.cos(math.radians(30 * (1 - C.out_cubic(lt / 0.6)))))), sy=1)


@graphic("laptop", "course")
def g_laptop(lt, spec, ctx):
    w = int(spec.get("w", 640))
    h = int(w * 0.68)
    cv = canvas(w, h, "#CBD5E1")
    paste(cv, rrect(int(w * 0.8), int(h * 0.72), 18, "#1F2937", 255, "#9CA3AF", 3), w / 2, h * 0.4)
    paste(cv, rrect(int(w * 0.74), int(h * 0.62), 10, "#0F172A"), w / 2, h * 0.4)
    paste(cv, rrect(w, int(h * 0.08), 14, "#CBD5E1", 255, None, 0, grad=("#E2E8F0", "#94A3B8")), w / 2, h * 0.8)
    scr = spec.get("screen", "chart")
    if scr == "play":
        k = C.out_back(lt / 0.5)
        pl = canvas(140, 140, ctx.style["accent"])
        paste(pl, disc(140, ctx.style["accent"]), 70, 70)
        cv_poly(pl, [(55, 40), (55, 100), (105, 70)], "#FFFFFF")
        paste(cv, C.transform(pl, C.clamp(k, 0.05, 1.1)), w / 2, h * 0.4)
    else:
        gr = g_growth(lt, {"w": int(w * 0.66), "h": int(h * 0.5)}, ctx)
        paste(cv, gr, w / 2, h * 0.4)
    return cv


@graphic("table", "spreadsheet")
def g_table(lt, spec, ctx):
    w, rows, cols = int(spec.get("w", 720)), spec.get("rows", 6), spec.get("cols", 4)
    rh = 66
    cv = canvas(w, rh * rows + 10, "#FFFFFF")
    paste(cv, rrect(w, cv.shape[0], 20, "#F8FAFC", 240), w / 2, cv.shape[0] / 2)
    paste(cv, rrect(w, rh, 20, ctx.style["accent2"]), w / 2, rh / 2)
    for r in range(1, rows):
        cv_line(cv, [(10, r * rh), (w - 10, r * rh)], "#CBD5E1", 2)
    for c in range(1, cols):
        cv_line(cv, [(c * w / cols, 0), (c * w / cols, cv.shape[0])], "#CBD5E1", 2)
    hl = int(C.clamp(lt / 0.35, 1, rows - 1))
    if lt < rows * 0.35 + 0.5:
        paste(cv, rrect(w - 8, rh - 6, 8, ctx.style["accent"], 90), w / 2, hl * rh + rh / 2)
    for r in range(1, rows):
        for c in range(cols):
            k = C.clamp((lt - 0.1 * (r + c)) / 0.3, 0, 1)
            L = (w / cols - 40) * (0.5 + 0.4 * ((r * 7 + c * 3) % 5) / 5) * k
            cv_line(cv, [(c * w / cols + 20, r * rh + rh / 2), (c * w / cols + 20 + L, r * rh + rh / 2)], "#475569", 8)
    return cv


@graphic("percent_big", "percent")
def g_percent(lt, spec, ctx):
    s = int(spec.get("size", 380))
    cv = canvas(s, s, ctx.style["accent"])
    k = C.out_cubic(lt / 0.8)
    cv_arc(cv, (s / 2, s / 2), s * 0.42, -90, -90 + 360 * k, ctx.style["accent"], 14)
    val = spec.get("value")
    tx = ("%s%%" % val) if val is not None else "%"
    paste(cv, label(tx, int(s * (0.3 if val is not None else 0.5)), "#FFFFFF", "black"), s / 2, s / 2)
    return C.transform(cv, 1, 8 * math.sin(lt * 2))


@graphic("kpi", "finance_indicators")
def g_kpi(lt, spec, ctx):
    """плитки показателей: labels + стрелки вверх (цифры — только из spec.values)"""
    labs = spec.get("labels", ["ӨТІЛ", "ЖАРНА", "ТАБЫС"])
    vals = spec.get("values")
    w = int(spec.get("w", 800))
    tw = (w - 20 * (len(labs) - 1)) / len(labs)
    cv = canvas(w, 260, "#FFFFFF")
    for i, lb in enumerate(labs):
        k = C.out_back((lt - i * 0.15) / 0.4)
        if k <= 0:
            continue
        tile = canvas(int(tw), 240, "#FFFFFF")
        paste(tile, rrect(int(tw), 240, 28, "#FFFFFF", 40, "#FFFFFF", 2), tw / 2, 120)
        paste(tile, icon_shape("arrow_up", 90, ctx.style["success"]), tw / 2, 80)
        paste(tile, label(lb, C.fit_size(lb, "black", 40, tw - 20), "#FFFFFF", "black"), tw / 2, 170)
        if vals and i < len(vals):
            paste(tile, label(str(vals[i]), 34, ctx.style["accent"], "black"), tw / 2, 212)
        paste(cv, C.transform(tile, C.clamp(k, 0.05, 1.1)), tw / 2 + i * (tw + 20), 130)
    return cv


# ---------------------------------------------------------------- статусы
@graphic("error_alert", "alert")
def g_alert(lt, spec, ctx):
    w = int(spec.get("w", 640))
    h = 200
    col = ctx.style["danger"]
    cv = canvas(w, h, col)
    paste(cv, rrect(w, h, 34, col, 60, col, 4), w / 2, h / 2)
    tri = canvas(140, 130, col)
    cv_poly(tri, [(70, 6), (136, 124), (4, 124)], col)
    paste(tri, icon_shape("exclaim", 80, "#FFFFFF"), 70, 82)
    paste(cv, tri, 100, h / 2)
    tx = spec.get("text", "ҚАТЕ?")
    paste(cv, label(tx, C.fit_size(tx, "black", 64, w - 220), "#FFFFFF", "black"), 190 + (w - 190) / 2 - 10, h / 2)
    shake = math.sin(lt * 50) * 10 * math.exp(-lt * 4)
    blink = 0.75 + 0.25 * (math.sin(lt * 8) > 0)
    return C.with_alpha(np.roll(cv, int(shake), axis=1), blink)


@graphic("success_doc", "doc_ok")
def g_success_doc(lt, spec, ctx):
    s = int(spec.get("size", 460))
    cv = canvas(s, s, "#F8FAFC")
    p = paper(int(s * 0.62), int(s * 0.8), spec.get("title"), 6)
    paste(cv, p, s * 0.45, s / 2)
    if lt > 0.4:
        paste(cv, g_check(lt - 0.4, {"size": int(s * 0.38), "color": ctx.style["success"]}, ctx), s * 0.72, s * 0.7)
    return cv


@graphic("sum_up", "money_counter")
def g_sum_up(lt, spec, ctx):
    """растущая сумма ₸ — только для суммы из сценария (spec.value)"""
    if spec.get("value") is None:
        return None
    from .text_fx import fmt_money
    val = float(spec["value"])
    k = C.out_expo(lt / spec.get("count_dur", 1.4))
    txt = fmt_money(val * k, val) + " ₸"
    t = label(txt, C.fit_size(txt, "black", 110, 860), ctx.style["accent"], "black", 8)
    cv = canvas(t.shape[1] + 40, t.shape[0] + 150, ctx.style["accent"])
    paste(cv, t, cv.shape[1] / 2, t.shape[0] / 2 + 10)
    c = coin(90)
    for i in range(5):
        kk = C.out_bounce((lt - i * 0.12) / 0.4)
        if kk > 0:
            paste(cv, C.transform(c, 1, 0, sx=1, sy=0.45), cv.shape[1] / 2 + (i - 2) * 80, cv.shape[0] - 40 - (1 - kk) * 100)
    return cv


@graphic("compare_calc", "compare_two")
def g_compare(lt, spec, ctx):
    """сравнение двух расчётов: столбцы A и B; values — только из сценария"""
    w, h = int(spec.get("w", 760)), int(spec.get("h", 460))
    cv = canvas(w, h, "#FFFFFF")
    vals = spec.get("values") or [0.55, 1.0]
    labs = spec.get("labels", ["1-ЕСЕП", "2-ЕСЕП"])
    cols = [ctx.style["danger"], ctx.style["success"]]
    mx = max(vals)
    for i in range(2):
        k = C.out_back((lt - 0.2 - i * 0.3) / 0.6)
        bh = max(4, (h - 140) * vals[i] / mx * C.clamp(k, 0, 1.1))
        x = w * (0.3 + 0.4 * i)
        paste(cv, rrect(int(w * 0.24), int(bh), 20, cols[i], 255, grad=(C.mix(cols[i], "#FFFFFF", .3), cols[i])), x, h - 70 - bh / 2)
        paste(cv, label(labs[i], 40, "#FFFFFF", "black"), x, h - 30)
        if spec.get("value_labels"):
            paste(cv, label(spec["value_labels"][i], 40, "#FFFFFF", "black"), x, h - 100 - bh)
    return cv


@graphic("finance_chart")
def g_fin_chart(lt, spec, ctx):
    cv = g_growth(lt, dict(spec, w=spec.get("w", 600), h=spec.get("h", 380)), ctx)
    t = label("₸", 90, ctx.style["accent"], "black")
    paste(cv, t, 60, 60)
    return cv


# ---------------------------------------------------------------- триггеры по смыслу
# (регулярное выражение по корню, элемент, sfx, иконка для карточек, роль)
TRIGGERS = [
    (r"зейнет|пенси", "pension", "coin", "star"),
    (r"жарна|взнос|отчисл|аударым", "contributions", "coin", "chart"),
    (r"өтіл|стаж", "calendar", "swipe", "clock"),
    (r"\bип\b|\bжк\b|жеке кәсіпкер|кәсіпкер|предприним", "folder", "swipe", "doc"),
    (r"салық|налог|декларац", "declaration", "keyboard", "doc"),
    (r"шарт|договор|келісім", "contract", "swipe", "doc"),
    (r"эцқ|эцп|қол қою|подпис", "esign", "digital_click", "lock"),
    (r"құжат|документ|анықтама|справк", "documents", "swipe", "doc"),
    (r"есеп|есепте|расч|калькул|шамамен|қанша", "calculator", "keyboard", "percent"),
    (r"теңге|тенге|₸|ақша|деньг|табыс|доход", "banknotes", "cash_register", "star"),
    (r"карта|банк", "bank_card", "notification", "lock"),
    (r"пайыз|процент|%", "percent_big", "digital_click", "percent"),
    (r"кесте|таблиц|бухгалт|есептілік|отчет", "table", "keyboard", "chart"),
    (r"өс|рост|көбей|артт", "finance_chart", "rise", "arrow_up"),
    (r"қате|ошиб|қауіп|айыппұл|штраф|жоғалт|проблем|мәселе", "error_alert", "error", "exclaim"),
    (r"тексер|провер|дұрыс|сенімд", "success_doc", "success", "check"),
    (r"курс|оқу|үйрен|обуч|сабақ", "laptop", "digital_click", "star"),
    (r"кеңес|консульт|көмектес", "chat", "notification", "chat"),
    (r"direct|директ|жазыңыз|напиш|хабарлас", "phone", "notification", "chat"),
]

NUM_RE = re.compile(r"(\d[\d\s]*(?:[.,]\d+)?)\s*(мың|млн|миллион|тыс|теңге|тенге|тг|₸|%)?", re.I)


def find_triggers(text):
    """[(позиция_слова, элемент, sfx, иконка)] — по каждому слову текста"""
    words = text.replace("*", "").split()
    out = []
    used = set()
    for i, w in enumerate(words):
        lw = w.lower()
        for pat, el, sfx, icon in TRIGGERS:
            if re.search(pat, lw) and el not in used:
                out.append((i, el, sfx, icon))
                used.add(el)
                break
    return out


def find_amounts(text):
    """суммы из текста пользователя: [(индекс_слова, значение, суффикс)]"""
    words = text.replace("*", "").split()
    out = []
    i = 0
    while i < len(words):
        m = re.fullmatch(r"(\d[\d.,]*)", words[i].strip(".,!?"))
        if m:
            raw = m.group(1).replace(",", ".")
            j = i + 1
            while j < len(words) and re.fullmatch(r"\d{3}[.,!?]?", words[j]):   # «1 250 000»
                raw += words[j].strip(".,!?")
                j += 1
            try:
                val = float(raw)
            except ValueError:
                i += 1
                continue
            unit = words[j].lower().strip(".,!?") if j < len(words) else ""
            if unit in ("мың", "тыс"):
                val *= 1000
                unit = words[j + 1].lower().strip(".,!?") if j + 1 < len(words) else ""
            elif unit in ("млн", "миллион"):
                val *= 1e6
                unit = words[j + 1].lower().strip(".,!?") if j + 1 < len(words) else ""
            kind = "percent" if unit in ("%", "пайыз", "процент") else "money" if unit in ("теңге", "тенге", "тг", "₸") else "number"
            out.append((i, val, kind))
            i = j
        else:
            i += 1
    return out
