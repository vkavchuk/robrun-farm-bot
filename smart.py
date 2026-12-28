"""Розумний режим: бот сам дивиться, які столи дозріли, йде до них, збирає і несе мішки в сховище
(сейф або шафу).

Як це працює:
1. Старт — перед сейфом або шафою. Бот запам'ятовує, куди дивиться сховище, і робить «фото місця»:
   відступає на крок і знімає, як виглядає стіна зі сховищем. Фото зберігається на диск, тож
   наступного разу можна стартувати будь-де в кімнаті — бот сам знайде сховище по фото.
2. Огляд: розвертається по колу і шукає над столами іконки «листок з галочкою».
3. Підхід: повертає камеру на іконку і йде короткими кроками, поки біля прицілу не з'явиться
   меню GROW TABLE → Harvest. Якщо персонаж уперся — крок назад і вбік.
4. Збирає (E), шукає наступний дозрілий стіл, і так поки дозрілих не залишиться.
5. Назад: спершу приблизно тим самим шляхом, далі — по «фото місця» (поворот на фото і кроки до нього),
   а біля стіни — шукає меню сховища. Так помилка в підрахунку кроків не накопичується.
6. Якщо сховище повне або не відкрилось — несе мішки в інше відоме сховище.
7. Одразу після складання ще раз дивиться, чи не лишилось дозрілих; далі — раз на кілька хвилин.

Модуль не знає про клавіатуру і екран напряму: усе через `act` (двигун) і `eyes` (зір),
тому логіку можна перевірити на симуляції без гри.
"""
import math
import os
import time

import smartvision as sv
from i18n import tr

OPP = {"w": "s", "s": "w", "a": "d", "d": "a"}
LM_VIEWS = ("near", "far", "far_l", "far_r")  # «фото місця»: впритул, з кроку назад, і з кроку назад лівіше/правіше
DIRS = {"w": 0, "d": 90, "s": 180, "a": 270}  # куди відносно камери веде клавіша


class Eyes:
    """Зір на справжньому екрані: mss-скріншот + пошук іконок + OCR компаса і меню."""

    def __init__(self, vision, ocr, debug_dir=None, keep=120):
        self.v, self.ocr = vision, ocr
        self.finder = sv.MarkerFinder()
        self.dfinder = sv.DiamondFinder()
        self.debug_dir, self.keep, self.n = debug_dir, keep, 0
        self.last = None
        self.extra = ()   # назви сховищ, яких бот навчився (заголовки меню)

    def size(self):
        m = self.v.sct.monitors[1]
        return m["width"], m["height"]

    def frame(self):
        return self.v.grab_bgr(None)[0]

    def look(self, menu=False, note="", dias=False):
        img = self.frame()
        out = {"img": img, "markers": self.finder.find(img), "heading": None, "menu": (None, False),
               "dias": self.dfinder.find(img) if dias else []}
        x0, y0, x1, y1 = sv.frac_box(img.shape, sv.COMPASS_REGION)
        if self.ocr is not None and self.ocr.ok:
            out["heading"], _ = sv.parse_heading(self.ocr.words(img[y0:y1, x0:x1]), x1 - x0)
            if menu:
                mx0, my0, mx1, my1 = sv.frac_box(img.shape, sv.MENU_REGION)
                out["menu"] = sv.parse_menu(self.ocr.words(img[my0:my1, mx0:mx1]), self.extra)
        self.last = out
        if self.debug_dir:
            self._save(out, note)
        return out

    def _save(self, L, note):
        import cv2
        try:
            os.makedirs(self.debug_dir, exist_ok=True)
            self.n += 1
            pic = sv.draw(L["img"], L["markers"], L["heading"], L["menu"][0], dias=L.get("dias"))
            pic = cv2.resize(pic, None, fx=0.5, fy=0.5, interpolation=cv2.INTER_AREA)
            if note:
                cv2.putText(pic, note, (12, pic.shape[0] - 14), cv2.FONT_HERSHEY_SIMPLEX, 0.6, (255, 255, 255), 2)
            name = time.strftime("%H%M%S") + f"_{self.n:04d}.jpg"
            ok, buf = cv2.imencode(".jpg", pic, [cv2.IMWRITE_JPEG_QUALITY, 70])
            if ok:
                buf.tofile(os.path.join(self.debug_dir, name))
            files = sorted(f for f in os.listdir(self.debug_dir) if f.endswith(".jpg"))
            for f in files[:-self.keep]:
                os.remove(os.path.join(self.debug_dir, f))
        except Exception:
            pass

    def motion(self, a, b):
        return sv.motion(a, b)

    # «фото місця» біля сховища
    def snap_landmark(self, path=None):
        img = self.frame()
        lm = sv.Landmark()
        if not lm.fit(img):
            return None
        if path:
            try:
                os.makedirs(os.path.dirname(path), exist_ok=True)
                lm.save(path, img)
            except Exception:
                pass
        return lm

    def load_landmark(self, path):
        try:
            return sv.Landmark.load(path)
        except Exception:
            return None

    def locate(self, lm):
        return lm.locate(self.frame()) if lm is not None else None


class SmartFarm:
    """act — двигун (Engine або симуляція): key_down, key_up, tap, mouse_dx, sleep, checkpoint, log, emit.
    cfg["smart"] — налаштування і те, що бот вивчив (чутливість, кут огляду, столи)."""

    def __init__(self, act, eyes, cfg, data_dir=None):
        self.a, self.e, self.cfg = act, eyes, cfg
        self.s = cfg.setdefault("smart", {})
        self.W, self.H = eyes.size()
        self.data_dir = data_dir
        self.heading = None
        self.home = None        # сховище, до якого повертаємось: {"id", "title", "kind", "heading"}
        self.lms = {}           # id сховища → {"far": фото з кроку назад, "near": фото впритул}
        self.carrying = False   # у сумці лишились мішки з минулого заходу (не вдалось скласти)
        self.walked = 0.0       # секунд ходьби до поточної цілі
        self.checked = {}       # сховища, чиї фото вже звірені в цій сесії
        self.survey_fresh = False
        self.surveying = False  # іде розвідка кімнати (столи не «згортаються» до table_count)
        self.roaming = False    # розвідка без сховища на старті: шукаємо його по кімнаті
        self.seen_markers = 0   # скільки іконок (будь-яких) бачив останній огляд
        self.survey_req = bool(self.s.pop("survey_req", False))  # кнопка «Розвідати кімнату»
        self.e.extra = tuple(st["title"] for st in self.storages() if st.get("title"))
        self.path = []          # [(напрямок камери, клавіша, секунди)] від сейфа
        self.pos = (0.0, 0.0)   # де ми відносно сейфа (у «секундах ходьби»)
        self.blocked = []       # спроби цього заходу, які не вдались
        self.used = set()       # столи, вже названі цього заходу

    # ------------------------------------------------------------------ вивчені величини
    @property
    def mouse_per_deg(self):
        v = self.s.get("mouse_per_deg")
        return v or self.cfg["settings"].get("px_per_90deg", 600) / 90.0

    @property
    def view_deg_per_px(self):
        return self.s.get("view_deg_per_px") or 80.0 / self.W  # приблизно 80° по горизонталі

    def learn(self, key, value, lo, hi, w=0.35):
        if not (lo < value < hi):
            return
        old = self.s.get(key)
        self.s[key] = value if not old else old * (1 - w) + value * w
        self.a.emit("cfg_set", "smart", key, round(self.s[key], 5))

    # ------------------------------------------------------------------ зір
    def look(self, menu=False, note="", dias=False):
        L = self.e.look(menu=menu, note=note, dias=dias) if dias else self.e.look(menu=menu, note=note)
        L.setdefault("dias", [])
        if L["heading"] is not None:
            self.heading = L["heading"]
        m = tuple(L.get("menu") or (None, False))
        kind = "storage" if m[0] == "safe" else m[0]   # 'safe' — старий формат (симуляція)
        L["menu"] = (kind, bool(m[1]) if len(m) > 1 else False, m[2] if len(m) > 2 else "")
        return L

    @property
    def safe_heading(self):
        return self.home["heading"] if self.home else None

    def bearing(self, m):
        """Абсолютний напрямок на іконку (градуси компаса)."""
        return (self.heading + (m["x"] - self.W / 2.0) * self.view_deg_per_px) % 360

    def ready(self, L):
        return [m for m in L["markers"] if m["ready"]]

    # ------------------------------------------------------------------ поворот камери
    def turn_deg(self, deg):
        if abs(deg) < 0.3:
            return
        self.a.mouse_dx(deg * self.mouse_per_deg)
        self.a.sleep(self.s.get("turn_settle", 0.12))

    def face(self, target, tol=3.0, tries=5):
        """Повернути камеру на напрямок target за компасом (з уточненням чутливості миші)."""
        if self.heading is None:
            self.look()
        for _ in range(tries):
            if self.heading is None:
                self.turn_deg(30)
                self.look()
                continue
            d = sv.angle_diff(self.heading, target)
            if abs(d) <= tol:
                return True
            before = self.heading
            self.turn_deg(d)
            self.look()
            if self.heading is not None:
                moved = sv.angle_diff(before, self.heading)
                if abs(d) > 8 and abs(moved) > 4 and (moved > 0) == (d > 0):
                    self.learn("mouse_per_deg", abs(d * self.mouse_per_deg / moved), 0.2, 400)
        return self.heading is not None and abs(sv.angle_diff(self.heading, target)) <= tol * 2

    # ------------------------------------------------------------------ ходьба
    def walk(self, key, sec, record=True):
        h = self.heading
        before = self.e.frame()
        self.a.key_down(key)
        try:
            self.a.sleep(sec)
        finally:
            self.a.key_up(key)
        if self.e.motion(before, self.e.frame()) < self.s.get("stuck_motion", 2.2):
            return False  # картинка не змінилась — стоїмо в стіні; такий крок не рахуємо в шлях
        self.walked += sec
        if record and h is not None:
            self.path.append((h, key, sec))
            ang = math.radians(h + DIRS[key])
            self.pos = (self.pos[0] + math.sin(ang) * sec, self.pos[1] + math.cos(ang) * sec)
        return True

    # ------------------------------------------------------------------ огляд
    def scan(self, center=None, span=360, step=None):
        """Огляд по колу (або сектору span навколо center). Повертає дозрілі цілі:
        [{"bearing", "h", "ready"}], найближчі (найбільші іконки) першими."""
        L = self.look()
        if self.heading is None:
            self.a.log(tr("sm.no_compass"))
            return []
        fov = self.view_deg_per_px * self.W
        step = step or max(25.0, min(70.0, fov * 0.7))
        n = max(1, int(math.ceil(span / step)))
        start = self.heading if center is None else (center - span / 2.0 + step / 2.0)
        found, prev = [], None
        for i in range(n):
            self.a.checkpoint()
            want = (start + i * step) % 360
            if not (i == 0 and center is None):
                self.face(want, tol=6, tries=2)
                L = self.look(note=f"scan {i + 1}/{n}")
            if prev is not None:
                self._learn_fov(prev, L)
            for m in L["markers"]:
                found.append({"bearing": self.bearing(m), "h": m["h"], "ready": m["ready"]})
            prev = (self.heading, L["markers"])
        self.seen_markers = len(self._merge(found, ready_only=False))
        return self._merge(found)

    def _learn_fov(self, prev, L):
        """Одна й та сама іконка на двох кадрах огляду → скільки градусів в одному пікселі екрану."""
        h0, ms0 = prev[0], prev[1]
        if h0 is None or self.heading is None:
            return
        dh = sv.angle_diff(h0, self.heading)
        if abs(dh) < 8:
            return
        est = []
        for a in ms0:
            for b in L["markers"]:
                dx = a["x"] - b["x"]
                if abs(a["y"] - b["y"]) < a["h"] * 0.35 and 0.75 < b["h"] / a["h"] < 1.33 and dx * dh > 0:
                    est.append(dh / dx)
        if not est and len(prev) > 2 and not ms0 and not L["markers"]:
            # іконок нема — те саме по ромбиках (однакова висота на екрані = той самий ромбик)
            for a in prev[2]:
                for b in L.get("dias", []):
                    dx = a["x"] - b["x"]
                    if abs(a["y"] - b["y"]) < 0.012 * self.H and dx * dh > 0 and abs(dx) > 0.05 * self.W:
                        est.append(dh / dx)
            if len(est) > 1:   # кілька пар — беремо найчастіше значення (решта — різні ромбики)
                est.sort()
                best = max(est, key=lambda e: sum(1 for o in est if abs(o / e - 1) < 0.08))
                est = [o for o in est if abs(o / best - 1) < 0.08]
        if len(est) == 1 or (len(est) > 1 and max(est) / min(est) < 1.4):
            est.sort()
            self.learn("view_deg_per_px", est[len(est) // 2], 15.0 / self.W, 150.0 / self.W, w=0.3)

    @staticmethod
    def _merge(found, ready_only=True):
        # одна іконка з різних кадрів: той самий напрямок і схожий розмір
        # (стіл за столом теж на тому ж напрямку, але його іконка менша)
        out = []
        for f in sorted(found, key=lambda f: -f["h"]):
            for o in out:
                if abs(sv.angle_diff(o["bearing"], f["bearing"])) < 5 and 0.72 < f["h"] / o["h"] < 1.39 \
                        and o["ready"] == f["ready"]:
                    break
            else:
                out.append(dict(f))
        return [o for o in out if o["ready"] or not ready_only]

    # ------------------------------------------------------------------ підхід до столу
    def approach(self, target):
        """Йти до іконки. Повертає 'harvest' (меню з Harvest перед нами), 'not_ready', 'lost' або 'stuck'."""
        s = self.s
        b = target["bearing"]
        self.face(b, tol=4)
        close_h = s.get("close_h", 0.11) * self.H
        t_end = time.time() + s.get("approach_timeout", 25)
        prev_img, stuck, lost, last_h, side = None, 0, 0, target["h"], 1
        hist, first, servo = [], True, None
        self.walked = 0.0
        for _ in range(int(s.get("approach_steps", 70))):
            if time.time() > t_end or self.walked > s.get("approach_walk_max", 12.0):
                break  # надто довго йдемо до однієї цілі — не блукати, а подивитись заново
            self.a.checkpoint()
            L = self.look(menu=True, note="approach")
            kind, harvest, _ = L["menu"]
            if kind == "table" and harvest:
                return "harvest"
            ms = self.ready(L)
            pick = None
            if ms:
                pick = min(ms, key=lambda m: abs(sv.angle_diff(b, self.bearing(m))))
                # на першому кадрі напрямок ще неточний (кут огляду не вивчений) — ширше вікно
                if abs(sv.angle_diff(b, self.bearing(pick))) > (40 if first else 16):
                    pick = None
            first = False
            if pick is not None and servo is not None:
                # після повороту на servo[1]° іконка зсунулась з servo[0] до pick.x — уточнити кут огляду
                h0, x0, turned = servo
                if self.heading is not None and abs(x0 - pick["x"]) > self.W * 0.02:
                    real = sv.angle_diff(h0, self.heading)
                    if abs(real) > 1.5 and (real > 0) == (x0 > pick["x"]):
                        self.learn("view_deg_per_px", real / (x0 - pick["x"]), 15.0 / self.W, 150.0 / self.W, w=0.3)
            servo = None
            if kind == "table" and (pick is None or pick["h"] >= close_h * 0.7):
                return "not_ready"  # ми біля столу, а збирати нічого
            if kind == "table":
                # перед нами інший стіл (не дозрілий), а ціль за ним — обійти збоку
                if not self._sidestep(side):
                    side = -side
                    if not self._sidestep(side):
                        return "stuck"
                prev_img, hist, first = None, [], True
                continue
            if pick is not None:
                hist.append(pick["h"])
            if len(hist) >= 5 and hist[-1] < hist[-5] * 1.03:
                # іконка не росте — ми не наближаємось (уперлися в щось)
                hist = []
                stuck += 1
                if stuck > s.get("max_stuck", 5):
                    return "stuck"
                self.walk("s", 0.25)
                self.walk("d" if side > 0 else "a", 0.35 + 0.1 * stuck)
                side = -side
                prev_img, first = None, True
                continue
            if prev_img is not None and self.e.motion(prev_img, L["img"]) < s.get("stuck_motion", 2.2):
                stuck += 1
                if stuck > s.get("max_stuck", 5):
                    return "stuck"
                # уперлися: крок назад і вбік (по черзі в різні боки)
                self.walk("s", 0.25)
                self.walk("d" if side > 0 else "a", 0.35 + 0.1 * stuck)
                side = -side
                prev_img, first = None, True
                continue
            if pick is not None:
                lost = 0
                b = self.bearing(pick)
                last_h = pick["h"]
                if abs(pick["x"] - self.W / 2) > self.W * 0.025:
                    servo = (self.heading, pick["x"], 0)
                    self.face(b, tol=2, tries=1)
                    continue  # подивитись ще раз, перш ніж іти
            else:
                lost += 1
                # іконка зникла: або ми вже під нею (вона пішла вгору за край), або її закрило
                if lost > (6 if last_h > close_h * 0.6 else 3):
                    return "lost"
            near = min(1.0, last_h / close_h)
            sec = s.get("step_far", 0.45) * (1 - near) + s.get("step_near", 0.14) * near
            if pick is None:
                sec = s.get("step_near", 0.14)
            prev_img = L["img"]
            self.walk("w", sec)
        return "lost"

    def _sidestep(self, side, max_sec=1.6):
        """Крок назад і вбік, поки меню чужого столу не зникне. True — обійшли."""
        self.walk("s", 0.2)
        key = "d" if side > 0 else "a"
        t = 0.0
        while t < max_sec:
            self.walk(key, 0.25)
            t += 0.25
            if self.look(menu=True, note="sidestep")["menu"][0] != "table":
                self.walk(key, 0.3)  # ще трохи, щоб пройти край столу
                return True
        return False

    def harvest(self, name, stats):
        h = self.cfg["harvest"]
        key = h.get("key", "e")
        if h.get("mode", "press") == "hold":
            self.a.key_down(key)
            try:
                self.a.sleep(h.get("duration", 5.5))
            finally:
                self.a.key_up(key)
        else:
            self.a.tap(key)
            self.a.sleep(h.get("duration", 5.5))
        for _ in range(int(h.get("pickup_presses", 0))):
            self.a.sleep(h.get("pickup_gap", 0.4))
            self.a.tap(h.get("pickup_key", key))
        self.a.sleep(h.get("after", 0.3))
        L = self.look(menu=True, note="after harvest")
        ok = not L["menu"][1]  # пункту Harvest більше нема — зібрали
        status = "ok" if ok else "not_ready"
        if ok:
            stats["harvested"] += 1
            stats.setdefault("tt", {})[name] = round(time.time())
            self.a.log(tr("e.harvested", n=name))
        else:
            stats["not_ready"] += 1
            self.a.log(tr("sm.harvest_unsure", n=name))
        stats["tables"][name] = status
        self.a.emit("table", name, status)
        return ok

    # ------------------------------------------------------------------ назви столів
    def table_name(self):
        """Стіл впізнається за тим, де він відносно сейфа: позиція бота (з кроків від старту)
        плюс трохи вперед за напрямком камери — там сам стіл."""
        tables = self.s.setdefault("tables", [])
        # під час розвідки рахуємо центр столу (ромбик), а не край — так той самий стіл з різних боків
        # дає майже ту саму точку
        reach = self.s.get("reach_center", 0.65) if self.surveying else self.s.get("reach", 0.45)
        ang = math.radians(self.heading or 0)
        x, y = self.pos[0] + math.sin(ang) * reach, self.pos[1] + math.cos(ang) * reach
        # за один захід кожен стіл збирається лише раз — вже названі цього заходу не пропонуємо
        # під час розвідки той самий стіл можна побачити двічі (з різних боків) — тоді він не новий
        free = tables if self.surveying else [t for t in tables if t["name"] not in self.used]
        best = min(((math.hypot(t["x"] - x, t["y"] - y), t) for t in free), key=lambda z: z[0], default=None)
        full = not (self.surveying and self.survey_fresh) and len(tables) >= int(self.s.get("table_count", 6) or 99)
        radius = self.s.get("same_table_radius", 0.6) * (self.s.get("survey_radius_k", 1.1) if self.surveying else 1.0)
        if best and (best[0] < radius or full):
            t = best[1]
            t["x"], t["y"] = t["x"] * 0.8 + x * 0.2, t["y"] * 0.8 + y * 0.2
            self.used.add(t["name"])
        else:
            t = {"name": tr("sm.table_n", n=len(tables) + 1), "x": x, "y": y}
            tables.append(t)
        self.used.add(t["name"])
        self.a.emit("cfg_set", "smart", "tables", [dict(z, x=round(z["x"], 3), y=round(z["y"], 3)) for z in tables])
        return t["name"]

    # ------------------------------------------------------------------ розвідка кімнати
    def _front(self, reach=None):
        """Точка перед персонажем (там стоїть предмет, меню якого бачимо)."""
        reach = self.s.get("reach", 0.45) if reach is None else reach
        a = math.radians(self.heading or 0)
        return self.pos[0] + math.sin(a) * reach, self.pos[1] + math.cos(a) * reach

    # --- відстань до позначки: вчиться на кожному підході (іконка: розмір, ромбик: висота на екрані)
    def _dist_est(self, c):
        s = self.s
        if c["icon"]:
            k = s.get("k_icon")
            if k and s.get("k_icon_n", 0) >= 2 and c["hf"] > 0:
                return k / c["hf"]
            # відстань іконки ще не вивчена — узяти з ромбика того ж столу (той самий напрямок)
            return self._dist_est(c["pair"]) if c.get("pair") else None
        fit = s.get("dia_fit")
        if fit and c["yf"] > fit[0] + 0.01:
            return max(0.2, fit[1] / (c["yf"] - fit[0]) - 0.25)
        return None

    def _learn_dist(self, c, d):
        s = self.s
        if d <= 0.05:
            return
        if c["icon"]:
            k = d * c["hf"]
            s["k_icon"] = k if not s.get("k_icon") else s["k_icon"] * 0.7 + k * 0.3
            s["k_icon_n"] = s.get("k_icon_n", 0) + 1
            return
        sm = s.setdefault("dia_samples", [])
        sm.append((round(c["yf"], 4), round(d, 3)))
        del sm[:-30]
        if len(sm) < 3:
            return
        best = None
        for y0 in [0.2 + 0.01 * i for i in range(40)]:
            pts = [(yf, dd) for yf, dd in sm if yf > y0 + 0.005]
            if len(pts) < 3:
                continue
            kd = sum((dd + 0.25) * (yf - y0) for yf, dd in pts) / len(pts)
            err = sum((kd / (yf - y0) - 0.25 - dd) ** 2 for yf, dd in pts) / len(pts)
            if best is None or err < best[0]:
                best = (err, y0, kd)
        if best:
            s["dia_fit"] = [round(best[1], 3), round(best[2], 4)]

    def _point(self, c, d):
        a = math.radians(c["bearing"])
        return c["origin"][0] + math.sin(a) * d, c["origin"][1] + math.cos(a) * d

    def _skip(self, c, tried):
        """Чи варто йти до позначки: та сама позначка (звідти ж, тим же напрямком, схожа відстань) уже
        перевірялась, або за оцінкою відстані там уже відомий стіл / предмет."""
        for t in tried:
            if math.hypot(t["origin"][0] - c["origin"][0], t["origin"][1] - c["origin"][1]) < 0.5 and \
                    abs(sv.angle_diff(t["bearing"], c["bearing"])) < 4 and t["icon"] == c["icon"] and \
                    abs(t["near"] - c["near"]) < 0.12:
                return True
        if c["origin"] == (0.0, 0.0) and not c["icon"] and c["near"] > 0.45 and \
                self.safe_heading is not None and abs(sv.angle_diff(self.safe_heading, c["bearing"])) < 30:
            return True  # ромбик сховища, біля якого стоїмо
        d = self._dist_est(c)
        if not c["icon"]:
            # ромбик у бік відомого сховища (за сховищем — стіна): вже знаємо, що там
            ox, oy = c["origin"]
            a = math.radians(c["bearing"])
            for o in self.s.get("others", []):
                if o.get("what") not in ("home", "storage"):
                    continue
                vx, vy = o["x"] - ox, o["y"] - oy
                proj = vx * math.sin(a) + vy * math.cos(a)
                if proj > 0 and abs(vx * math.cos(a) - vy * math.sin(a)) < 0.45 + 0.1 * proj and \
                        abs(sv.angle_diff(c["bearing"], math.degrees(math.atan2(vx, vy)))) < 35 and \
                        (d is None or d > proj - 0.6):
                    return True
        if d is None:
            return False
        x, y = self._point(c, d)
        tol = max(0.55, 0.25 * d)
        # звичайний обхід без іконок: відомі столи, яких цього заходу ще не відвідали, — якраз ціль
        tables = self.s.get("tables", []) if self.survey_fresh else \
            [t for t in self.s.get("tables", []) if t["name"] in self.used]
        return any(math.hypot(o["x"] - x, o["y"] - y) < tol for o in tables + self.s.get("others", []))

    def scan_all(self, center=None, span=360):
        """Огляд з ромбиками: усі позначки предметів — іконки столів (і дозрілі, і ні) та ромбики ◇.
        Повертає [{"bearing", "near" (0..1, чим більше — тим ближче), "icon", "ready"}]."""
        L = self.look(dias=True)
        if self.heading is None:
            self.a.log(tr("sm.no_compass"))
            return []
        fov = self.view_deg_per_px * self.W
        step = max(25.0, min(70.0, fov * 0.7))
        n = max(1, int(math.ceil(span / step)))
        start = self.heading if center is None else (center - span / 2.0 + step / 2.0)
        found, prev = [], None
        for i in range(n):
            self.a.checkpoint()
            if not (i == 0 and center is None):
                self.face((start + i * step) % 360, tol=6, tries=2)
                L = self.look(dias=True, note=f"survey {i + 1}/{n}")
            if prev is not None:
                self._learn_fov(prev, L)
            prev = (self.heading, L["markers"], L["dias"])
            for m in L["markers"]:
                found.append({"bearing": self.bearing(m), "near": min(1.0, m["h"] / (0.16 * self.H)),
                              "icon": True, "ready": m["ready"], "hf": m["h"] / self.H, "yf": 0.0,
                              "origin": self.pos})
            for d in L["dias"]:
                found.append({"bearing": self.bearing(d), "near": max(0.0, (d["y"] / self.H - 0.3) / 0.58),
                              "icon": False, "ready": False, "hf": 0.0, "yf": d["y"] / self.H,
                              "origin": self.pos})
        out = []
        for f in sorted(found, key=lambda f: -f["near"]):
            dup = None
            for o in out:
                # іконку і ромбик не зливаємо: за столом на тому ж напрямку може стояти шафа
                if abs(sv.angle_diff(o["bearing"], f["bearing"])) < 4 and o["icon"] == f["icon"] and \
                        abs(o["near"] - f["near"]) < 0.12:
                    dup = o
                    break
            if dup is None:
                out.append(dict(f))
        # іконка і ромбик одного столу: на тому ж напрямку, по порядку від ближчого
        icons = sorted((o for o in out if o["icon"]), key=lambda o: -o["near"])
        dias = [o for o in out if not o["icon"]]
        used = set()
        for ic in icons:
            same = sorted((d for d in dias if id(d) not in used and
                           abs(sv.angle_diff(d["bearing"], ic["bearing"])) < 5), key=lambda d: -d["near"])
            if same:
                used.add(id(same[0]))
                ic["pair"] = same[0]
        return out

    def approach_any(self, c):
        """Йти до позначки (іконка або ромбик) у напрямку c["bearing"], поки біля прицілу не з'явиться
        будь-яке меню. Повертає меню (kind, harvest, title) або None — не дійшли."""
        s = self.s
        b = c["bearing"]
        self.face(b, tol=4)
        self.walked = 0.0
        prev, stuck, lost, side, first = None, 0, 0, 1, True
        for _ in range(int(s.get("visit_steps", 60))):
            if self.walked > s.get("approach_walk_max", 12.0):
                break
            self.a.checkpoint()
            L = self.look(menu=True, dias=True, note="visit")
            kind, hv, title = L["menu"]
            if kind or title:
                return L["menu"]
            pts = [(self.bearing(m), m["y"] + m["h"] * 1.5) for m in L["markers"]] + \
                  [(self.bearing(d), d["y"]) for d in L["dias"]]
            pick = min(pts, key=lambda p: abs(sv.angle_diff(b, p[0])), default=None)
            if pick is not None and abs(sv.angle_diff(b, pick[0])) > (30 if first else 12):
                pick = None
            first = False
            if prev is not None and self.e.motion(prev, L["img"]) < s.get("stuck_motion", 2.2):
                stuck += 1
                if stuck > s.get("max_stuck", 5):
                    return None
                self.walk("s", 0.25)
                self.walk("d" if side > 0 else "a", 0.35 + 0.1 * stuck)
                side, prev, first = -side, None, True
                continue
            if pick is not None:
                lost = 0
                b = pick[0]
                if abs(sv.angle_diff(self.heading, b)) > 2.5:
                    self.face(b, tol=2, tries=1)
                    continue
                near = min(1.0, max(0.0, (pick[1] / self.H - 0.45) / 0.4))
            else:
                lost += 1
                if lost > 4:
                    return None
                near = 1.0
            sec = s.get("step_far", 0.45) * (1 - near) + s.get("step_near", 0.14) * near
            prev = L["img"]
            self.walk("w", sec)
        return None

    def fix_pos(self):
        """Уточнити, де ми, по «фото місця» домашнього сховища: озирнутись на нього, знайти фото на кадрі,
        і за його розміром та напрямком порахувати точну позицію (кроки з часом «пливуть»).
        True — позицію уточнено."""
        st = self.home
        lms = self._lm(st) if st else {}
        if not lms or self.pos == (0.0, 0.0):
            return False
        a0, back, side = st.get("a0", self.s.get("lm_a0", 0.35)), self.s.get("lm_back", 0.9), self.s.get("lm_side", 0.8)
        snap_d = {"far": back + a0, "far_l": math.hypot(side, back + a0), "far_r": math.hypot(side, back + a0)}
        # a0 — від камери (вона за спиною персонажа) до стіни, коли стоїмо впритул до сховища;
        # gap — від персонажа до стіни; різниця — наскільки камера позаду персонажа
        gap = min(a0, self.s.get("dock_gap", 0.15))
        cam = a0 - gap
        h = math.radians(st["heading"])
        ax, ay = math.sin(h) * gap, math.cos(h) * gap        # точка на стіні, куди дивились фото
        h0 = self.heading
        self.face(math.degrees(math.atan2(ax - self.pos[0], ay - self.pos[1])) % 360, tol=5, tries=2)
        self.look()
        best = None
        for which, lm in lms.items():
            if which not in snap_d:
                continue
            r = self.e.locate(lm)
            if r and 0.3 < r["scale"] < 3.0 and (best is None or r["inliers"] > best[1]["inliers"]):
                best = (which, r)
        ok = False
        if best:
            which, r = best
            d = snap_d[which] / r["scale"]
            b = math.radians(self.heading + (r["x"] - 0.5) * self.view_deg_per_px * self.W)
            hc = math.radians(self.heading)
            nx = ax - math.sin(b) * d + math.sin(hc) * cam   # де камера, плюс зсув до персонажа
            ny = ay - math.cos(b) * d + math.cos(hc) * cam
            if math.hypot(nx - self.pos[0], ny - self.pos[1]) < max(1.2, 0.5 * math.hypot(*self.pos)):
                self.pos = (nx, ny)
                ok = True
        self.face(h0, tol=3, tries=3)
        return ok

    def _visit(self, menu, stats):
        """Що за предмет перед нами: стіл (зібрати, якщо дозрів), сховище (запам'ятати) чи щось інше."""
        kind, hv, title = menu
        if kind == "table" and self.surveying and self.s.get("survey_fix", True):
            if self.fix_pos():
                m = self.look(menu=True)["menu"]
                if m[0] != "table":  # після повороту трохи збились — дотягнутись до столу
                    for sec in (0.12, 0.12):
                        self.walk("w", sec)
                        m = self.look(menu=True)["menu"]
                        if m[0] == "table":
                            break
                if m[0] == "table":
                    hv = m[1]
        if kind == "table":
            name = self.table_name()
            if hv:
                self.harvest(name, stats)
            elif stats["tables"].get(name) not in ("ok",):
                stats["growing"] = stats.get("growing", 0) + 1
                stats["tables"][name] = "growing"
                self.a.emit("table", name, "growing")
                self.a.log(tr("sm.found_table", n=name))
            return "table"
        if kind == "storage":
            known = [st for st in self.storages() if st.get("title", "") == title]
            st = self._remember(title, self.heading)
            if not known:
                self.a.log(tr("sm.found_storage", s=self.storage_name(st)))
            if self.roaming:
                self.home = st   # знайшли сховище — далі розвідка вже від нього
            if not self._lm(st):
                self._capture(st)
            x, y = self._front(self.s.get("reach_center", 0.65))
            if not any(math.hypot(o["x"] - x, o["y"] - y) < 0.6 for o in self.s.get("others", [])):
                self.s.setdefault("others", []).append({"x": round(x, 3), "y": round(y, 3), "what": "storage"})
            return "storage"
        x, y = self._front(self.s.get("reach_center", 0.65))
        self.s.setdefault("others", []).append({"x": round(x, 3), "y": round(y, 3), "what": title[:24]})
        return "other"

    def survey(self, stats, fresh=True, roam=False):
        """Розвідка: з точки біля сховища оглянути кімнату, по черзі дійти до кожної позначки (іконки чи
        ромбика), подивитись, що це, і повернутись до сховища. Біля кожного столу ще раз озирнутись —
        чи не видно звідти того, що зі старту закривали інші столи. Дозрілі столи одразу збираються.
        Відстань до позначок бот вчиться оцінювати по ходу — щоб не плутати стіл за столом з переднім."""
        s = self.s
        stats["surveyed"] = True
        self.surveying, self.survey_fresh, self.roaming = True, fresh, roam
        if fresh:
            s["tables"], s["others"] = [], []
            self.a.log(tr("sm.survey_roam" if roam else "sm.survey_start"))
        else:
            s["others"] = [o for o in s.get("others", []) if o.get("what") != "home"]
        if roam:
            start_home, self.home = self.home, None
        else:
            # сховище, біля якого стоїмо, — вже відомий предмет (його ромбик не перевіряти)
            a = math.radians(self.safe_heading)
            s.setdefault("others", []).append({"x": round(math.sin(a) * 0.4, 3), "y": round(math.cos(a) * 0.4, 3),
                                               "what": "home"})
        self.a.emit("step", tr("sm.step_survey"))
        icons = False
        t_end = time.time() + s.get("survey_timeout_min", 15) * 60
        self.path, self.pos = [], (0.0, 0.0)

        def home_scan():
            return self.scan_all(center=None if roam else (self.safe_heading + 180) % 360, span=360)
        queue = home_scan()
        icons |= any(c["icon"] for c in queue)
        # скільки іконок видно здалеку (від сховища): якщо менше, ніж столів, — іконки видно лише зблизька
        home_icons = sum(1 for c in queue if c["icon"])
        found_home = False

        def got_home():
            return roam and bool(self.home and self.home.get("title"))
        tried, visits, misses, lost_home = [], 0, 0, False
        max_visits = int(s.get("survey_max", 30))

        def n_known():
            # нове — знайдений предмет; у звичайному обході — ще й стіл, якого цього заходу не відвідали
            return len(s.get("tables", [])) + len(s.get("others", [])) + len(self.storages()) + \
                (0 if fresh else len(self.used))

        def go(c):
            """Дійти до позначки c і розібратись, що там. None — не дійшли; True — знайшли щось нове;
            False — дійшли, але це вже відомий предмет."""
            nonlocal misses
            tried.append(c)
            before = n_known()
            menu = self.approach_any(c)
            if not menu:
                misses += 1
                d = self._dist_est(c) or 1.2
                x, y = self._point(c, d)
                s.setdefault("others", []).append({"x": round(x, 3), "y": round(y, 3), "what": "?"})
                return None
            for detour in range(int(s.get("detours", 2)) + 1):
                self._visit(menu, stats)
                fx, fy = self._front(self.s.get("reach_center", 0.65))
                d = math.hypot(fx - c["origin"][0], fy - c["origin"][1])
                est = self._dist_est(c)
                if est is None or est - d < max(s.get("detour_gap", 0.55), 0.3 * est):
                    if est is None or abs(est - d) < 0.5 * max(d, est):
                        self._learn_dist(c, d)
                    return n_known() > before
                if detour == s.get("detours", 2):
                    break
                # ціль далі, ніж те, у що вперлися (стіл попереду закриває задній) — обійти збоку
                tx, ty = self._point(c, est)
                rel = sv.angle_diff(self.heading, math.degrees(math.atan2(tx - self.pos[0], ty - self.pos[1])))
                self.walk("s", 0.3)
                side = "d" if (rel > 0) == (detour % 2 == 0) else "a"
                self.walk(side, s.get("detour_side", 0.9))
                self.walk("w", s.get("detour_fwd", 0.7))
                b = math.degrees(math.atan2(tx - self.pos[0], ty - self.pos[1])) % 360
                c2 = dict(c, bearing=b, origin=self.pos)
                menu = self.approach_any(c2)
                if not menu:
                    break
            return n_known() > before

        stale = 0
        while visits < max_visits and time.time() < t_end and stale < int(s.get("survey_stale", 6)):
            self.a.checkpoint()
            todo = [c for c in queue if not self._skip(c, tried)]
            if not todo:
                break
            c = max(todo, key=lambda c: c["near"])
            self.path, self.pos = [], (0.0, 0.0)
            self.a.emit("step", tr("sm.step_survey"))
            visits += 1
            r = go(c)
            stale = 0 if r else stale + 1
            if got_home():
                found_home = True   # стоїмо перед сховищем — далі звичайна розвідка від нього
                break
            if r is not None:
                # озирнутись звідси: нові позначки, яких не пояснюють уже відомі предмети
                for _ in range(int(s.get("survey_local", 4))):
                    if time.time() > t_end or visits >= max_visits:
                        break
                    # бік, де щойно стояли: стіл, від якого відійшли (його іконку не чіпати)
                    fx, fy = self._front(self.s.get("reach_center", 0.65))
                    self.walk("s", s.get("back_after", 0.3))
                    here = math.degrees(math.atan2(fx - self.pos[0], fy - self.pos[1])) % 360
                    local = [l for l in self.scan_all(span=360) if not self._skip(l, tried) and
                             not (abs(sv.angle_diff(l["bearing"], here)) < 14 and l["near"] > 0.4)]
                    icons |= any(l["icon"] for l in local)
                    r2 = None
                    # усе нове, що видно звідси: спершу ближче; відомий стіл — не привід зупинятись
                    for l in sorted(local, key=lambda l: -l["near"]):
                        if visits >= max_visits or time.time() > t_end or got_home():
                            break
                        if self._skip(l, tried):
                            continue
                        visits += 1
                        r2 = go(l)
                        stale = 0 if r2 else stale + 1
                        if r2 is not None:
                            break   # дійшли — далі озирнутись уже звідти
                    if got_home() or r2 is None:
                        break   # не дійшли; відомий стіл — озирнутись ще й звідти
                if got_home():
                    found_home = True
                    break
            else:
                stats["missed"] += 1
            n_t = len(s.get("tables", []))
            self.a.emit("progress", n_t, max(n_t, 1))
            if self.path or self.pos != (0.0, 0.0):
                if roam:
                    self._retrace()
                elif not self.go_home():
                    lost_home = True
                    break
            # з точки біля сховища — свіжий огляд (відстань уже краще відома)
            if visits % 3 == 0:
                queue = home_scan()
                home_icons = max(home_icons, sum(1 for c in queue if c["icon"]))
        self.surveying = self.roaming = False
        if roam:
            if found_home:
                self.a.log(tr("sm.roam_found", s=self.storage_name(self.home)))
                return "rehome"
            if self.path or self.pos != (0.0, 0.0):
                self._retrace()
            self.home = start_home
            self.survey_req = True
            self.a.log(tr("sm.roam_none"))
            return False
        tables = s.get("tables", [])
        if fresh and not tables:
            self.survey_req = True   # нічого не знайшли — наступного разу спробувати ще
        if fresh and tables:
            if tables:
                s["table_count"] = len(tables)
            far = home_icons >= max(1, math.ceil(s.get("far_icons_k", 0.6) * len(tables)))
            s["map"] = {"tables": len(tables), "icons": bool(icons and far) or not tables,
                        "storages": [st.get("kind", "storage") for st in self.storages()],
                        "t": round(time.time()), "misses": misses}
            for k in ("tables", "others", "map", "table_count", "k_icon", "k_icon_n", "dia_fit", "dia_samples"):
                if k in s:
                    self.a.emit("cfg_set", "smart", k, s.get(k))
        stats["table_n"] = len(tables)
        names = ", ".join(self.storage_name(st) for st in self.storages()) or "—"
        self.a.log(tr("sm.survey_done", n=len(tables), s=names) if tables or not fresh else tr("sm.survey_none"))
        if tables and not (s.get("map") or {}).get("icons", True):
            self.a.log(tr("sm.no_icons"))
        self.a.emit("survey", len(tables), names)
        return not lost_home

    # ------------------------------------------------------------------ сховища
    def storages(self):
        return self.s.setdefault("storages", [])

    def _save_storages(self):
        self.e.extra = tuple(st["title"] for st in self.storages() if st.get("title"))
        self.a.emit("cfg_set", "smart", "storages", [dict(st) for st in self.storages()])

    def _remember(self, title, heading):
        """Сховище, перед яким стоїмо: знайти серед відомих (та сама назва і схожий напрямок) або додати."""
        sts = self.storages()
        # напрямок сховища не уточнюємо: до нього прив'язані фото, а меню видно і збоку
        same = [st for st in sts if st.get("title", "") == title]
        hit = next((st for st in same if abs(sv.angle_diff(st["heading"], heading)) < 35), None)
        if hit is None and self.home in same:
            hit = self.home  # щойно сюди прийшли по фото / шляху — це те саме сховище, просто стоїмо під кутом
        if hit is None:  # та сама назва, але стоїмо під іншим кутом — може, це те саме сховище (фото збігається)
            hit = next((st for st in same if self._locate(st)[1]), None)
        if hit is not None:
            st = hit
        else:
            n = max([st.get("id", 0) for st in sts] + [0]) + 1
            st = {"id": n, "title": title, "kind": sv.storage_label(title), "heading": heading}
            sts.append(st)
            self.a.log(tr("sm.new_storage", s=self.storage_name(st)))
        st["heading"] = round(st["heading"], 1)
        st["used"] = round(time.time())
        self._save_storages()
        return st

    def storage_name(self, st=None):
        st = st or self.home or {}
        if st.get("kind", "storage") == "storage" and st.get("title"):
            return st["title"].title()
        return tr("st." + st.get("kind", "storage"))

    def _lm_path(self, st, which, new=False):
        """Файл «фото місця». Назва записується в саме сховище — щоб не підхопити старе фото з диска."""
        if not self.data_dir or "id" not in st:
            return None
        photos = st.setdefault("photos", {})
        if new:
            photos[which] = f"home_{st['id']}_{int(time.time() * 1000) % 10 ** 9}_{which}.png"
        name = photos.get(which)
        return os.path.join(self.data_dir, "templates", name) if name else None

    def _lm(self, st):
        """Фото місця біля сховища (з пам'яті або з диска)."""
        if st is None or "id" not in st:
            return {}
        got = self.lms.get(st["id"])
        if got is None:
            got = {}
            if hasattr(self.e, "load_landmark"):
                for which in LM_VIEWS:
                    path = self._lm_path(st, which)
                    lm = self.e.load_landmark(path) if path else None
                    if lm is not None:
                        got[which] = lm
            self.lms[st["id"]] = got
        return got

    def _capture(self, st):
        """Стоїмо перед сховищем: фото впритул; крок назад — фото здалеку; ще лівіше і правіше —
        фото під кутом (щоб упізнати місце і збоку кімнати). Потім назад до сховища."""
        if not hasattr(self.e, "snap_landmark"):
            return
        got = {}
        hd = st["heading"]

        def snap(which):
            lm = self.e.snap_landmark(self._lm_path(st, which, new=True))
            if lm is not None:
                got[which] = lm
            else:
                st.get("photos", {}).pop(which, None)
        snap("near")
        back, side = self.s.get("lm_back", 0.9), self.s.get("lm_side", 0.8)
        self.walk("s", back, record=False)
        self.face(hd, tol=3)
        snap("far")
        # наскільки зменшилось ближнє фото після кроку назад — з цього видно відстань до стіни
        # (потрібно, щоб потім за розміром фото рахувати, де ми в кімнаті)
        if "near" in got:
            r = self.e.locate(got["near"])
            if r and 0.15 < r["scale"] < 0.95:
                st["a0"] = round(min(6.0, max(0.03, back * r["scale"] / (1 - r["scale"]))), 3)
        ang = math.degrees(math.atan2(side, back + 0.35))  # під яким кутом видно сховище збоку
        self.walk("a", side, record=False)
        self.face((hd + ang) % 360, tol=3)
        snap("far_l")
        self.face(hd, tol=4)
        self.walk("d", side * 2, record=False)
        self.face((hd - ang) % 360, tol=3)
        snap("far_r")
        self.face(hd, tol=4)
        self.walk("a", side, record=False)
        self.lms[st["id"]] = got
        self._save_storages()
        self.walk("w", back + 0.2, record=False)
        self.dock(st)
        self.a.log(tr("sm.lm_saved" if got else "sm.lm_fail", s=self.storage_name(st)))

    def _locate(self, st):
        """Найкращий збіг фото сховища на поточному кадрі: (which, result) або (None, None)."""
        best = (None, None)
        for which, lm in self._lm(st).items():
            r = self.e.locate(lm)
            if r and (best[1] is None or r["inliers"] > best[1]["inliers"]):
                best = (which, r)
        return best

    def _find_lm(self, st, retreat=True):
        """Розвертатись, поки на кадрі не з'явиться фото сховища. Спершу — у бік сховища.
        Не видно ніде — відійти від стіни зі сховищем до середини кімнати і подивитись ще раз."""
        for d in (0, 35, -35, 70, -70, 110, -110, 150, -150, 180):
            self.a.checkpoint()
            self.face((st["heading"] + d) % 360, tol=6, tries=2)
            which, r = self._locate(st)
            if r:
                return which, r
        if retreat:
            self.face(st["heading"], tol=5, tries=2)
            self.walk("s", self.s.get("lm_retreat", 1.2), record=False)
            return self._find_lm(st, retreat=False)
        return None, None

    def go_visual(self, st, steps=None):
        """Дійти до сховища по фото. Не вийшло (уперлись у стіну збоку від сховища) — відійти від стіни
        на середину кімнати і спробувати ще раз."""
        if not self._lm(st):
            return False
        for attempt in range(int(self.s.get("visual_tries", 2))):
            if attempt:
                self.a.log(tr("sm.retry_home", s=self.storage_name(st)))
                self.face(st["heading"], tol=5, tries=2)
                self.walk("s", self.s.get("lm_retreat", 1.2), record=False)
            if self._go_visual(st, steps):
                return True
        return False

    def _go_visual(self, st, steps=None):
        """Одна спроба: повернутись на фото і йти, поки не опинимось там, де знімали, далі — до стіни."""
        self.a.emit("step", tr("sm.step_home_s", s=self.storage_name(st)))
        if self._at_storage(st):
            return True
        which, r = self._find_lm(st)
        if not r:
            self.a.log(tr("sm.lm_lost", s=self.storage_name(st)))
            return self.dock(st, quiet=True)
        lost, side, tries = 0, 1, 0
        for _ in range(int(steps or self.s.get("visual_steps", 40))):
            self.a.checkpoint()
            if self._at_storage(st):
                return True
            which, r = self._locate(st)
            if not r:
                lost += 1
                if lost > 2:
                    which, r = self._find_lm(st)
                    if not r:
                        break
                    lost = 0
                else:
                    self.walk("w", 0.15, record=False)
                    continue
            lost = 0
            rel = (r["x"] - 0.5) * self.W * self.view_deg_per_px
            if abs(rel) > 3:
                self.turn_deg(rel)
                self.look()
            # дійшли до місця, звідки знімали «здалеку» (або вже бачимо фото «впритул»)
            if (which == "far" and r["scale"] >= 0.97) or (which == "near" and r["scale"] >= 0.7):
                break
            sec = 0.55 if r["scale"] < 0.6 else 0.35 if r["scale"] < 0.85 else 0.2
            if not self.walk("w", sec, record=False):
                if r["scale"] >= 0.9:
                    break  # уперлись уже біля стіни зі сховищем
                # уперлись у стіл на шляху: назад і вбік, щоразу трохи далі; після трьох спроб — в інший бік
                tries += 1
                if tries > 3:
                    side, tries = -side, 1
                self.walk("s", 0.3, record=False)
                self.walk("d" if side > 0 else "a", 0.35 + 0.3 * tries, record=False)
        return self.dock(st, quiet=True)

    # ------------------------------------------------------------------ дорога назад
    def _segs(self):
        segs = []
        for h, k, sec in self.path:  # злити однакові кроки
            if segs and segs[-1][1] == k and abs(sv.angle_diff(segs[-1][0], h)) < 6:
                segs[-1] = (segs[-1][0], k, segs[-1][2] + sec)
            else:
                segs.append((h, k, sec))
        return segs

    def _retrace(self, segs=None):
        """Тим самим шляхом назад до точки старту."""
        for h, k, sec in reversed(self._segs() if segs is None else segs):
            self.a.checkpoint()
            if self.heading is None or abs(sv.angle_diff(self.heading, h)) > 7:
                self.face(h, tol=4, tries=3)
            self.walk(OPP[k], sec, record=False)
        self.path, self.pos = [], (0.0, 0.0)

    def go_home(self):
        """До сховища: спершу приблизно тим самим шляхом, далі — по фото і пошук меню біля стіни."""
        segs = self._segs()
        st = self.home
        self.a.log(tr("sm.home_s", s=self.storage_name(st), n=len(segs)))
        self.a.emit("step", tr("sm.step_home_s", s=self.storage_name(st)))
        self._retrace(segs)
        if self._lm(st):
            if self.go_visual(st):
                return True
            self.a.log(tr("sm.no_storage", s=self.storage_name(st)))
            return False
        return self.dock(st)

    def _at_storage(self, st=None):
        """Біля прицілу меню сховища (а якщо задано st — саме цього: назва збігається)."""
        kind, _, title = self.look(menu=True, note="dock")["menu"]
        if kind != "storage":
            return False
        want = (st or {}).get("title") or ""
        if not want or not title:
            return True
        a, b = set(w for w in want.split() if len(w) > 2), set(w for w in title.split() if len(w) > 2)
        return title == want or bool(a & b)

    def dock(self, st=None, quiet=False):
        """Стати перед сховищем: повернутись на нього, підійти до стіни, а якщо меню нема —
        покрутити камерою і пошукати вбік (кроки туди-сюди все ширше)."""
        st = st or self.home
        heading = st["heading"]

        def check(sweep=True):
            for d in ((0, 15, -15, 30, -30) if sweep else (0,)):
                self.a.checkpoint()
                if d:
                    self.face((heading + d) % 360, tol=4, tries=2)
                if self._at_storage(st):
                    if d:  # знайшли під кутом — спробувати стати рівно (меню може лишитись)
                        self.face(heading, tol=4, tries=2)
                        if not self._at_storage(st):
                            self.face((heading + d) % 360, tol=4, tries=2)
                    return True
            self.face(heading, tol=4, tries=2)
            return False
        self.face(heading, tol=3)
        if check(sweep=False):
            return True
        for _ in range(int(self.s.get("dock_forward", 6))):  # підійти до стіни зі сховищем
            moved = self.walk("w", 0.2, record=False)
            if check(sweep=False):
                return True
            if not moved:
                break  # уперлися в стіну
        if self._slide_to_lm(st, heading):
            return True
        if check():
            return True
        pos, side = 0.0, 1
        for i in range(1, int(self.s.get("dock_search", 8)) + 1):
            target = side * 0.3 * i
            key = "d" if target > pos else "a"
            self.walk(key, abs(target - pos), record=False)
            pos, side = target, -side
            self.walk("w", 0.15, record=False)
            if check():
                return True
        if not quiet:
            self.a.log(tr("sm.no_storage", s=self.storage_name(st)))
        return False

    def _slide_to_lm(self, st, heading):
        """Біля стіни, але меню нема: якщо видно «фото впритул» — йти вбік, поки сховище не стане по центру."""
        if not self._lm(st):
            return False
        for _ in range(int(self.s.get("slide_steps", 12))):
            self.a.checkpoint()
            which, r = self._locate(st)
            if not r:
                return False
            rel = (r["x"] - 0.5) * self.W * self.view_deg_per_px
            if abs(rel) < 4:
                return self._at_storage(st)
            self.walk("d" if rel > 0 else "a", 0.2, record=False)
            self.face(heading, tol=4, tries=2)
            if self._at_storage(st):
                return True
        return False

    # ------------------------------------------------------------------ захід
    def begin(self):
        """Перед заходом: де ми? Біля сховища — запам'ятати його (і зробити фото, якщо ще нема).
        Деінде — знайти відоме сховище по фото."""
        L = self.look(menu=True, note="start")
        if self.heading is None:
            self.a.log(tr("sm.no_compass"))
            return False
        kind, _, title = L["menu"]
        if kind == "storage":
            self.home = self._remember(title, self.heading)
            if not self._lm(self.home):
                self._capture(self.home)
            elif not self.checked.get(self.home["id"]):
                # раз за сесію: чи впізнається місце (може, переїхали в інший будинок або переставили сейф)
                self.checked[self.home["id"]] = True
                if not self._locate(self.home)[1]:
                    self.face(self.home["heading"], tol=4, tries=2)
                    if not self._locate(self.home)[1]:
                        self.a.log(tr("sm.lm_renew", s=self.storage_name(self.home)))
                        self._capture(self.home)
            return True
        known = sorted((st for st in self.storages() if self._lm(st)), key=lambda st: -st.get("used", 0))
        if self.home in known:
            known.remove(self.home)
            known.insert(0, self.home)
        for st in known[:2]:
            self.a.log(tr("sm.find_storage", s=self.storage_name(st)))
            if self.go_visual(st):
                self.home = self._remember(self.look(menu=True)["menu"][2] or st.get("title", ""), self.heading)
                return True
        if self.home is None:
            # сховище невідоме — як раніше: «сховище там, куди зараз дивимось»
            self.a.log(tr("sm.start_not_safe"))
            self.home = {"title": "", "kind": "storage", "heading": self.heading}
        return True

    def peek(self):
        """Не відходячи від сховища: розвернутись до кімнати і порахувати дозрілі столи."""
        if not self.begin():
            return 0
        self.a.emit("step", tr("sm.step_peek"))
        found = self.scan(center=(self.safe_heading + 180) % 360, span=self.s.get("peek_span", 200))
        self.face(self.safe_heading, tol=4)
        return len(found)

    def _deposit(self, stats, deposit):
        """Скласти мішки тут; якщо сховище повне або не відкрилось — в інше відоме сховище."""
        res = deposit(stats, self.storage_name())
        if res in (None, "ok"):
            self.carrying = False
            return True
        for st in [st for st in self.storages() if st is not self.home and self._lm(st)]:
            self.a.log(tr("sm.try_other", s=self.storage_name(st)))
            if self.go_visual(st):
                self.home = self._remember(self.look(menu=True)["menu"][2] or st.get("title", ""), self.heading)
                res = deposit(stats, self.storage_name())
                if res in (None, "ok"):
                    self.carrying = False
                    return True
        self.carrying = True
        return False

    def cycle(self, stats, deposit):
        """Один захід: зібрати все дозріле і скласти в сховище. deposit(stats, назва) — складання (з двигуна),
        повертає 'ok' / 'closed' / 'full'."""
        if not self.begin():
            return
        self.path, self.pos, self.blocked, self.used = [], (0.0, 0.0), [], set()
        mp = self.s.get("map")
        real_home = bool(self.home and self.home.get("title"))
        if (self.survey_req or not mp) and not real_home:
            # старт не біля сховища: спершу знайти сейф чи шафу, обходячи все, що видно (столи — збираючи)
            self.survey_req = False
            self.a.emit("cfg_set", "smart", "survey_req", False)
            if self.survey(stats, fresh=True, roam=True) == "rehome":
                real_home = True
                self.survey_req = True
        if (self.survey_req or not mp) and real_home:
            # перший раз (або на прохання): обійти всю кімнату, порахувати столи, знайти сховища
            self.survey_req = False
            self.a.emit("cfg_set", "smart", "survey_req", False)
            self.survey(stats, fresh=True)
            targets = []
        elif stats.get("surveyed"):
            targets = []   # розвідка без сховища вже обійшла все, що видно
        elif mp and not mp.get("icons", True) and real_home:
            # у цій кімнаті над столами нема іконок — обходити всі відомі столи по ромбиках
            self.survey(stats, fresh=False)
            targets = []
        else:
            self.a.emit("step", tr("sm.step_scan"))
            targets = self.scan(center=(self.safe_heading + 180) % 360, span=360)
            if self.seen_markers < len(self.s.get("tables", [])) and real_home:
                # здалеку видно не всі столи (іконки показуються лише зблизька) — обійти всі відомі столи
                targets = []
                self.a.log(tr("sm.icons_near"))
                if mp and self.seen_markers * 2 <= len(self.s.get("tables", [])):
                    mp["icons"] = False   # здалеку видно менше половини — далі чекати по таймеру росту
                    self.a.emit("cfg_set", "smart", "map", mp)
                self.survey(stats, fresh=False)
        if not stats.get("surveyed"):
            self.a.log(tr("sm.seen", n=len(targets)))
        done = 0
        limit = int(self.s.get("max_tables", 12))
        stats["table_n"] = len(targets)
        self.a.emit("progress", 0, max(1, len(targets)))
        t_end = time.time() + self.s.get("cycle_timeout_min", 8) * 60
        while targets and done < limit and time.time() < t_end:
            self.a.checkpoint()
            t = targets[0]
            self.a.emit("step", tr("sm.step_go"))
            res = self.approach(t)
            if res == "harvest":
                name = self.table_name()
                self.harvest(name, stats)
                done += 1
            elif res == "not_ready":
                name = self.table_name()
                stats["not_ready"] += 1
                stats["tables"][name] = "not_ready"
                self.a.emit("table", name, "not_ready")
                self.blocked.append(t["bearing"])
                done += 1
            else:
                stats["missed"] += 1
                self.blocked.append(t["bearing"])
                self.a.log(tr("sm.fail", r=tr("sm.r_" + res)))
            stats["table_i"] = done
            self.a.emit("progress", done, max(done + 1, stats.get("table_n", 0)))
            self.walk("s", self.s.get("back_after", 0.3))
            # що ще дозріле видно звідси (спершу поточний кадр, потім огляд)
            L = self.look()
            here = [{"bearing": self.bearing(m), "h": m["h"], "ready": True} for m in self.ready(L)]
            if len(self.blocked) >= int(self.s.get("max_fails", 4)):
                break
            targets = here or self.scan()
        if done == 0 and not stats["missed"] and not stats.get("surveyed"):
            self.a.log(tr("sm.nothing"))
        if self.path or stats["harvested"] or self.carrying:
            if self.go_home():
                if stats["harvested"] or self.carrying:
                    self._deposit(stats, deposit)
            else:
                stats["safe_fail"] = stats.get("safe_fail", 0) + 1
                if stats["harvested"]:
                    self.carrying = True
        else:
            self.face(self.safe_heading, tol=4)
        stats["storage"] = self.storage_name()
