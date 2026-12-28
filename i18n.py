"""Переклади інтерфейсу і журналу: українська / English."""

LANGS = {"uk": "UA", "en": "EN"}
_lang = "uk"

T = {
    # ---------------------------------------------------------------- загальне
    "app.sub": ("Farm Bot", "Farm Bot"),
    "nav.home": ("Панель", "Dashboard"),
    "nav.stats": ("Статистика", "Statistics"),
    "nav.route": ("Маршрут", "Route"),
    "nav.settings": ("Налаштування", "Settings"),
    "hotkeys": ("F6 старт / пауза · F10 стоп", "F6 start / pause · F10 stop"),
    "uptime": ("Працює {t}", "Running {t}"),
    "ok": ("OK", "OK"),
    "cancel": ("Скасувати", "Cancel"),
    "yes": ("Так", "Yes"),
    "no": ("Ні", "No"),
    "save": ("Зберегти", "Save"),
    "saved": ("Збережено", "Saved"),
    "error": ("Помилка", "Error"),
    "need_number": ("Потрібне число", "A number is required"),
    "bad_value": ("Невірне значення: {v}", "Invalid value: {v}"),
    "version": ("Версія {v}", "Version {v}"),

    # ---------------------------------------------------------------- стани
    "st.running": ("ПРАЦЮЄ", "RUNNING"),
    "st.waiting": ("ЧЕКАЄ", "WAITING"),
    "st.paused": ("ПАУЗА", "PAUSED"),
    "st.stopped": ("ЗУПИНЕНО", "STOPPED"),
    "st.running.t": ("Бот збирає ферму", "Harvesting the farm"),
    "st.waiting.t": ("Чекаю, поки кущі дозріють", "Waiting for plants to grow"),
    "st.paused.t": ("Бот на паузі", "Bot is paused"),
    "st.focus.t": ("Гра не у фокусі", "Game is not focused"),
    "st.stopped.t": ("Бот не працює", "Bot is stopped"),
    "st.running.s": ("Збирає ферму", "Harvesting"),
    "st.waiting.s": ("Чекає дозрівання", "Waiting to grow"),
    "st.paused.s": ("Пауза", "Paused"),
    "st.focus.s": ("Гра не у фокусі", "Game not focused"),
    "st.stopped.s": ("Зупинено", "Stopped"),

    # ---------------------------------------------------------------- панель
    "home.sub": ("Керування ботом і поточний захід", "Bot control and the current run"),
    "home.hint": ("Натисни «Старт» або F6 у грі", "Press “Start” or F6 in the game"),
    "once": ("Один захід", "Single run"),
    "btn.now": ("Зібрати зараз", "Harvest now"),
    "btn.stop": ("Стоп", "Stop"),
    "btn.start": ("Старт", "Start"),
    "btn.pause": ("Пауза", "Pause"),
    "btn.resume": ("Продовжити", "Resume"),
    "t.session": ("Зароблено за сесію", "Earned this session"),
    "t.gold": ("Золоті мішки", "Gold bags"),
    "t.purple": ("Фіолетові мішки", "Purple bags"),
    "t.next": ("Наступний захід", "Next run"),
    "t.runs_session": ("{n} заходів за сесію", "{n} runs this session"),
    "t.no_session": ("сесія не почата", "no session yet"),
    "t.now": ("зараз", "now"),
    "t.running_run": ("іде захід", "run in progress"),
    "t.at": ("о {t}", "at {t}"),
    "t.not_running": ("бот не запущений", "bot is not running"),
    "cur.title": ("Поточний захід", "Current run"),
    "cur.tables": ("Столи: {i} з {n}", "Tables: {i} of {n}"),
    "cur.tables0": ("Столи: —", "Tables: —"),
    "cur.no_route": ("Маршруту ще нема — запиши його на сторінці «Маршрут».",
                     "No route yet — record one on the “Route” page."),
    "last.title": ("Останній захід", "Last run"),
    "last.gold": ("Золоті", "Gold"),
    "last.purple": ("Фіолетові", "Purple"),
    "last.money": ("Сума", "Total"),
    "last.when": ("Коли", "When"),
    "log.title": ("Журнал", "Log"),
    "log.ready": ("Готово. Стань біля сейфа, переключись у гру і натисни F6.",
                  "Ready. Stand at the safe, switch to the game and press F6."),
    "chip.ok": ("зібрано", "harvested"),
    "chip.growing": ("росте", "growing"),
    "chip.not_ready": ("не дозрів", "not ready"),
    "chip.miss": ("не знайдено", "not found"),

    # ---------------------------------------------------------------- статистика
    "stats.sub": ("Скільки мішків і грошей приносить кожен захід", "Bags and money from every run"),
    "s.total": ("Всього зароблено", "Total earned"),
    "s.gold": ("Золотих мішків", "Gold bags"),
    "s.purple": ("Фіолетових мішків", "Purple bags"),
    "s.avg": ("Середньо за захід", "Average per run"),
    "s.runs": ("{n} заходів", "{n} runs"),
    "s.at_price": ("{m} за поточною ціною", "{m} at current price"),
    "s.per_hour": ("≈ {m} / год", "≈ {m} / hour"),
    "s.per_run": ("за один захід", "per run"),
    "s.no_data": ("ще нема даних", "no data yet"),
    "chart.title": ("Заробіток за заходи", "Earnings per run"),
    "chart.gold": ("золоті", "gold"),
    "chart.purple": ("фіолетові", "purple"),
    "chart.empty": ("Графік з'явиться після першого заходу", "The chart appears after the first run"),
    "chart.tip1": ("Захід #{n} · {t}", "Run #{n} · {t}"),
    "chart.tip2": ("Золоті: {g}   Фіолетові: {p}", "Gold: {g}   Purple: {p}"),
    "chart.tip3": ("Сума: {m}", "Total: {m}"),
    "tables.title": ("Столи", "Tables"),
    "tables.empty": ("Поки нема даних", "No data yet"),
    "tables.line": ("зібрано {ok} · не дозріло {nr} · не знайдено {miss}",
                    "harvested {ok} · not ready {nr} · not found {miss}"),
    "hist.title": ("Історія заходів", "Run history"),
    "hist.csv": ("CSV", "CSV"),
    "hist.reset": ("Скинути", "Reset"),
    "col.n": ("#", "#"),
    "col.when": ("Коли", "When"),
    "col.tables": ("Столи", "Tables"),
    "col.gold": ("Золоті", "Gold"),
    "col.purple": ("Фіолетові", "Purple"),
    "col.money": ("Сума", "Total"),
    "col.dur": ("Тривалість", "Duration"),
    "reset.q": ("Видалити всю історію заходів? Це не можна скасувати.",
                "Delete the whole run history? This cannot be undone."),
    "reset.t": ("Скинути статистику", "Reset statistics"),
    "csv.saved": ("Статистику збережено: {p}", "Statistics saved: {p}"),
    "csv.head": (["#", "Початок", "Кінець", "Зібрано", "Не дозріло", "Не знайдено", "Золоті", "Фіолетові",
                  "Сума $", "Точна сума"],
                 ["#", "Start", "End", "Harvested", "Not ready", "Not found", "Gold", "Purple",
                  "Total $", "Exact total"]),

    # ---------------------------------------------------------------- маршрут
    "route.sub": ("Кроки, які бот проходить кожен захід: від сейфа по столах і назад до сейфа",
                  "Steps the bot walks each run: from the safe through the tables and back"),
    "rec.btn": ("Записати маршрут", "Record route"),
    "rec.in": ("Старт через {n}…", "Starting in {n}…"),
    "rec.on": ("Іде запис · F12 — кінець", "Recording · F12 to finish"),
    "k.walk": ("ходьба", "walk"),
    "k.f5": ("камера по компасу", "camera by compass"),
    "k.f8": ("стіл", "table"),
    "k.f9": ("сейф", "safe"),
    "k.f7": ("клітинка сейфа", "safe slot"),
    "k.f12": ("кінець", "finish"),
    "route.info": ("{s} кроків · {t} столів · ≈ {d} на захід", "{s} steps · {t} tables · ≈ {d} per run"),
    "col.step": ("Крок", "Step"),
    "g.add": ("Додати крок", "Add step"),
    "g.edit": ("Змінити", "Edit"),
    "g.file": ("Файл", "File"),
    "a.table": ("Стіл (зібрати)", "Table (harvest)"),
    "a.safe": ("Сейф", "Safe"),
    "a.move": ("Рух", "Move"),
    "a.turn": ("Поворот", "Turn"),
    "a.wait": ("Чекати", "Wait"),
    "a.compass": ("Камера по компасу", "Camera by compass"),
    "a.clear": ("Очистити все", "Clear all"),
    "a.import": ("Імпорт", "Import"),
    "a.export": ("Експорт", "Export"),
    "q.turn": ("Градуси (+ вправо, − вліво):", "Degrees (+ right, − left):"),
    "q.move": ("Клавіша і секунди, наприклад:  w 1.5", "Key and seconds, e.g.  w 1.5"),
    "q.move_bad": ("Формат: клавіша і секунди, наприклад  w 1.5", "Format: key and seconds, e.g.  w 1.5"),
    "q.move_cur": ("Клавіша і секунди (зараз: {k} {h}):", "Key and seconds (now: {k} {h}):"),
    "q.wait": ("Скільки секунд:", "How many seconds:"),
    "q.wait_cur": ("Секунд (зараз: {v}):", "Seconds (now: {v}):"),
    "q.table": ("Назва столу (зараз: {v}):", "Table name (now: {v}):"),
    "q.turn_cur": ("Градуси (зараз: {v}):", "Degrees (now: {v}):"),
    "q.head": ("Куди дивитись: N, E, S або W (зараз: {v}):", "Face: N, E, S or W (now: {v}):"),
    "q.json": ("Крок у форматі JSON:", "Step as JSON:"),
    "q.json_bad": ("Невірний JSON: {e}", "Invalid JSON: {e}"),
    "q.clear": ("Видалити всі кроки маршруту?", "Delete all route steps?"),
    "q.clear_t": ("Очистити маршрут", "Clear route"),
    "rec.title": ("Запис маршруту", "Record route"),
    "rec.text": ("Після OK у тебе 5 секунд: перейди в гру і стань біля сейфа.\n\n"
                 "• Ходи W/A/S/D, мишкою крути тільки стоячи на місці.\n"
                 "• Після кожного повороту — F5 (бот запам'ятає напрям по компасу).\n"
                 "• Біля столу, коли видно меню Harvest — F8.\n"
                 "• Біля сейфа — F9.\n"
                 "• F12 — кінець запису.\n\n"
                 "Кроки додаються в кінець маршруту.",
                 "After OK you have 5 seconds: switch to the game and stand at the safe.\n\n"
                 "• Walk with W/A/S/D, turn the mouse only while standing still.\n"
                 "• After every turn press F5 (the bot remembers the compass heading).\n"
                 "• At a table, when the Harvest menu is visible — F8.\n"
                 "• At the safe — F9.\n"
                 "• F12 — finish recording.\n\n"
                 "Steps are appended to the end of the route."),
    "rec.started": ("Запис маршруту почався (F12 — кінець)", "Route recording started (F12 to finish)"),
    "rec.done": ("Запис завершено: {n} кроків, маршрут збережено", "Recording finished: {n} steps, route saved"),
    "rec.toast": ("Маршрут збережено", "Route saved"),
    "rec.slots_moved": ("{n} клітинок сейфа перенесено в дії сейфа (навести + G)",
                        "{n} safe slots moved into the safe actions (hover + G)"),
    "rec.no_compass": ("Компас не розпізнано — зніми шаблони букв у Налаштуваннях",
                       "Compass not recognised — capture the letter templates in Settings"),
    "no_route.t": ("Нема маршруту", "No route"),
    "no_route": ("Спочатку запиши маршрут на сторінці «Маршрут».", "Record a route on the “Route” page first."),
    "table_n": ("Стіл {n}", "Table {n}"),

    # ---------------------------------------------------------------- налаштування
    "set.sub": ("Усе зберігається автоматично в твоїй папці користувача", "Everything is stored in your user folder"),
    "sec.cycle": ("Цикл", "Cycle"),
    "f.grow": ("Час дозрівання, хв", "Grow time, min"),
    "f.grow.h": ("Скільки чекати після повного збору. Без апгрейдів ≈ 60 хв, з вентилятором, помпою і лампою ≈ 30.",
                 "How long to wait after a full harvest. ≈ 60 min without upgrades, ≈ 30 with fan, pump and lamp."),
    "f.retry": ("Перевірити знову, хв", "Check again, min"),
    "f.retry.h": ("Якщо частина кущів ще не дозріла — через скільки хвилин прийти ще раз.",
                  "If some plants were not ready — when to come back."),
    "f.delay": ("Затримка старту, с", "Start delay, s"),
    "f.delay.h": ("Час, щоб переключитись у гру.", "Time to switch to the game."),
    "f.focus": ("Пауза, коли гра не у фокусі", "Pause when the game is not focused"),
    "f.focus.h": ("Бот не тисне клавіші в інші вікна; продовжить сам, коли повернешся в гру.",
                  "The bot never types into other windows and resumes when you return to the game."),
    "sec.harvest": ("Збір", "Harvest"),
    "f.key": ("Клавіша збору", "Harvest key"),
    "f.mode": ("Як тиснути", "Key mode"),
    "f.mode.h": ("Натиснути один раз або тримати весь час збору.", "Press once or hold for the whole harvest."),
    "mode.press": ("Натиснути", "Press"),
    "mode.hold": ("Тримати", "Hold"),
    "f.dur": ("Тривалість збору, с", "Harvest duration, s"),
    "f.pickup": ("Підібрати мішок (разів E)", "Pick up bag (E presses)"),
    "f.pickup.h": ("0 — якщо мішки одразу йдуть у BAG.", "0 — if bags go straight into the BAG."),
    "f.notready": ("Розпізнавати «Not ready»", "Detect “Not ready”"),
    "f.notready.h": ("Якщо кущ не дозрів — бот запише це і прийде пізніше.",
                     "If a plant is not ready the bot notes it and comes back later."),
    "sec.prices": ("Ціни мішків", "Bag prices"),
    "f.gold": ("Золотий мішок, $", "Gold bag, $"),
    "f.gold.h": ("У грі: 6 шт ≈ $48 000 → $8 000 за штуку.", "In game: 6 pcs ≈ $48,000 → $8,000 each."),
    "f.purple": ("Фіолетовий мішок, $", "Purple bag, $"),
    "f.learn": ("Уточнювати ціни автоматично", "Refine prices automatically"),
    "f.learn.h": ("Після кожного складання бот порівнює суму сейфа «до» і «після».",
                  "After each deposit the bot compares the safe total before and after."),
    "sec.safe": ("Сейф", "Safe"),
    "f.open": ("Відкрити сейф", "Open safe"),
    "f.close": ("Закрити сейф", "Close safe"),
    "f.test": ("Перевірити підрахунок", "Test counting"),
    "f.test.h": ("Відкрий сейф у грі: бот порахує мішки і суму, нічого не перекладаючи.",
                 "Open the safe in the game: the bot counts bags and the total without moving anything."),
    "btn.test": ("Тест", "Test"),
    "f.slots": ("Клітинки сейфа вручну", "Safe slots manually"),
    "f.slots.h": ("Запасний варіант, якщо бот не бачить мішки: наведи мишку на кожну клітинку і F7.",
                  "Fallback if the bot can't see bags: hover each slot and press F7."),
    "btn.record": ("Записати", "Record"),
    "sec.vision": ("Розпізнавання", "Recognition"),
    "tpl.harvest_prompt": ("Меню «Harvest»", "“Harvest” menu"),
    "tpl.not_ready": ("Напис «Not ready to harvest»", "“Not ready to harvest” text"),
    "tpl.harvest_bag": ("Іконка мішка в BAG", "Bag icon in the BAG"),
    "tpl.compass": ("Компас {h}", "Compass {h}"),
    "btn.snip": ("Зняти", "Capture"),
    "sec.camera": ("Камера", "Camera"),
    "f.px90": ("Пікселів миші на 90°", "Mouse pixels per 90°"),
    "f.px90.h": ("Підбирається сам під час вирівнювання по компасу.", "Tuned automatically while aligning by compass."),
    "f.thr": ("Точність розпізнавання", "Recognition threshold"),
    "f.thr.h": ("0.8 — стандарт. Менше — м'якше.", "0.8 is the default. Lower is more lenient."),
    "btn.compass": ("Перевірити компас", "Test compass"),
    "btn.turn500": ("Поворот 500 px", "Turn 500 px"),
    "sec.adv": ("Дії біля сейфа (для досвідчених)", "Safe actions (advanced)"),
    "sec.about": ("Про програму", "About"),
    "about.data": ("Папка даних", "Data folder"),
    "about.open": ("Відкрити", "Open"),
    "about.lang": ("Мова інтерфейсу", "Interface language"),
    "dep.bad_json": ("Дії сейфа — невірний JSON: {e}", "Safe actions — invalid JSON: {e}"),
    "slots.t": ("Клітинки сейфа", "Safe slots"),
    "slots.text": ("Після OK — 5 секунд: перейди в гру, стань біля сейфа і відкрий його.\n\n"
                   "Наводь мишку на кожну клітинку BAG, де можуть лежати мішки, і тисни F7 "
                   "(G не тисни — бот зробить сам). F12 — кінець.",
                   "After OK — 5 seconds: switch to the game, stand at the safe and open it.\n\n"
                   "Hover every BAG slot where bags can be and press F7 (don't press G — the bot does it). "
                   "F12 — finish."),
    "slots.started": ("Запис клітинок сейфа: наводь мишку і F7, кінець — F12", "Recording safe slots: hover + F7, F12 to finish"),
    "slots.none": ("Клітинок не записано", "No slots recorded"),
    "slots.done": ("Записано {n} клітинок сейфа", "Recorded {n} safe slots"),
    "snip.t": ("Зняти шаблон", "Capture template"),
    "snip.harvest_prompt": ("Підійди до столу, щоб з'явилось меню з «Harvest». Обведи саме слово Harvest.",
                            "Walk up to a table until the menu with “Harvest” appears. Select the word Harvest."),
    "snip.harvest_bag": ("Відкрий сейф. Обведи центр іконки мішка в BAG (без цифри в куті).",
                         "Open the safe. Select the centre of a bag icon in the BAG (without the number)."),
    "snip.not_ready": ("Натисни E на недозрілому столі, щоб з'явився напис «Not ready to harvest».",
                       "Press E on an unripe table so “Not ready to harvest” appears."),
    "snip.compass": ("Поверни камеру так, щоб буква була на компасі зверху. Обведи тільки букву.",
                     "Turn the camera so the letter is on the compass. Select only the letter."),
    "snip.after": ("Після OK — 3 секунди, щоб перейти в гру.", "After OK — 3 seconds to switch to the game."),
    "snip.overlay": ("Обведи мишкою шматок для шаблону  ·  Esc — скасувати", "Drag to select the template  ·  Esc to cancel"),
    "snip.saved": ("Шаблон {k} збережено ({w}×{h})", "Template {k} saved ({w}×{h})"),
    "snip.toast": ("Шаблон збережено", "Template saved"),
    "compass.t": ("Перевірка компаса", "Compass test"),
    "compass.res": ("Компас — {r}", "Compass — {r}"),
    "compass.seen": ("{h}: видно ({o:+.0f}px)", "{h}: visible ({o:+.0f}px)"),
    "compass.none": ("{h}: нема ({s:.2f})", "{h}: not found ({s:.2f})"),
    "safe.t": ("Тест сейфа", "Safe test"),
    "safe.after": ("Після OK — 3 секунди: перейди в гру з відкритим сейфом.",
                   "After OK — 3 seconds: switch to the game with the safe open."),
    "safe.res": ("Тест сейфа: стаків {n}, золотих {g}, фіолетових {p} (≈ {v}); сума сейфа: {m}",
                 "Safe test: {n} stacks, {g} gold, {p} purple (≈ {v}); safe total: {m}"),
    "safe.unread": ("; не прочитано цифр: {n}", "; unread numbers: {n}"),
    "safe.no_money": ("не прочиталась", "not read"),
    "safe.err": ("Тест сейфа: помилка {e}", "Safe test: error {e}"),
    "turn.t": ("Поворот", "Turn"),
    "turn.text": ("Після OK — 5 секунд, щоб перейти в гру. Камера повернеться на 500 px.\n"
                  "Пікселів на 90° = 500 × 90 / кут, на який повернулась камера.",
                  "After OK — 5 seconds to switch to the game. The camera turns by 500 px.\n"
                  "Pixels per 90° = 500 × 90 / the angle the camera turned."),
    "cfg.saved": ("Налаштування і маршрут збережено", "Settings and route saved"),

    # ---------------------------------------------------------------- кроки маршруту
    "step.move": ("Рух  {k} · {h} с", "Move  {k} · {h} s"),
    "step.turn": ("Поворот {d:+}°", "Turn {d:+}°"),
    "step.turn_px": ("Поворот мишею {d:+} px", "Mouse turn {d:+} px"),
    "step.harvest": ("Зібрати — {n}", "Harvest — {n}"),
    "step.deposit": ("Сейф — скласти мішки", "Safe — deposit bags"),
    "step.wait": ("Чекати {s} с", "Wait {s} s"),
    "step.press": ("Натиснути {k}", "Press {k}"),
    "step.stash": ("Знайти мішки і перекинути ({k})", "Find bags and transfer ({k})"),
    "step.hover": ("Навести ({x}, {y}) і {k}", "Hover ({x}, {y}) and {k}"),
    "step.click": ("Клік ({x}, {y})", "Click ({x}, {y})"),
    "step.align": ("Камера на {h} (компас)", "Camera to {h} (compass)"),
    "step.table": ("стіл", "table"),

    # ---------------------------------------------------------------- журнал двигуна
    "e.vision_off": ("Розпізнавання вимкнено (нема opencv/mss)", "Recognition disabled (no opencv/mss)"),
    "e.vision": ("Розпізнавання: {t}", "Recognition: {t}"),
    "e.vision_none": ("шаблонів нема — збираю наосліп", "no templates — harvesting blind"),
    "e.focus_lost": ("Гра не у фокусі — чекаю, поки повернешся у вікно гри",
                     "Game lost focus — waiting until you return to the game"),
    "e.focus_back": ("Гра знову у фокусі — продовжую", "Game focused again — continuing"),
    "e.paused": ("Пауза", "Paused"),
    "e.resumed": ("Продовжую", "Resuming"),
    "e.no_compass_tpl": ("  нема шаблону compass_{h}.png — пропускаю вирівнювання",
                         "  no compass_{h}.png template — skipping alignment"),
    "e.compass_lost": ("  не знайшов {h} на компасі", "  could not find {h} on the compass"),
    "e.cam_ok": ("  камера на {h} (зсув {o:+.0f}px)", "  camera facing {h} (offset {o:+.0f}px)"),
    "e.cam_gone": ("  {h}: компас пропав", "  {h}: compass lost"),
    "e.growing": ("  {n}: росте (зібрано {m} хв тому)", "  {n}: growing (harvested {m} min ago)"),
    "e.seek": ("  {n}: довернув камеру на {d:+}°", "  {n}: nudged the camera by {d:+}°"),
    "e.no_menu": ("  {n}: меню Harvest не видно — пропускаю", "  {n}: Harvest menu not visible — skipping"),
    "e.harvested": ("  {n}: зібрано", "  {n}: harvested"),
    "e.not_ready": ("  {n}: ще не дозрів", "  {n}: not ready yet"),
    "e.safe": ("Сейф: складаю мішки", "Safe: depositing bags"),
    "e.no_bags": ("  мішків у BAG не знайдено (або не відкрився сейф)", "  no bags found in the BAG (or the safe did not open)"),
    "e.bad_sum": ("  сума сейфа ({m}) не схожа на мішки — рахую за цінами",
                  "  safe total ({m}) doesn't match the bags — using prices"),
    "e.deposit": ("  у сейф: золотих {g}, фіолетових {p} · {m}", "  deposited: {g} gold, {p} purple · {m}"),
    "e.src_safe": (" — точно, з лічильника сейфа", " — exact, from the safe counter"),
    "e.src_bag": (" — точно, з лічильника BAG", " — exact, from the BAG counter"),
    "e.src_prices": (" — приблизно, за цінами мішків", " — estimated from bag prices"),
    "e.safe_retry": ("  сейф не відкрився — тисну ще раз", "  the safe did not open — trying again"),
    "e.safe_closed": ("  сейф не відкрився: бот, мабуть, не дійшов до сейфа. Мішки лишились у BAG",
                      "  the safe did not open: the bot probably didn't reach it. Bags stay in the BAG"),
    "e.cycle_money": (" · {m}", " · {m}"),
    "e.price": ("  ціна {c} мішка уточнена: {m}", "  {c} bag price refined: {m}"),
    "e.c_gold": ("золотого", "gold"),
    "e.c_purple": ("фіолетового", "purple"),
    "e.safe_full": ("  мішок не перекидається — можливо, сейф повний", "  bag won't move — the safe may be full"),
    "e.switch": ("Переключись у вікно гри — чекаю…", "Switch to the game window — waiting…"),
    "e.window": ("Вікно гри: «{t}»", "Game window: “{t}”"),
    "e.no_ocr": ("OCR недоступний — суму рахую за цінами мішків", "OCR unavailable — totals use bag prices"),
    "e.no_count": ("Підрахунок мішків вимкнено: {e}", "Bag counting disabled: {e}"),
    "e.start_in": ("Старт через {s} с — переключись у гру", "Starting in {s} s — switch to the game"),
    "e.cycle": ("Захід {n}", "Run {n}"),
    "e.cycle_err": ("Помилка в заході: {e} ({i}/{m})", "Error during the run: {e} ({i}/{m})"),
    "e.too_many": ("Забагато помилок підряд — зупиняюсь", "Too many errors in a row — stopping"),
    "e.cycle_done": ("Захід {n} готово: зібрано {h}/{t}, не дозріло {r}, не знайдено {m}",
                     "Run {n} done: harvested {h}/{t}, not ready {r}, not found {m}"),
    "e.lost": ("Жодного столу не знайдено кілька заходів підряд — маршрут збився, зупиняюсь",
               "No tables found for several runs — the route is off, stopping"),
    "e.why_partial": ("частина кущів ще не дозріла — дозберу", "some plants weren't ready — will come back"),
    "e.why_none": ("кущі ще не дозріли — перевірю ще раз", "plants weren't ready — will check again"),
    "e.why_grow": ("чекаю, поки виросте", "waiting for plants to grow"),
    "e.next": ("Наступний захід через {m} хв ({w})", "Next run in {m} min ({w})"),
    "e.error": ("Помилка: {e}", "Error: {e}"),
    "e.stopped": ("Бот зупинено", "Bot stopped"),
    # ---------------------------------------------------------------- статистика v1.1
    "p.today": ("Сьогодні", "Today"),
    "p.week": ("7 днів", "7 days"),
    "p.all": ("Увесь час", "All time"),
    "s.runs_t": ("Заходів", "Runs"),
    "s.avg_run": ("в середньому {m} за захід", "{m} per run on average"),
    "s.hour": ("≈ {m} за годину", "≈ {m} per hour"),
    "s.bags_val": ("≈ {m}", "≈ {m}"),
    "runs.title": ("Заходи", "Runs"),
    "runs.empty": ("Тут з'явиться кожен захід: скільки золотих і фіолетових мішків бот склав у сейф і на яку суму.",
                   "Every run will appear here: how many gold and purple bags went into the safe and for how much."),
    "runs.empty_p": ("За цей період заходів нема", "No runs in this period"),
    "runs.shown": ("останні {a} з {b}", "latest {a} of {b}"),
    "col.status": ("Статус", "Status"),
    "b.exact": ("точно", "exact"),
    "b.approx": ("приблизно", "estimate"),
    "b.safe_fail": ("сейф не відкрився", "safe didn't open"),
    "b.stopped": ("зупинено", "stopped"),
    "b.no_safe": ("без сейфа", "no deposit"),
    "b.old": ("без підрахунку", "not counted"),
    "b.uncounted": ("не пораховано", "not counted"),
    "b.unknown_bags": ("мішки не розпізнано", "bags not recognised"),
    "chart.unknown": ("без розбивки", "no breakdown"),
    "chart.tip_tables": ("Столи: {h} з {t}", "Tables: {h} of {t}"),
    "last.empty": ("Ще не було жодного заходу", "No runs yet"),
    "last.sum": ("Сума", "Total"),
    "last.tables": ("{h} з {t} столів", "{h} of {t} tables"),
    "f.debug": ("Знімки сейфа", "Safe snapshots"),
    "f.debug.h": ("Знімок екрану біля сейфа (останні 40) — щоб побачити, що бачив бот, якщо підрахунок не спрацював.",
                  "A screenshot at the safe (last 40) — to see what the bot saw if counting fails."),
    "about.logs": ("Журнали і знімки", "Logs and snapshots"),
    "about.logs.h": ("Журнал кожного дня і знімки сейфа", "Daily logs and safe snapshots"),
    "n.runs": (("захід", "заходи", "заходів"), ("run", "runs")),
    "n.bags": (("мішок", "мішки", "мішків"), ("bag", "bags")),
}

# ---------------------------------------------------------------- 1.2: три кольори мішків, 4 сторони, теми
T.update({
    "nav.route": ("Маршрути", "Routes"),
    "route.sub": ("Окремий маршрут для кожної сторони будинку: від сейфа по столах і назад",
                  "A separate route for each side of the house: from the safe through the tables and back"),
    "set.sub": ("Зберігаються самі, коли переходиш на іншу сторінку", "Saved automatically when you leave the page"),
    "bag.green": ("Зелені", "Green"),
    "bag.purple": ("Фіолетові", "Purple"),
    "bag.gold": ("Золоті", "Gold"),
    "t.bags": ("Мішки за сесію", "Bags this session"),
    "s.bags": ("Мішки", "Bags"),
    "bags.val": ("≈ {m} за поточними цінами", "≈ {m} at current prices"),
    "bags.none": ("ще нема", "none yet"),
    "f.green": ("Зелений мішок, $", "Green bag, $"),
    "f.green.h": ("Звичайний (Uncommon) ≈ $4 000.", "Uncommon ≈ $4,000."),
    "f.purple.h": ("Оцінка — уточнюється сама з суми сейфа.", "An estimate — refined from the safe total."),
    "f.gold.h": ("Легендарний: 6 шт ≈ $48 000 → $8 000 за штуку.", "Legendary: 6 pcs ≈ $48,000 → $8,000 each."),
    "e.deposit3": ("  у сейф: зелених {gr}, фіолетових {p}, золотих {g} · {m}",
                   "  deposited: {gr} green, {p} purple, {g} gold · {m}"),
    "e.c_green": ("зеленого", "green"),
    "e.deposit_unknown": ("  у сейф: {m} (які саме мішки — не розпізнано)", "  deposited: {m} (bag types not recognised)"),
    "chart.tip2": ("Зелені {gr} · Фіолетові {p} · Золоті {g}", "Green {gr} · Purple {p} · Gold {g}"),
    "col.green": ("Зелені", "Green"),
    "col.purple": ("Фіолет.", "Purple"),
    "csv.head": (["#", "Початок", "Кінець", "Зібрано", "Не дозріло", "Не знайдено", "Зелені", "Фіолетові",
                  "Золоті", "Сума $", "Точна сума", "Сторона"],
                 ["#", "Start", "End", "Harvested", "Not ready", "Not found", "Green", "Purple", "Gold",
                  "Total $", "Exact total", "Side"]),
    "safe.res": ("Тест сейфа: стаків {n} — зелених {gr}, фіолетових {p}, золотих {g} (≈ {v}); сума сейфа: {m}",
                 "Safe test: {n} stacks — {gr} green, {p} purple, {g} gold (≈ {v}); safe total: {m}"),
    "runs.empty": ("Тут з'явиться кожен захід: скільки зелених, фіолетових і золотих мішків бот склав у сейф "
                   "і на яку суму.",
                   "Every run appears here: how many green, purple and gold bags went into the safe and for how much."),
    "side.title": ("Сторона будинку", "House side"),
    "side.short": ("Маршрут", "Route"),
    "side.info": ("Обери сторону, куди дивиться твій сейф. У кожної сторони свій маршрут.",
                  "Pick the side your safe faces. Each side has its own route."),
    "side.line": ("{h}: {t} столів", "{h}: {t} tables"),
    "side.line_empty": ("{h}: порожній", "{h}: empty"),
    "side.gen": ("Створити інші сторони", "Build other sides"),
    "side.gen.t": ("Інші сторони", "Other sides"),
    "side.gen.q": ("Створити маршрути {o} з маршруту {h}?\n\nМаршрут повертається на 90°, 180° і 270°: рухи і "
                   "столи ті самі, змінюються лише букви компаса (N→E→S→W).",
                   "Build routes {o} from route {h}?\n\nThe route is rotated by 90°, 180° and 270°: moves and tables "
                   "stay the same, only compass letters change (N→E→S→W)."),
    "side.gen.warn": ("\n\nВже записані маршрути {l} буде замінено.", "\n\nExisting routes {l} will be replaced."),
    "side.gen.done": ("Створено маршрути {l} з маршруту {h}", "Built routes {l} from route {h}"),
    "side.mirror": ("Віддзеркалити", "Mirror"),
    "side.mirror.t": ("Дзеркальний маршрут", "Mirror route"),
    "side.mirror.q": ("Віддзеркалити маршрут {h} зліва направо?\n\nA↔D, повороти в інший бік, E↔W на компасі. "
                      "Потрібно, якщо в іншому будинку столи стоять дзеркально.",
                      "Mirror route {h} left to right?\n\nA↔D, turns the other way, E↔W on the compass. "
                      "Use it if the tables in another house are laid out as a mirror image."),
    "side.mirror.done": ("Маршрут {h} віддзеркалено", "Route {h} mirrored"),
    "side.switched": ("Активний маршрут: {h}", "Active route: {h}"),
    "side.busy": ("Сторону можна змінити, коли бот зупинений.", "You can change the side when the bot is stopped."),
    "side.empty_run": ("Маршрут {h} порожній. Запиши його або створи з іншої сторони на сторінці «Маршрути».",
                       "Route {h} is empty. Record it or build it from another side on the “Routes” page."),
    "side.no_base": ("Спочатку запиши маршрут хоча б для однієї сторони.", "Record a route for at least one side first."),
    "log.renumber": ("Столи перейменовано по порядку: {a}", "Tables renamed in order: {a}"),
    "theme.light": ("Світла тема", "Light theme"),
    "theme.dark": ("Темна тема", "Dark theme"),
    "home.side": ("Маршрут", "Route"),
    "s.per_run2": ("≈ {m} за захід", "≈ {m} per run"),
    "s.runs_sub": ("{a} з підрахунком", "{a} counted"),
    "tables.sub": ("Як часто бот доходить до столу", "How often the bot reaches each table"),
    "runs.side": ("Стор.", "Side"),
})


def table_name(name):
    """«Стіл 3» / «Table 3» → назва поточною мовою; свої назви — як є."""
    import re
    m = re.fullmatch(r"(?:Стіл|Table)\s*(\d+)", (name or "").strip())
    if m:
        return tr("table_n", n=int(m.group(1)))
    return name or tr("step.table")


class TStr(str):
    """Рядок, який пам'ятає свій ключ — щоб журнал можна було перекласти при зміні мови."""
    key, kw = None, None


def retr(s):
    if isinstance(s, TStr) and s.key:
        return tr(s.key, **{k: retr(v) for k, v in (s.kw or {}).items()})
    return s


def set_lang(code):
    global _lang
    _lang = code if code in LANGS else "uk"


def lang():
    return _lang


def tr(key, **kw):
    v = T.get(key)
    if v is None:
        return key
    s = v[0] if _lang == "uk" else v[1]
    if not isinstance(s, str):
        return s
    if kw:
        try:
            s = s.format(**kw)
        except (KeyError, ValueError, IndexError):
            pass
    out = TStr(s)
    out.key, out.kw = key, kw
    return out


def plural(n, key):
    """«5 заходів», «2 заходи», «1 захід» / «1 run», «5 runs»."""
    forms = T[key][0 if _lang == "uk" else 1]
    n = int(n)
    if _lang != "uk":
        return f"{n} {forms[0] if n == 1 else forms[1]}"
    if n % 10 == 1 and n % 100 != 11:
        f = forms[0]
    elif 2 <= n % 10 <= 4 and not 12 <= n % 100 <= 14:
        f = forms[1]
    else:
        f = forms[2]
    return f"{n} {f}"


def money(v):
    """$1 234 567 (uk) / $1,234,567 (en)."""
    s = f"{int(round(v or 0)):,}"
    return "$" + (s.replace(",", " ") if _lang == "uk" else s)


# ---------------------------------------------------------------- 1.3: новий інтерфейс
T.update({
    "app.sub2": ("Farm Bot · grow room", "Farm Bot · grow room"),
    "nav.tables": ("Столи", "Tables"),
    "tp.sub": ("Як кожен стіл збирається: досяжність, історія, гроші", "How each table performs: reach, history, money"),
    "apply": ("Застосувати", "Apply"),
    "adv.h": ("Кроки біля сейфа у форматі JSON. Змінюй, лише якщо знаєш, що робиш.",
              "Safe steps as JSON. Change only if you know what you're doing."),
    "ago.now": ("щойно", "just now"),
    "ago.min": ("{n} хв тому", "{n} min ago"),
    "ago.h": ("{n} год тому", "{n} h ago"),
    "ago.d": ("{n} дн тому", "{n} d ago"),
    "u.s": ("с", "s"),
    "u.min": ("хв", "min"),
    "a.add_tip": ("Додати після виділеного кроку", "Insert after the selected step"),
    "btn.now.tip": ("Не чекати таймер — зібрати всі столи зараз", "Skip the timer and harvest all tables now"),
    "chart.m_runs": ("Заходи", "Runs"),
    "chart.m_total": ("Разом", "Total"),
    "chart.tip_total": ("Разом до цього: {m}", "Running total: {m}"),
    "col.type": ("Крок", "Step"),
    "col.param": ("Що", "Target"),
    "col.value": ("Скільки", "Amount"),
    "import.bad": ("У файлі немає маршруту.", "This file has no route in it."),
    "map.title": ("Схема маршруту", "Route map"),
    "map.hint": ("Вигляд згори за компасом і часом ходьби. Номери — столи, жовтий квадрат — сейф. "
                 "Виділи крок у списку, щоб побачити, де він.",
                 "Top-down view from compass headings and walk times. Numbers are tables, the yellow square is the "
                 "safe. Select a step to see where it is."),
    "map.empty": ("Маршрут порожній — запиши його або додай кроки.", "The route is empty — record it or add steps."),
    "route.edit_hint": ("Подвійний клік — змінити · Del — видалити · Ctrl+↑↓ — пересунути",
                        "Double-click to edit · Del to delete · Ctrl+↑↓ to move"),
    "st.edit_tip": ("Подвійний клік, щоб змінити", "Double-click to edit"),
    "s.best": ("Найкращий захід", "Best run"),
    "s.best_sub": ("№{n} · {t}", "#{n} · {t}"),
    "share.title": ("Мішки за кольором", "Bags by colour"),
    "side.gen.tip": ("Повернути цей маршрут на інші сторони світу", "Rotate this route to the other headings"),
    "side.mirror.tip": ("Віддзеркалити ліво ↔ право", "Flip left ↔ right"),
    "tables.empty_long": ("Тут з'явиться статистика кожного столу після першого заходу.",
                          "Per-table statistics appear here after the first run."),
    "tp.reach": ("Досяжність столів", "Table reach"),
    "tp.reach_sub": ("з {n} підходів", "of {n} visits"),
    "tp.reach_tip": ("Як часто бот дійшов до столу і побачив меню (зібрав або «ще не дозрів»)",
                     "How often the bot reached the table and saw its menu (harvested or not ready)"),
    "tp.best": ("Найприбутковіший", "Top earner"),
    "tp.best_sub": ("≈ {m} за період", "≈ {m} in period"),
    "tp.worst": ("Проблемний стіл", "Problem table"),
    "tp.worst_sub": ("досяжність {p}% · промахів {m}", "reach {p}% · {m} misses"),
    "tp.worst_none": ("Усі столи досяжні", "Every table is reachable"),
    "tp.interval": ("Цикл росту", "Grow cycle"),
    "tp.interval_sub": ("середній час між зборами", "average time between harvests"),
    "tp.interval_one": ("Між зборами", "Between harvests"),
    "tp.last": ("зібрано {t}", "harvested {t}"),
    "tp.never": ("ще не збирався", "never harvested"),
    "tp.ok": ("Зібрано", "Harvested"),
    "tp.nr": ("Ще не дозрів", "Not ready"),
    "tp.miss": ("Не знайдено", "Missed"),
    "tp.seek": ("Довертав камеру", "Camera corrections"),
    "tp.seek_v": ("{n} × ~{d}°", "{n} × ~{d}°"),
    "tp.money": ("Частка заробітку", "Share of earnings"),
    "tp.hist_tip": ("Останні 24 підходи: зелений — зібрано, жовтий — не дозрів, червоний — не знайдено",
                    "Last 24 visits: green — harvested, amber — not ready, red — missed"),
    "tp.tip_fix": ("Бот часто не влучає в цей стіл — підправ «Рух» перед ним на сторінці «Маршрути».",
                   "The bot often misses this table — adjust the Move step before it on the Routes page."),
    "tpl.pick": ("Вибрати файл PNG", "Choose a PNG file"),
    "tpl.missing": ("Шаблон ще не знято", "Template not captured yet"),
    "type.move": ("Рух", "Move"),
    "type.turn": ("Поворот", "Turn"),
    "type.align": ("Компас", "Compass"),
    "type.harvest": ("Стіл", "Table"),
    "type.deposit": ("Сейф", "Safe"),
    "type.wait": ("Чекати", "Wait"),
    "type.press": ("Клавіша", "Key"),
    "type.hover_key": ("Клітинка", "Slot"),
    "type.click": ("Клік", "Click"),
    "type.stash_bags": ("Мішки → сейф", "Bags → safe"),
    "type.log": ("Нотатка", "Note"),
})

T.update({
    "a.table": ("Стіл", "Table"),
    "a.compass": ("Компас", "Compass"),
    "a.clear": ("Очистити", "Clear"),
    "tb.up": ("Вище (Ctrl+↑)", "Move up (Ctrl+↑)"),
    "tb.down": ("Нижче (Ctrl+↓)", "Move down (Ctrl+↓)"),
    "tb.dup": ("Дублювати (Ctrl+D)", "Duplicate (Ctrl+D)"),
    "tb.del": ("Видалити (Del)", "Delete (Del)"),
})

T.update({
    "set.sub": ("Усе зберігається одразу після зміни", "Every change is saved right away"),
})

# ---------------------------------------------------------------- 2.0: фінальна версія
T.update({
    "f.all_sides": ("Усі", "All"),
    "f.side_tip": ("Показати заходи лише для однієї сторони будинку", "Show runs for one side of the house only"),
    "runs.sort_tip": ("Клік по заголовку — сортувати · правий клік по заходу — видалити",
                      "Click a header to sort · right-click a run to delete it"),
    "ts.title": ("Сортувати:", "Sort:"),
    "ts.route": ("За маршрутом", "Route order"),
    "ts.reach": ("Проблемні", "Problems first"),
    "ts.money": ("Заробіток", "Earnings"),
    "ts.miss": ("Промахи", "Misses"),
    "sec.data": ("Дані і статистика", "Data & statistics"),
    "bk.save": ("Резервна копія", "Backup"),
    "bk.save.h": ("Зберегти копію статистики в папку backups (зберігаються останні 30).",
                  "Save a copy of the statistics to the backups folder (last 30 are kept)."),
    "bk.save.btn": ("Зберегти копію", "Back up now"),
    "bk.saved": ("Копію статистики збережено: {p}", "Statistics backup saved: {p}"),
    "bk.toast": ("Копію збережено", "Backup saved"),
    "bk.restore": ("Відновити статистику", "Restore statistics"),
    "bk.restore.h": ("Повернути статистику з резервної копії. Поточна теж збережеться в копію.",
                     "Bring statistics back from a backup. The current one is backed up first."),
    "bk.restore.btn": ("Відновити…", "Restore…"),
    "bk.bad": ("Це не файл статистики програми.", "This is not a statistics file from this app."),
    "bk.q": ("Замінити поточну статистику ({c} заходів) статистикою з копії ({n} заходів)?\n\n"
             "Поточну я спершу збережу в резервну копію.",
             "Replace the current statistics ({c} runs) with the backup ({n} runs)?\n\n"
             "The current statistics will be backed up first."),
    "bk.restored": ("Статистику відновлено: {n} заходів", "Statistics restored: {n} runs"),
    "hist.csv.l": ("Експорт для Excel", "Export for Excel"),
    "hist.csv.h": ("Усі заходи у файл CSV.", "All runs to a CSV file."),
    "reset.h": ("Видалити всі заходи. Перед цим автоматично зберігається резервна копія.",
                "Delete every run. A backup is saved automatically first."),
    "reset.btn": ("Скинути", "Reset"),
    "reset.word": ("СКИНУТИ", "RESET"),
    "reset.q2": ("Буде видалено всю статистику: {n} заходів, мішки, гроші, дані по столах.\n\n"
                 "Перед скиданням я збережу резервну копію — її можна відновити в «Налаштування → Дані».\n\n"
                 "Щоб підтвердити, введи слово {w}:",
                 "All statistics will be deleted: {n} runs, bags, money and per-table data.\n\n"
                 "A backup is saved first — you can restore it in Settings → Data.\n\n"
                 "To confirm, type {w}:"),
    "reset.empty": ("Статистика вже порожня.", "Statistics are already empty."),
    "reset.done": ("Статистику скинуто, копію збережено", "Statistics reset, backup saved"),
    "reset.log": ("Статистику скинуто ({n} заходів). Резервна копія: {p}", "Statistics reset ({n} runs). Backup: {p}"),
    "runs.del": ("Видалити захід №{n}", "Delete run #{n}"),
    "runs.del.t": ("Видалити захід", "Delete run"),
    "runs.del.q": ("Видалити захід №{n} ({t}) зі статистики?\n\nПеред видаленням збережеться резервна копія.",
                   "Delete run #{n} ({t}) from the statistics?\n\nA backup is saved first."),
    "runs.deleted": ("Захід №{n} видалено", "Run #{n} deleted"),
    "share.t": ("Як дати програму іншій людині", "Sharing the app"),
    "share.h": ("Короткі кроки для друга, який встановлює вперше.", "Short steps for a friend installing it."),
    "share.btn": ("Як це зробити", "How to"),
    "share.text": ("1. Надішли один файл RobRunFarmBot_Setup_<версія>.exe (Telegram, Google Drive тощо).\n"
                   "2. Людина запускає його і тисне «Встановити». Python і права адміністратора не потрібні.\n"
                   "3. Якщо Windows покаже «Windows захистив ваш ПК» — «Докладніше» → «Усе одно запустити» "
                   "(у програми немає платного цифрового підпису).\n"
                   "4. Після встановлення на Панелі буде картка «Перші кроки»: записати маршрут, зняти букви "
                   "компаса, іконку мішка, перевірити сейф і зробити пробний захід.\n\n"
                   "Свій маршрут можна передати файлом: Маршрути → Експорт, у друга — Імпорт. "
                   "Статистика і налаштування в кожного свої.",
                   "1. Send the single file RobRunFarmBot_Setup_<version>.exe (Telegram, Google Drive, etc.).\n"
                   "2. They run it and click Install. No Python or admin rights needed.\n"
                   "3. If Windows shows “Windows protected your PC”, click “More info” → “Run anyway” "
                   "(the app has no paid code-signing certificate).\n"
                   "4. After installing, the Dashboard shows a “First steps” card: record the route, capture the "
                   "compass letters and the bag icon, test the safe, do a trial run.\n\n"
                   "You can share your route as a file: Routes → Export, then Import on their PC. "
                   "Statistics and settings stay separate."),
    "ob.title": ("Перші кроки", "First steps"),
    "ob.sub": ("натисни на крок, щоб перейти", "click a step to go there"),
    "ob.hide": ("Сховати", "Hide"),
    "ob.route": ("Записати маршрут", "Record the route"),
    "ob.compass": ("Букви компаса", "Compass letters"),
    "ob.bag": ("Іконка мішка", "Bag icon"),
    "ob.safe": ("Тест сейфа", "Safe test"),
    "ob.trial": ("Пробний захід", "Trial run"),
    "ob.route.tip": ("Маршрути → «Записати маршрут»: від сейфа по всіх столах і назад", "Routes → Record route: from the safe past every table and back"),
    "ob.compass.tip": ("Налаштування → Розпізнавання → «Зняти» для кожної букви, яку використовує маршрут",
                       "Settings → Recognition → Capture each compass letter the route uses"),
    "ob.bag.tip": ("Налаштування → Розпізнавання → «Іконка мішка в BAG» → «Зняти»",
                   "Settings → Recognition → Bag icon in BAG → Capture"),
    "ob.safe.tip": ("Відкрий сейф у грі, потім Налаштування → Сейф → «Тест»",
                    "Open the safe in the game, then Settings → Safe → Test"),
    "ob.trial.tip": ("Панель: увімкни «Один захід» і натисни «Старт»", "Dashboard: turn on Single run and press Start"),
})

# ---------------------------------------------------------------- 2.1: бібліотека маршрутів, довідка, автор
T.update({
    "n.tables": (("стіл", "столи", "столів"), ("table", "tables")),
    "nav.help": ("Довідка", "Help"),
    "help.sub": ("Як почати, гарячі клавіші і відповіді на часті питання", "Getting started, hotkeys and FAQ"),
    "side.fixed": ("Маршрути сторін E/S/W перебудовано з {h} (раніше там була копія без повороту компаса)",
                   "Routes for the other sides were rebuilt from {h} (they were unrotated copies)"),
    "lib.title": ("Готові маршрути", "Route library"),
    "lib.short": ("Набір", "Set"),
    "lib.combo_tip": ("Готовий маршрут під кількість твоїх столів", "A ready route for your number of tables"),
    "lib.save": ("Зберегти поточний", "Save current"),
    "lib.save.tip": ("Зберегти поточний маршрут (усі 4 сторони) у бібліотеку", "Save the current route (all 4 sides) to the library"),
    "lib.save.q": ("Назва набору (наприклад «5 столів»). Збережуться маршрути всіх чотирьох сторін.",
                   "Name for this set (e.g. “5 tables”). Routes for all four sides are saved."),
    "lib.overwrite": ("Набір «{n}» уже є. Замінити його поточним маршрутом?", "“{n}” already exists. Replace it with the current route?"),
    "lib.saved": ("Набір «{n}» збережено", "Set “{n}” saved"),
    "lib.import.tip": ("Імпорт набору з файлу (.json)", "Import a set from a file (.json)"),
    "lib.imported": ("Набір «{n}» додано в бібліотеку", "“{n}” added to the library"),
    "lib.import_use": ("Набір «{n}» додано. Обрати його зараз?", "“{n}” was added. Use it now?"),
    "lib.st_clean": ("Зараз обрано: «{n}»", "In use: “{n}”"),
    "lib.st_mod": ("Обрано «{n}», але ти змінив кроки. Натисни «Зберегти поточний», щоб не загубити зміни.",
                   "“{n}” is in use but you changed its steps. Click “Save current” to keep the changes."),
    "lib.st_none": ("Зараз свій маршрут (не з бібліотеки). Його можна зберегти кнопкою «Зберегти поточний».",
                    "You're using your own route. Save it with “Save current”."),
    "lib.st_empty": ("Обери готовий маршрут під кількість своїх столів — або запиши свій.",
                     "Pick a ready route for your number of tables — or record your own."),
    "lib.none": ("Бібліотека порожня.", "The library is empty."),
    "lib.own": ("Свій маршрут", "Own route"),
    "lib.pick": ("— обери маршрут —", "— pick a route —"),
    "lib.draft": ("чернетка", "draft"),
    "lib.builtin": ("вбудований", "built-in"),
    "lib.mine": ("мій", "mine"),
    "lib.modified": ("змінено", "modified"),
    "lib.tables_tip": ("Скільки столів збирає цей маршрут", "How many tables this route harvests"),
    "lib.use": ("Обрати", "Use"),
    "lib.active": ("Обрано", "In use"),
    "lib.more": ("Ще: експорт, видалення", "More: export, delete"),
    "lib.export": ("Експорт у файл", "Export to file"),
    "lib.exported": ("Файл набору збережено", "Set file saved"),
    "lib.delete": ("Видалити набір", "Delete set"),
    "lib.delete.q": ("Видалити набір «{n}» з бібліотеки?", "Delete “{n}” from the library?"),
    "lib.use_t": ("Обрати маршрут", "Use route"),
    "lib.use_q": ("Поточні маршрути всіх сторін буде замінено набором «{n}».\n\n"
                  "Копію поточних я збережу в папку backups.",
                  "Current routes for all sides will be replaced with “{n}”.\n\nA copy is saved to the backups folder."),
    "lib.backup": ("Копія попередніх маршрутів: {p}", "Previous routes backed up: {p}"),
    "lib.applied": ("Обрано маршрут «{n}» ({t} ст.)", "Using route “{n}” ({t} tables)"),
    "ob.route": ("Обрати маршрут", "Choose a route"),
    "ob.route.tip": ("Маршрути → «Готові маршрути»: обери набір під кількість своїх столів (або запиши свій)",
                     "Routes → Route library: pick a set for your number of tables (or record your own)"),
    "about.built": ("збірка {d}", "built {d}"),
    "about.author": ("Автор", "Author"),
    "about.author.h": ("Програму створено в грудні 2026.", "Made in December 2026."),
    "about.me": ("Твоє ім'я для маршрутів", "Your name on routes"),
    "about.me.h": ("Підписує набори, які ти зберігаєш у бібліотеку.", "Signs the sets you save to the library."),
    "about.me.ph": ("напр. Vito", "e.g. Vito"),
    "help.start": ("Як почати", "Getting started"),
    "help.s1": ("Обери маршрут", "Choose a route"),
    "help.s1.t": ("Маршрути → «Готові маршрути»: набір під кількість твоїх столів. Чернетки на 5–1 стіл ходять "
                  "повним шляхом і збирають лише перші столи. Свій маршрут можна записати кнопкою «Записати маршрут».",
                  "Routes → Route library: a set for your number of tables. Drafts for 5–1 walk the full path and "
                  "harvest only the first tables. You can also record your own."),
    "help.s2": ("Вибери сторону будинку", "Pick the house side"),
    "help.s2.t": ("N / E / S / W — куди дивиться камера, коли стоїш обличчям до сейфа. Перевір по компасу вгорі екрана.",
                  "N / E / S / W — where the camera faces when you stand facing the safe. Check the compass at the top."),
    "help.s3": ("Перевір розпізнавання", "Check recognition"),
    "help.s3.t": ("Налаштування → Розпізнавання: якщо в тебе інша роздільна здатність, зніми заново букви компаса й "
                  "іконку мішка. Відкрий сейф у грі і натисни Сейф → «Тест».",
                  "Settings → Recognition: on a different resolution, recapture the compass letters and the bag icon. "
                  "Open the safe in the game and press Safe → Test."),
    "help.s4": ("Пробний захід", "Trial run"),
    "help.s4.t": ("Стань перед сейфом, на Панелі увімкни «Один захід», перейди в гру і натисни F6.",
                  "Stand facing the safe, turn on Single run, switch to the game and press F6."),
    "help.s5": ("Запусти і йди", "Start and walk away"),
    "help.s5.t": ("Вимкни «Один захід» і натисни F6. Бот сам чекає, поки виросте, збирає і складає в сейф; "
                  "якщо згорнеш гру — стане на паузу.",
                  "Turn off Single run and press F6. The bot waits for the plants, harvests and stores the bags; "
                  "it pauses when the game isn't focused."),
    "help.keys": ("Гарячі клавіші", "Hotkeys"),
    "help.k.f6": ("старт / пауза (працює з гри)", "start / pause (works in game)"),
    "help.k.f10": ("стоп", "stop"),
    "help.k.pages": ("сторінки програми", "app pages"),
    "help.k.del": ("видалити крок маршруту", "delete a route step"),
    "help.faq": ("Часті питання", "FAQ"),
    "help.q1": ("Гра не реагує на бота", "The game ignores the bot"),
    "help.a1": ("Запусти програму від імені адміністратора (правий клік по ярлику). Гра має бути у фокусі.",
                "Run the app as administrator (right-click the shortcut). Keep the game focused."),
    "help.q2": ("Бот не доходить до столу", "The bot doesn't reach a table"),
    "help.a2": ("Сторінка «Столи» покаже, який стіл часто «не знайдено». На «Маршрутах» двічі клікни по кроку «Рух» "
                "перед ним і зміни секунди на 0.05–0.1.",
                "The Tables page shows which table is often missed. On Routes, double-click the Move step before it "
                "and change the seconds by 0.05–0.1."),
    "help.q3": ("Камера крутиться не туди", "The camera turns the wrong way"),
    "help.a3": ("Перевір сторону будинку (N/E/S/W) і зніми букви компаса заново. «Перевірити компас» у Налаштуваннях "
                "покаже, які букви бот бачить.",
                "Check the house side and recapture the compass letters. “Test compass” in Settings shows what the bot sees."),
    "help.q4": ("Сейф не відкрився / мішки не перекладаються", "The safe didn't open / bags don't move"),
    "help.a4": ("Стань ближче до сейфа в кінці маршруту. Перевір «Тест» сейфа. Якщо мішків не видно — зніми «Іконку "
                "мішка в BAG» заново.",
                "Stand closer to the safe at the end of the route. Try the safe Test. If bags aren't seen, recapture "
                "the bag icon."),
    "help.q5": ("Сума в статистиці «≈»", "Totals show “≈”"),
    "help.a5": ("Бот не прочитав лічильник сейфа і порахував за цінами мішків. Ціни можна виправити в Налаштуваннях.",
                "The safe counter wasn't read, so the total uses bag prices. You can fix prices in Settings."),
    "help.q6": ("Як додати свій маршрут на 5 / 4 / 3 столи", "How to add my own 5 / 4 / 3 table route"),
    "help.a6": ("Запиши маршрут, на «Маршрутах» натисни «Зберегти поточний» і дай назву, напр. «5 столів». "
                "Свій набір замінить вбудовану чернетку з такою ж кількістю столів.",
                "Record the route, click “Save current” on Routes and name it, e.g. “5 tables”. Your set replaces "
                "the built-in draft with the same table count."),
    "help.q7": ("Як поділитися маршрутом", "How to share a route"),
    "help.a7": ("У «Готових маршрутах» біля набору ⋯ → «Експорт у файл». Друг додає файл кнопкою імпорту.",
                "In the Route library, ⋯ → Export to file next to the set. A friend adds it with the import button."),
    "help.q8": ("Де мої дані", "Where my data lives"),
    "help.a8": ("Маршрути, налаштування, статистика і копії — у %APPDATA%\\RobRunFarmBot. Оновлення програми їх не чіпає.",
                "Routes, settings, statistics and backups are in %APPDATA%\\RobRunFarmBot. Updates never touch them."),
    "help.about": ("Бот для ферми в ROB RUN: ходить по столах, збирає, складає мішки в сейф і рахує заробіток. "
                   "Користуйся на свій ризик — правила гри можуть забороняти ботів.",
                   "A farm bot for ROB RUN: walks the tables, harvests, stores bags in the safe and counts earnings. "
                   "Use at your own risk — the game's rules may forbid bots."),
})

T.update({
    "side.line": ("{h}: {t}", "{h}: {t}"),
    "a.clear_all": ("Очистити весь маршрут цієї сторони", "Clear this side's whole route"),
})

# ---- розумний режим (3.0)
T.update({
    "sm.table_n": ("Стіл {n}", "Table {n}"),
    "sm.no_compass": ("Не бачу компаса вгорі екрана — розумний режим без нього не працює",
                      "Can't see the compass at the top of the screen — smart mode needs it"),
    "sm.start_not_safe": ("Біля прицілу немає меню LARGE SAFE. Стань перед сейфом, щоб бот знав, куди повертатись",
                          "No LARGE SAFE menu near the crosshair. Stand in front of the safe so the bot knows where to return"),
    "sm.seen": ("Огляд: дозрілих столів видно — {n}", "Scan: ready tables in sight — {n}"),
    "sm.harvest_unsure": ("  {n}: пункт Harvest не зник — можливо, не зібрано", "  {n}: Harvest is still there — maybe not harvested"),
    "sm.fail": ("  Не дійшов до столу: {r}", "  Couldn't reach a table: {r}"),
    "sm.r_lost": ("іконка зникла з виду", "the icon went out of sight"),
    "sm.r_stuck": ("персонаж уперся і не зміг обійти", "the character got stuck"),
    "sm.home": ("Назад до сейфа ({n} відрізків шляху)", "Back to the safe ({n} path segments)"),
    "sm.no_safe": ("Не знайшов сейф після повернення — мішки залишились у сумці", "Couldn't find the safe after returning — bags stay in the bag"),
    "sm.nothing": ("Дозрілих столів не видно", "No ready tables in sight"),
    "sm.step_scan": ("Оглядаю кімнату", "Scanning the room"),
    "sm.step_go": ("Іду до дозрілого столу", "Walking to a ready table"),
    "sm.step_home": ("Несу мішки до сейфа", "Carrying bags to the safe"),
    "sm.step_peek": ("Дивлюсь, чи щось дозріло", "Checking if anything is ready"),
    "sm.peek": ("Перевірка з сейфа: дозрілих — {n}", "Check from the safe: ready — {n}"),
    "sm.watch": ("Дозрілих нема — перевірю ще раз через {m} хв", "Nothing ready — checking again in {m} min"),
})

T.update({
    "sm.started": ("Розумний режим: бот сам шукає дозрілі столи. Старт — стоячи перед сейфом",
                   "Smart mode: the bot finds ready tables itself. Start standing in front of the safe"),
    "sm.step_wait": ("Чекаю, поки дозріє", "Waiting for plants to grow"),
})

T.update({
    "mode.l": ("Режим", "Mode"),
    "mode.route": ("Маршрут", "Route"),
    "mode.smart": ("Розумний", "Smart"),
    "mode.smart.h": ("Сам шукає дозрілі столи за іконками над ними, йде, збирає і несе в сейф · бета",
                     "Finds ready tables by the icons above them, walks over, harvests and stores · beta"),
    "mode.t": ("Режим роботи", "Mode"),
    "mode.busy": ("Зупини бота (F10), щоб змінити режим.", "Stop the bot (F10) to change the mode."),
    "mode.set": ("Режим: {m}", "Mode: {m}"),
    "sec.smart": ("Розумний режим", "Smart mode"),
    "smart.h": ("Бот бачить іконки над столами: листок з галочкою — дозрів, з годинником — росте. Напрямок "
                "бере з компаса вгорі, а чутливість миші і кут огляду вивчає сам під час роботи. Старт — "
                "стоячи перед сейфом, як і в режимі маршруту.",
                "The bot sees the icons above tables: a leaf with a check is ready, with a clock — growing. It reads "
                "the direction from the compass at the top and learns mouse sensitivity and field of view while "
                "working. Start standing in front of the safe, same as in route mode."),
    "f.tcount": ("Скільки столів у кімнаті", "Tables in the room"),
    "f.tcount.h": ("Для назв столів у статистиці", "Used to name tables in the stats"),
    "f.watch": ("Перевіряти кожні, хв", "Check every, min"),
    "f.watch.h": ("Як часто між заходами дивитись з сейфа, чи щось дозріло",
                  "How often to look from the safe whether anything is ready"),
    "f.frames": ("Зберігати кадри", "Save frames"),
    "f.frames.h": ("Останні 120 кадрів з позначками — щоб розібратись, якщо бот помилився",
                   "Last 120 annotated frames — to see what went wrong"),
    "btn.vision": ("Перевірити зір", "Test vision"),
    "btn.frames": ("Кадри", "Frames"),
    "btn.smart_reset": ("Скинути вивчене", "Reset learned"),
    "smart.reset.t": ("Скинути вивчене", "Reset learned values"),
    "smart.reset.q": ("Бот забуде чутливість миші, кут огляду і де стоять столи, і вивчить їх заново. Продовжити?",
                      "The bot will forget mouse sensitivity, field of view and table positions and learn them again. Continue?"),
    "smart.reset.done": ("Вивчене скинуто", "Learned values reset"),
    "vis.t": ("Що бачить бот", "What the bot sees"),
    "vis.res": ("Зір: дозрілих {r}, ростуть {g} · компас {h} · меню біля прицілу: {m}",
                "Vision: ready {r}, growing {g} · compass {h} · menu near crosshair: {m}"),
    "vis.no_hd": ("не прочитано", "not read"),
    "vis.menu_table": ("стіл", "table"),
    "vis.menu_safe": ("сейф", "safe"),
    "vis.legend": ("Зелена рамка — дозрілий стіл, помаранчева — ще росте. Якщо дозріла іконка без рамки — надішли "
                   "цей кадр (Налаштування → Розумний режим → Кадри).",
                   "Green box — ready table, orange — still growing. If a ready icon has no box, send this frame "
                   "(Settings → Smart mode → Frames)."),
    "vis.err": ("Перевірка зору: помилка {e}", "Vision test: error {e}"),
    "help.q9": ("Що таке розумний режим", "What is smart mode"),
    "help.a9": ("Замість записаного маршруту бот сам дивиться на іконки над столами, йде до дозрілих, збирає і "
                "повертається тим самим шляхом до сейфа. Перемикач — на Панелі. Перед першим запуском: "
                "Налаштування → Розумний режим → «Перевірити зір».",
                "Instead of a recorded route the bot watches the icons above tables, walks to ready ones, harvests "
                "and returns the same way to the safe. Switch it on the Dashboard. Before the first run: "
                "Settings → Smart mode → “Test vision”."),
    "help.q10": ("Розумний режим помиляється", "Smart mode makes mistakes"),
    "help.a10": ("Це бета: він вперше бачить твою кімнату. Перші заходи роби з «Один захід» і поруч. Якщо застряг — "
                 "F10, і відкрий «Кадри»: там видно, що бот бачив. Режим «Маршрут» нікуди не дівся.",
                 "It's a beta that sees your room for the first time. Do the first runs with “One run” while watching. "
                 "If it gets stuck press F10 and open “Frames” to see what it saw. Route mode is still there."),
})

# ---- 3.1: сейф і шафа, повернення по «фото місця»
T.update({
    "st.safe": ("Сейф", "Safe"),
    "st.wardrobe": ("Шафа", "Wardrobe"),
    "st.storage": ("Сховище", "Storage"),
    "st.nightstand": ("Тумба", "Nightstand"),
    "e.store": ("{s}: складаю мішки", "{s}: storing bags"),
    "e.safe_closed": ("  сховище не відкрилось: бот, мабуть, не дійшов до нього. Мішки лишились у BAG",
                      "  the storage did not open: the bot probably didn't reach it. Bags stay in the BAG"),
    "e.safe_full": ("  мішок не перекидається — можливо, сховище повне", "  bag won't move — the storage may be full"),
    "sm.start_not_safe": ("Біля прицілу немає меню сейфа чи шафи. Стань перед сховищем, щоб бот знав, куди нести мішки",
                          "No safe or wardrobe menu near the crosshair. Stand in front of the storage so the bot knows where to bring bags"),
    "sm.started": ("Розумний режим: бот сам шукає дозрілі столи і несе мішки в сейф або шафу",
                   "Smart mode: the bot finds ready tables itself and brings bags to the safe or wardrobe"),
    "sm.new_storage": ("Нове сховище: {s} — запам'ятав", "New storage: {s} — remembered"),
    "sm.lm_saved": ("Зробив «фото місця» біля: {s} — тепер можна стартувати будь-де в кімнаті",
                    "Took a «place photo» at: {s} — now you can start anywhere in the room"),
    "sm.lm_fail": ("Не вдалось зробити «фото місця» біля: {s} (замало деталей на кадрі)",
                   "Couldn't take a «place photo» at: {s} (too few details in the frame)"),
    "sm.lm_lost": ("Не бачу місця біля: {s} — шукаю біля стіни", "Can't see the place at: {s} — searching along the wall"),
    "sm.find_storage": ("Шукаю по фото: {s}", "Looking for: {s} by photo"),
    "sm.try_other": ("Несу мішки в інше сховище: {s}", "Taking bags to another storage: {s}"),
    "sm.home_s": ("Назад до: {s} ({n} відрізків шляху)", "Back to: {s} ({n} path segments)"),
    "sm.step_home_s": ("Несу мішки: {s}", "Carrying bags: {s}"),
    "sm.no_storage": ("Не знайшов: {s} — мішки залишились у сумці, донесу наступного заходу",
                      "Couldn't find: {s} — bags stay in the bag, will bring them next run"),
    "sm.peek": ("Перевірка: дозрілих — {n}", "Check: ready — {n}"),
    "vis.menu_storage": ("сховище", "storage"),
    "mode.smart.h": ("Сам шукає дозрілі столи за іконками над ними, йде, збирає і несе в сейф або шафу",
                     "Finds ready tables by the icons above them, walks over, harvests and stores in the safe or wardrobe"),
    "smart.h": ("Бот бачить іконки над столами: листок з галочкою — дозрів, з годинником — росте. Напрямок бере з "
                "компаса вгорі. Перший старт — стоячи перед сейфом або шафою: бот зробить «фото місця» і далі "
                "знаходитиме сховище сам, навіть якщо стартувати деінде в кімнаті. Знає кілька сховищ: якщо одне "
                "повне — несе в інше.",
                "The bot sees the icons above tables: a leaf with a check is ready, with a clock — growing. It reads the "
                "direction from the compass at the top. First start — standing in front of the safe or wardrobe: the bot "
                "takes a «place photo» and will then find the storage itself, even if you start elsewhere in the room. "
                "It knows several storages: if one is full, it uses another."),
    "smart.reset.q": ("Бот забуде чутливість миші, кут огляду, столи, сховища і їхні «фото місця» і вивчить заново. Продовжити?",
                      "The bot will forget mouse sensitivity, field of view, tables, storages and their place photos and learn them again. Continue?"),
})
T.update({
    "sm.retry_home": ("Не дійшов до: {s} — відходжу від стіни і шукаю ще раз", "Didn't reach: {s} — stepping away from the wall and searching again"),
})
T.update({
    "sts.none": ("Сховищ ще не знає. Перший старт — стоячи перед сейфом або шафою.",
                 "No storage known yet. First start — standing in front of the safe or wardrobe."),
    "sts.list": ("Знає сховища: {s}", "Known storages: {s}"),
    "sts.photo": ("є фото місця", "place photo saved"),
})
T.update({
    "help.a9": ("Замість записаного маршруту бот сам дивиться на іконки над столами, йде до дозрілих, збирає і несе "
                "мішки в сейф або шафу. Перший старт — перед сховищем: бот зробить «фото місця» і далі знаходитиме "
                "його сам, навіть якщо стартувати деінде в кімнаті. Перемикач — на Панелі. Перед першим запуском: "
                "Налаштування → Розумний режим → «Перевірити зір».",
                "Instead of a recorded route the bot watches the icons above tables, walks to ready ones, harvests and "
                "brings bags to the safe or wardrobe. First start — in front of the storage: the bot takes a «place "
                "photo» and will then find it itself, even if you start elsewhere in the room. Switch it on the "
                "Dashboard. Before the first run: Settings → Smart mode → “Test vision”."),
    "help.a10": ("Перші заходи роби з «Один захід» і поруч. Якщо застряг — F10, і відкрий «Кадри»: там видно, що бот "
                 "бачив. Якщо переїхав у інший будинок або переставив сейф — «Скинути вивчене», щоб бот зробив нові "
                 "фото місця. Режим «Маршрут» нікуди не дівся.",
                 "Do the first runs with “One run” while watching. If it gets stuck press F10 and open “Frames” to see "
                 "what it saw. If you moved house or moved the safe — “Reset learned” so the bot takes new place "
                 "photos. Route mode is still there."),
})
T.update({
    "sm.lm_renew": ("Місце біля «{s}» виглядає інакше, ніж на фото — роблю нові фото", "The place at «{s}» looks different from the photo — taking new photos"),
})

# ---- 3.2: розвідка кімнати
T.update({
    "sm.survey_start": ("Розвідка кімнати: обійду всі столи і сховища, щоб скласти карту",
                        "Room survey: visiting every table and storage to build a map"),
    "sm.step_survey": ("Розвідка кімнати", "Surveying the room"),
    "sm.found_table": ("  {n}: знайдено (ще росте)", "  {n}: found (still growing)"),
    "sm.found_storage": ("  Знайдено сховище: {s}", "  Found storage: {s}"),
    "sm.survey_done": ("Розвідка готова: столів — {n}, сховища: {s}", "Survey done: tables — {n}, storages: {s}"),
    "sm.no_icons": ("Над столами не видно іконок — бот обходитиме всі столи за таймером росту",
                    "No icons above the tables — the bot will visit every table on the grow timer"),
    "sm.watch_timer": ("Наступний обхід столів через {m} хв", "Next round of the tables in {m} min"),
    "btn.survey": ("Розвідати кімнату", "Survey the room"),
    "survey.req": ("Наступний старт почнеться з розвідки кімнати", "The next start will begin with a room survey"),
    "survey.done_t": ("Розвідку завершено", "Survey finished"),
    "survey.done": ("Столів знайдено: {n}. Сховища: {s}.", "Tables found: {n}. Storages: {s}."),
    "sts.map": ("Карта кімнати: столів — {n}, розвідано {d}", "Room map: {n} tables, surveyed {d}"),
    "sts.nomap": ("Карти кімнати ще нема — перший старт почнеться з розвідки (бот обійде всі столи)",
                  "No room map yet — the first start begins with a survey (the bot visits every table)"),
})
T.update({
    "sm.survey_need_home": ("Для розвідки кімнати стань перед сейфом або шафою і запусти ще раз",
                            "To survey the room, stand in front of the safe or wardrobe and start again"),
    "sm.survey_none": ("Розвідка не знайшла жодного столу — спробую ще раз наступного заходу",
                       "The survey found no tables — will try again next round"),
    "sm.survey_roam": ("Розвідка: сховища біля прицілу нема — обходжу кімнату, щоб знайти сейф чи шафу і столи",
                       "Survey: no storage at the crosshair — walking the room to find the safe or wardrobe and the tables"),
    "sm.roam_found": ("Знайшов сховище: {s}. Тепер повна розвідка від нього",
                      "Found storage: {s}. Now a full survey from it"),
    "sm.roam_none": ("Сейф чи шафу не знайшов. Стань перед ним і запусти ще раз",
                     "Couldn't find the safe or wardrobe. Stand in front of it and start again"),
    "upd.t": ("Оновлення", "Updates"),
    "upd.check": ("Перевірити оновлення", "Check for updates"),
    "upd.auto": ("Перевіряти при запуску", "Check on startup"),
    "upd.auto.h": ("Програма сама дізнається про нову версію на GitHub і запропонує її поставити",
                   "The app checks GitHub for a new version and offers to install it"),
    "upd.norepo": ("Оновлення через GitHub ще не налаштовані в цій збірці",
                   "GitHub updates aren't set up in this build"),
    "upd.repo": ("Джерело оновлень: github.com/{r}", "Update source: github.com/{r}"),
    "upd.checking": ("Перевіряю оновлення…", "Checking for updates…"),
    "upd.latest": ("У тебе остання версія ({v})", "You have the latest version ({v})"),
    "upd.avail": ("Доступна нова версія {v}", "New version {v} is available"),
    "upd.noasset": ("Версія {v} вийшла, але в релізі нема інсталятора. Спробуй пізніше.",
                    "Version {v} is out, but the release has no installer yet. Try later."),
    "upd.ask": ("Вийшла версія {v} (у тебе {c}). Встановити зараз? Програма закриється, оновиться і відкриється знову. "
                "Маршрути, налаштування і статистика збережуться.",
                "Version {v} is out (you have {c}). Install now? The app will close, update and reopen. "
                "Routes, settings and stats are kept."),
    "upd.skip": ("Пропустити версію", "Skip this version"),
    "upd.later": ("Пізніше", "Later"),
    "upd.now": ("Оновити", "Update"),
    "upd.busy": ("Бот зараз працює. Зупинити його і оновитись?", "The bot is running. Stop it and update?"),
    "upd.dl": ("Завантажую оновлення… {p}%", "Downloading update… {p}%"),
    "upd.install": ("Встановлюю оновлення…", "Installing the update…"),
    "upd.err": ("Не вдалось перевірити чи завантажити оновлення: {e}", "Couldn't check or download the update: {e}"),
    "upd.dev": ("Інсталятор завантажено: {p}", "Installer downloaded: {p}"),
    "sm.icons_near": ("Здалеку іконок не видно — обходжу всі столи, щоб перевірити зблизька",
                      "No icons visible from afar — visiting every table to check up close"),
})
T.update({
    "f.tcount.h": ("Бот рахує сам під час розвідки кімнати. Помилився — виправ тут",
                   "The bot counts them itself during the room survey. Wrong? Fix it here"),
})

T.update({
    "mode.smart.h2": ("Від шафи по рядах: {n} столів, кожен перевіряє і збирає, повторює проходи, поки не збере все",
                      "From the wardrobe row by row: {n} tables, checks and harvests each, repeats passes until all are done"),
    "rf.h": ("Бот стає перед шафою або сейфом, за компасом визначає, куди повернутий будинок, і йде по рядах "
             "перевіреним маршрутом. Біля кожного столу читає меню: є Harvest — збирає і перевіряє, що зібралось. "
             "Мішки складає в шафу. Якщо не всі столи зібрані — ще прохід через «Перевірити знову» (розділ «Цикл»), "
             "скільки треба. Усе зібрано — контрольний прохід через кілька хвилин, далі чекає наступного збору. "
             "Старт — стоячи перед шафою, щоб було видно її меню.",
             "The bot stands at the wardrobe or safe, reads the compass to see which way the house faces, and walks "
             "the rows on a proven route. At each table it reads the menu: Harvest → harvests and checks it worked. "
             "Bags go to the wardrobe. If not every table is done — another pass after «Check again» (Cycle "
             "section), as many as needed. All done — a control pass a few minutes later, then it waits for the "
             "next harvest. Start facing the wardrobe so its menu is visible."),
    "rf.info": ("Сторона будинку: {s} · {n} столів · маршрут: {r}{m}", "House side: {s} · {n} tables · route: {r}{m}"),
    "rf.side_auto": ("визначиться на старті", "found at start"),
    "rf.src.own": ("твій записаний", "your recorded one"),
    "rf.src.preset": ("«6 столів» з бібліотеки", "«6 tables» from the library"),
    "rf.src.none": ("немає", "none"),
    "rf.mirror": (" · дзеркально", " · mirrored"),
    "f.mirror": ("Перший ряд праворуч", "First row on the right"),
    "f.mirror.h": ("Увімкни, якщо, стоячи спиною до шафи, перший ряд столів у тебе праворуч, а не ліворуч.",
                   "Turn on if, with your back to the wardrobe, the first row of tables is on the right, not the left."),
    "f.confirm": ("Контрольний прохід через, хв", "Control pass after, min"),
    "f.confirm.h": ("Після того як усі столи зібрані — ще один прохід, щоб точно нічого не лишилось.",
                    "After every table is harvested — one more pass to be sure nothing is left."),
    "btn.rf_reset": ("Скинути прогрес", "Reset progress"),
    "rf.reset.t": ("Скинути прогрес", "Reset progress"),
    "rf.reset.q": ("Бот забуде, які столи вже зібрав у цьому рості, і сторону будинку. Маршрути не зміняться.",
                   "The bot forgets which tables it already harvested this growth and the house side. Routes stay."),
    "rf.no_storage": ("Не бачу шафи чи сейфа перед собою. Стань перед ними (щоб було видно меню Open) і запусти знову.",
                      "No wardrobe or safe in front. Stand facing it (so the Open menu shows) and start again."),
    "rf.stopped": ("Бот зупинився, щоб не блукати.", "The bot stopped instead of wandering."),
    "rf.no_route": ("Немає маршруту для цієї сторони будинку.", "No route for this side of the house."),
    "rf.begin": ("Будинок: {s} · {n} столів · маршрут {r}{m}", "House: {s} · {n} tables · route {r}{m}"),
    "rf.step_table": ("Перевіряю: {n}", "Checking: {n}"),
    "rf.miss": ("{n}: столу не видно (раз {k})", "{n}: table not visible (time {k})"),
    "rf.fail": ("{n}: натиснув збір, але Harvest не зник — спробую наступним проходом",
                "{n}: pressed harvest but Harvest is still there — will retry next pass"),
    "rf.no_bags": ("Нічого не зібрано — шафу не відкриваю", "Nothing harvested — not opening the wardrobe"),
    "rf.storage_lost": ("Не бачу шафи — мішки лишаю в рюкзаку, складу наступним проходом",
                        "Can't see the wardrobe — keeping the bags, will store them next pass"),
    "rf.dep_full": ("Шафа повна — мішки лишились у рюкзаку", "The wardrobe is full — bags stay in the bag"),
    "rf.dep_closed": ("Шафа не відкрилась — спробую наступним проходом", "The wardrobe didn't open — will retry next pass"),
    "rf.lost": ("{t}: не видно {k} проходи поспіль — перевір маршрут (рахую як зібраний, щоб не ходити без кінця)",
                "{t}: not seen {k} passes in a row — check the route (counted as done so the bot doesn't loop forever)"),
    "rf.why_pending": ("Ще не зібрано ({n}): {t} — ще один прохід", "Not harvested yet ({n}): {t} — another pass"),
    "rf.why_confirm": ("Усі столи зібрано — контрольний прохід", "All tables harvested — control pass"),
    "rf.why_grow": ("Усе зібрано й перевірено — чекаю наступного збору", "All harvested and checked — waiting for the next harvest"),
    "rf.why_carry": ("Мішки ще в рюкзаку — спробую скласти", "Bags still in the bag — will try to store them"),
    "rf.next": ("Наступний прохід через {m} хв: {w}", "Next pass in {m} min: {w}"),
})
T.update({
    "sm.started": ("Розумний режим: від шафи по рядах, кожен стіл з перевіркою; проходи — поки не зібрано все",
                   "Smart mode: from the wardrobe row by row, every table checked; passes until everything is harvested"),
})

T.update({
    "sm.started": ("Розумний режим: обраний маршрут по рядах, кожен стіл з перевіркою; проходи — поки не зібрано все",
                   "Smart mode: the chosen route row by row, every table checked; passes until everything is harvested"),
    "mode.smart.h2": ("Іде обраним маршрутом ({n} ст.) по рядах. Перевіряє кожен стіл, повторює проходи, поки не "
                      "збере все, потім контрольний прохід.",
                      "Walks the chosen route ({n} tables) row by row. Checks every table, repeats passes until "
                      "everything is harvested, then a control pass."),
    "rf.begin2": ("Маршрут {s} · {n} столів · по черзі, ряд за рядом", "Route {s} · {n} tables · in order, row by row"),
    "rf.no_route2": ("Маршрут {h} не готовий: потрібні столи і крок «Шафа/Сейф». Обери або запиши маршрут на сторінці "
                     "«Маршрути».", "Route {h} is not ready: it needs tables and a Storage step. Pick or record a "
                     "route on the Routes page."),
    "rf.h2": ("Бот іде обраним маршрутом (сторінка «Маршрути», сторона N/E/S/W) — тим самим, що й у режимі «Маршрут». "
              "Біля кожного столу перевіряє, що Harvest зник; мішки складає, лише якщо щось зібрав. Не всі столи "
              "дозріли — ще прохід через «Перевірити знову». Усе зібрано — контрольний прохід, потім чекає збору.",
              "The bot walks the chosen route (Routes page, side N/E/S/W) — the same one as in Route mode. At each "
              "table it checks that Harvest is gone; it stores bags only if it harvested something. Not all tables "
              "ripe — another pass after “Check again”. Everything harvested — a control pass, then it waits."),
    "rf.info2": ("Маршрут {s}: {n} столів", "Route {s}: {n} tables"),
    "e.harvest_again": ("  {n}: Harvest ще видно — натискаю ще раз", "  {n}: Harvest still visible — pressing again"),
    "e.compass_deg_lost": ("  Компас: не прочитав градуси (ціль {d}). Перевір: Налаштування → Розпізнавання → «Тест компаса»",
                           "  Compass: could not read degrees (target {d}). Check: Settings → Recognition → “Compass test”"),
    "e.cam_deg_ok": ("    камера на {d} (зараз {h}°)", "    camera at {d} (now {h}°)"),
    "e.cam_deg_far": ("    камера: ціль {d}, вийшло {h}°", "    camera: target {d}, got {h}°"),
    "compass.deg": ("градуси (OCR): {d}", "degrees (OCR): {d}"),
    "compass.deg_none": ("градуси (OCR): не прочитано", "degrees (OCR): not read"),
    "step.align": ("Камера на {h} (компас)", "Camera to {h} (compass)"),
    "st.align_tip": ("Буква N, NE, E, SE, S, SW, W, NW або число градусів 0–359 (наприклад 15 або 300)",
                     "Letter N, NE, E, SE, S, SW, W, NW or degrees 0–359 (e.g. 15 or 300)"),
    "rec.no_compass": ("Компас не розпізнано (ні букв, ні цифр). Перевір «Тест компаса» в Налаштуваннях",
                       "Compass not recognised (no letters, no numbers). Check “Compass test” in Settings"),
    # ---- маршрути
    "rt.title": ("Маршрут", "Route"),
    "rt.new": ("Новий маршрут", "New route"),
    "rt.new.tip": ("Створити порожній маршрут з назвою; старі маршрути не змінюються",
                   "Create an empty named route; your other routes stay as they are"),
    "rt.new.q": ("Назва нового маршруту (наприклад «Мій дім, 6 столів»).",
                 "Name of the new route (e.g. “My house, 6 tables”)."),
    "rt.new.default": ("Мій маршрут {n}", "My route {n}"),
    "rt.created": ("Створено маршрут «{n}»", "Route “{n}” created"),
    "rt.rec.q": ("Куди записати?\n\n«Новий маршрут» — окремий маршрут з цією назвою, інші не зміняться.\n"
                 "«Дописати» — кроки додаються в кінець поточного маршруту {h}.\n\nПісля вибору у тебе 5 секунд: "
                 "перейди в гру і стань біля шафи/сейфа. W A S D — рух (будь-яка розкладка), Shift, F5 — камера по "
                 "компасу, F8 — стіл, F9 — шафа/сейф, F12 — кінець.",
                 "Where to record?\n\n“New route” — a separate route with this name, others stay as they are.\n"
                 "“Append” — steps are added to the end of the current route {h}.\n\nAfter that you have 5 seconds: "
                 "switch to the game and stand at the storage. W A S D — move (any keyboard layout), Shift, F5 — camera "
                 "by compass, F8 — table, F9 — storage, F12 — finish."),
    "rt.rec.new": ("Новий маршрут", "New route"),
    "rt.rec.append": ("Дописати", "Append"),
    "rt.copy_made": ("Вбудований маршрут не змінюється — створено твою копію «{n}», зміни зберігаються в неї",
                     "Built-in routes stay unchanged — your copy “{n}” was created and changes are saved there"),
    "rt.copy_name": ("{n} (моя копія)", "{n} (my copy)"),
    "rt.autosave": ("Зміни зберігаються автоматично", "Changes are saved automatically"),
    "rt.sort": ("Сортування", "Sort"),
    "rt.sort.recent": ("Нові", "Recent"),
    "rt.sort.name": ("Назва", "Name"),
    "rt.sort.tables": ("Столи", "Tables"),
    "rt.rename": ("Перейменувати", "Rename"),
    "rt.rename.q": ("Нова назва маршруту", "New route name"),
    "rt.duplicate": ("Дублювати", "Duplicate"),
    "rt.renamed": ("Маршрут перейменовано: «{n}»", "Route renamed: “{n}”"),
    "rt.duplicated": ("Створено копію «{n}»", "Copy “{n}” created"),
    "rt.empty_side": ("Сторона {h} порожня. Запиши маршрут (кнопка «Записати») або додай кроки кнопками вище.",
                      "Side {h} is empty. Record a route (“Record”) or add steps with the buttons above."),
    "rt.updated": ("змінено {d}", "edited {d}"),
    "lib.title": ("Мої маршрути", "My routes"),
    "lib.save": ("Зберегти як…", "Save as…"),
    "lib.save.tip": ("Зберегти поточний маршрут (усі 4 сторони) під новою назвою", "Save the current route (all 4 sides) under a new name"),
    "lib.more": ("Ще: перейменувати, дублювати, експорт, видалити", "More: rename, duplicate, export, delete"),
    "lib.delete": ("Видалити маршрут", "Delete route"),
    "lib.delete.q": ("Видалити маршрут «{n}»? Це не можна скасувати.", "Delete route “{n}”? This cannot be undone."),
    "lib.st_clean": ("Активний: «{n}»", "Active: “{n}”"),
    "lib.st_mod": ("Активний: «{n}»", "Active: “{n}”"),
    "lib.st_none": ("Зараз маршрут без назви. Збережи його кнопкою «Зберегти як…».",
                    "The current route has no name. Save it with “Save as…”."),
    "lib.st_empty": ("Обери маршрут зі списку або створи новий.", "Pick a route from the list or create a new one."),
})

T.update({
    "a.door_open": ("Відкрити двері", "Open door"),
    "a.door_close": ("Закрити двері", "Close door"),
    "type.door": ("Двері", "Door"),
    "door.open": ("Відкрити", "Open"),
    "door.close": ("Закрити", "Close"),
    "step.door_open": ("Двері: відкрити ({k})", "Door: open ({k})"),
    "step.door_close": ("Двері: закрити ({k})", "Door: close ({k})"),
    "k.f3": ("двері відкрити", "door open"),
    "k.f4": ("двері закрити", "door close"),
    "rt.empty_short": ("маршрут порожній", "route is empty"),
    "rt.tables_tip": ("Скільки столів в активному маршруті", "Tables in the active route"),
})

T.update({
    "e.storage_aimed": ("    сховище знайдено: камера {d}° вниз, {s}° вбік, крок {f} с", "    storage found: camera {d}° down, {s}° sideways, step {f} s"),
    "e.storage_not_found": ("    меню сховища не видно навіть з нахилом камери — пробую відкрити як є",
                            "    storage menu not visible even with camera tilt — trying to open as is"),
    "tp.reset": ("Скинути дані столів", "Reset table data"),
    "tp.reset.t": ("Скинути дані столів", "Reset table data"),
    "tp.reset.q": ("Стерти історію і таймери всіх столів (зібрано / росте / не знайдено, коли востаннє зібрано)?\n\n"
                   "Гроші, мішки і заходи в статистиці залишаться. Перед скиданням зберігається копія.",
                   "Erase the history and timers of all tables (harvested / growing / not found, last harvest)?\n\n"
                   "Money, bags and runs in the statistics stay. A backup is saved first."),
    "tp.reset.done": ("Дані столів скинуто", "Table data reset"),
    "f.pitch": ("Камера вниз біля сховища, °", "Camera down at storage, °"),
    "f.pitch.h": ("Бот підбирає сам, якщо меню шафи/сейфа не видно. 0 — не нахиляти",
                  "The bot finds it itself if the storage menu is not visible. 0 — no tilt"),
    "fail": ("не зібрано", "not harvested"),
})

T.update({"chip.fail": ("не зібрано", "not harvested")})

T.update({"e.icon": ("      іконка {n}: годинник (збіг {sc}, зеленого {g}%)", "      icon {n}: clock (match {sc}, green {g}%)")})

T.update({
    "e.no_menu2": ("    {n}: меню столу не видно — пропускаю (камеру не кручу, щоб не збити маршрут)",
                   "    {n}: table menu not visible — skipping (camera not turned, to keep the route)"),
    "e.menu_px": ("      меню {n}: Harvest сірий (яскравих {a} / потрібно ≈{b})", "      menu {n}: Harvest grey (bright {a} / need ≈{b})"),
    "e.heading_fix": ("      курс {a}° → повертаю на {b}°, як було до стола", "      heading {a}° → back to {b}° as before the table"),
    "e.repair": ("    у меню сховища першим стоїть Repair — сховище зламане, полагодь його (E відкриє ремонт, а не сховище)",
                 "    the storage menu shows Repair first — the storage is broken, repair it (E would start repair, not open)"),
})
