"""scriptgen — анализ текста и сборка продающего плана.

Не выдумывает факты: текст пользователя не переписывается (только делится на сцены
и размечается акцентами). Боли ЦА — гипотезы по нише, помечены как предположения.
Если пользователь дал только описание услуги/преимущества — собирается черновик
сценария из шаблонов, где подставляются ТОЛЬКО его формулировки.
"""
import re

from . import niche as N

NICHES = {
    "pension": dict(
        name="Зейнетақы кеңесі", keys=r"зейнет|пенси|өтіл|стаж|жарна|взнос|ҰЗАҚ|ензк|енпф|бжзқ",
        audience="45–63 жастағы, зейнетке жақындаған адамдар және олардың ересек балалары",
        pains=["зейнетақы қанша болатынын білмейді", "еңбек өтілі мен жарналарда қате болуы мүмкін деп алаңдайды",
               "қандай құжат керек екенін білмейді", "кезекте көп уақыт жоғалтқысы келмейді"],
        tags=["#зейнетақы", "#зейнеткерлер", "#пенсия", "#пенсиякз", "#еңбекөтілі", "#зейнетақыесептеу",
              "#қазақстан", "#кеңес"],
        hooks=["Зейнетақыңыз қанша болатынын қазірден білгіңіз келе ме?",
               "Еңбек өтіліңізде қате болса, оны қашан байқайсыз?",
               "Зейнетке шығар алдында құжаттарыңызды тексердіңіз бе?",
               "Жарналарыңыз толық ескерілгеніне сенімдісіз бе?"]),
    "accounting": dict(
        name="Бухгалтерия", keys=r"бухгалт|есептілік|отчет|баланс|1с|қаржы|финанс",
        audience="жеке кәсіпкерлер мен шағын бизнес иелері",
        pains=["есептілікті уақытында тапсыра алмай қалудан қорқады", "айыппұл алудан алаңдайды",
               "бухгалтерияға уақыт жетпейді"],
        tags=["#бухгалтер", "#бухгалтерия", "#ип", "#бизнесказахстан", "#есептілік", "#салық", "#кәсіпкер"],
        hooks=["Есептілікті соңғы күнге қалдырасыз ба?", "Бухгалтерияға қанша уақытыңыз кетеді?",
               "Айыппұлдан қалай сақтануға болады?"]),
    "tax": dict(
        name="Салық кеңесі", keys=r"салық|налог|декларац|910|270|айыппұл|штраф",
        audience="жеке кәсіпкерлер, жалдамалы қызметкерлер, мүлік иелері",
        pains=["декларацияны қате толтырудан қорқады", "айыппұл алудан алаңдайды", "қай форма керек екенін білмейді"],
        tags=["#салық", "#декларация", "#налоги", "#ип", "#салықкеңесі", "#қазақстан", "#бухгалтер"],
        hooks=["Декларацияны дұрыс толтырдыңыз ба?", "Салық айыппұлынан қалай сақтанасыз?",
               "Қай декларация сізге керек?"]),
    "ip": dict(
        name="ЖК ашу/жабу", keys=r"\bип\b|\bжк\b|кәсіпкер|предприним|ашу|жабу",
        audience="кәсіп бастағысы келетін немесе ЖК-ны жабатын адамдар",
        pains=["қай режимді таңдауды білмейді", "құжаттармен шатасудан қорқады", "жабу кезінде қарыз қалудан алаңдайды"],
        tags=["#ип", "#жк", "#кәсіпкер", "#бизнес", "#ипашу", "#ипжабу", "#қазақстан"],
        hooks=["ЖК ашпас бұрын мұны біліңіз", "ЖК-ны дұрыс жабу керек пе?", "Қай салық режимі сізге тиімді?"]),
    "courses": dict(
        name="Онлайн-курс / оқыту", keys=r"курс|оқу|үйрен|сабақ|обуч|тренинг|вебинар",
        audience="кәсіпкерлер мен жаңа мамандық үйренгісі келетіндер",
        pains=["қайдан бастау керегін білмейді", "уақыт пен ақшаны босқа жұмсаудан қорқады"],
        tags=["#онлайнкурс", "#оқу", "#кәсіпкер", "#бизнес", "#білім", "#қазақстан"],
        hooks=["Үйренгіңіз келеді, бірақ қайдан бастау керек?", "Бір курс бәрін өзгерте ме?"]),
    "beauty": dict(
        name="Сұлулық салоны", keys=r"салон|мастер|красот|сұлулық|маникюр|ногт|тырнақ|бров|ресниц|кірпік|шаш|волос|космет|бьюти",
        audience="өзіне күтім жасайтын, сапа мен сервисті бағалайтын әйелдер",
        pains=["арзан материалдан кейін нәтиже тез бұзылады", "шебер мен сервиске сенім жоқ", "жеңілдік қуып, сапасыз қызмет алып қалған"],
        tags=["#сұлулықсалоны", "#салонкрасоты", "#бьюти", "#сапа", "#сервис", "#шебер", "#қазақстан", "#күтім"],
        hooks=["Сапалы салонды қалай таңдайсыз?", "Неге біз жеңілдік жасамаймыз?", "Арзан материал сізге қаншаға түседі?"]),
    "consult": dict(
        name="Эксперттік кеңес", keys=r"кеңес|консульт|көмектес|эксперт",
        audience="нақты сұрағына жауап іздеп жүрген адамдар",
        pains=["сенімді маманды таба алмайды", "интернеттегі ақпаратқа сенбейді"],
        tags=["#кеңес", "#эксперт", "#консультация", "#қазақстан", "#сұрақжауап"],
        hooks=["Сұрағыңызға нақты жауап керек пе?", "Маманнан сұрағыңыз келе ме?"]),
}

PAIN_RE = r"сенімдісіз бе|білесіз бе|қате|мәселе|қиын|қорқ|алаңда|жоғалт|айыппұл|проблем|ошиб|уақыт жоқ|білмейсіз|дұрыс .*бе\??$"
SOLUTION_RE = r"көмектес|жүргіз|аламыз|біле аласыз|тексеріп|шешім|жасаймын|дайындаймын|үйретемін|анықта|помог|сделаю"
PROOF_RE = r"жыл тәжірибе|клиент|отзыв|пікір|нәтиже|сертификат|лиценз|опыт"
CTA_RE = r"жазыңыз|хабарласыңыз|тіркеліңіз|басыңыз|қоңырау|напиш|звон|запиш|direct|директ|сілтеме"
BA_RE = r"бұрын|кейін|болған соң|до\b|после"
STORY_RE = r"бір күні|менің клиент|есімде|кезінде мен|однажды"


def sentences(text):
    text = re.sub(r"\s+", " ", text.strip())
    parts = re.split(r"(?<=[.!?…])\s+(?=[«\"A-ZА-ЯӘҒҚҢӨҰҮҺІЁ*])", text)
    out = []
    for p in parts:
        p = p.strip()
        if not p:
            continue
        words = p.split()
        if len(words) > 16 and "," in p:              # длинное предложение → по запятой
            k = p.find(",", len(p) // 3)
            if k > 0:
                out += [p[:k + 1].strip(), p[k + 1:].strip()]
                continue
        out.append(p)
    return out


def detect_niche(text):
    lw = text.lower()
    best, score = "consult", 0
    for k, v in NICHES.items():
        sc = len(re.findall(v["keys"], lw))
        if sc > score:
            best, score = k, sc
    return best


def role_of(i, n, s):
    ls = s.lower()
    if i == n - 1 and re.search(CTA_RE, ls):
        return "cta"
    if i == 0:
        return "hook"
    if re.search(CTA_RE, ls):
        return "cta"
    if re.search(PROOF_RE, ls):
        return "proof"
    if re.search(SOLUTION_RE, ls):
        return "solution"
    if re.search(PAIN_RE, ls) or s.rstrip().endswith("?"):
        return "problem"
    return "benefit"


def choose_framework(roles, text):
    lt = text.lower()
    if re.search(STORY_RE, lt):
        return "Storytelling"
    if re.search(BA_RE, lt):
        return "Before-After-Bridge"
    if roles.count("problem") >= 2 or ("problem" in roles and "solution" in roles and roles[0] == "hook"):
        return "PAS"
    if "problem" in roles and "solution" in roles:
        return "Problem-Solution-CTA"
    return "AIDA"


FRAME_STEPS = {
    "PAS": ["Hook (0–3 с)", "Problem (3–7 с)", "Agitate (7–12 с)", "Solution (12–20 с)", "Proof (если есть, 20–25 с)", "CTA"],
    "AIDA": ["Attention", "Interest", "Desire", "Action"],
    "Before-After-Bridge": ["Before", "After", "Bridge", "CTA"],
    "Storytelling": ["Hook", "История", "Поворот", "Вывод", "CTA"],
    "Problem-Solution-CTA": ["Problem", "Solution", "CTA"],
}


def code_word(text):
    """слово-код в CTA: «ПЕНСИЯ деп жазыңыз» → ПЕНСИЯ"""
    m = re.search(r"\b([A-ZА-ЯӘҒҚҢӨҰҮҺІЁ]{2,})\b\s+(?:деп|словом|напиш)", text)
    if m:
        return m.group(1)
    caps = re.findall(r"\b[A-ZА-ЯӘҒҚҢӨҰҮҺІЁ]{3,}\b", text)
    return caps[-1] if caps else None


def mark_accents(s, level=5):
    """*акцент* на тематических словах, суммах и словах КАПСОМ (текст не меняется)"""
    if "*" in s:
        return s
    words = s.split()
    hits = set(i for i, *_ in N.find_triggers(s))
    hits |= set(i for i, w in enumerate(words) if re.fullmatch(r"[A-ZА-ЯӘҒҚҢӨҰҮҺІЁ]{2,}[!?.,]*", w))
    hits |= set(i for i, *_ in N.find_amounts(s))
    lim = {1: 1, 2: 1, 3: 2, 4: 2, 5: 3}.get(level, 2)
    hits = sorted(hits)[:lim]
    out = []
    for i, w in enumerate(words):
        if i in hits:
            m = re.match(r"^(.*?)([.,!?…]*)$", w)
            out.append("*%s*%s" % (m.group(1), m.group(2)))
        else:
            out.append(w)
    return " ".join(out)


ADJ = {"жеке", "дұрыс", "толық", "нақты", "қажетті", "болашақ", "тегін", "жылдам", "личный", "точный", "бесплатный"}
LINKS = {"бен", "мен", "пен", "және", "и", "или", "немесе"}


def auto_head(s, role, cta_word=None):
    """короткий заголовок 1–4 слова: только слова из самого предложения"""
    clean = re.sub(r"\*", "", s).strip()
    words = clean.split()
    if role == "cta":
        if cta_word:
            return "%s деп жазыңыз" % cta_word if re.search(r"деп", clean) else cta_word
        return " ".join(words[:3])
    if len(words) <= 4:
        return clean
    trig = [i for i, *_ in N.find_triggers(clean)]
    if role == "hook" and clean.endswith("?"):
        # «Зейнетке шығуға дайынсыз ба?» → «ЗЕЙНЕТКЕ ДАЙЫНСЫЗ БА?» (первое + два последних слова)
        return " ".join([words[0]] + words[-2:])
    if trig:
        trig = sorted(trig)
        q = "?" if role in ("problem", "agitate") and clean.endswith("?") else ""
        w0 = trig[0]
        pre = [words[w0 - 1]] if w0 > 0 and words[w0 - 1].lower().strip(",.") in ADJ else []
        if len(trig) >= 2 and not pre:
            w1 = trig[-1]
            link = [words[w0 + 1]] if w0 + 1 < len(words) and words[w0 + 1].lower() in LINKS else []
            ws = [words[w0]] + link + [words[w1]]
        else:
            ws = pre + [words[w0]]
        return " ".join(w.strip(",.!?") for w in ws) + q
    return " ".join(w.strip(",.") for w in words[:3])


ROLE_ANIMS = {
    "hook": ["kinetic", "pop", "text3d"],
    "problem": ["glitch", "mask_reveal", "strike", "slide_in"],
    "agitate": ["glitch", "highlight"],
    "solution": ["blur_reveal", "mask_reveal", "highlight", "underline"],
    "benefit": ["word_by_word", "tracking", "marker"],
    "proof": ["counter", "scale_in"],
    "cta": ["pop", "glow", "neon"],
}


def plan_from_text(text, name, style="auto", level=5, cta_button=None, insta=None, voice=None, source=None,
                   speed=1.07):
    sents = sentences(text)
    n = len(sents)
    roles = [role_of(i, n, s) for i, s in enumerate(sents)]
    # PAS: второй «problem» подряд — это agitate
    for i in range(1, n):
        if roles[i] == "problem" and roles[i - 1] == "problem":
            roles[i] = "agitate"
    nk = detect_niche(text)
    fw = choose_framework(roles, text)
    cw = code_word(sents[-1]) if roles[-1] == "cta" else None
    scenes = []
    for i, (s, r) in enumerate(zip(sents, roles)):
        scenes.append({"role": r, "text": mark_accents(s, level), "head": auto_head(s, r, cw).upper(),
                       "head_anim": ROLE_ANIMS[r][i % len(ROLE_ANIMS[r])]})
    niche_info = NICHES[nk]
    plan = {
        "engine": "premium-sales-pro", "name": name, "lang": "kk", "style": style, "level": int(level),
        "source": source or {"type": "text"},
        "voice": voice or {"engine": "piper", "speaker": "auto", "speed": speed},
        "music": "auto", "watermark": insta,
        "cta": {"button": cta_button or (("%s деп жазыңыз" % cw) if cw else "Direct-ке жазыңыз"), "word": cw, "insta": insta},
        "analysis": {
            "niche": nk, "niche_name": niche_info["name"], "audience": niche_info["audience"] + " (болжам)",
            "pains": [p + " (болжам)" for p in niche_info["pains"]],
            "framework": fw, "structure": FRAME_STEPS[fw], "roles": roles,
            "missing": [x for x, ok in (("дәлел/тәжірибе (proof) — мәтінде жоқ, ойдан қосылмайды", "proof" in roles),
                                         ("Instagram аты", bool(insta))) if not ok],
        },
        "scenes": scenes,
    }
    return plan


def draft_from_brief(product, benefits, cta, niche_key=None):
    """черновик сценария ТОЛЬКО из формулировок пользователя (название + преимущества + CTA)"""
    nk = niche_key or detect_niche(product + " " + " ".join(benefits))
    hook = NICHES[nk]["hooks"][0]
    lines = [hook, "%s — сізге арналған." % product.strip().rstrip(".")]
    for b in benefits[:4]:
        lines.append(b.strip().rstrip(".") + ".")
    lines.append(cta.strip())
    return " ".join(lines)
