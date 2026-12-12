# Библиотека PREMIUM SALES PRO

Сгенерировано из кода (`psp/*.py`). Алиасы через « / ».

## Анимации текста (32 эффектов, 49 имён)

Параметры каждой: `dur` (длительность входа), `x`,`y` (центр), `size`, `color`, `accent`, `font`, `ease` (linear, in_out, out_cubic, out_expo, out_back, out_elastic, out_bounce, spring…), `stagger`, `out` (fade | scale_out | slide_out | none), `out_dur`.

- `3d` / `text3d`
- `animated_number` / `counter`
- `animated_underline` / `underline`
- `around_person` / `text_around_person`
- `behind_person` / `text_behind_person`
- `blur_reveal`
- `bounce`
- `elastic`
- `flip` / `flip_digits`
- `float` / `floating`
- `from_behind` / `mask_reveal`
- `glitch` / `glitch_text`
- `glow` / `glow_text`
- `gradient` / `gradient_text`
- `handwritten`
- `highlight`
- `karaoke`
- `kinetic` / `kinetic_typography`
- `letter_by_letter`
- `marker`
- `neon`
- `perspective` / `perspective_text`
- `pop`
- `reveal` / `text_reveal`
- `scale_in`
- `scale_out`
- `slide_in`
- `slide_out`
- `strike` / `strikethrough`
- `text_tracking` / `tracking`
- `typewriter` / `typewriter_machine`
- `word_by_word`

## Motion graphics (54 элементов, 91 имён)

Общие параметры: `s`,`e`, `x`,`y`, `size`/`w`/`h`, `color`, `enter` (pop, zoom, drop, slide_up, slide_left, slide_right, from_behind, fade), `float`, `shadow`, `reflect`, `glow`, `sweep` (блик), `fit` (вписать в зону), `out`.

### Универсальные

- `arrow` — рисующаяся изогнутая стрелка; dir: down | right | left | up
- `bar_chart` — растущие столбцы. values — только подтверждённые данные; без values — иллюстрация без цифр
- `before_after` / `compare` — сравнение «до/после»: две панели и бегунок
- `benefit_card` / `card` / `service_card` — карточка: icon + title + text. Для стоимости — price_card (цена только из данных пользователя)
- `brackets` / `frame` — 
- `burst` / `lines` — 
- `button` / `cta_button` — CTA-кнопка: появление, пульс, подсветка, нажатие (press_at) с волной
- `chat` — переписка: msgs = [["in"|"out", "текст"], ...], сообщения появляются по очереди, «печатает…»
- `check` / `galochka` — 
- `checklist` / `list` — анимированный список: items — строки (из сценария, без выдумок)
- `circle` / `ring` — кольцо, обводящее объект (рисуется по кругу, как маркером)
- `confetti` / `sparkle` — 
- `cross` / `krestik` — 
- `cursor` / `tap` — курсор/палец: подлетает к точке и «кликает» (волна)
- `direct` / `dm` — экран личных сообщений: поле ввода печатает слово-код, нажатие «отправить», пузырь сообщения
- `donut` / `pie` — 
- `exclaim` / `warning` — 
- `floating_icons` — 
- `glass_card` — 
- `growth` / `line_chart` — 
- `icon` — 
- `icon3d` — объёмная иконка: выдавливание + градиент + блик
- `light_sweep` / `shine` — диагональный световой блик по всему кадру
- `notification` — 
- `particles` — 
- `phone` / `smartphone` — смартфон; screen: chat | notification | search | dm | blank
- `price_card` — 
- `progress` — 
- `search` / `search_bar` — 
- `sticker` — 
- `timer` — 

### Ниша: финансы, пенсия, налоги, ИП, обучение

- `alert` / `error_alert` — 
- `bank_card` — 
- `banknotes` / `money` / `tenge` — 
- `calc_steps` / `calculation` — анимированный расчёт по шагам: items — строки, последняя строка — итог (без выдуманных чисел)
- `calculator` — калькулятор: кнопки «нажимаются», на дисплее — spec.display (по умолчанию без чисел: «≈ ? ₸»)
- `calendar` / `stazh` — календарь: листы перелистываются (стаж/сроки), подсвечивается день
- `coins` — монеты падают и складываются в стопки
- `compare_calc` / `compare_two` — сравнение двух расчётов: столбцы A и B; values — только из сценария
- `contract` — 
- `contributions` / `pension_contributions` — ай сайынғы жарналар: 12 ұяшық, әр айға монета түседі
- `course` / `laptop` — 
- `declaration` / `tax_declaration` — обобщённая форма декларации: поля заполняются и отмечаются галочками (без реквизитов госорганов)
- `doc_ok` / `success_doc` — 
- `docs` / `documents` — 
- `e_signature` / `esign` — электронная подпись: ключ-токен + линия подписи + галочка
- `finance_chart` — 
- `finance_indicators` / `kpi` — плитки показателей: labels + стрелки вверх (цифры — только из spec.values)
- `folder` / `ip_docs` — папка открывается, из неё выезжают документы (ИП: открытие/закрытие)
- `money_counter` / `sum_up` — растущая сумма ₸ — только для суммы из сценария (spec.value)
- `pension` / `pension_savings` — пенсионные накопления: банка/сейф наполняется монетами, уровень растёт
- `percent` / `percent_big` — 
- `spreadsheet` / `table` — 
- `stamp` — печать: удар с «прессом», надпись spec.text (по умолчанию «ТЕКСЕРІЛДІ»)

### Триггеры по смыслу слов (niche.TRIGGERS)

- `зейнет|пенси` → **pension** (звук coin)
- `жарна|взнос|отчисл|аударым` → **contributions** (звук coin)
- `өтіл|стаж` → **calendar** (звук swipe)
- `\bип\b|\bжк\b|жеке кәсіпкер|кәсіпкер|предприним` → **folder** (звук swipe)
- `салық|налог|декларац` → **declaration** (звук keyboard)
- `шарт|договор|келісім` → **contract** (звук swipe)
- `эцқ|эцп|қол қою|подпис` → **esign** (звук digital_click)
- `құжат|документ|анықтама|справк` → **documents** (звук swipe)
- `есеп|есепте|расч|калькул|шамамен|қанша` → **calculator** (звук keyboard)
- `теңге|тенге|₸|ақша|деньг|табыс|доход` → **banknotes** (звук cash_register)
- `карта|банк` → **bank_card** (звук notification)
- `пайыз|процент|%` → **percent_big** (звук digital_click)
- `кесте|таблиц|бухгалт|есептілік|отчет` → **table** (звук keyboard)
- `өс|рост|көбей|артт` → **finance_chart** (звук rise)
- `қате|ошиб|қауіп|айыппұл|штраф|жоғалт|проблем|мәселе` → **error_alert** (звук error)
- `тексер|провер|дұрыс|сенімд` → **success_doc** (звук success)
- `курс|оқу|үйрен|обуч|сабақ` → **laptop** (звук digital_click)
- `кеңес|консульт|көмектес` → **chat** (звук notification)
- `direct|директ|жазыңыз|напиш|хабарлас` → **phone** (звук notification)
- сумма в тексте («50 000 теңге») → `sum_up` счётчик ₸; процент → `percent_big`

## Переходы (23)

- `blur` — 0.45 с, звук soft_pop
- `camera_shake` — 0.35 с, звук bass_hit
- `dynamic_crop` — 0.45 с, звук digital_click
- `film_burn` — 0.70 с, звук rise
- `flash` — 0.35 с, звук impact
- `freeze_frame` — 0.60 с, звук camera_shutter
- `glitch_cut` — 0.30 с, звук digital_click
- `light_leak` — 0.70 с, звук rise
- `luma_fade` — 0.60 с, звук soft_pop
- `mask` — 0.50 с, звук whoosh
- `match_cut` — 0.20 с, звук digital_click
- `motion_blur` — 0.40 с, звук swipe
- `page_flip` — 0.60 с, звук swipe
- `parallax` — 0.55 с, звук swipe
- `push` — 0.45 с, звук swipe
- `rotation3d` — 0.55 с, звук whoosh
- `seamless` — 0.50 с, звук whoosh
- `smooth_zoom` — 0.50 с, звук whoosh
- `speed_ramp` — 0.50 с, звук rise
- `spin` — 0.45 с, звук whoosh
- `split_screen` — 0.55 с, звук swipe
- `swipe` — 0.40 с, звук swipe
- `whip_pan` — 0.35 с, звук whoosh

## Звуки (18, синтез numpy — коммерчески свободно)

- whoosh, mouse_click, soft_pop, swipe, notification, cash_register, coin, keyboard, camera_shutter, bass_hit, impact, rise, transition, success, error, sparkle, digital_click, cinematic_hit

Музыка: `audio.music_bed` — оригинальная подложка (пэд, арпеджио, бит, бас), темп и настроение от стиля. Дакинг под голос (−11 дБ), fade in/out 1.2 с. Голос: highpass 80 Гц → afftdn (для записей) → EQ 3 кГц +3 дБ → компрессор 3:1 → loudnorm −16 LUFS; финал −14 LUFS.

## Стили

- `premium_expert` — **PREMIUM EXPERT**: белый, чёрный, золотой — дорогой экспертный стиль
- `finance_pro` — **FINANCE PRO**: тёмно-синий, белый, изумрудный — финансы и бухгалтерия
- `luxury_gold` — **LUXURY GOLD**: чёрный фон, золотые объёмные элементы
- `viral_reels` — **VIRAL REELS**: яркие акценты, быстрый монтаж, активная типографика
- `minimal_premium` — **MINIMAL PREMIUM**: минимализм, чистая композиция, мягкие анимации
- `motion_3d` — **3D MOTION**: объёмные объекты и пространственные переходы
- `glass_premium` — **GLASS PREMIUM**: стеклянные карточки, размытие, световые эффекты
- `cinematic` — **CINEMATIC**: кинематографическая цветокоррекция и плавное движение
- `sales_max` — **SALES MAX**: максимально динамичная продающая реклама
- `ai_future` — **AI FUTURE**: современная технологичная графика
- по умолчанию: `premium_expert+finance_pro+glass_premium`

## Уровни анимации

| Уровень | Что включено |
|---|---|
| 1 | заголовок только у хука и CTA, 1 герой на сцену, переход blur, тихие SFX |
| 2 | заголовки всех сцен, 1 герой на сцену (≥ 3 с), мягкие переходы |
| 3 | до 2 героев (≥ 2.2 с), частицы, наезды камеры, блики, переходы стиля, размытие фона у человека |
| 4 | до 3 героев (≥ 1.8 с), тряска/«опасность» на проблеме, свечение силуэта, sparkle на успехе, whip/seamless |
| 5 | до 4 героев (смена акцента каждые 1.5–3 с), максимум эффектов + авто-контроль: вписывание в зоны, QA наложений/контраста |

