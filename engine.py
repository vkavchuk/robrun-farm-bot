"""
ROB RUN Farm Bot — двигун: конфіг, «зір» (шаблони, компас), проходження маршруту, сейф, запис маршруту.
"""

import copy
import ctypes
import json
import os
import queue
import sys
import threading
import time

if "PySide6" not in sys.modules:  # вікно на Qt саме вмикає Per-Monitor DPI v2
    try:  # щоб координати екрану, миші і скріншотів збігались при масштабі Windows 125/150%
        ctypes.windll.shcore.SetProcessDpiAwareness(2)
    except Exception:
        pass

import shutil

import pydirectinput as di
from pynput import keyboard as pk
from pynput import mouse as pm

from i18n import money, table_name, tr

di.PAUSE = 0.0
di.FAILSAFE = False

# назви сховищ (заголовки вікна), як у smartvision — тут копія, щоб двигун не тягнув cv2 до старту
STORAGE_WORDS = ("SAFE", "WARDROBE", "CLOSET", "CABINET", "LOCKER", "STORAGE", "CHEST", "DRAWER", "DRESSER",
                 "CUPBOARD", "STASH")

APP_NAME = "ROB RUN Farm Bot"
APP_VERSION = "3.6.5"
APP_AUTHOR = "Vito"
APP_SIGN = "by Vito <3"
APP_BUILT = "2026-12-27"  # дата збірки (рік-місяць-день)
APP_SINCE = "2026-12"  # коли почато проєкт
UPDATE_REPO = "vkavchuk/robrun-farm-bot"  # "власник/репозиторій" на GitHub, звідки брати оновлення (Releases)

# RES — файли, вбудовані в програму (шаблони за замовчуванням); APP_DIR — де лежить exe / скрипт
APP_DIR = os.path.dirname(sys.executable if getattr(sys, "frozen", False) else os.path.abspath(__file__))
RES = getattr(sys, "_MEIPASS", APP_DIR)
# встановлена програма: зібрана PyInstaller або вбудований Python поруч (папки runtime + app)
INSTALLED = bool(getattr(sys, "frozen", False)) or \
    os.path.exists(os.path.join(APP_DIR, os.pardir, "runtime", "pythonw.exe"))


def _data_dir():
    """Дані користувача: %APPDATA%\\RobRunFarmBot. Портативний режим — файл portable.txt поруч з exe."""
    if os.path.exists(os.path.join(APP_DIR, "portable.txt")):
        return APP_DIR
    root = os.environ.get("APPDATA") or os.path.expanduser("~")
    return os.path.join(root, "RobRunFarmBot")


DATA = _data_dir()
BASE = DATA  # шляхи шаблонів «templates/...» рахуються від папки даних
CONFIG_PATH = os.path.join(DATA, "config.json")
STATS_PATH = os.path.join(DATA, "stats.json")


def ensure_data():
    """Створити папку даних і докласти шаблони за замовчуванням, яких ще нема (свої шаблони не чіпає)."""
    os.makedirs(os.path.join(DATA, "templates"), exist_ok=True)
    src = os.path.join(RES, "templates")
    if os.path.isdir(src) and os.path.normcase(os.path.abspath(src)) != \
            os.path.normcase(os.path.abspath(os.path.join(DATA, "templates"))):
        for name in os.listdir(src):
            dst = os.path.join(DATA, "templates", name)
            if not os.path.exists(dst):
                try:
                    shutil.copy2(os.path.join(src, name), dst)
                except OSError:
                    pass

DEFAULT_CONFIG = {
    "settings": {"grow_wait_min": 60, "retry_min": 10, "storage_pitch": 0, "start_delay": 3, "after_move_pause": 0.15,
                 "px_per_90deg": 600, "key_hold": 0.08, "focus_guard": True, "max_errors": 5,
                 "max_lost_cycles": 3, "debug_shots": True},
    # ціна одного мішка: зелений $4.000, золотий $8.000 (з підказки в грі: 6 шт ≈ $48.000),
    # фіолетовий — оцінка зі скріна. Якщо learn = True, ціни уточнюються з різниці суми сейфа.
    "prices": {"green": 4000, "purple": 26000, "gold": 8000, "learn": True},
    "harvest": {"key": "e", "mode": "press", "duration": 5.5, "pickup_presses": 0,
                "pickup_key": "e", "pickup_gap": 0.4, "after": 0.3, "check_not_ready": True},
    # біля сейфа: E (Open) → знайти всі Harvest Bag у BAG і на кожному G → Esc
    "deposit": [{"type": "press", "key": "e", "times": 1, "gap": 1.2},
                {"type": "stash_bags", "key": "g"},
                {"type": "wait", "sec": 0.3},
                {"type": "press", "key": "escape", "times": 1, "gap": 0.8}],
    "vision": {"threshold": 0.8, "search_region": None,
               # смуга компаса зверху екрану, частки екрану: [зліва, зверху, ширина, висота]
               "compass_region": [0.3, 0.02, 0.4, 0.07],
               "compass_threshold": 0.85,
               # відкритий сейф: панель BAG (мішки) і сума над панеллю LARGE SAFE
               "bag_region": [0.575, 0.165, 0.25, 0.66],
               "safe_money_region": [0.45, 0.13, 0.12, 0.045],
               # смуга заголовків відкритого сейфа: «LARGE SAFE $158.000 | BAG $758.160»;
               # сума лівіше header_split (частка ширини екрану) — сейф, правіше — BAG
               "header_region": [0.30, 0.125, 0.55, 0.055], "header_split": 0.575,
               "templates": {"harvest_prompt": "templates/harvest.png",
                             "not_ready": "templates/not_ready.png",
                             "harvest_bag": "templates/harvest_bag.png",
                             "compass_N": "templates/compass_N.png",
                             "compass_E": "templates/compass_E.png",
                             "compass_S": "templates/compass_S.png",
                             "compass_W": "templates/compass_W.png"},
               # на якій ширині екрану знятий кожен шаблон (шаблони з бота — зі скрінів 2000px)
               "template_width": {"compass_N": 2000, "compass_S": 2000,
                                  "harvest_prompt": 2000, "harvest_bag": 2000}},
    "route": [],
    # чотири варіанти маршруту для будинків, повернутих на N / E / S / W; route — активний з них
    "routes": {},
    "route_side": None,
    # режим роботи: "route" — за записаним маршрутом, "smart" — сам шукає дозрілі столи
    "mode": "route",
    # розумний режим: маршрут «6 столів» (або свій) для сторони, яку бот визначає за компасом біля сховища;
    # mirror — перший ряд праворуч від сховища; confirm_min — контрольний прохід після повного збору
    "smart": {"table_count": 6, "watch_min": 4, "save_frames": True, "mirror": False, "confirm_min": 5,
              "max_miss": 3},
    "ui": {"lang": "uk", "theme": "light"},
    "update": {"auto": True, "skip": ""},
}

SIDES = "NESW"


def load_json(path, default):
    try:
        with open(path, encoding="utf-8") as f:
            return json.load(f)
    except (FileNotFoundError, json.JSONDecodeError):
        return copy.deepcopy(default)


def save_json(path, data):
    tmp = path + ".tmp"
    with open(tmp, "w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False, indent=2)
    os.replace(tmp, path)


def load_config():
    ensure_data()
    cfg = load_json(CONFIG_PATH, None) or copy.deepcopy(DEFAULT_CONFIG)
    # доповнити відсутні ключі значеннями за замовчуванням
    for k, v in DEFAULT_CONFIG.items():
        if k not in cfg:
            cfg[k] = copy.deepcopy(v)
        elif isinstance(v, dict):
            for k2, v2 in v.items():
                cfg[k].setdefault(k2, copy.deepcopy(v2))
    cfg["prices"].setdefault("green", DEFAULT_CONFIG["prices"]["green"])
    for k, v in DEFAULT_CONFIG["vision"]["templates"].items():
        cfg["vision"]["templates"].setdefault(k, v)
    if cfg.get("mode") not in ("route", "smart"):
        cfg["mode"] = "smart"   # 3.4.0 мала окремий режим «План» — тепер це розумний режим
    fix_deposit_slots(cfg)
    link_routes(cfg)
    return cfg


# ----------------------------------------------------------------------- компас: букви і градуси
COMPASS = {"N": 0, "NE": 45, "E": 90, "SE": 135, "S": 180, "SW": 225, "W": 270, "NW": 315}
COMPASS_ORDER = ["N", "NE", "E", "SE", "S", "SW", "W", "NW"]


def nearest_side(deg):
    return SIDES[int(round((float(deg) % 360) / 90.0)) % 4]


def align_target(s):
    """Крок «Компас» → (буква або None, градуси). Буква: {"heading": "N"}; число: {"deg": 300}."""
    if "deg" in s and s.get("deg") is not None:
        d = float(s["deg"]) % 360
        return None, d
    h = str(s.get("heading", "N")).upper()
    if h in COMPASS:
        return h, float(COMPASS[h])
    try:
        return None, float(h) % 360
    except ValueError:
        return "N", 0.0


def align_label(s):
    h, d = align_target(s)
    return h if h else f"{d:.0f}°"


def set_align(s, value):
    """Записати в крок «Компас» букву (N, NE …) або число градусів 0–359. False — значення не підходить."""
    v = str(value).strip().upper().rstrip("°").strip()
    if v in COMPASS:
        s.pop("deg", None)
        s["heading"] = v
        return True
    try:
        d = float(v.replace(",", "."))
    except ValueError:
        return False
    if not 0 <= d <= 360:
        return False
    d = round(d) % 360
    letter = next((k for k, x in COMPASS.items() if x == d), None)
    if letter:
        s.pop("deg", None)
        s["heading"] = letter
    else:
        s.pop("heading", None)
        s["deg"] = d
    return True


def _set_deg(s, d):
    d = round(float(d)) % 360
    s.pop("heading", None)
    s.pop("deg", None)
    set_align(s, d)


# ----------------------------------------------------------------------- 4 сторони
def guess_side(route):
    """Сторона маршруту = куди дивиться камера біля сейфа (останній «компас» перед кроком «Сейф»)."""
    last = None
    for s in route:
        if s.get("type") == "align":
            last = nearest_side(align_target(s)[1])
        elif s.get("type") == "deposit" and last:
            return last
    heads = [nearest_side(align_target(s)[1]) for s in route if s.get("type") == "align"]
    return heads[0] if heads else None


def link_routes(cfg):
    """cfg["route"] — той самий список, що й cfg["routes"][активна сторона]."""
    routes = cfg.get("routes")
    if not isinstance(routes, dict):
        routes = {}
    for h in SIDES:
        if not isinstance(routes.get(h), list):
            routes[h] = []
    side = cfg.get("route_side")
    if side not in tuple(SIDES):
        side = guess_side(cfg.get("route") or []) or "N"
    if cfg.get("route") and not routes[side]:
        routes[side] = cfg["route"]  # перехід зі старих версій: один маршрут → його сторона
    cfg["routes"], cfg["route_side"] = routes, side
    cfg["route"] = routes[side]
    return cfg


def rotate_route(route, k):
    """Повернути маршрут на k×90° за годинниковою: N→E→S→W. Рухи і повороти — відносні, тож
    змінюються лише букви компаса."""
    out = copy.deepcopy(route)
    for s in out:
        if s.get("type") == "align":
            _set_deg(s, align_target(s)[1] + 90 * k)
    return out


def mirror_route(route):
    """Дзеркало зліва-направо: A↔D, повороти в інший бік, E↔W на компасі."""
    swap_k = {"a": "d", "d": "a"}
    out = copy.deepcopy(route)
    for s in out:
        t = s.get("type")
        if t == "move":
            if "key" in s:
                s["key"] = swap_k.get(s["key"], s["key"])
            if "keys" in s:
                s["keys"] = [swap_k.get(k, k) for k in s["keys"]]
        elif t == "turn":
            if "deg" in s:
                s["deg"] = -s["deg"]
            if "dx" in s:
                s["dx"] = -s["dx"]
        elif t == "align":
            _set_deg(s, 360 - align_target(s)[1])
    return out


def renumber_tables(cfg):
    """Столи «Стіл 4…9» → «Стіл 1…6» за порядком в активному маршруті. Повертає {старе: нове}."""
    import re
    names = [s.get("name", "") for s in cfg["route"] if s.get("type") == "harvest"]
    nums = []
    for n in names:
        m = re.fullmatch(r"(?:Стіл|Table)\s*(\d+)", n.strip())
        if not m:
            return {}
        nums.append(int(m.group(1)))
    if not nums or nums == list(range(1, len(nums) + 1)) or len(set(names)) != len(names):
        return {}
    mapping = {old: f"Стіл {i}" for i, old in enumerate(names, 1)}
    for route in cfg["routes"].values():
        for s in route:
            if s.get("type") == "harvest" and s.get("name") in mapping:
                s["name"] = mapping[s["name"]]
    return mapping


def fix_deposit_slots(cfg):
    """Кліки (F7), записані в маршруті одразу після сейфа (F9), — це клітинки з мішками.
    Переносимо їх у дії сейфа як «навести мишку + G», бо кліком предмети не перекидаються."""
    route, out, slots = cfg.get("route", []), [], []
    i = 0
    while i < len(route):
        s = route[i]
        out.append(s)
        i += 1
        if s.get("type") == "deposit":
            while i < len(route) and route[i].get("type") in ("click", "hover_key"):
                r = route[i]
                slots.append({"type": "hover_key", "x": int(r["x"]), "y": int(r["y"]), "key": "g", "times": 1})
                i += 1
    if not slots:
        return 0
    old = cfg.get("deposit") or []
    presses = [d for d in old if d.get("type") == "press"]
    open_k = presses[0]["key"] if presses else "e"
    close_k = presses[-1]["key"] if len(presses) > 1 else "escape"
    cfg["route"] = out
    cfg["deposit"] = ([{"type": "press", "key": open_k, "times": 1, "gap": 1.2}] + slots +
                      [{"type": "stash_bags", "key": "g"},  # добирає мішки, які лягли не в записані клітинки
                       {"type": "wait", "sec": 0.3},
                       {"type": "press", "key": close_k, "times": 1, "gap": 0.8}])
    return len(slots)


STEP_KIND = {"move": "move", "turn": "turn", "align": "turn", "harvest": "harvest", "deposit": "safe",
             "wait": "wait", "press": "key", "hover_key": "key", "stash_bags": "safe", "click": "key", "log": "wait"}


def step_text(s):
    t = s.get("type")
    if t == "move":
        keys = " + ".join(k.upper() for k in (s.get("keys") or [s.get("key", "?")]))
        return tr("step.move", k=keys, h=s.get("hold"))
    if t == "turn":
        return tr("step.turn", d=s["deg"]) if "deg" in s else tr("step.turn_px", d=s.get("dx", 0))
    if t == "harvest":
        return tr("step.harvest", n=table_name(s.get("name")))
    if t == "deposit":
        return tr("step.deposit")
    if t == "wait":
        return tr("step.wait", s=s.get("sec"))
    if t == "door":
        return tr("step.door_" + ("close" if s.get("action") == "close" else "open"),
                  k=str(s.get("key", "e")).upper())
    if t == "press":
        return tr("step.press", k=s.get("key", "").upper()) + (f" ×{s['times']}" if s.get("times", 1) > 1 else "")
    if t == "stash_bags":
        return tr("step.stash", k=s.get("key", "g").upper())
    if t == "hover_key":
        return tr("step.hover", x=s.get("x"), y=s.get("y"), k=s.get("key", "g").upper())
    if t == "click":
        return tr("step.click", x=s.get("x"), y=s.get("y"))
    if t == "log":
        return s.get("text", "")
    if t == "align":
        return tr("step.align", h=align_label(s))
    return json.dumps(s, ensure_ascii=False)


# ======================================================================= Vision
class Vision:
    def __init__(self, vcfg, log):
        self.enabled, self.templates, self.cfg = False, {}, vcfg
        try:
            import cv2
            import mss
            import numpy as np
        except ImportError:
            log(tr("e.vision_off"))
            return
        self.cv2, self.np = cv2, np
        self.sct = mss.MSS() if hasattr(mss, "MSS") else mss.mss()
        for name, path in vcfg.get("templates", {}).items():
            full = path if os.path.isabs(path) else os.path.join(BASE, path)
            if os.path.exists(full):
                data = np.fromfile(full, dtype=np.uint8)  # працює з кирилицею в шляху
                img = cv2.imdecode(data, cv2.IMREAD_GRAYSCALE)
                if img is not None:
                    self.templates[name] = img
        self.enabled = bool(self.templates)
        log(tr("e.vision", t=", ".join(self.templates) if self.enabled else tr("e.vision_none")))

    def has(self, name):
        return self.enabled and name in self.templates

    def tscale(self, name):
        """Масштаб шаблону: ширина екрану зараз / ширина екрану, на якому шаблон зняли.
        Шаблони з бота зняті на скрінах 2000px; зняті кнопкою «📷» — на твоєму екрані (масштаб 1)."""
        if name == "harvest_bag" and self.cfg.get("bag_scale"):
            return float(self.cfg["bag_scale"])  # підібраний на справжньому сейфі
        w = self.sct.monitors[1]["width"]
        src = self.cfg.get("template_width", {}).get(name) or w
        return w / float(src)

    def grab_bgr(self, frac):
        """Кольоровий скріншот частини екрану (BGR) і монітор-прямокутник."""
        m = self.sct.monitors[1]
        if frac:
            mon = {"left": m["left"] + int(m["width"] * frac[0]), "top": m["top"] + int(m["height"] * frac[1]),
                   "width": max(1, int(m["width"] * frac[2])), "height": max(1, int(m["height"] * frac[3]))}
        else:
            mon = dict(m)
        return self.np.ascontiguousarray(self.np.array(self.sct.grab(mon))[:, :, :3]), mon

    def scaled(self, name):
        """Шаблон, приведений до масштабу поточного екрану."""
        return self._tpl(name, self.tscale(name))

    def grab_frac(self, frac):
        """Скріншот частини екрану; frac = [зліва, зверху, ширина, висота] у частках або None (весь)."""
        m = self.sct.monitors[1]
        if frac:
            mon = {"left": m["left"] + int(m["width"] * frac[0]), "top": m["top"] + int(m["height"] * frac[1]),
                   "width": max(1, int(m["width"] * frac[2])), "height": max(1, int(m["height"] * frac[3]))}
        else:
            mon = dict(m)
        gray = self.cv2.cvtColor(self.np.array(self.sct.grab(mon)), self.cv2.COLOR_BGRA2GRAY)
        return gray, mon

    def _tpl(self, name, s):
        tpl = self.templates[name]
        if s == 1.0:
            return tpl
        return self.cv2.resize(tpl, None, fx=s, fy=s,
                               interpolation=self.cv2.INTER_AREA if s < 1 else self.cv2.INTER_LINEAR)

    def match(self, name, gray, thr):
        """Найкращий збіг з урахуванням масштабу. Повертає (score, (x, y), (w, h)) у координатах gray."""
        base = self.tscale(name)
        # точний масштаб ± невеликий запас на округлення
        scales = [base] if abs(base - 1.0) < 1e-6 else [base, base * 0.97, base * 1.03]
        best = (0.0, (0, 0), (0, 0))
        for s in scales:
            t = self._tpl(name, s)
            if t.shape[0] > gray.shape[0] or t.shape[1] > gray.shape[1] or min(t.shape) < 5:
                continue
            _, sc, _, loc = self.cv2.minMaxLoc(self.cv2.matchTemplate(gray, t, self.cv2.TM_CCOEFF_NORMED))
            if sc > best[0]:
                best = (sc, loc, (t.shape[1], t.shape[0]))
            if sc >= thr:
                break
        return best

    def find(self, name):
        gray, _ = self.grab_frac(self.cfg.get("search_region"))
        return self.match(name, gray, self.cfg.get("threshold", 0.8))[0] >= self.cfg.get("threshold", 0.8)

    def table_icons(self, thr=None, scale=0.5):
        """Іконки над столами на екрані: [{"x", "y", "ready", "score"}] (екранні координати центру).
        Рамку іконки шукаємо шаблоном «Harvest» (він схожий і на іконку «росте», тому поріг нижчий),
        а «готово» відрізняємо за лаймово-зеленою галочкою: в іконці з годинником зеленого нема."""
        if not self.has("harvest_prompt"):
            return []
        thr = float(self.cfg.get("icon_threshold", 0.68)) if thr is None else thr
        cv2, np = self.cv2, self.np
        bgr, mon = self.grab_bgr(self.cfg.get("search_region"))
        s = self.tscale("harvest_prompt")
        small = cv2.resize(bgr, None, fx=scale, fy=scale, interpolation=cv2.INTER_AREA)
        gray = cv2.cvtColor(small, cv2.COLOR_BGR2GRAY)
        found = []   # (score, x, y, w, h) — іконка буває меншою, коли стіл далі
        for k in self.cfg.get("icon_scales", (1.0, 0.86, 0.74, 1.15)):
            tpl = self._tpl("harvest_prompt", s * scale * k)
            if tpl.shape[0] > gray.shape[0] or tpl.shape[1] > gray.shape[1] or min(tpl.shape) < 6:
                continue
            res = cv2.matchTemplate(gray, tpl, cv2.TM_CCOEFF_NORMED)
            th_, tw = tpl.shape
            for _ in range(10):
                _, sc, _, loc = cv2.minMaxLoc(res)
                if sc < thr:
                    break
                x, y = loc
                res[max(0, y - th_):y + th_ + 1, max(0, x - tw):x + tw + 1] = -1
                found.append((sc, x, y, tw, th_))
        found.sort(reverse=True)
        out, taken = [], []
        for sc, x, y, tw, th_ in found:
            cx, cy = x + tw / 2, y + th_ / 2
            if any(abs(cx - a) < max(tw, b2) * 0.7 and abs(cy - c) < max(th_, b2) * 0.7 for a, c, b2 in taken):
                continue
            taken.append((cx, cy, max(tw, th_)))
            crop = small[y:y + th_, x:x + tw]
            hsv = cv2.cvtColor(crop, cv2.COLOR_BGR2HSV)
            lime = ((hsv[..., 0] >= 30) & (hsv[..., 0] <= 55) & (hsv[..., 1] > 110) & (hsv[..., 2] > 140)).mean()
            out.append({"x": mon["left"] + int(cx / scale), "y": mon["top"] + int(cy / scale),
                        "ready": bool(lime > 0.008), "score": float(sc), "lime": float(lime)})
        return out

    def find_screen(self, name, frac, thr):
        """Де на екрані шаблон: (x, y) центру в екранних координатах або None."""
        gray, mon = self.grab_frac(frac)
        sc, loc, (w, h) = self.match(name, gray, thr)
        if sc < thr:
            return None
        return mon["left"] + loc[0] + w // 2, mon["top"] + loc[1] + h // 2

    def compass_offset(self, heading):
        """Де на компасі буква heading (N/E/S/W) відносно центру екрану.
        Повертає (зсув_у_пікселях, score) або (None, score), якщо букви не видно."""
        name = "compass_" + heading
        if not self.has(name):
            return None, 0.0
        m = self.sct.monitors[1]
        gray, mon = self.grab_frac(self.cfg.get("compass_region", [0.3, 0.02, 0.4, 0.07]))
        thr = self.cfg.get("compass_threshold", 0.85)
        score, loc, (w, h) = self.match(name, gray, thr)
        if score < thr:
            return None, score
        cx = mon["left"] + loc[0] + w / 2
        return cx - (m["left"] + m["width"] / 2), score

    def nearest_heading(self):
        """Яка з букв N/E/S/W зараз найближче до центру компаса (для запису маршруту)."""
        best = None
        for h in "NESW":
            off, _ = self.compass_offset(h)
            if off is not None and (best is None or abs(off) < abs(best[1])):
                best = (h, off)
        return best


# ======================================================================= Двигун бота
class Stopped(Exception):
    pass


class Engine:
    """Проходить маршрут у окремому потоці. Події для інтерфейсу — через чергу:
    log, state, step, progress, next, cycle_start, table, bags, cycle_done, gain, price."""

    def __init__(self, events: queue.Queue):
        self.ev = events
        self.running = threading.Event()
        self.stop_flag = threading.Event()
        self.skip_wait = threading.Event()
        self.thread = None
        self.held = set()
        self.cfg = None
        self.once = False
        self.game_hwnd = None
        self.need_focus = False
        self.stash_full = False
        self.vision = None
        self.scanner = None
        self.last_ok = {}  # стіл → коли востаннє зібрано (щоб не тиснути E на кущах, які ще ростуть)
        self.clock = time.time

    # --- службове
    def emit(self, *a):
        self.ev.put(a)

    def log(self, m):
        self.emit("log", m)

    @property
    def alive(self):
        return self.thread is not None and self.thread.is_alive()

    @staticmethod
    def foreground():
        try:
            return ctypes.windll.user32.GetForegroundWindow()
        except Exception:
            return None

    @staticmethod
    def window_title(hwnd):
        try:
            buf = ctypes.create_unicode_buffer(256)
            ctypes.windll.user32.GetWindowTextW(hwnd, buf, 256)
            return buf.value
        except Exception:
            return ""

    def checkpoint(self):
        if self.stop_flag.is_set():
            raise Stopped
        if not self.running.is_set():
            self.release_all()
            self.emit("state", "paused")
            self.running.wait()
            if self.stop_flag.is_set():
                raise Stopped
            self.emit("state", "running")
        # гра не у фокусі — не тиснемо клавіші в чуже вікно, чекаємо
        if self.need_focus and self.game_hwnd and self.cfg["settings"].get("focus_guard", True) \
                and self.foreground() != self.game_hwnd:
            self.release_all()
            self.emit("state", "focus")
            self.log(tr("e.focus_lost"))
            while self.foreground() != self.game_hwnd:
                if self.stop_flag.is_set():
                    raise Stopped
                time.sleep(0.3)
            self.emit("state", "running")
            self.log(tr("e.focus_back"))
            time.sleep(1.0)

    def sleep(self, sec, skippable=False):
        end = time.time() + sec
        while True:
            self.checkpoint()
            if skippable and self.skip_wait.is_set():
                self.skip_wait.clear()
                return True
            left = end - time.time()
            if left <= 0:
                return False
            time.sleep(min(0.05, left))

    def key_down(self, k):
        di.keyDown(k)
        self.held.add(k)

    def key_up(self, k):
        di.keyUp(k)
        self.held.discard(k)

    def tap(self, k, hold=None):
        """Натискання з утриманням: гра читає клавішу раз на кадр, миттєве down/up вона пропускає."""
        di.keyDown(k)
        time.sleep(hold if hold is not None else self.cfg["settings"].get("key_hold", 0.08))
        di.keyUp(k)

    def hover(self, x, y, wait=0.25):
        """Навести мишку так, щоб гра «побачила» наведення: стрибок + маленький рух."""
        di.moveTo(int(x), int(y))
        time.sleep(0.05)
        di.moveRel(3, 0, relative=True)
        time.sleep(0.03)
        di.moveRel(-3, 0, relative=True)
        self.sleep(wait)

    def release_all(self):
        for k in list(self.held):
            try:
                di.keyUp(k)
            except Exception:
                pass
        self.held.clear()

    # --- керування
    def start(self, cfg, once=False):
        if self.alive:
            self.running.set()
            return
        self.cfg, self.once = copy.deepcopy(cfg), once
        self.stop_flag.clear()
        self.skip_wait.clear()
        self.running.set()
        self.thread = threading.Thread(target=self._run, daemon=True)
        self.thread.start()

    def toggle(self, cfg):
        if not self.alive:
            self.start(cfg)
        elif self.running.is_set():
            self.running.clear()
            self.log(tr("e.paused"))
        else:
            self.running.set()
            self.log(tr("e.resumed"))

    def harvest_now(self):
        """«Зібрати зараз»: не чекати таймер і пройти всі столи, навіть ті, що «ростуть»."""
        self.last_ok.clear()
        self.skip_wait.set()

    def stop(self):
        self.stop_flag.set()
        self.running.set()
        self.release_all()

    # --- кроки
    def run_steps(self, steps, stats):
        for s in steps:
            self.checkpoint()
            self.emit("step", step_text(s))
            t = s["type"]
            if t == "move":
                keys = s.get("keys") or [s["key"]]
                for k in keys:
                    self.key_down(k)
                try:
                    self.sleep(s["hold"])
                finally:
                    for k in keys:
                        self.key_up(k)
                self.sleep(self.cfg["settings"].get("after_move_pause", 0.15))
            elif t == "press":
                for _ in range(s.get("times", 1)):
                    self.checkpoint()
                    self.tap(s["key"])
                    self.sleep(s.get("gap", 0.25))
            elif t == "turn":
                self.turn(s)
            elif t == "hover_key":
                self.hover(s["x"], s["y"], s.get("hover", 0.25))
                for _ in range(int(s.get("times", 1))):
                    self.checkpoint()
                    self.tap(s.get("key", "g"))
                    self.sleep(s.get("gap", 0.35))
            elif t == "click":
                di.moveTo(s["x"], s["y"])
                self.sleep(0.1)
                di.click(button=s.get("button", "left"))
                self.sleep(s.get("after", 0.4))
            elif t == "wait":
                self.sleep(s["sec"])
            elif t == "door":
                # двері: стати, E (відкрити або закрити), почекати, поки анімація дверей пройде
                self.tap(s.get("key", "e"))
                self.sleep(float(s.get("wait", 1.0)))
            elif t == "harvest":
                stats["table_i"] = stats.get("table_i", 0) + 1
                self.emit("progress", stats["table_i"], stats.get("table_n", 0))
                self.harvest(s, stats)
            elif t == "deposit":
                self.deposit(stats)
            elif t == "log":
                self.log(s["text"])
            elif t == "align":
                self.align_step(s)
            elif t == "stash_bags":
                self.stash_bags(s)

    def mouse_dx(self, dx):
        n = max(1, abs(int(dx)) // 40)
        done = 0
        for i in range(1, n + 1):
            self.checkpoint()
            t = round(dx * i / n)
            di.moveRel(t - done, 0, relative=True)
            done = t
            time.sleep(0.01)

    def align_step(self, s):
        """Крок «Компас»: буква — по знімку букви (найточніше), якщо знімок є; інакше і для чисел — за
        градусами, які бот читає з компаса (цифри 15, 30 … 345 і букви)."""
        letter, deg = align_target(s)
        if letter and letter in tuple(SIDES) and self.vision.has("compass_" + letter):
            return self.align(letter, s.get("tolerance", 3))
        return self.align_deg(deg, s.get("tol_deg", 2.0))

    def compass_deg(self):
        """Куди зараз дивиться камера, градуси 0–359 (OCR смуги компаса). None — не прочитали."""
        ocr = getattr(self.scanner, "ocr", None)
        if ocr is None or not getattr(ocr, "ok", False) or not (self.vision and self.vision.enabled):
            return None
        import smartvision as sv
        img = self.vision.grab_bgr(None)[0]
        x0, y0, x1, y1 = sv.frac_box(img.shape, sv.COMPASS_REGION)
        h, _ = sv.parse_heading(ocr.words(img[y0:y1, x0:x1]), x1 - x0)
        return h

    def align_deg(self, target, tol=2.0):
        """Повернути камеру на target градусів за компасом. Вчить чутливість миші (px_per_90deg)."""
        import smartvision as sv
        st = self.cfg["settings"]
        label = f"{target:.0f}°"
        h = self.compass_deg()
        tries = 0
        while h is None and tries < 3:   # цифри не прочитались — трохи повернути і ще раз
            self.mouse_dx(st["px_per_90deg"] / 6)
            self.sleep(0.25)
            h = self.compass_deg()
            tries += 1
        if h is None:
            self.log(tr("e.compass_deg_lost", d=label))
            return False
        for i in range(10):
            d = sv.angle_diff(h, target)
            if abs(d) <= tol:
                self.log(tr("e.cam_deg_ok", d=label, h=f"{h:.0f}"))
                return True
            ppd = st["px_per_90deg"] / 90.0
            move = d * ppd * (0.85 if i == 0 else 1.0)
            self.mouse_dx(move)
            self.sleep(0.25)
            new = self.compass_deg()
            if new is None:
                continue
            moved = sv.angle_diff(h, new)
            if abs(d) > 8 and abs(moved) > 3 and (moved > 0) == (d > 0):
                real = abs(move / moved) * 90
                if 300 < real < 30000:
                    st["px_per_90deg"] = round(st["px_per_90deg"] * 0.5 + real * 0.5)
            h = new
        self.log(tr("e.cam_deg_far", d=label, h=f"{h:.0f}"))
        return False

    def align(self, heading, tol=3):
        """Повертає камеру мишею, поки буква heading на компасі не стане під центральну рисочку."""
        if not self.vision.has("compass_" + heading):
            if heading in COMPASS:
                return self.align_deg(COMPASS[heading])
            self.log(tr("e.no_compass_tpl", h=heading))
            return
        # скільки пікселів миші на 1 піксель компаса; уточнюється по ходу
        gain = self.cfg["settings"].get("compass_gain", 0.0) or \
            self.cfg["settings"]["px_per_90deg"] / 90 * 0.28
        off, _ = self.vision.compass_offset(heading)
        tries = 0
        # букви не видно (наприклад, треба розвернутись на 180°) — крутимось кроками по ~60°, поки не з'явиться
        step = self.cfg["settings"]["px_per_90deg"] * 0.66
        while off is None and tries < 12:
            # якщо видно іншу букву — крутимось у бік, де має бути потрібна
            nb = self.vision.nearest_heading()
            direction = 1
            if nb:
                order = "NESW"
                diff = (order.index(heading) - order.index(nb[0])) % 4  # 1 = праворуч, 3 = ліворуч, 2 = позаду
                direction = -1 if diff == 3 else 1
            self.mouse_dx(step * direction)
            self.sleep(0.25)
            off, _ = self.vision.compass_offset(heading)
            tries += 1
        if off is None:
            self.log(tr("e.compass_lost", h=heading))
            return
        learned = bool(self.cfg["settings"].get("compass_gain"))
        for i in range(14):
            if abs(off) <= tol:
                break
            # перший рух пробний (40%), поки не знаємо точної чутливості
            move = off * gain * (1.0 if learned or i > 0 else 0.4)
            self.mouse_dx(move)
            self.sleep(0.2)
            new, _ = self.vision.compass_offset(heading)
            if new is None:  # перестрибнули — назад і менший крок
                self.mouse_dx(-move)
                self.sleep(0.2)
                gain *= 0.5
                continue
            moved = off - new
            if abs(moved) > 2 and (moved > 0) == (off > 0):  # підлаштувати коефіцієнт
                gain = max(0.05, min(50.0, abs(move / moved)))
            off = new
        self.cfg["settings"]["compass_gain"] = gain
        # компас: 15° ≈ 2.75% ширини екрану → з gain знаємо, скільки пікселів миші на 90°
        width = self.vision.sct.monitors[1]["width"]
        self.cfg["settings"]["px_per_90deg"] = round(gain * width * 0.165)
        self.emit("gain", gain, self.cfg["settings"]["px_per_90deg"])
        self.log(tr("e.cam_ok", h=heading, o=off) if off is not None else tr("e.cam_gone", h=heading))

    def turn(self, s):
        if "deg" in s:
            dx = int(s["deg"] / 90 * self.cfg["settings"]["px_per_90deg"])
        else:
            dx = int(s.get("dx", 0))
        dy = int(s.get("dy", 0))
        n = max(1, (abs(dx) + abs(dy)) // 40)
        sx, sy = dx / n, dy / n
        done_x = done_y = 0
        for i in range(1, n + 1):
            self.checkpoint()
            tx, ty = round(sx * i), round(sy * i)
            di.moveRel(tx - done_x, ty - done_y, relative=True)
            done_x, done_y = tx, ty
            time.sleep(0.01)
        self.sleep(0.2)

    def table_state(self):
        """Стіл перед прицілом: 'ready' | 'growing' | None (меню столу не видно).
        Головна ознака — меню біля прицілу «GROW TABLE»: пункт Harvest яскравий — готово, сірий — росте.
        Без розпізнавання тексту — за іконкою над столом (менш надійно)."""
        self.icon_info = None
        if not (self.vision and self.vision.enabled):
            return "ready"   # бачити нічого не можемо — по-старому: просто тиснемо E
        ocr = getattr(self.scanner, "ocr", None)
        if ocr is not None and getattr(ocr, "ok", False):
            import smartvision as sv
            img = self.vision.grab_bgr(None)[0]
            x0, y0, x1, y1 = sv.frac_box(img.shape, sv.MENU_REGION)
            crop = img[y0:y1, x0:x1]
            st, info = sv.harvest_state(crop, ocr.words(crop))
            self.icon_info = dict(info, src="menu")
            return st if st in ("ready", "growing") else None
        if not self.vision.has("harvest_prompt"):
            return "ready"
        icons = self.vision.table_icons()
        if not icons:
            return None
        m = self.vision.sct.monitors[1]
        cx, cy = m["left"] + m["width"] / 2, m["top"] + m["height"] / 2
        near = min(icons, key=lambda i: (i["x"] - cx) ** 2 + (i["y"] - cy) ** 2 * 0.5)
        self.icon_info = dict(near, src="icon")
        if abs(near["x"] - cx) > m["width"] * float(self.cfg["harvest"].get("icon_max_dx", 0.3)):
            return None
        return "ready" if near["ready"] else "growing"

    def _look_table(self, tries=3):
        """Подивитись на стіл: меню з'являється не миттєво після зупинки — кілька коротких спроб."""
        for k in range(tries):
            st = self.table_state()
            if st is not None:
                return st
            if k < tries - 1:
                self.sleep(0.25)
        return None

    def _heading(self):
        try:
            return self.compass_deg()
        except Exception:
            return None

    def _keep_heading(self, h0):
        """Після столу камера має дивитись туди ж, куди й до нього — щоб маршрут ішов однаково щоразу."""
        if h0 is None:
            return
        h = self._heading()
        if h is None:
            return
        d = (h - h0 + 540) % 360 - 180
        if abs(d) > float(self.cfg["harvest"].get("heading_tol", 2.0)):
            self.log(tr("e.heading_fix", a=f"{h:.0f}", b=f"{h0:.0f}"))
            self.align_deg(h0, tol=1.5)

    def _icon_note(self, name):
        """Для журналу: що саме бот побачив на іконці (щоб розібратись, якщо він помилився)."""
        i = getattr(self, "icon_info", None) or {}
        if i.get("src") == "menu":
            self.log(tr("e.menu_px", n=table_name(name), a=i.get("harvest_px", "?"), b=i.get("ref_px", "?")))
        elif i.get("src") == "icon":
            self.log(tr("e.icon", n=table_name(name), sc=f"{i['score']:.2f}", g=f"{i['lime'] * 100:.1f}"))
        self._debug_shot("table_growing")

    def _press_harvest(self, h, key):
        if h.get("mode", "press") == "hold":
            self.key_down(key)
            try:
                self.sleep(h.get("duration", 5.5))
            finally:
                self.key_up(key)
        else:
            self.tap(key)
            self.sleep(h.get("duration", 5.5))

    def harvest(self, s, stats):
        """Біля столу: подивитись на меню біля прицілу. Harvest яскравий — E і перевірити, що зібрано;
        сірий — одразу далі. Камеру не крутить і з місця не сходить, а курс після столу звіряє з компасом —
        тож маршрут щоразу однаковий, готовий стіл чи ні."""
        h = self.cfg["harvest"]
        name = s.get("name") or tr("step.table")
        key = h.get("key", "e")
        grow = self.cfg["settings"].get("grow_wait_min", 60) * 60
        ago = self.clock() - self.last_ok.get(name, 0)
        recent = ago < grow * 0.92
        h0 = self._heading() if h.get("keep_heading", True) else None
        turned = 0
        state = self._look_table()
        if state is None and h.get("seek", False):
            deg_px = self.cfg["settings"]["px_per_90deg"] / 90
            for deg in h.get("seek_degrees", [4, -4, 8, -8]):
                target = int(deg * deg_px)
                self.mouse_dx(target - turned)
                turned = target
                self.sleep(0.2)
                state = self._look_table(1)
                if state is not None:
                    self.log(tr("e.seek", n=table_name(name), d=deg))
                    stats.setdefault("seek", {})[name] = deg
                    break
        status = None
        if state is None:
            self._debug_shot("table_none")
            self.log(tr("e.no_menu2", n=table_name(name)))
            stats["missed"] += 1
            status = "miss"
        elif state == "growing":
            self._icon_note(name)
            status = "growing" if recent else "not_ready"
            if status == "growing":
                self.log(tr("e.growing", n=table_name(name), m=f"{ago / 60:.0f}"))
                stats["growing"] += 1
            else:
                self.log(tr("e.not_ready", n=table_name(name)))
                stats["not_ready"] += 1
        else:
            status = "fail"
            for attempt in range(2):
                if attempt:
                    self.log(tr("e.harvest_again", n=table_name(name)))
                self._press_harvest(h, key)
                self.sleep(0.4)
                if self._look_table(2) != "ready":
                    status = "ok"
                    break
            if status == "fail":
                self._debug_shot("table_fail")
                self.log(tr("rf.fail", n=table_name(name)))
                stats["not_ready"] += 1
            else:
                for _ in range(int(h.get("pickup_presses", 0))):
                    self.sleep(h.get("pickup_gap", 0.4))
                    self.tap(h.get("pickup_key", key))
                self.log(tr("e.harvested", n=table_name(name)))
                stats["harvested"] += 1
                self.last_ok[name] = self.clock()
                stats.setdefault("tt", {})[name] = round(time.time())
            self.sleep(h.get("after", 0.3))
        if turned:
            self.mouse_dx(-turned)
            self.sleep(0.15)
        self._keep_heading(h0)
        stats["tables"][name] = status
        self.emit("table", name, status)

    # --- сейф
    def mouse_dy(self, dy):
        """Камера вгору/вниз (dy > 0 — вниз)."""
        n = max(1, abs(int(dy)) // 40)
        done = 0
        for i in range(1, n + 1):
            self.checkpoint()
            t_ = round(dy * i / n)
            di.moveRel(0, t_ - done, relative=True)
            done = t_
            time.sleep(0.01)

    def storage_in_view(self):
        """Чи перед прицілом меню сховища (сейф / шафа / тумба…): True / False; None — не можемо прочитати."""
        ocr = getattr(self.scanner, "ocr", None)
        if ocr is None or not getattr(ocr, "ok", False) or not (self.vision and self.vision.enabled):
            return None
        import smartvision as sv
        img = self.vision.grab_bgr(None)[0]
        x0, y0, x1, y1 = sv.frac_box(img.shape, sv.MENU_REGION)
        words = ocr.words(img[y0:y1, x0:x1])
        kind = sv.parse_menu(words)[0]
        if kind == "storage":
            items = [w[0].strip().upper() for w in sorted(words, key=lambda w: w[2])]
            if "REPAIR" in items and ("OPEN" not in items or items.index("REPAIR") < items.index("OPEN")):
                if not getattr(self, "_repair_said", False):
                    self.log(tr("e.repair"))
                    self._repair_said = True
        return kind == "storage"

    def _aim_move(self, cur, new):
        ppd = self.cfg["settings"]["px_per_90deg"] / 90.0
        if new[0] != cur[0]:
            self.mouse_dx((new[0] - cur[0]) * ppd)
        if new[1] != cur[1]:
            self.mouse_dy((new[1] - cur[1]) * ppd)
        fwd = round(new[2] - cur[2], 2)
        if fwd:
            k = "w" if fwd > 0 else "s"
            self.key_down(k)
            try:
                self.sleep(abs(fwd))
            finally:
                self.key_up(k)
        self.sleep(0.25)

    def aim_storage(self):
        """Навести приціл на сховище, щоб E відкрила його: якщо меню не видно — камера вниз, трохи вбік,
        крок уперед. Повертає зсув (градуси вбік, градуси вниз, секунди вперед), який потім відкотити;
        None — не знайшли (камеру вже повернуто). Вдалий нахил униз запам'ятовується."""
        seen = self.storage_in_view()
        if seen is None:
            pitch = float(self.cfg["settings"].get("storage_pitch", 0) or 0)
            if pitch:
                self._aim_move((0, 0, 0), (0, pitch, 0))
            return (0, pitch, 0)
        if seen:
            return (0, 0, 0)
        learned = float(self.cfg["settings"].get("storage_pitch", 0) or 0)
        tries = ([(0, learned, 0)] if learned else []) + [
            (0, 8, 0), (0, 16, 0), (0, 24, 0), (-6, 14, 0), (6, 14, 0), (0, -8, 0),
            (0, 10, 0.15), (0, 20, 0.15), (-6, 16, 0.15), (6, 16, 0.15)]
        cur = (0, 0, 0)
        for tgt in tries:
            self.checkpoint()
            self._aim_move(cur, tgt)
            cur = tgt
            if self.storage_in_view():
                if tgt[0] == 0 and tgt[2] == 0 and tgt[1] != learned:
                    self.cfg["settings"]["storage_pitch"] = tgt[1]
                    self.emit("pitch", tgt[1])
                self.log(tr("e.storage_aimed", d=f"{tgt[1]:+.0f}", s=f"{tgt[0]:+.0f}", f=f"{tgt[2]:.2f}"))
                return cur
        self._aim_move(cur, (0, 0, 0))
        self.log(tr("e.storage_not_found"))
        return None

    def unaim_storage(self, cur):
        if cur and any(cur):
            self._aim_move(cur, (0, 0, 0))

    def _bag_template(self, gray):
        """Шаблон іконки мішка під масштаб інтерфейсу гри. Якщо на розрахунковому масштабі
        збігу нема — пробує інші (інтерфейс гри масштабується не завжди пропорційно) і запам'ятовує вдалий."""
        v = self.vision
        base = v.tscale("harvest_bag")
        fixed = self.cfg["vision"].get("bag_scale")
        cands = ([fixed] if fixed else []) + [base * f for f in (1.0, 0.92, 1.08, 0.84, 1.17, 0.76, 1.27, 0.68, 1.4)]
        thr = self.cfg["vision"].get("threshold", 0.8)
        best = (0.0, None)
        for s in cands:
            t = v._tpl("harvest_bag", s)
            if t.shape[0] > gray.shape[0] or t.shape[1] > gray.shape[1] or min(t.shape) < 8:
                continue
            sc = float(v.cv2.minMaxLoc(v.cv2.matchTemplate(gray, t, v.cv2.TM_CCOEFF_NORMED))[1])
            if sc > best[0]:
                best = (sc, s)
            if sc >= thr + 0.08:
                break
        if best[1] is None or best[0] < thr:
            return None
        if not fixed or abs(best[1] - fixed) > 1e-3:
            self.cfg["vision"]["bag_scale"] = best[1]
            self.emit("cfg_set", "vision", "bag_scale", best[1])
        return v._tpl("harvest_bag", best[1])

    def _bag_scan(self):
        """Знайти мішки в панелі BAG: список {x, y (екран), color, count}."""
        if not (self.scanner and self.vision.has("harvest_bag")):
            return []
        self._park_mouse()
        bgr, mon = self.vision.grab_bgr(self.cfg["vision"].get("bag_region", [0.575, 0.165, 0.25, 0.66]))
        tpl = self._bag_template(self.vision.cv2.cvtColor(bgr, self.vision.cv2.COLOR_BGR2GRAY))
        if tpl is None:
            return []
        bags = self.scanner.scan(bgr, tpl, self.cfg["vision"].get("threshold", 0.8))
        for b in bags:
            b["x"] += mon["left"]
            b["y"] += mon["top"]
        return bags

    def _park_mouse(self):
        m = self.vision.sct.monitors[1]
        di.moveTo(m["left"] + int(m["width"] * 0.5), m["top"] + int(m["height"] * 0.04))  # мишку геть
        time.sleep(0.3)

    @property
    def can_read(self):
        return bool(self.scanner and self.scanner.ocr.ok and self.vision and self.vision.enabled)

    def _read_header(self, tries=3):
        """Заголовки відкритого сейфа: {'open', 'safe', 'bag'} — суми LARGE SAFE і BAG.
        Якщо жодної суми не видно кілька спроб поспіль — сейф, найімовірніше, не відкритий."""
        res = {"open": False, "safe": None, "bag": None}
        if not self.can_read:
            return res
        vc = self.cfg["vision"]
        frac = vc.get("header_region", [0.30, 0.125, 0.55, 0.055])
        split = vc.get("header_split", 0.575)
        m = self.vision.sct.monitors[1]
        for i in range(tries):
            self._park_mouse()  # щоб підказка предмета не закрила лічильник
            bgr, mon = self.vision.grab_bgr(frac)
            for val, cx in self.scanner.read_moneys(bgr):
                fx = (mon["left"] - m["left"] + cx) / m["width"]
                res["safe" if fx < split else "bag"] = val
            if res["safe"] is not None or res["bag"] is not None:
                res["open"] = True
                return res
            # у шафи може не бути лічильника грошей — тоді відкрите вікно видно із заголовків панелей
            try:
                text = " ".join(w[0] for w in self.scanner.ocr.words(bgr)).upper()
            except Exception:
                text = ""
            if "BAG" in text or any(k in text for k in STORAGE_WORDS):
                res["open"] = True
                return res
            if i + 1 < tries:
                self.sleep(0.6)
        return res

    def _debug_shot(self, tag):
        """Знімок екрану біля сейфа в папку debug (останні 40) — щоб було видно, що побачив бот."""
        if not self.cfg["settings"].get("debug_shots", True) or not (self.vision and self.vision.enabled):
            return
        try:
            cv2 = self.vision.cv2
            d = os.path.join(DATA, "debug")
            os.makedirs(d, exist_ok=True)
            bgr, _ = self.vision.grab_bgr(None)
            s = 1600 / bgr.shape[1]
            if s < 1:
                bgr = cv2.resize(bgr, None, fx=s, fy=s, interpolation=cv2.INTER_AREA)
            name = time.strftime("%Y%m%d_%H%M%S") + f"_{tag}.jpg"
            cv2.imencode(".jpg", bgr, [cv2.IMWRITE_JPEG_QUALITY, 80])[1].tofile(os.path.join(d, name))
            files = sorted(f for f in os.listdir(d) if f.endswith(".jpg"))
            for f in files[:-40]:
                os.remove(os.path.join(d, f))
        except Exception:
            pass

    def deposit(self, stats, place=None):
        """Відкрити сховище (сейф / шафу) → перевірити, що відкрилось → порахувати мішки і суми →
        перекинути всі (G) → суми після → закрити. Повертає 'ok', 'closed' (не відкрилось) або 'full'."""
        self.log(tr("e.store", s=place or tr("st.safe")))
        self.stash_full = False
        steps = self.cfg["deposit"]
        i = 0
        while i < len(steps) and steps[i]["type"] in ("press", "wait"):  # відкрити сейф
            i += 1
        j = len(steps)
        while j > i and steps[j - 1]["type"] in ("press", "wait"):  # закрити сейф
            j -= 1
        opening, middle, closing = steps[:i], steps[i:j], steps[j:]
        aim = self.aim_storage()
        try:
            return self._deposit_open(stats, opening, middle, closing)
        finally:
            self.unaim_storage(aim)

    def _deposit_open(self, stats, opening, middle, closing):
        self.run_steps(opening, stats)
        self.sleep(0.5)
        before = self._read_header()
        bags = self._bag_scan()
        if self.can_read and not before["open"] and not bags:
            # E могла не спрацювати (гра пропустила натискання) — ще одна спроба
            self.log(tr("e.safe_retry"))
            self.run_steps([s for s in opening if s["type"] == "press"][:1], stats)
            self.sleep(0.9)
            before = self._read_header()
            bags = self._bag_scan()
        self._debug_shot("safe")
        if self.can_read and not before["open"] and not bags:
            # сейф не відкрився: G/Esc без меню сейфа можуть викинути предмет або відкрити меню гри
            self.log(tr("e.safe_closed"))
            stats["safe_fail"] = stats.get("safe_fail", 0) + 1
            return "closed"
        if bags:
            for b in bags:
                self.checkpoint()
                self.hover(b["x"], b["y"], 0.2)
                self.tap("g")
                self.sleep(0.3)
        else:
            if self.vision.has("harvest_bag"):
                self.log(tr("e.no_bags"))
            self.run_steps([s for s in middle if s["type"] != "stash_bags"], stats)  # записані клітинки
        self.stash_bags({"key": "g"})  # добрати те, що залишилось
        self.sleep(0.4)
        left = self._bag_scan() if bags else []
        full = self.stash_full or bool(left)
        after = self._read_header(tries=2)
        self.run_steps(closing, stats)
        stats["deposits"] += 1

        # скільки грошей переїхало в сейф: лічильник сейфа виріс / лічильник BAG зменшився
        prices = self.cfg["prices"]
        d_safe = after["safe"] - before["safe"] if before["safe"] is not None and after["safe"] is not None else None
        d_bag = before["bag"] - after["bag"] if before["bag"] is not None and after["bag"] is not None else None
        diff, source = None, "prices"
        for val, src in ((d_safe, "safe"), (d_bag, "bag")):
            if val and val > 0:
                diff, source = val, src
                break
        from bagscan import COLORS, split_money, summarize
        summ = summarize(bags, prices, diff)
        # перевірка правдоподібності: лічильник сильно не збігається з мішками → не довіряємо OCR суми
        if diff and summ["value"] and not summ["estimated"] and not 0.5 <= diff / summ["value"] <= 2.0:
            other = d_bag if source == "safe" else None
            if other and other > 0 and 0.5 <= other / summ["value"] <= 2.0:
                diff, source = other, "bag"
            else:
                self.log(tr("e.bad_sum", m=money(diff)))
                diff, source = None, "prices"
        counts, est = {c: summ[c] for c in COLORS}, summ["estimated"]
        if not bags and diff:  # мішків не розпізнали, але сума точна — пробуємо розкласти її на мішки
            sp = split_money(diff, prices)
            if sp:
                counts, est = sp, True
            else:
                stats["unknown_bags"] = True
        for c in COLORS:
            stats[c] = stats.get(c, 0) + counts[c]
        value = diff or summ["value"]
        stats["money"] += value
        if diff:
            stats["money_exact"] = True
        stats["source"] = source
        stats["estimated"] = stats.get("estimated", False) or est
        self.emit("bags", dict(counts, money=value, exact=bool(diff), before=before["safe"], after=after["safe"]))
        if stats.get("unknown_bags") and not any(counts.values()):
            self.log(tr("e.deposit_unknown", m=money(value)) + tr("e.src_" + source))
        else:
            self.log(tr("e.deposit3", gr=counts["green"], p=counts["purple"], g=counts["gold"], m=money(value)) +
                     tr("e.src_" + source))
        if diff and bags and not summ["estimated"] and prices.get("learn", True):
            self.learn_prices({c: summ[c] for c in COLORS}, diff)
        if self.scanner:
            self.scanner.digits.save()
        return "full" if full else "ok"

    def learn_prices(self, counts, diff):
        """Уточнити ціну: якщо в заході був один колір — ціна = сума / кількість;
        якщо кольорів кілька — уточнюємо той, якого найбільше за вартістю, віднявши решту за поточними цінами."""
        p = self.cfg["prices"]
        present = [c for c, n in counts.items() if n]
        if not present:
            return
        if len(present) == 1:
            col = present[0]
            val = diff / counts[col]
        else:
            col = max(present, key=lambda c: counts[c] * float(p.get(c) or 0))
            rest = sum(counts[c] * float(p.get(c) or 0) for c in present if c != col)
            val = (diff - rest) / counts[col]
        if 500 <= val <= 500000:
            val = round((p[col] + val) / 2 / 100) * 100 if p.get(col) else round(val / 100) * 100
            if val != p.get(col):
                p[col] = val
                self.emit("price", col, val)
                self.log(tr("e.price", c=tr("e.c_" + col), m=money(val)))

    def stash_bags(self, s):
        """Сейф відкритий: поки в BAG видно іконку мішка — навести і G (для залишків)."""
        if not self.vision.has("harvest_bag"):
            return 0
        frac = self.cfg["vision"].get("bag_region", [0.575, 0.165, 0.25, 0.66])
        thr = s.get("threshold", 0.8)
        m = self.vision.sct.monitors[1]
        park = (m["left"] + int(m["width"] * 0.5), m["top"] + int(m["height"] * 0.04))
        moved, last, same = 0, None, 0
        for _ in range(int(s.get("max", 40))):
            self.checkpoint()
            di.moveTo(*park)  # прибрати мишку, щоб підказка не закривала клітинки
            self.sleep(0.25)
            pos = self.vision.find_screen("harvest_bag", frac, thr)
            if pos is None:
                break
            if last and abs(pos[0] - last[0]) < 10 and abs(pos[1] - last[1]) < 10:
                same += 1
                if same >= 3:
                    self.log(tr("e.safe_full"))
                    self.stash_full = True
                    break
            else:
                same = 0
            last = pos
            self.hover(*pos, wait=s.get("hover", 0.25))
            self.tap(s.get("key", "g"))
            self.sleep(s.get("gap", 0.35))
            moved += 1
        return moved

    # --- головний цикл
    def _lock_game_window(self):
        """Запам'ятати вікно гри (активне після затримки старту), щоб не тиснути клавіші в інші вікна."""
        hwnd = self.foreground()
        title = self.window_title(hwnd)
        if "Farm Bot" in title:
            self.log(tr("e.switch"))
            while "Farm Bot" in self.window_title(self.foreground()):
                if self.stop_flag.is_set():
                    raise Stopped
                time.sleep(0.3)
            time.sleep(0.8)
            hwnd = self.foreground()
            title = self.window_title(hwnd)
        self.game_hwnd = hwnd
        self.log(tr("e.window", t=title or "?"))

    def _run(self):
        self.emit("state", "running")
        self.vision = Vision(self.cfg.get("vision", {}), self.log)
        try:
            from bagscan import BagScanner, Digits, Ocr  # важкі бібліотеки — тільки коли бот стартує
            ocr = Ocr()
            self.scanner = BagScanner(ocr, Digits(os.path.join(DATA, "templates", "digits.npz")))
            if not ocr.ok:
                self.log(tr("e.no_ocr"))
        except Exception as e:
            self.scanner = None
            self.log(tr("e.no_count", e=repr(e)))
        s = self.cfg["settings"]
        smart_mode = self.cfg.get("mode") == "smart"
        farm = None
        if smart_mode:
            import rowfarm
            farm = rowfarm.RowFarm(self, self.cfg, DATA)
            n_tables = len(farm.tables()) or 6
            self.log(tr("sm.started"))
        else:
            n_tables = sum(1 for st in self.cfg["route"] if st["type"] == "harvest")
        errors = lost = 0
        try:
            self.log(tr("e.start_in", s=s.get("start_delay", 3)))
            self.sleep(s.get("start_delay", 3))
            self._lock_game_window()
            cycle = 0
            while True:
                cycle += 1
                stats = {"harvested": 0, "not_ready": 0, "missed": 0, "growing": 0, "deposits": 0, "green": 0,
                         "gold": 0, "purple": 0,
                         "money": 0, "money_exact": False, "estimated": False, "safe_fail": 0, "source": None,
                         "tables": {},
                         "table_i": 0, "table_n": n_tables}
                t0 = time.time()
                self.log(tr("e.cycle", n=cycle))
                self.emit("cycle_start", cycle)
                self.emit("next", None)
                stopped = False
                try:
                    self.need_focus = True
                    if farm:
                        if not farm.begin():
                            self.log(tr("rf.stopped"))
                            break
                        farm.run_pass(stats)
                    else:
                        self.run_steps(self.cfg["route"], stats)
                    errors = 0
                except Stopped:
                    stopped = True
                except Exception as e:  # щоб бот без нагляду не падав від однієї помилки
                    errors += 1
                    self.release_all()
                    self.log(tr("e.cycle_err", e=repr(e), i=errors, m=s.get("max_errors", 5)))
                    if errors >= s.get("max_errors", 5):
                        self.log(tr("e.too_many"))
                        break
                finally:
                    self.need_focus = False
                    self.release_all()
                if farm:
                    n_tables = len(farm.tables()) or n_tables
                rec = {k: v for k, v in stats.items() if k not in ("table_i", "table_n", "surveyed")}
                rec.update(start=t0, end=time.time(), n_tables=n_tables,
                           side=self.cfg.get("route_side"), mode="smart" if farm else "route")
                if stopped:
                    # зупинили посеред заходу — зберегти те, що вже встигли зібрати і скласти
                    if stats["harvested"] or stats["deposits"]:
                        rec["stopped"] = True
                        self.emit("cycle_done", rec)
                    raise Stopped
                self.emit("cycle_done", rec)
                self.log(tr("e.cycle_done", n=cycle, h=stats["harvested"], t=n_tables, r=stats["not_ready"],
                            m=stats["missed"]) + (tr("e.cycle_money", m=money(stats["money"]))
                                                  if stats["deposits"] else ""))
                if self.once:
                    break
                if farm:
                    # розумний режим: ще прохід, поки не всі столи зібрані; потім контрольний; потім — до збору
                    wait, why, kw = farm.next_wait()
                    self.emit("next", time.time() + wait)
                    self.emit("step", tr(why, **kw))
                    self.log(tr("rf.next", m=f"{wait / 60:.0f}", w=tr(why, **kw)))
                    self.sleep(wait, skippable=True)
                    self.emit("next", None)
                    continue
                # маршрут збився: жодного столу не знайдено кілька циклів підряд
                if n_tables and stats["missed"] == n_tables:
                    lost += 1
                    if lost >= s.get("max_lost_cycles", 3):
                        self.log(tr("e.lost"))
                        break
                else:
                    lost = 0
                # коли наступний захід: до найближчого столу, який має дозріти
                now, grow = time.time(), s.get("grow_wait_min", 60) * 60
                retry = s.get("retry_min", 10) * 60
                due = []
                for name, st in stats["tables"].items():
                    if st in ("ok", "growing") and name in self.last_ok:
                        due.append(self.last_ok[name] + grow)
                    elif st == "not_ready":
                        due.append(now + retry)
                    else:
                        due.append(now + grow)
                wait = max(60.0, (min(due) if due else now + grow) - now)
                if stats["not_ready"]:
                    why = tr("e.why_partial") if stats["harvested"] else tr("e.why_none")
                else:
                    why = tr("e.why_grow")
                self.emit("next", time.time() + wait)
                self.emit("step", why.capitalize())
                self.log(tr("e.next", m=f"{wait / 60:.0f}", w=why))
                self.sleep(wait, skippable=True)
                self.emit("next", None)
        except Stopped:
            pass
        except Exception as e:
            self.log(tr("e.error", e=repr(e)))
        finally:
            self.need_focus = False
            self.release_all()
            self.emit("next", None)
            self.emit("state", "stopped")
            self.log(tr("e.stopped"))


# ======================================================================= Запис маршруту
class Recorder:
    MOVE = {"w", "a", "s", "d"}
    VK = {0x57: "w", 0x41: "a", 0x53: "s", 0x44: "d"}   # коди клавіш — однакові на EN/UA/RU розкладці
    SPECIAL = {pk.Key.shift: "shift", pk.Key.shift_l: "shift", pk.Key.shift_r: "shift", pk.Key.space: "space"}

    def __init__(self, events):
        self.ev = events
        self.active = False
        self.steps, self.down, self.n = [], {}, 0
        self.mouse = pm.Controller()

    def start(self, table_start=0):
        self.steps, self.down, self.n = [], {}, table_start
        self.active = True
        self.mode = getattr(self, "next_mode", "route")  # "route" або "deposit"
        self.next_mode = "route"
        self.listener = pk.Listener(on_press=self._press, on_release=self._release)
        self.listener.start()

    def _name(self, key):
        if key in self.SPECIAL:
            return self.SPECIAL[key]
        vk = getattr(key, "vk", None)
        if vk in self.VK:
            return self.VK[vk]
        ch = getattr(key, "char", None)
        return ch.lower() if ch and ch.lower() in self.MOVE else None

    def _press(self, key):
        if key == pk.Key.f12:
            self.active = False
            self.ev.put(("rec_done", self.steps, self.mode))
            return False
        if self.mode == "deposit":  # запис слотів сейфа: тільки F7
            if key == pk.Key.f7:
                x, y = self.mouse.position
                self._add({"type": "hover_key", "x": x, "y": y, "key": "g", "times": 1})
            return
        if key == pk.Key.f8:
            self.n += 1
            self._add({"type": "harvest", "name": tr("table_n", n=self.n)})
        elif key == pk.Key.f9:
            self._add({"type": "deposit"})
        elif key == pk.Key.f3:   # двері: відкрити (у грі натисни E сам)
            self._add({"type": "door", "action": "open", "key": "e", "wait": 1.0})
        elif key == pk.Key.f4:   # двері: закрити
            self._add({"type": "door", "action": "close", "key": "e", "wait": 1.0})
        elif key == pk.Key.f5:
            self.ev.put(("rec_align",))  # GUI подивиться на компас і додасть крок
        elif key == pk.Key.f7:  # клітинка з мішком у сейфі: навести + G
            x, y = self.mouse.position
            self._add({"type": "hover_key", "x": x, "y": y, "key": "g", "times": 1})
        else:
            k = self._name(key)
            if k and k not in self.down:
                self.down[k] = time.time()

    def _release(self, key):
        k = self._name(key)
        if k and k in self.down:
            dur = round(time.time() - self.down.pop(k), 2)
            if dur >= 0.05:
                combo = [k] + list(self.down)
                self._add({"type": "move", "keys": combo, "hold": dur} if len(combo) > 1
                          else {"type": "move", "key": k, "hold": dur})

    def _add(self, s):
        self.steps.append(s)
        self.ev.put(("rec_step", s, self.mode))

