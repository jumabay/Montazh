"""compose — режиссёр (план + тайминги → элементы на таймлайне) и рендер кадров.

Правила композиции (уровень 5 с авто-контролем):
  • заголовок — 18–28 % высоты, субтитры — 58–65 %, герой-графика — между ними;
  • в каждый момент один главный визуальный акцент (герой меняется каждые 1.5–3 с по смыслу слов);
  • ничего не перекрывает лицо (в режиме с человеком), всё внутри safe zone Reels;
  • звук каждого элемента стартует вместе с анимацией.
"""
import math
import os
import re
import subprocess

import numpy as np

from . import core as C
from . import motion as Mo
from . import niche as N
from . import text_fx as T
from . import transitions as TR
from .subs import Subs

HEAD_CY = 440
HERO_CY, HERO_MAXH, HERO_MAXW = 790, 430, 860
CTA_BTN_Y = 1395

ROLE_DEFAULT = {
    "hook": [("icon3d", {"name": "question"})],
    "problem": [("error_alert", {})],
    "agitate": [("exclaim", {})],
    "solution": [("check", {"size": 300})],
    "benefit": [("icon3d", {"name": "star"})],
    "proof": [("frame", {"w": 640, "h": 420})],
}
SFX_OF = {"check": "success", "error_alert": "error", "exclaim": "error", "cross": "error", "stamp": "impact",
          "coins": "coin", "banknotes": "cash_register", "calculator": "keyboard", "calc_steps": "keyboard",
          "pension": "coin", "contributions": "coin", "calendar": "swipe", "documents": "swipe", "declaration": "keyboard",
          "contract": "swipe", "esign": "digital_click", "folder": "swipe", "bank_card": "notification", "laptop": "digital_click",
          "table": "keyboard", "percent_big": "digital_click", "finance_chart": "rise", "success_doc": "success",
          "phone": "notification", "chat": "notification", "dm": "notification", "notification": "notification",
          "list": "soft_pop", "card": "soft_pop", "icon3d": "soft_pop", "icon": "soft_pop", "sticker": "soft_pop",
          "sum_up": "cash_register", "kpi": "digital_click", "compare_calc": "swipe", "before_after": "swipe",
          "button": "mouse_click", "cursor": "mouse_click", "frame": "digital_click", "arrow": "swipe"}
ENTER_OF = {"error_alert": "slide_left", "card": "slide_up", "list": "slide_up", "phone": "slide_up", "chat": "slide_up",
            "calculator": "slide_up", "documents": "drop", "stamp": "zoom", "coins": "fade", "pension": "pop",
            "calendar": "pop", "declaration": "slide_up", "contract": "slide_up", "folder": "pop", "table": "slide_up",
            "bank_card": "slide_right", "laptop": "slide_up", "finance_chart": "slide_up", "success_doc": "pop"}


class Ctx:
    """что видят анимации: стиль, время, лицо, журнал"""

    def __init__(self, style):
        self.style = style
        self.measure = False
        self.log = None
        self.bg_samples = []
        self.face = None
        self.t = 0.0
        self.particles = Mo.Particles(46, 7, "#FFFFFF")


# ---------------------------------------------------------------- режиссёр
class Director:
    def __init__(self, plan, tl, style, person=None):
        self.plan, self.tl, self.st = plan, tl, style
        self.level = int(plan.get("level", 5))
        self.person = person
        self.els = []           # элементы: dict(type, scene, s, e, spec, layer)
        self.sfx = []           # (t, name, vol)
        self.trans = []         # (b, d, name, i)
        self.cam = []           # (t, kind, amount)
        self.words = [w for sc in tl["scenes"] for w in sc["words"]]
        self.used = set()
        self.build()

    def add(self, typ, scene, spec, layer="front", sfx=None, vol=0.55):
        spec = dict(spec)
        self.els.append({"type": typ, "scene": scene, "s": spec["s"], "e": spec["e"], "spec": spec, "layer": layer,
                         "id": "%s_%d_%d" % (spec.get("g", spec.get("anim", typ)), scene, len(self.els))})
        if sfx:
            self.sfx.append((spec["s"], sfx, vol))

    def build(self):
        L = self.level
        sv = {1: 0.35, 2: 0.45, 3: 0.55, 4: 0.6, 5: 0.65}[L]
        scenes = self.tl["scenes"]
        pmode = self.person is not None
        for k, ts in enumerate(scenes):
            i = ts["i"]
            ps = self.plan["scenes"][i]
            role = ps.get("role", "benefit")
            s, e = ts["s"], ts["e"]
            if k == 0:
                s = 0.0
            words = ts["words"]
            # --- заголовок (18–28 % высоты)
            if ps.get("head") and (L >= 2 or role in ("hook", "cta")):
                anim = ps.get("head_anim") or self.st["head_anims"][k % len(self.st["head_anims"])]
                if L <= 2 and anim in ("glitch", "neon", "text3d", "kinetic"):
                    anim = "blur_reveal"
                hs = {"anim": anim, "text": ps["head"], "s": s + 0.05, "e": e - 0.05, "y": HEAD_CY, "size": ps.get("head_size", 96),
                      "maxw": 900, "lines": 2, "dur": 0.7 if anim not in ("typewriter",) else 2.0, "upper": True,
                      "shadow": 12, "stroke": 2 if pmode else 0}
                if anim in ("highlight", "marker", "underline", "strike") and "*" not in hs["text"]:
                    ws = hs["text"].split()
                    hs["text"] = " ".join(ws[:-1] + ["*%s*" % ws[-1]]) if len(ws) > 1 else "*%s*" % ws[0]
                layer = "behind" if (pmode and ps.get("behind", True) and self.person.head_zone_blocked(s, e)) else "front"
                if pmode and layer == "behind":
                    hs["anim"] = "behind_person"
                    hs["size"] = ps.get("head_size", 130)
                    # за голову уходит только низ последней строки (≈30 %), текст читается целиком
                    blk = T.block_for(dict(hs, upper=True), self.st)
                    hs["y"] = self.person.behind_head_y(s, e, blk.h, blk.lh)
                    hs["shadow"], hs["stroke"] = 14, 0
                self.add("text", k, hs, layer, "whoosh" if k == 0 else "mouse_click", sv)
            # --- герой-графика по смыслу слов
            beats = self.beats(ps, ts, role)
            for bi, (t0, g, extra) in enumerate(beats):
                t1 = beats[bi + 1][0] - 0.05 if bi + 1 < len(beats) else e - 0.08
                spec = {"g": g, "s": t0, "e": max(t0 + 0.8, t1), "x": 540, "y": HERO_CY, "fit": (HERO_MAXW, HERO_MAXH),
                        "enter": ENTER_OF.get(g, "pop"), "float": True}
                spec.update(extra)
                if pmode:
                    spec.update(self.person.hero_slot(t0, spec))
                if spec.get("skip"):
                    continue
                self.add("graphic", k, spec, spec.pop("layer", "front"), SFX_OF.get(g, "soft_pop"), sv * 0.9)
                if L >= 4 and g in ("check", "stamp", "success_doc", "sum_up"):
                    self.add("graphic", k, {"g": "sparkle", "s": t0 + 0.3, "e": t0 + 1.3, "x": spec["x"], "y": spec["y"]}, "front",
                             "sparkle", sv * 0.6)
                if L >= 3:
                    self.cam.append((t0, "punch", 0.025 + 0.01 * (L - 3)))
            # --- роль сцены
            if role == "hook":
                self.sfx.append((max(0.0, s + 0.02), "cinematic_hit", 0.75 if L >= 4 else 0.5))
                if L >= 4:
                    self.add("graphic", k, {"g": "lines", "s": s + 0.1, "e": s + 1.0, "x": 540, "y": HERO_CY, "size": 640,
                                            "shadow": False, "float": False}, "behind" if pmode else "front")
                    self.add("graphic", k, {"g": "light_sweep", "s": s + 0.2, "e": s + 1.2}, "front")
                    self.cam.append((s, "punch", 0.06))
                    self.cam.append((s + 0.05, "shake", 0.6))
            if role in ("problem", "agitate") and L >= 4:
                self.cam.append((s + 0.4, "danger", 1.0))
            if role == "cta":
                self.cta(k, ps, ts, sv)
            if pmode and L >= 3:            # акцент на лице во время важных слов
                last = -9
                for w in words:
                    if w.get("a") and w["s"] - last > 2.0:
                        self.cam.append((w["s"] - 0.1, "punch", 0.05 + 0.015 * (L - 3)))
                        last = w["s"]
        # --- переходы между сценами
        pal = self.st["transitions"]
        for k in range(len(scenes) - 1):
            a, b = scenes[k], scenes[k + 1]
            bnd = (a["e"] + b["s"]) / 2
            ra = self.plan["scenes"][a["i"]].get("role")
            rb = self.plan["scenes"][b["i"]].get("role")
            name = self.plan["scenes"][b["i"]].get("transition") or pick_transition(ra, rb, pal, self.level, k, pmode)
            d = TR.DUR.get(name, 0.45) / max(0.6, self.st.get("pace", 1.0)) ** 0.5
            self.trans.append((bnd, d, name, k))
            if TR.SFX.get(name):
                self.sfx.append((bnd - d / 2, TR.SFX[name], sv * 0.8))
        # --- водяной знак (только если пользователь указал)
        self.sfx.sort()

    def beats(self, ps, ts, role):
        """моменты смены героя: слова-триггеры, суммы, роль; интервал 1.5–3 с"""
        L = self.level
        if "visuals" in ps:          # ручная раскадровка из плана
            out = []
            for v in ps["visuals"]:
                wi = v.get("word", 0)
                t0 = ts["words"][min(wi, len(ts["words"]) - 1)]["s"] - 0.12 if ts["words"] else ts["s"]
                ex = {k2: v2 for k2, v2 in v.items() if k2 not in ("word", "g")}
                out.append((max(ts["s"], t0), v["g"], ex))
            return out
        if role == "cta":
            return []
        text = re.sub(r"\*", "", ps["text"])
        found = []
        for wi, val, kind in N.find_amounts(text):
            g = "sum_up" if kind == "money" else "percent_big"
            found.append((wi, g, {"value": val} if kind == "money" else {"value": int(val) if val == int(val) else val}))
        used = {f[1] for f in found}
        for wi, el, snd, icon in N.find_triggers(text):
            if el not in used:
                found.append((wi, el, {}))
        found.sort()
        fresh = [f for f in found if f[1] not in self.used]
        if fresh:
            found = fresh
        words = ts["words"]
        out = []
        min_gap = {1: 9, 2: 3.0, 3: 2.2, 4: 1.8, 5: 1.5}[L]
        max_n = {1: 1, 2: 1, 3: 2, 4: 3, 5: 4}[L]
        for wi, g, ex in found:
            if wi >= len(words):
                continue
            t0 = max(ts["s"] + (0.0 if not out else 0), words[wi]["s"] - 0.15)
            if out and t0 - out[-1][0] < min_gap:
                continue
            if out and ts["e"] - t0 < 1.0:
                continue
            out.append((t0, g, ex))
            if len(out) >= max_n:
                break
        if not out:
            for g, ex in ROLE_DEFAULT.get(role, []):
                out.append((ts["s"] + 0.15, g, dict(ex)))
        # проблема/усиление: в конце — красное предупреждение (на вопросе «…сенімдісіз бе?»)
        if role in ("problem", "agitate") and L >= 4 and words and not any(g == "error_alert" for _, g, _ in out):
            t_alert = words[max(0, len(words) - 2)]["s"] - 0.1
            if t_alert - out[-1][0] >= 1.2 and ts["e"] - t_alert >= 0.9:
                out.append((t_alert, "error_alert", {"text": "ҚАТЕ БОЛСА?" if self.plan.get("lang", "kk") == "kk" else "ОШИБКА?"}))
        for _, g, _ in out:
            self.used.add(g)
        # первый акцент — с начала сцены (чтобы не было пустоты)
        if out and out[0][0] - ts["s"] > 1.2 and L >= 3:
            g, ex = ROLE_DEFAULT.get(role, [("icon3d", {"name": "star"})])[0]
            out.insert(0, (ts["s"] + 0.1, g, dict(ex)))
        # решение после проблемы: галочка/список из фраз самого предложения
        # (с человеком в кадре список не ставим: сбоку от лица он слишком узкий и не читается)
        if role == "solution" and L >= 3 and "," in text and (ts["e"] - out[-1][0]) > 3.0 and self.person is None:
            items = [p.strip(" .!") for p in text.split(",") if p.strip()]
            items = [shorten(x) for x in items][:3]
            out.append((out[-1][0] + max(1.6, (ts["e"] - out[-1][0]) / 2), "list", {"items": items, "w": 860}))
        return out

    def cta(self, k, ps, ts, sv):
        s, e = ts["s"], ts["e"]
        cta = self.plan.get("cta", {})
        word = cta.get("word")
        pmode = self.person is not None
        ru = self.plan.get("lang") == "ru"
        tail = not ts.get("words")          # финальный экран без речи: ждём, пока уйдёт последний субтитр
        s = s + (0.55 if tail else 0.0)
        hero = {"g": "phone", "s": s + 0.05, "e": e - 0.05, "x": 540, "y": HERO_CY + 10, "w": 330, "h": 560,
                "screen": "dm", "word": word or ("ИӘ" if ru is False else "ДА"),
                "placeholder": "Сообщение..." if ru else "Хабарлама...", "enter": "slide_up", "fit": (HERO_MAXW, HERO_MAXH + 20)}
        if pmode:
            hero.update(self.person.hero_slot(s, hero))
        if not hero.get("skip"):
            self.add("graphic", k, hero, "front", "notification", sv)
        press = max(1.4, (ts["speech_e"] - s) * 0.75)
        btn = {"g": "button", "s": s + 0.5, "e": e, "x": 540, "y": CTA_BTN_Y, "text": cta.get("button", "Direct-ке жазыңыз"),
               "press_at": press, "enter": "pop", "float": False, "fit": (820, 250), "sweep": True, "font_size": 66, "w": 800}
        self.add("graphic", k, btn, "front", "soft_pop", sv)
        self.sfx.append((s + 0.5 + press, "mouse_click", sv * 1.2))
        self.sfx.append((s + 0.5 + press + 0.15, "success", sv * 0.8))
        self.add("graphic", k, {"g": "cursor", "s": s + 0.5 + press - 0.6, "e": s + 0.5 + press + 0.9, "x": 610, "y": CTA_BTN_Y - 10,
                                "enter": "fade", "float": False, "shadow": False, "sweep": False}, "front")
        self.add("graphic", k, {"g": "arrow", "s": s + 0.9, "e": e, "x": 880 if not pmode else 160, "y": CTA_BTN_Y - 150,
                                "size": 170, "dir": "down", "enter": "fade", "float": False, "sweep": False}, "front", "swipe", sv * 0.6)
        if self.level >= 4:
            self.add("graphic", k, {"g": "sparkle", "s": s + 0.5 + press + 0.1, "e": s + 0.5 + press + 1.2, "x": 540,
                                    "y": CTA_BTN_Y}, "front")
        insta = cta.get("insta") or self.plan.get("watermark")
        if insta:
            self.add("text", k, {"anim": "slide_in", "dir": "up", "text": insta, "s": s + 1.0, "e": e, "y": CTA_BTN_Y + 120,
                                 "size": 44, "maxw": 600, "lines": 1, "upper": False, "font": "bold", "shadow": 8,
                                 "color": self.st["muted"]}, "front")

    def scene_at(self, t):
        sc = self.tl["scenes"]
        for k, s in enumerate(sc):
            nxt = sc[k + 1]["s"] if k + 1 < len(sc) else 1e9
            if t < nxt - 0.001:
                return k
        return len(sc) - 1


def shorten(x, n=4):
    ws = x.split()
    drop = {"мен", "сізге", "сіз", "біз", "я", "вам", "мы"}
    ws2 = [w for w in ws if w.lower() not in drop] or ws
    return " ".join(ws2[:n])


def pick_transition(ra, rb, pal, level, k, pmode):
    if level <= 1:
        return "blur"
    if pmode:
        opts = ["smooth_zoom", "flash", "light_leak", "camera_shake", "blur", "match_cut"]
        if rb in ("problem", "agitate"):
            return "camera_shake" if level >= 4 else "flash"
        if rb == "cta":
            return "light_leak"
        return opts[k % len(opts)] if level >= 3 else "blur"
    if level == 2:
        return ["blur", "luma_fade", "smooth_zoom"][k % 3]
    if rb in ("problem", "agitate"):
        return "whip_pan" if level >= 4 else "push"
    if ra in ("problem", "agitate") and rb in ("solution", "benefit"):
        return "light_leak"
    if rb == "cta":
        return "seamless" if level >= 4 else "smooth_zoom"
    return pal[k % len(pal)]


# ---------------------------------------------------------------- фон
class Background:
    def __init__(self, style, seed=3):
        self.st = style
        self.c1 = np.array(C.hex_rgb(style["bg1"]), np.float32)
        self.c2 = np.array(C.hex_rgb(style["bg2"]), np.float32)
        self.acc = np.array(C.hex_rgb(style["accent"]), np.float32)
        self.acc2 = np.array(C.hex_rgb(style["accent2"]), np.float32)
        sw, sh = 270, 480
        self.sw, self.sh = sw, sh
        yy, xx = np.mgrid[0:sh, 0:sw].astype(np.float32)
        self.xx, self.yy = xx / sw, yy / sh
        r = np.sqrt((self.xx - 0.5) ** 2 + ((self.yy - 0.45) * 1.6) ** 2)
        self.vig = np.clip(1 - r * style.get("vignette", 0.35) * 1.3, 0.25, 1)[:, :, None]

    def frame(self, t, danger=0.0):
        import cv2
        xx, yy = self.xx, self.yy
        g = (yy * 0.85 + 0.15 * np.sin(xx * 3 + t * 0.3))[:, :, None]
        img = self.c1 * (1 - g) + self.c2 * g
        for k, (col, sp, ph) in enumerate(((self.acc, 0.23, 0), (self.acc2, 0.17, 2.1), (self.acc2, 0.11, 4.2))):
            cx = 0.5 + 0.38 * math.sin(t * sp + ph)
            cy = 0.35 + 0.3 * math.cos(t * sp * 0.8 + ph)
            d = ((xx - cx) ** 2 + ((yy - cy) * 0.6) ** 2)
            img += col * (np.exp(-d / 0.05) * (0.16 if k == 0 else 0.13))[:, :, None]
        pat = self.st.get("bg_pattern", "grid")
        if pat == "grid":
            gx = np.abs(((xx - 0.5) / np.maximum(0.15, yy) * 2.2 + 0.0) % 0.25 - 0.125) < 0.004 / np.maximum(0.15, yy)
            gy = np.abs((1 / np.maximum(0.12, yy) + t * 0.6) % 1.0 - 0.5) < 0.02
            m = ((gx | gy) & (yy > 0.62)).astype(np.float32) * np.clip((yy - 0.62) * 3, 0, 1)
            img += (self.acc2 * 0.22) * m[:, :, None]
        elif pat == "rays":
            ang = np.arctan2(yy + 0.15, xx - 0.5)
            rays = (np.sin(ang * 18 + t * 0.4) > 0.75).astype(np.float32) * np.clip(1 - yy * 1.2, 0, 1)
            img += (self.acc * 0.07) * rays[:, :, None]
        elif pat == "dots":
            dd = ((xx * 27) % 1 - 0.5) ** 2 + ((yy * 48 + t * 0.2) % 1 - 0.5) ** 2 < 0.02
            img += 14 * dd[:, :, None] * (yy[:, :, None] * 0.8)
        elif pat == "film":
            img *= 0.92 + 0.08 * np.sin(t * 7)
        if danger > 0:
            red = np.array(C.hex_rgb(self.st["danger"]), np.float32)
            r = np.sqrt((xx - 0.5) ** 2 + (yy - 0.5) ** 2)
            img += red * (np.clip(r - 0.25, 0, 1) * 0.55 * danger)[:, :, None]
        img = img * self.vig
        out = cv2.resize(np.clip(img, 0, 255).astype(np.uint8), (C.W, C.H), interpolation=cv2.INTER_LINEAR)
        return out


# ---------------------------------------------------------------- рендер кадров
class Renderer:
    def __init__(self, plan, tl, style, director, person=None, media=None):
        self.plan, self.tl, self.st, self.d = plan, tl, style, director
        self.person = person
        self.media = media or {}
        self.bg = Background(style)
        self.ctx = Ctx(style)
        self.subs = Subs(director.words, style, C.SUB_CY if not person else person.sub_y())
        if person is not None:
            self.subs.clear = person.sub_clear
        self.dur = tl["dur"]
        self.log = C.LayoutLog()
        self.by_scene = {}
        for el in director.els:
            self.by_scene.setdefault(el["scene"], []).append(el)

    # --- камера: наезды (spring), тряска, «опасность»
    def camera(self, t):
        sc, sx, sy, danger = 1.0, 0.0, 0.0, 0.0
        for t0, kind, amt in self.d.cam:
            lt = t - t0
            if lt < 0 or lt > 2.5:
                continue
            if kind == "punch":
                sc += amt * (C.spring(lt, 1.6, 4.0)) * math.exp(-lt * 0.8)
            elif kind == "shake" and lt < 0.45:
                k = (1 - lt / 0.45) * amt * 22
                sx += k * math.sin(lt * 70)
                sy += k * math.cos(lt * 53)
            elif kind == "danger":
                danger = max(danger, math.sin(min(1, lt / 1.5) * math.pi) * amt)
        return sc, sx, sy, danger

    def scene_frame(self, k, t, cam):
        sc, sx, sy, danger = cam
        ctx = self.ctx
        if self.person is not None:
            fr, alpha, face = self.person.layers(t, sc, k, self.d)
            ctx.face = face
        else:
            src = self.media.get(k)
            fr = src.frame(t) if src else self.bg.frame(t, danger)
            if abs(sc - 1) > 0.002 and src is None:
                import cv2
                M = np.float32([[sc, 0, (1 - sc) * C.W / 2], [0, sc, (1 - sc) * C.H * 0.45]])
                fr = cv2.warpAffine(fr, M, (C.W, C.H), borderMode=cv2.BORDER_REFLECT)
            alpha = None
        if self.st.get("particles", 0) > 0 and self.d.level >= 3:
            ctx.particles.draw(fr, t, self.st["particles"] * (0.5 + 0.1 * self.d.level), None, 1.0)
        els = self.by_scene.get(k, [])
        for layer in ("behind", "front"):
            if layer == "front" and self.person is not None:
                self.person.composite(fr, alpha, t, self.d, k)
            for el in els:
                if el["layer"] != layer:
                    continue
                if not (el["s"] - 0.001 <= t <= el["e"] + 0.001):
                    continue
                ctx.t = t
                if el["type"] == "text":
                    box = T.draw(fr, el["spec"], t, ctx)
                    role = "headline"
                else:
                    box = Mo.draw(fr, el["spec"], t, ctx)
                    role = "graphic"
                if ctx.log is not None and box:
                    cr = None
                    if el["type"] == "text" and ctx.bg_samples:
                        bgc = tuple(int(v) for v in np.mean(ctx.bg_samples, 0))
                        cr = C.contrast(el["spec"].get("color", self.st["text"]), bgc)
                        ctx.bg_samples = []
                    ctx.log.add(t, el["id"], el["spec"].get("g", el["spec"].get("anim")), box,
                                role if el["layer"] == "front" else "behind", cr)
        return fr

    def frame(self, t, log=False):
        C.TIGHT[0] = bool(log)
        ctx = self.ctx
        ctx.log = self.log if log else None
        ctx.measure = log
        cam = self.camera(t)
        k = self.d.scene_at(t)
        tr = None
        for bnd, d, name, kk in self.d.trans:
            if bnd - d / 2 <= t <= bnd + d / 2 and d > 0:
                tr = (bnd, d, name, kk)
                break
        if tr:
            bnd, d, name, kk = tr
            A = self.scene_frame(kk, t, cam)
            B = self.scene_frame(kk + 1, t, cam)
            fr = TR.TRANS[name](A, B, (t - (bnd - d / 2)) / d, kk)
            fr = np.ascontiguousarray(fr)
        else:
            fr = self.scene_frame(k, t, cam)
        _, sx, sy, _ = cam
        if abs(sx) + abs(sy) > 0.5:
            fr = TR._shift(fr, sx, sy)
        # поверх всего: субтитры, прогресс
        self.subs.draw(fr, t, ctx.log)
        self.progress(fr, t)
        if self.st.get("grain", 0) > 0:
            rng = np.random.default_rng(int(t * 30))
            n = rng.integers(-12, 12, (C.H // 2, C.W // 2, 1), dtype=np.int16)
            import cv2
            n = cv2.resize(n.astype(np.float32), (C.W, C.H))[:, :, None]
            fr = np.clip(fr + n * self.st["grain"] * 4, 0, 255).astype(np.uint8)
        return fr

    def progress(self, fr, t):
        end = self.tl["scenes"][-1]["speech_e"]
        k = C.clamp(t / max(0.1, end), 0, 1)
        y, x0, x1 = 236, 100, 980
        fr[y:y + 6, x0:x1] = (fr[y:y + 6, x0:x1] * 0.6 + 255 * 0.12).astype(np.uint8)
        xe = int(x0 + (x1 - x0) * k)
        if xe > x0:
            fr[y:y + 6, x0:xe] = C.hex_rgb(self.st["accent"])


# ---------------------------------------------------------------- медиа (фото/видео сцены)
class FrameSource:
    """видео-клип или фото (Ken Burns) как фон сцены, вписанный в 1080×1920 без чёрных полос"""

    def __init__(self, path, t0_scene, t_from=0.0, kind=None):
        import cv2
        self.path, self.t0, self.tf = path, t0_scene, t_from
        self.kind = kind or ("photo" if path.lower().endswith((".jpg", ".jpeg", ".png", ".webp", ".heic")) else "video")
        self.cap, self.last, self.cur = None, -1, None
        if self.kind == "photo":
            im = cv2.imread(path)[:, :, ::-1]
            self.img = cover(im, int(C.W * 1.15), int(C.H * 1.15))

    def frame(self, t):
        import cv2
        lt = max(0.0, t - self.t0)
        if self.kind == "photo":
            k = 1.0 + 0.0 * lt
            z = 1.0 - 0.06 * C.in_out(lt / 6)
            h, w = self.img.shape[:2]
            cw, ch = int(w * z / 1.15 * 1.0), int(h * z / 1.15)
            x0 = int((w - cw) * (0.5 + 0.3 * math.sin(lt * 0.15)))
            y0 = int((h - ch) * 0.4)
            del k
            return np.ascontiguousarray(cv2.resize(self.img[y0:y0 + ch, x0:x0 + cw], (C.W, C.H)))
        if self.cap is None:
            self.cap = cv2.VideoCapture(self.path)
            self.fps = self.cap.get(cv2.CAP_PROP_FPS) or 30
        idx = int((self.tf + lt) * self.fps)
        if idx != self.last:
            if idx != self.last + 1:
                self.cap.set(cv2.CAP_PROP_POS_FRAMES, idx)
            ok, fr = self.cap.read()
            if ok:
                self.cur = cover(fr[:, :, ::-1], C.W, C.H)
            self.last = idx
        return self.cur.copy() if self.cur is not None else np.zeros((C.H, C.W, 3), np.uint8)


def cover(im, W, H):
    import cv2
    h, w = im.shape[:2]
    s = max(W / w, H / h)
    r = cv2.resize(im, (int(w * s + 1), int(h * s + 1)), interpolation=cv2.INTER_AREA)
    y0, x0 = (r.shape[0] - H) // 2, (r.shape[1] - W) // 2
    return np.ascontiguousarray(r[y0:y0 + H, x0:x0 + W])


# ---------------------------------------------------------------- многопроцессный рендер
_REND = [None]      # рендерер передаётся процессам через fork, без pickle (в нём модули cv2/mediapipe)


def _worker(args):
    i0, i1, path, logpath = args
    rend = _REND[0]
    pers = getattr(rend, "person", None)
    if pers is not None:            # у каждого процесса свой декодер видео
        pers.cap, pers.last, pers.cur = None, -1, None
    enc = subprocess.Popen(["ffmpeg", "-v", "error", "-y", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", "%dx%d" % (C.W, C.H),
                            "-r", str(C.FPS), "-i", "-", "-c:v", "libx264", "-preset", "medium", "-crf", "17",
                            "-pix_fmt", "yuv420p", "-color_primaries", "bt709", "-color_trc", "bt709", "-colorspace", "bt709",
                            "-g", str(C.FPS * 2), path], stdin=subprocess.PIPE)
    for i in range(i0, i1):
        fr = rend.frame(i / C.FPS, log=(i % 3 == 0))
        enc.stdin.write(np.ascontiguousarray(fr, np.uint8).tobytes())
    enc.stdin.close()
    enc.wait()
    C.jsave(logpath, {"items": rend.log.items, "active": rend.log.active})
    return path


def render_video(rend, wd, workers=4):
    import multiprocessing as mp
    n = int(math.ceil(rend.dur * C.FPS))
    workers = max(1, min(workers, os.cpu_count() or 1))
    step = int(math.ceil(n / workers))
    jobs = []
    for w in range(workers):
        i0, i1 = w * step, min(n, (w + 1) * step)
        if i0 < i1:
            jobs.append((i0, i1, os.path.join(wd, "part%02d.mp4" % w), os.path.join(wd, "layout%02d.json" % w)))
    ctx = mp.get_context("fork")
    _REND[0] = rend
    with ctx.Pool(len(jobs)) as pool:
        parts = pool.map(_worker, jobs)
    lst = os.path.join(wd, "parts.txt")
    with open(lst, "w") as f:
        for p in parts:
            f.write("file '%s'\n" % os.path.abspath(p))
    out = os.path.join(wd, "video_only.mp4")
    C.run(["ffmpeg", "-v", "error", "-y", "-f", "concat", "-safe", "0", "-i", lst, "-c", "copy", out])
    items, active = [], {}
    for j in jobs:
        lg = C.jload(j[3])
        items += lg["items"]
        for kk, v in lg["active"].items():
            active[kk] = active.get(kk, 0) + v
    C.jsave(os.path.join(wd, "layout.json"), {"items": items, "active": active,
                                              "elements": [{"id": e["id"], "s": e["s"], "e": e["e"], "type": e["type"],
                                                            "name": e["spec"].get("g", e["spec"].get("anim")),
                                                            "layer": e["layer"]} for e in rend.d.els]})
    return out, n
