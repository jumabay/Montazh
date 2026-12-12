"""Тесты PREMIUM SALES PRO.  Запуск: /opt/mzpro/bin/python -m unittest discover -s .claude/skills/premium-sales-pro/tests -v"""
import os
import sys
import tempfile
import unittest

import numpy as np

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "scripts"))
from psp import core as C, styles, scriptgen as S, niche as N, text_fx as T, motion as Mo, transitions as TR  # noqa: E402
from psp import audio as A, subs as SB, compose, voice as V  # noqa: E402

DEMO = ("Зейнетке шығуға дайынсыз ба? Еңбек өтіліңіз бен зейнетақы жарналарыңыз дұрыс есептелгеніне сенімдісіз бе? "
        "Құжаттарыңызды алдын ала тексеріп, болашақ зейнетақыңыздың шамамен қанша болатынын біле аласыз. "
        "Мен сізге жеке есеп жүргізіп, қажетті құжаттарды анықтауға көмектесемін. "
        "Кеңес алу үшін Direct-ке ПЕНСИЯ деп жазыңыз!")


def ctx(style="auto"):
    return compose.Ctx(styles.resolve(style))


class TestCore(unittest.TestCase):
    def test_easing_bounds(self):
        for name in C.EASE:
            self.assertAlmostEqual(C.ease(name, 0), 0, places=3, msg=name)
            self.assertAlmostEqual(C.ease(name, 1), 1, places=3, msg=name)
        self.assertGreater(max(C.spring(t / 100) for t in range(100)), 1.0)   # пружина с перелётом

    def test_zones(self):
        self.assertEqual((C.HEAD_Y0, C.HEAD_Y1), (345, 537))     # 18–28 %
        self.assertTrue(C.SUB_Y0 <= C.SUB_CY <= C.SUB_Y1)          # 58–65 %

    def test_kazakh_fonts(self):
        for f in ("black", "xbold", "bold", "medium", "oswald", "hand", "rubik"):
            cm = C.font_cmap(f)
            self.assertFalse([c for c in C.KAZ_LETTERS if ord(c) not in cm], f)
        self.assertIn(ord("₸"), C.font_cmap("black"))


class TestStyles(unittest.TestCase):
    def test_ten_styles(self):
        self.assertEqual(len(styles.STYLES), 10)
        for k in styles.STYLES:
            st = styles.resolve(k)
            self.assertGreater(C.contrast(st["text"], st["bg1"]), 4.5, k)

    def test_default_blend(self):
        st = styles.resolve("auto")
        self.assertEqual(st["accent"], styles.STYLES["premium_expert"]["accent"])      # золото
        self.assertEqual(st["accent2"], styles.STYLES["finance_pro"]["accent"])        # изумруд
        self.assertGreaterEqual(st["glass"], 0.9)                                      # стекло


class TestScript(unittest.TestCase):
    def test_demo_plan(self):
        p = S.plan_from_text(DEMO, "t")
        self.assertEqual(p["analysis"]["niche"], "pension")
        roles = p["analysis"]["roles"]
        self.assertEqual(roles[0], "hook")
        self.assertEqual(roles[-1], "cta")
        self.assertEqual(p["cta"]["word"], "ПЕНСИЯ")
        self.assertIn(p["analysis"]["framework"], S.FRAME_STEPS)
        joined = " ".join(sc["text"].replace("*", "") for sc in p["scenes"])
        self.assertEqual(joined.split(), DEMO.split())                 # текст пользователя не изменён
        self.assertTrue(any("proof" in m for m in p["analysis"]["missing"]))   # отзыв/факты не выдумываются

    def test_amounts(self):
        self.assertEqual([(v, k) for _, v, k in N.find_amounts("бар болғаны 50 000 теңге төлейсіз")], [(50000.0, "money")])
        self.assertEqual([(v, k) for _, v, k in N.find_amounts("жарна 10 %")], [(10.0, "percent")])

    def test_triggers(self):
        els = [e for _, e, _, _ in N.find_triggers("ИП ашу, салық декларациясы және зейнетақы")]
        self.assertIn("folder", els)
        self.assertIn("declaration", els)
        self.assertIn("pension", els)


class TestLibraries(unittest.TestCase):
    def test_text_anims(self):
        g = ctx()
        self.assertGreaterEqual(len(set(T.ANIMS.values())), 30)
        for a in T.ALL:
            fr = np.zeros((C.H, C.W, 3), np.uint8)
            T.draw(fr, {"anim": a, "text": "Қазақ *ӘҒҚҢӨҰҮҺІ* ₸", "s": 0, "e": 3, "value": 1500, "size": 90}, 1.4, g)
            self.assertGreater(fr.max(), 0, a)

    def test_graphics(self):
        g = ctx()
        names = Mo.all_names()
        self.assertGreaterEqual(len(names), 60)
        skip_empty = {"price_card", "sum_up", "money_counter", "light_sweep", "shine", "confetti", "sparkle"}
        for nm in names:
            fr = np.zeros((C.H, C.W, 3), np.uint8)
            g.t = 1.0
            t = 0.3 if nm in ("lines", "burst") else 1.0        # вспышка линий гаснет к 0.8 с
            Mo.draw(fr, {"g": nm, "s": 0, "e": 3, "x": 540, "y": 800, "items": ["Жеке есеп"]}, t, g)
            if nm not in skip_empty and nm not in ("particles",):
                self.assertGreater(int(fr.max()), 0, nm)

    def test_no_invented_numbers(self):
        g = ctx()
        self.assertIsNone(Mo.GRAPHICS["price_card"][0](1.0, {}, g))      # без цены пользователя — нет карточки
        self.assertIsNone(Mo.GRAPHICS["sum_up"][0](1.0, {}, g))          # без суммы — нет счётчика

    def test_transitions(self):
        self.assertGreaterEqual(len([t for t in TR.ALL if t != "cut"]), 22)
        Aa = np.full((C.H, C.W, 3), 30, np.uint8)
        B = np.full((C.H, C.W, 3), 220, np.uint8)
        for n in TR.ALL:
            for p in (0.0, 0.5, 1.0):
                o = TR.TRANS[n](Aa, B, p, 1)
                self.assertEqual(o.shape, Aa.shape, n)
                self.assertEqual(o.dtype, np.uint8, n)
            self.assertGreater(TR.TRANS[n](Aa, B, 1.0, 1).mean(), 120, n + ": в конце должен быть кадр B")


class TestAudio(unittest.TestCase):
    def test_sfx18(self):
        self.assertEqual(len(A.NAMES18), 18)
        for n in A.NAMES18:
            x = A.sfx(n)
            self.assertGreater(np.abs(x).max(), 0.1, n)
            self.assertLess(np.abs(x).max(), 1.0, n)

    def test_mix_ducking(self):
        sr = A.SR
        t = np.arange(sr * 4) / sr
        voice = (np.sin(2 * np.pi * 220 * t) * 0.3 * (t > 1) * (t < 3)).astype(np.float32)
        music, beats = A.music_bed(4, 100)
        out, m, st = A.mix(voice, None, music)
        self.assertGreaterEqual(st["voice_over_music_db"], 12)
        self.assertGreater(len(beats), 4)


class TestSubs(unittest.TestCase):
    def test_chunks_two_lines(self):
        ws = []
        t = 0
        for w in DEMO.split():
            ws.append({"w": w, "s": t, "e": t + 0.3, "a": False})
            t += 0.35
        s = SB.Subs(ws, styles.resolve("auto"))
        for i in range(len(s.ch)):
            items, size, lh, nl = s.layout(i)
            self.assertLessEqual(nl, 2)
            self.assertGreaterEqual(size, 44)
            for _, _, x, _, wd in items:
                self.assertLessEqual(x + wd / 2, C.LOW_R)       # не залезает под кнопки Instagram
        with tempfile.TemporaryDirectory() as d:
            p = SB.write_srt(ws, os.path.join(d, "a.srt"))
            txt = open(p, encoding="utf-8").read()
            self.assertIn("00:00:00,000 -->", txt)
            self.assertIn("ПЕНСИЯ", txt)


class TestEdit(unittest.TestCase):
    def test_pauses_and_retakes(self):
        words = [{"w": w, "s": s, "e": s + 0.3} for w, s in
                 [("сәлем", 0.0), ("бүгін", 0.4), ("мен", 0.8), ("айтам", 1.2),       # неудачный дубль
                  ("бүгін", 3.0), ("мен", 3.4), ("айтам", 3.8), ("зейнетақы", 4.2),
                  ("туралы", 7.5)]]                                                   # длинная пауза
        segs, dropped = V.edit_list(words, 9.0)
        self.assertTrue(dropped)                       # дубль найден
        total = sum(b - a for a, b in segs)
        self.assertLess(total, 6.0)                    # паузы убраны


if __name__ == "__main__":
    unittest.main()
