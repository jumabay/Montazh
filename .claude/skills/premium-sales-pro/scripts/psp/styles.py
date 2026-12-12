"""styles — 10 премиальных стилей и смешивание стилей.

Каждый стиль задаёт палитру, шрифты, фон, плотность эффектов, предпочтительные
анимации заголовков и переходы, темп музыки. Стиль можно смешать: "premium_expert+finance_pro+glass_premium".
"""
from . import core as C

BASE = {
    "bg1": "#0A1A33", "bg2": "#050B16", "bg_pattern": "grid",   # grid | rays | dots | none | film
    "text": "#FFFFFF", "muted": "#AFC0D8", "accent": "#D4AF37", "accent2": "#10B981",
    "danger": "#FF4D4F", "success": "#22C55E",
    "head_font": "black", "sub_font": "xbold", "hand_font": "hand",
    "glass": 0.6, "particles": 0.5, "light_sweep": True, "grain": 0.0, "vignette": 0.35,
    "head_anims": ["kinetic", "mask_reveal", "blur_reveal", "tracking", "pop"],
    "transitions": ["smooth_zoom", "light_leak", "push", "luma_fade", "blur"],
    "sub_box": "glass",                 # glass | outline | shadow | bar
    "music": {"bpm": 104, "mood": "warm"},
    "grade": "none",                    # none | cinematic | warm | cool
    "pace": 1.0,                        # множитель частоты смены акцентов
}

STYLES = {
    "premium_expert": dict(
        name="PREMIUM EXPERT", desc="белый, чёрный, золотой — дорогой экспертный стиль",
        bg1="#16130D", bg2="#050505", accent="#D4AF37", accent2="#F5E6B8", text="#FFFFFF", muted="#CFC6B0",
        bg_pattern="rays", glass=0.5, particles=0.45, head_anims=["mask_reveal", "tracking", "blur_reveal", "gradient"],
        transitions=["smooth_zoom", "luma_fade", "light_leak", "push"], sub_box="shadow", music={"bpm": 96, "mood": "warm"}),
    "finance_pro": dict(
        name="FINANCE PRO", desc="тёмно-синий, белый, изумрудный — финансы и бухгалтерия",
        bg1="#0B2447", bg2="#050F24", accent="#10B981", accent2="#7DD3FC", text="#FFFFFF", muted="#A7B8D6",
        bg_pattern="grid", glass=0.6, particles=0.35, head_anims=["kinetic", "slide_in", "mask_reveal", "pop"],
        transitions=["push", "swipe", "smooth_zoom", "split_screen"], music={"bpm": 108, "mood": "bright"}),
    "luxury_gold": dict(
        name="LUXURY GOLD", desc="чёрный фон, золотые объёмные элементы",
        bg1="#141008", bg2="#000000", accent="#E8B04B", accent2="#FFE7A3", text="#FFF8E7", muted="#C9B98F",
        bg_pattern="rays", glass=0.35, particles=0.8, head_anims=["text3d", "gradient", "glow", "tracking"],
        transitions=["light_leak", "flash", "smooth_zoom", "rotation3d"], sub_box="shadow", grade="warm",
        music={"bpm": 92, "mood": "warm"}),
    "viral_reels": dict(
        name="VIRAL REELS", desc="яркие акценты, быстрый монтаж, активная типографика",
        bg1="#2B0A3D", bg2="#0A0614", accent="#FFE600", accent2="#FF3D7F", text="#FFFFFF", muted="#E5D7F0",
        bg_pattern="dots", glass=0.3, particles=0.6, head_anims=["kinetic", "pop", "bounce", "glitch", "elastic"],
        transitions=["whip_pan", "flash", "camera_shake", "spin", "swipe"], sub_box="outline", pace=1.4,
        music={"bpm": 124, "mood": "bright"}),
    "minimal_premium": dict(
        name="MINIMAL PREMIUM", desc="минимализм, чистая композиция, мягкие анимации",
        bg1="#1C1C1E", bg2="#0E0E10", accent="#E6B43C", accent2="#FFFFFF", text="#FFFFFF", muted="#B8B8B8",
        bg_pattern="none", glass=0.4, particles=0.1, light_sweep=False, head_anims=["blur_reveal", "word_by_word", "tracking"],
        transitions=["blur", "luma_fade", "smooth_zoom"], sub_box="shadow", pace=0.7, music={"bpm": 88, "mood": "calm"}),
    "motion_3d": dict(
        name="3D MOTION", desc="объёмные объекты и пространственные переходы",
        bg1="#10234A", bg2="#060B1A", accent="#5EEAD4", accent2="#A78BFA", text="#FFFFFF", muted="#B7C4E0",
        bg_pattern="grid", glass=0.55, particles=0.6, head_anims=["text3d", "perspective", "elastic", "pop"],
        transitions=["rotation3d", "page_flip", "parallax", "spin", "seamless"], music={"bpm": 112, "mood": "bright"}),
    "glass_premium": dict(
        name="GLASS PREMIUM", desc="стеклянные карточки, размытие, световые эффекты",
        bg1="#0E2A4F", bg2="#071226", accent="#7FD3FF", accent2="#D4AF37", text="#FFFFFF", muted="#B4C8E4",
        bg_pattern="dots", glass=0.95, particles=0.5, head_anims=["blur_reveal", "mask_reveal", "glow"],
        transitions=["blur", "light_leak", "smooth_zoom", "mask"], sub_box="glass", music={"bpm": 100, "mood": "warm"}),
    "cinematic": dict(
        name="CINEMATIC", desc="кинематографическая цветокоррекция и плавное движение",
        bg1="#1A1410", bg2="#060505", accent="#F2A541", accent2="#4FB3BF", text="#F4EFE6", muted="#C2B6A3",
        bg_pattern="film", glass=0.4, particles=0.3, grain=0.06, vignette=0.6,
        head_anims=["tracking", "blur_reveal", "mask_reveal"], transitions=["film_burn", "light_leak", "luma_fade", "smooth_zoom"],
        sub_box="shadow", grade="cinematic", pace=0.8, music={"bpm": 84, "mood": "calm"}),
    "sales_max": dict(
        name="SALES MAX", desc="максимально динамичная продающая реклама",
        bg1="#3A0B0B", bg2="#0C0303", accent="#FFD60A", accent2="#22C55E", text="#FFFFFF", muted="#F0D0D0",
        bg_pattern="rays", glass=0.4, particles=0.8, head_anims=["pop", "kinetic", "bounce", "elastic", "glitch"],
        transitions=["flash", "whip_pan", "camera_shake", "push", "spin"], sub_box="bar", pace=1.5,
        music={"bpm": 128, "mood": "bright"}),
    "ai_future": dict(
        name="AI FUTURE", desc="современная технологичная графика",
        bg1="#04122B", bg2="#01040C", accent="#3EC5FF", accent2="#B26BFF", text="#E9F6FF", muted="#9FB7D1",
        bg_pattern="grid", glass=0.7, particles=0.7, head_anims=["glitch", "neon", "typewriter", "letter_by_letter"],
        transitions=["glitch_cut", "luma_fade", "seamless", "dynamic_crop", "motion_blur"], sub_box="outline",
        music={"bpm": 116, "mood": "tech"}),
}

DEFAULT_EXPERT = "premium_expert+finance_pro+glass_premium"
ALIASES = {"premium": "premium_expert", "expert": "premium_expert", "finance": "finance_pro", "gold": "luxury_gold",
           "luxury": "luxury_gold", "viral": "viral_reels", "minimal": "minimal_premium", "3d": "motion_3d",
           "glass": "glass_premium", "cinema": "cinematic", "sales": "sales_max", "ai": "ai_future",
           "default": DEFAULT_EXPERT, "auto": DEFAULT_EXPERT}


def resolve(spec):
    """'a+b+c' → итоговый словарь. Первый стиль даёт палитру, второй — графику/переходы, третий — стекло."""
    spec = ALIASES.get(spec or "auto", spec or DEFAULT_EXPERT)
    parts = [ALIASES.get(p.strip(), p.strip()) for p in spec.split("+") if p.strip()]
    for p in parts:
        if p not in STYLES:
            C.die("неизвестный стиль '%s'. Есть: %s" % (p, ", ".join(STYLES)))
    st = dict(BASE)
    if len(parts) == 1:
        st.update(STYLES[parts[0]])
    else:
        # смешивание: фон финансовый (тёмно-синий), золото экспертное, стекло от glass
        first, second = STYLES[parts[0]], STYLES[parts[1]]
        st.update(second)                                   # фон, сетка, переходы
        st["accent"] = first["accent"]                      # золото
        st["accent2"] = second["accent"]                    # изумруд
        st["head_anims"] = first["head_anims"][:2] + second["head_anims"][:2]
        st["transitions"] = first["transitions"][:2] + second["transitions"][:3]
        st["name"] = " + ".join(STYLES[p]["name"] for p in parts)
        st["desc"] = "смешанный стиль"
        for p in parts[2:]:
            extra = STYLES[p]
            st["glass"] = max(st["glass"], extra["glass"])
            st["sub_box"] = extra["sub_box"]
            st["head_anims"] = st["head_anims"] + extra["head_anims"][:1]
            st["transitions"] = st["transitions"] + extra["transitions"][:1]
    st["key"] = "+".join(parts)
    return st


def listing():
    return [(k, v["name"], v["desc"]) for k, v in STYLES.items()]
