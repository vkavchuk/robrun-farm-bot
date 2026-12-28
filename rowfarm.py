"""Розумний режим (3.5): обхід рядів за перевіреним маршрутом + підтвердження кожного столу.

Висновки з робочого маршруту (записаний у грі, 6 столів):
  * біля кожного столу — своя зупинка (6 зупинок); до столу треба підійти близько, з середини проходу не дістає;
  * перед кожним прямим рухом камера вирівнюється по букві компаса — тоді короткі рухи за часом не «пливуть»;
  * старт і фініш — перед сховищем; маршрут однаковий у будь-якому будинку, лише повернутий (N/E/S/W)
    і, можливо, дзеркальний.

Що додає розумний режим поверх маршруту:
  * на старті стає лицем до шафи/сейфа, за компасом визначає, куди повернутий будинок, і бере маршрут цієї сторони;
  * біля кожного столу читає меню біля прицілу: стіл? є Harvest? → збирає і перевіряє, що Harvest зник;
    не видно столу — трохи доворот камери і крок уперед/назад;
  * мішки складає, лише якщо щось зібрав;
  * після проходу: не всі столи зібрані → ще прохід через retry_min хв (скільки треба);
    усі зібрані → контрольний прохід через confirm_min хв; контрольний нічого не знайшов → чекати наступного збору.
"""
import os
import time

import presets
from engine import SIDES, guess_side, load_json, mirror_route, rotate_route, save_json
from i18n import table_name, tr

DEG = {"N": 0.0, "E": 90.0, "S": 180.0, "W": 270.0}
BASE_PRESET = "vito_6"


def nearest_side(deg):
    return SIDES[int(round((deg % 360) / 90.0)) % 4]


def valid_route(route, side=None):
    harvests = sum(1 for s in route if s.get("type") == "harvest")
    has_dep = any(s.get("type") == "deposit" for s in route)
    return harvests >= 1 and has_dep and (side is None or guess_side(route) == side)


def mirror_side(route, side):
    """Дзеркало зліва-направо відносно сховища: для будь-якої сторони (mirror_route вміє лише N/S)."""
    k = (SIDES.index(side) - SIDES.index("S")) % 4
    return rotate_route(mirror_route(rotate_route(route, -k % 4)), k)


def side_route(cfg, side, mirror=None):
    """Маршрут для будинку, де сховище — на стороні side: свій записаний (якщо повний), інакше «6 столів»
    з бібліотеки, повернутий на цю сторону. Повертає (маршрут, джерело 'own'|'preset'|None)."""
    if mirror is None:
        mirror = bool(cfg.get("smart", {}).get("mirror"))
    own = (cfg.get("routes") or {}).get(side) or []
    if valid_route(own, side):
        route, src = own, "own"
    else:
        p = presets.find(BASE_PRESET) or {}
        base = (p.get("routes") or {}).get("S")
        if not base:
            return [], None
        route, src = rotate_route(base, (SIDES.index(side) - SIDES.index("S")) % 4), "preset"
    if mirror:
        route = mirror_side(route, side)
    return route, src


def table_names(route):
    return [s.get("name") for s in route if s.get("type") == "harvest"]


class RowFarm:
    def __init__(self, eng, farm, cfg, data_dir, clock=time.time):
        """eng — двигун (Engine або імітація); farm — smart.SmartFarm (зір, компас, ходьба з перевіркою руху)."""
        self.e, self.f, self.cfg = eng, farm, cfg
        self.s = cfg.setdefault("smart", {})
        self.clock = clock
        self.path = os.path.join(data_dir, "smart_state.json") if data_dir else None
        st = load_json(self.path, {}) if self.path else {}
        st.setdefault("done", {})
        st.setdefault("miss", {})
        self.st = st
        self.side = self.s.get("side")
        self.route, self.src = (side_route(cfg, self.side) if self.side else ([], None))
        self.harvested = 0          # зібрано за цей прохід
        self.found = 0              # столів, які бачили (зібрали чи ні)

    # ------------------------------------------------------------------ стан
    def save(self):
        if self.path:
            save_json(self.path, self.st)

    @property
    def carrying(self):
        return bool(self.st.get("carry"))

    def tables(self):
        return table_names(self.route)

    def _grow(self):
        return float(self.cfg["settings"].get("grow_wait_min", 60)) * 60

    def fresh(self, name, now=None):
        """Стіл зібрано в цьому рості (бот сам підтвердив Harvest → зник)."""
        now = self.clock() if now is None else now
        return now - self.st["done"].get(name, 0) < self._grow() * 0.9

    # ------------------------------------------------------------------ камера
    def face(self, letter):
        """Вирівняти камеру по букві компаса: шаблоном букви (як у записаному маршруті), а якщо його нема —
        за градусами з компаса (OCR)."""
        v = getattr(self.e, "vision", None)
        if v is not None and v.has("compass_" + letter):
            self.e.align(letter, 3)
            return True
        return bool(self.f.face(DEG[letter], tol=3))

    def look(self, note):
        return self.f.look(menu=True, note=note)["menu"]

    # ------------------------------------------------------------------ старт
    def begin(self):
        """Стати лицем до сховища і вибрати маршрут за стороною будинку. False — сховища не видно."""
        m = self.look("start")
        if m[0] != "storage" and self.side:
            # після минулого проходу бот стоїть біля сховища спиною до нього — розвернутись
            self.face(self.side)
            m = self.look("start 2")
        if m[0] != "storage":
            for _ in range(int(self.s.get("dock_steps", 4))):  # трохи ближче — меню з'являється лише впритул
                if not self.f.walk("w", 0.15, record=False):
                    break
                m = self.look("start dock")
                if m[0] == "storage":
                    break
        if m[0] != "storage":
            self.e.log(tr("rf.no_storage"))
            return False
        self.f.look()
        side = nearest_side(self.f.heading) if self.f.heading is not None else self.side
        if side is None:
            self.e.log(tr("sm.no_compass"))
            return False
        if side != self.side or not self.route:
            self.side = side
            self.e.emit("cfg_set", "smart", "side", side)
        self.route, self.src = side_route(self.cfg, side)
        if not self.route:
            self.e.log(tr("rf.no_route"))
            return False
        self.title = m[2] or ""
        self.e.log(tr("rf.begin", s=side, n=len(self.tables()), r=tr("rf.src." + self.src),
                      m=tr("rf.mirror") if self.s.get("mirror") else ""))
        return True

    # ------------------------------------------------------------------ прохід
    def run_pass(self, stats):
        self.harvested = self.found = 0
        stats["table_n"] = len(self.tables())
        for s in self.route:
            self.e.checkpoint()
            t = s.get("type")
            if t == "align":
                self.face(s["heading"])
            elif t == "harvest":
                self.e.emit("step", tr("rf.step_table", n=table_name(s.get("name"))))
                self.harvest(s.get("name") or "?", stats)
            elif t == "deposit":
                self.deposit(stats)
            else:
                self.e.run_steps([s], stats)

    def _check(self):
        """Що перед прицілом; якщо столу не видно — доворот камери і крок уперед/назад.
        Повертає (меню, як повернутись назад: (градуси, ключ, секунди) | None)."""
        m = self.look("table")
        if m[0] == "table":
            return m, None
        self.f.look()
        base = self.f.heading
        if base is not None:
            for d in self.s.get("seek_deg", (6, -6, 12, -12)):
                self.f.face((base + d) % 360, tol=2, tries=2)
                m = self.look("table seek")
                if m[0] == "table":
                    return m, (base, None, 0)
            self.f.face(base, tol=2, tries=2)
        moved = 0.0
        for key, sec in (("w", 0.12), ("s", 0.24), ("w", 0.24)):
            if not self.f.walk(key, sec, record=False):
                continue
            moved += sec if key == "w" else -sec
            m = self.look("table probe")
            if m[0] == "table":
                return m, (base, "s" if moved > 0 else "w", abs(moved))
        if abs(moved) > 1e-3:
            self.f.walk("s" if moved > 0 else "w", abs(moved), record=False)
        return (None, False, ""), None

    def _undo(self, undo):
        if not undo:
            return
        base, key, sec = undo
        if key and sec:
            self.f.walk(key, sec, record=False)
        if base is not None:
            self.f.face(base, tol=2, tries=2)

    def _press(self):
        h = self.cfg["harvest"]
        key = h.get("key", "e")
        if h.get("mode", "press") == "hold":
            self.e.key_down(key)
            try:
                self.e.sleep(h.get("duration", 5.5))
            finally:
                self.e.key_up(key)
        else:
            self.e.tap(key)
            self.e.sleep(h.get("duration", 5.5))
        for _ in range(int(h.get("pickup_presses", 0))):
            self.e.sleep(h.get("pickup_gap", 0.4))
            self.e.tap(h.get("pickup_key", key))
        self.e.sleep(h.get("after", 0.3))

    def harvest(self, name, stats):
        stats["table_i"] = stats.get("table_i", 0) + 1
        self.e.emit("progress", stats["table_i"], stats.get("table_n", 0))
        now = self.clock()
        m, undo = self._check()
        if m[0] != "table":
            n = self.st["miss"][name] = self.st["miss"].get(name, 0) + 1
            stats["missed"] += 1
            status = "miss"
            self.e.log(tr("rf.miss", n=table_name(name), k=n))
        else:
            self.found += 1
            self.st["miss"][name] = 0
            status = None
            if m[1]:
                for attempt in range(2):
                    self._press()
                    after = self.look("after harvest")
                    if after[0] != "table" or not after[1]:   # пункту Harvest більше нема — зібрали
                        status = "ok"
                        break
                if status == "ok":
                    self.st["done"][name] = now
                    self.st["carry"] = True
                    self.harvested += 1
                    stats["harvested"] += 1
                    stats.setdefault("tt", {})[name] = round(now)
                    if hasattr(self.e, "last_ok"):
                        self.e.last_ok[name] = now
                    self.e.log(tr("e.harvested", n=table_name(name)))
                else:
                    status = "fail"
                    stats["not_ready"] += 1
                    self.e.log(tr("rf.fail", n=table_name(name)))
            elif self.fresh(name, now):
                status = "growing"
                stats["growing"] += 1
            else:
                status = "not_ready"
                stats["not_ready"] += 1
                self.e.log(tr("e.not_ready", n=table_name(name)))
        self._undo(undo)
        stats["tables"][name] = status
        self.e.emit("table", name, status)
        self.save()

    def deposit(self, stats):
        if not self.carrying:
            self.e.log(tr("rf.no_bags"))
            return
        m = self.look("storage")
        for _ in range(int(self.s.get("dock_steps", 4))):
            if m[0] == "storage":
                break
            if not self.f.walk("w", 0.15, record=False):
                break
            m = self.look("storage dock")
        if m[0] != "storage":
            self.e.log(tr("rf.storage_lost"))
            return
        res = self.e.deposit(stats, self.f.storage_name() if getattr(self.f, "home", None) else None)
        if res in (None, "ok"):
            self.st["carry"] = False
        else:
            self.e.log(tr("rf.dep_" + ("full" if res == "full" else "closed")))
        self.save()

    # ------------------------------------------------------------------ що далі
    def next_wait(self):
        """Скільки чекати до наступного проходу і чому: (секунди, ключ причини, {параметри})."""
        now = self.clock()
        s = self.cfg["settings"]
        retry = max(1.0, float(s.get("retry_min", 10))) * 60
        confirm = max(1.0, float(self.s.get("confirm_min", 5))) * 60
        max_miss = int(self.s.get("max_miss", 3))
        names = self.tables()
        fresh = [n for n in names if self.fresh(n, now)]
        lost = [n for n in names if n not in fresh and self.st["miss"].get(n, 0) >= max_miss]
        pending = [n for n in names if n not in fresh and n not in lost]
        if lost:
            self.e.log(tr("rf.lost", t=", ".join(table_name(n) for n in lost), k=max_miss))
        if self.carrying:
            return retry, "rf.why_carry", {}
        if pending:
            self.st["confirmed"] = False
            self.save()
            return retry, "rf.why_pending", {"t": ", ".join(table_name(n) for n in pending), "n": len(pending)}
        if self.harvested:
            # щойно дозбирали останні — контрольний прохід, щоб точно нічого не лишилось
            self.st["confirmed"] = False
            self.save()
            return confirm, "rf.why_confirm", {}
        self.st["confirmed"] = True
        self.save()
        due = min((self.st["done"][n] + self._grow() for n in fresh), default=now + self._grow())
        return max(60.0, due - now), "rf.why_grow", {}
