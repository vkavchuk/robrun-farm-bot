"""Режим «План кімнати»: столи і сховище стоять на відомих місцях, тому маршрут будується по схемі,
а не пошуком по кімнаті.

Схема (формат експорту плану, version 1):
  * позиція [x, y] у клітинах; [0, 0] — лівий верхній кут; X праворуч, Y вниз;
  * локальні кути: 0 вгору, 90 праворуч, 180 вниз, 270 ліворуч;
  * компас ≈ (top + локальний кут) % 360, де top — що показує компас, коли дивишся «вгору на схемі».

Тут три частини, незалежні одна від одної:
  * Plan    — геометрія: точки підходу, прохідність, найкоротший шлях (Дейкстра по 4 сусідах), порядок обходу;
  * Runner  — автомат станів LOCALIZE → PLAN → MOVE → STOP → FACE → CHECK_TARGET → ACTION → VERIFY,
              журнал і збережений прогрес заходу; про гру нічого не знає, працює через «тіло» (body);
  * GameBody — тіло для справжньої гри (компас, ходьба за часом, меню біля прицілу, складання мішків).
Офлайн-перевірка підставляє в Runner імітоване тіло (див. tests/test_layout.py).
"""
import copy
import heapq
import itertools
import json
import math
import time

# План за десятьма кадрами Grow Room (реконструкція, не відкалібровано: клітини — умовні одиниці).
DEFAULT_PLAN = {
    "version": 1,
    "reference": "screenshot reconstruction, uncalibrated",
    "topCompassEstimate": 270,
    "map": {
        "width": 42, "height": 52, "start": [21, 43], "clearance": 3,
        "objects": [
            {"id": "T1", "x": 4, "y": 26, "w": 6, "h": 12, "side": "E", "gap": 4, "shift": 0},
            {"id": "T2", "x": 18, "y": 26, "w": 6, "h": 12, "side": "W", "gap": 4, "shift": 0},
            {"id": "T3", "x": 32, "y": 26, "w": 6, "h": 12, "side": "W", "gap": 4, "shift": 0},
            {"id": "T4", "x": 4, "y": 12, "w": 6, "h": 12, "side": "E", "gap": 4, "shift": 0},
            {"id": "T5", "x": 18, "y": 12, "w": 6, "h": 12, "side": "W", "gap": 4, "shift": 0},
            {"id": "T6", "x": 32, "y": 12, "w": 6, "h": 12, "side": "W", "gap": 4, "shift": 0},
            {"id": "C", "x": 22, "y": 0, "w": 6, "h": 3, "side": "S", "gap": 4, "shift": 1},
            {"id": "B1", "x": 0, "y": 46, "w": 19, "h": 6},
            {"id": "B2", "x": 7, "y": 0, "w": 12, "h": 4},
            {"id": "B3", "x": 40, "y": 6, "w": 2, "h": 30},
            {"id": "B4", "x": 4, "y": 24, "w": 6, "h": 2},
            {"id": "B5", "x": 18, "y": 24, "w": 6, "h": 2},
            {"id": "B6", "x": 32, "y": 24, "w": 6, "h": 2},
            {"id": "B7", "x": 33, "y": 0, "w": 7, "h": 4},
        ],
    },
    "stops": {"S": {"at": [21, 43]}, "T1": {"at": [14, 32], "heading": 270}, "T2": {"at": [14, 32], "heading": 90},
              "T3": {"at": [28, 32], "heading": 90}, "T4": {"at": [14, 18], "heading": 270},
              "T5": {"at": [14, 18], "heading": 90}, "T6": {"at": [28, 18], "heading": 90},
              "C": {"at": [26, 7], "heading": 0}},
    "cycle": {"ids": ["C", "T4", "T5", "T1", "T2", "T3", "T6", "C"]},
}

# з якого боку стоїмо → куди дивимось (локальний кут)
SIDE_FACE = {"E": 270, "W": 90, "S": 0, "N": 180}
STORAGE_IDS = ("C", "SAFE", "WARDROBE", "NIGHTSTAND")


def seg_heading(a, b):
    """Локальний напрямок руху від a до b (0 вгору, за годинниковою)."""
    return round(math.degrees(math.atan2(b[0] - a[0], a[1] - b[1]))) % 360


def path_len(via):
    return sum(abs(b[0] - a[0]) + abs(b[1] - a[1]) for a, b in zip(via, via[1:]))


class PlanError(ValueError):
    pass


class Plan:
    def __init__(self, data=None):
        data = copy.deepcopy(data or DEFAULT_PLAN)
        if "map" not in data or "objects" not in data["map"]:
            raise PlanError("no map.objects")
        self.data = data
        m = data["map"]
        self.W, self.H = int(m["width"]), int(m["height"])
        self.cl = int(m.get("clearance", 3))
        self.top = float(data.get("topCompassEstimate", 270))
        self.objects = {o["id"]: o for o in m["objects"]}
        self.extra = []          # тимчасові перешкоди (зайнятий прохід), [x, y, w, h]
        self.warnings = []
        self.tables = [i for i, o in self.objects.items() if self._kind(o) == "table"]
        st = [i for i, o in self.objects.items() if self._kind(o) == "storage"]
        if not st:
            raise PlanError("no storage (C) on the map")
        self.storage = st[0]
        if not self.tables:
            raise PlanError("no tables on the map")
        self.stops = self._stops()
        s = m.get("start") or data.get("stops", {}).get("S", {}).get("at")
        self.start = tuple(s) if s else None
        if self.start and not self.free(self.start):
            self.warnings.append(f"start {self.start} is inside an obstacle")
        for tid, (p, _) in self.stops.items():
            if not self.free(p):
                raise PlanError(f"stop of {tid} {p} is not reachable (inside an obstacle)")

    # ---------------------------------------------------------------- геометрія
    @staticmethod
    def _kind(o):
        k = o.get("kind")
        if k:
            return k
        oid = str(o["id"]).upper()
        if oid in STORAGE_IDS:
            return "storage"
        if oid.startswith("T") and o.get("side"):
            return "table"
        return "obstacle"

    def _stops(self):
        """Точка на підлозі перед кожним столом / сховищем і куди там дивитись. Рахується з габаритів
        (side, gap, shift), тож після правки геометрії старі точки не підставляються."""
        out, given = {}, self.data.get("stops", {})
        for oid, o in self.objects.items():
            if self._kind(o) not in ("table", "storage"):
                continue
            side = o.get("side")
            if side not in SIDE_FACE:
                g = given.get(oid)
                if not g:
                    raise PlanError(f"{oid}: no side and no stop")
                out[oid] = (tuple(g["at"]), float(g.get("heading", 0)))
                continue
            gap, shift = o.get("gap", 4), o.get("shift", 0)
            cx, cy = o["x"] + o["w"] / 2 + shift, o["y"] + o["h"] / 2 + shift
            p = {"E": (o["x"] + o["w"] + gap, cy), "W": (o["x"] - gap, cy),
                 "S": (cx, o["y"] + o["h"] + gap), "N": (cx, o["y"] - gap)}[side]
            p = (int(round(p[0])), int(round(p[1])))
            out[oid] = (p, float(SIDE_FACE[side]))
            g = given.get(oid)
            if g and tuple(g.get("at", p)) != p:
                self.warnings.append(f"{oid}: stop {tuple(g['at'])} in file, {p} from geometry — using geometry")
        return out

    def rects(self):
        for o in self.objects.values():
            yield o["x"], o["y"], o["w"], o["h"]
        for r in self.extra:
            yield r

    def free(self, p):
        """Центр персонажа може бути тут: від стін і меблів не ближче clearance (межа дозволена)."""
        x, y, c = p[0], p[1], self.cl
        if not (c <= x <= self.W - c and c <= y <= self.H - c):
            return False
        for rx, ry, rw, rh in self.rects():
            if rx - c < x < rx + rw + c and ry - c < y < ry + rh + c:
                return False
        return True

    def seg_ok(self, a, b):
        """Цілий відрізок вільний (перевірка з кроком в одну клітину). Лише по осях — кути не зрізаємо."""
        if a[0] != b[0] and a[1] != b[1]:
            return False
        n = max(abs(b[0] - a[0]), abs(b[1] - a[1]))
        for i in range(n + 1):
            p = (a[0] + (b[0] - a[0]) * i // max(n, 1), a[1] + (b[1] - a[1]) * i // max(n, 1))
            if not self.free(p):
                return False
        return True

    def block(self, p, size=1):
        """Позначити клітину як зайняту (хтось/щось стоїть у проході) — для перепланування."""
        self.extra.append((p[0] - size, p[1] - size, 2 * size, 2 * size))

    def path(self, a, b):
        """Найкоротший шлях по чотирьох сусідах (при рівній довжині — з меншою кількістю поворотів).
        Повертає точки повороту [a, ..., b] або None."""
        a, b = tuple(a), tuple(b)
        if a == b:
            return [a]
        if not self.free(b):
            return None
        dirs = ((0, -1), (1, 0), (0, 1), (-1, 0))
        TURN = 1e-3
        best = {}
        q = [(0.0, a, -1)]
        prev = {}
        while q:
            cost, p, d = heapq.heappop(q)
            if best.get((p, d), 1e18) < cost:
                continue
            if p == b:
                pts, s = [p], (p, d)
                while s in prev:
                    s = prev[s]
                    pts.append(s[0])
                pts.reverse()
                out = [pts[0]]
                for i in range(1, len(pts) - 1):
                    if (pts[i][0] - out[-1][0]) * (pts[i + 1][1] - pts[i][1]) != \
                            (pts[i][1] - out[-1][1]) * (pts[i + 1][0] - pts[i][0]):
                        out.append(pts[i])
                out.append(pts[-1])
                return out
            for nd, (dx, dy) in enumerate(dirs):
                n = (p[0] + dx, p[1] + dy)
                if not self.free(n):  # старт може бути біля перешкоди (після втрати позиції), далі — лише вільне
                    continue
                c = cost + 1 + (TURN if d not in (-1, nd) else 0)
                if c < best.get((n, nd), 1e18):
                    best[(n, nd)] = c
                    prev[(n, nd)] = (p, d)
                    heapq.heappush(q, (c, n, nd))
        return None

    # ---------------------------------------------------------------- маршрут
    def stop(self, oid):
        return self.stops[oid][0]

    def face(self, oid):
        return self.stops[oid][1]

    def compass(self, local):
        return (self.top + local) % 360

    def dist(self, a, b):
        p = self.path(a, b)
        return path_len(p) if p else None

    def order(self):
        """Порядок столів. Якщо у файлі є cycle.ids і там усі столи — він; інакше найкоротше коло
        від сховища (столи з однією точкою підходу — разом, «поворот без кроку»)."""
        ids = [i for i in self.data.get("cycle", {}).get("ids", []) if i in self.tables]
        if sorted(ids) == sorted(self.tables) and len(ids) == len(set(ids)):
            return ids
        groups = {}
        for t in self.tables:
            groups.setdefault(self.stop(t), []).append(t)
        pts = list(groups)
        home = self.stop(self.storage)
        if len(pts) > 8:  # жадібно для великих кімнат
            seq, cur, left = [], home, set(pts)
            while left:
                nxt = min(left, key=lambda p: (self.dist(cur, p) or 1e9, p))
                seq.append(nxt)
                left.remove(nxt)
                cur = nxt
        else:
            d = {}
            for u in pts + [home]:
                for v in pts + [home]:
                    d[u, v] = self.dist(u, v) if u != v else 0
            best = None
            for perm in itertools.permutations(pts):
                legs = [d[home, perm[0]]] + [d[perm[i], perm[i + 1]] for i in range(len(perm) - 1)] + \
                       [d[perm[-1], home]]
                if any(x is None for x in legs):
                    continue
                tot = sum(legs)
                if best is None or tot < best[0]:
                    best = (tot, perm)
            if best is None:
                raise PlanError("tables are not reachable from storage")
            seq = list(best[1])
        return [t for p in seq for t in groups[p]]

    def legs(self, start=None):
        """Коло: від start (за замовчуванням — сховище) по всіх столах і назад до сховища.
        Кожен відрізок: from, to, via (поточна точка, усі повороти, кінцева точка), face (локальний кут)."""
        home = self.storage
        cur_id = "S" if start == "S" else home
        cur = self.start if start == "S" else self.stop(home)
        out = []
        for t in self.order() + [home]:
            via = self.path(cur, self.stop(t))
            if via is None:
                raise PlanError(f"no path {cur_id} → {t}")
            out.append({"from": cur_id, "to": t, "via": [list(p) for p in via], "face": self.face(t)})
            cur, cur_id = self.stop(t), t
        return out

    def summary(self, start=None):
        L = self.legs(start)
        stops = len({tuple(l["via"][-1]) for l in L if l["to"] != self.storage})
        return {"tables": len(self.tables), "stops": stops, "cells": sum(path_len(l["via"]) for l in L),
                "ids": [L[0]["from"]] + [l["to"] for l in L]}


# ==================================================================== автомат станів
class Paused(Exception):
    def __init__(self, reason, detail=""):
        super().__init__(reason)
        self.reason, self.detail = reason, detail


class Runner:
    """Один захід по плану. body — що вміє тіло (справжня гра або імітація):
      localize(expect) → 'C' / 'S' / None        де ми на старті
      face(compass) → bool                        повернути камеру
      move(compass, cells) → ('ok'|'stuck', пройдено_клітин)
      check(kind, compass) → {'kind','ready','offset'}  що перед прицілом ('table'/'storage'/None)
      harvest(tid, stats) → 'ok'|'not_ready'|'fail'
      deposit(stats) → 'ok'|'full'|'closed'|None
      relocalize() → (x, y) або None              точна позиція після втрати (якщо тіло вміє)
    state — збережений прогрес заходу (dict); save(state) викликається після кожної підтвердженої дії."""

    def __init__(self, plan, body, state=None, save=None, log=None, per_trip=0, clock=time.time,
                 lap_ttl=3600.0):
        self.p, self.b = plan, body
        self.state = state if state is not None else {}
        self._save = save or (lambda s: None)
        self._log = log or (lambda line, rec: None)
        self.per_trip = int(per_trip or 0)
        self.clock = clock
        self.lap_ttl = lap_ttl
        self.journal = []
        self.pos = None
        self.target = None
        self.relocs = 0

    # ---------------------------------------------------------------- журнал
    def log(self, state, confirm="", reason=""):
        rec = {"t": round(self.clock(), 2), "state": state, "pos": list(self.pos) if self.pos else None,
               "target": self.target, "confirm": confirm, "reason": reason}
        self.journal.append(rec)
        tt = time.strftime("%H:%M:%S", time.localtime(rec["t"]))
        pos = f"({self.pos[0]},{self.pos[1]})" if self.pos else "(?)"
        line = f"{tt} {state:<12} pos={pos:<9} target={self.target or '-':<4} confirm={confirm or '-'}" + \
               (f" reason={reason}" if reason else "")
        self._log(line, rec)

    def save(self):
        self._save(self.state)

    # ---------------------------------------------------------------- рух
    def _goto(self, goal, why):
        """PLAN → MOVE → STOP до точки goal. Перешкода / застрягли → одна повторна локалізація
        і одне перепланування, далі пауза."""
        while True:
            via = self.p.path(self.pos, goal)
            if via is None:
                self.log("PLAN", reason="no_path")
                raise Paused("no_path", f"{self.pos} → {goal}")
            self.log("PLAN", confirm=f"{len(via) - 1} seg {path_len(via)} cells")
            ok = True
            for a, b in zip(via, via[1:]):
                h = seg_heading(a, b)
                cells = abs(b[0] - a[0]) + abs(b[1] - a[1])
                if not self.b.face(self.p.compass(h)):
                    self.log("MOVE", reason="compass_lost")
                    raise Paused("compass_lost")
                res, done = self.b.move(self.p.compass(h), cells)
                if res != "ok":
                    k = min(cells, max(0, int(done)))
                    self.pos = (a[0] + (b[0] - a[0]) * k // max(cells, 1), a[1] + (b[1] - a[1]) * k // max(cells, 1))
                    self.log("MOVE", reason="stuck")
                    self._lost("stuck", ahead=(a, b))
                    ok = False
                    break
                self.pos = tuple(b)
                self.log("STOP", confirm="arrived")
            if ok:
                return

    def _lost(self, reason, ahead=None):
        if self.relocs >= 1:
            self.log("LOCALIZE", reason=reason + "_again")
            raise Paused(reason, "after relocalization")
        self.relocs += 1
        p = self.b.relocalize()
        if p is None:
            self.log("LOCALIZE", reason="position_lost")
            raise Paused(reason, "position lost")
        self.pos = tuple(p)
        if ahead:  # що заважало — на карту як перешкоду, щоб перепланувати в обхід
            a, b = ahead
            dx = (b[0] > a[0]) - (b[0] < a[0])
            dy = (b[1] > a[1]) - (b[1] < a[1])
            self.p.block((self.pos[0] + dx * (self.p.cl + 1), self.pos[1] + dy * (self.p.cl + 1)))
        self.log("LOCALIZE", confirm="relocalized", reason=reason)

    # ---------------------------------------------------------------- захід
    def _check(self, oid, kind):
        self.log("FACE", confirm=f"{self.p.face(oid):.0f}")
        if not self.b.face(self.p.compass(self.p.face(oid))):
            raise Paused("compass_lost")
        r = self.b.check(kind, self.p.compass(self.p.face(oid))) or {}
        if r.get("kind") != kind or r.get("id") not in (None, oid):  # не той об'єкт або нічого
            self.log("CHECK_TARGET", reason="target_unknown")
            return None
        self.log("CHECK_TARGET", confirm=kind + (" ready" if r.get("ready") else ""))
        return r

    def _unload(self, stats):
        self.target = self.p.storage
        self._goto(self.p.stop(self.p.storage), "unload")
        r = self._check(self.p.storage, "storage")
        if r is None:
            self._lost("storage_not_found")
            return self._unload(stats)
        self.log("ACTION", confirm="deposit")
        res = self.b.deposit(stats)
        if res in ("ok",):
            self.state["carry"] = 0
            self.save()
            self.log("VERIFY", confirm="deposited")
            return
        why = {"full": "storage_full", "closed": "storage_closed"}.get(res, "deposit_unclear")
        self.log("VERIFY", reason=why)
        raise Paused(why)

    def run_lap(self, stats, start="C"):
        """Зібрати всі дозрілі столи і скласти в сховище. Повертає {'status': 'done'} або
        {'status': 'paused', 'reason': ...}. Прогрес (які столи вже оброблені) переживає перезапуск."""
        self.relocs = 0
        self.target = None
        st = self.state
        now = self.clock()
        if not st.get("lap_t") or now - st["lap_t"] > self.lap_ttl or st.get("finished"):
            carry = 0 if st.get("finished") else int(st.get("carry", 0))  # мішки з перерваного заходу
            st.clear()
            st.update(lap_t=now, done={}, carry=carry, finished=False)
        st.setdefault("done", {})
        st.setdefault("carry", 0)
        try:
            where = self.b.localize(start)
            if where == "S" and self.p.start:
                self.pos = self.p.start
            elif where == "C":
                self.pos = self.p.stop(self.p.storage)
            else:
                self.log("LOCALIZE", reason="no_position")
                raise Paused("no_position")
            self.log("LOCALIZE", confirm=where)
            resumed = bool(st["done"])
            if resumed:
                self.log("PLAN", confirm="resume " + ",".join(sorted(st["done"])))
            for tid in self.p.order():
                if tid in st["done"]:
                    continue
                if self.per_trip and st["carry"] >= self.per_trip:
                    self.log("PLAN", confirm="bag full", reason="unload")
                    self._unload(stats)
                self.target = tid
                self._goto(self.p.stop(tid), tid)
                r = self._check(tid, "table")
                if r is None:
                    self._lost("target_unknown")
                    self.target = tid
                    self._goto(self.p.stop(tid), tid)
                    r = self._check(tid, "table")
                    if r is None:
                        raise Paused("target_unknown", tid)
                note = getattr(self.b, "note", None)
                if not r.get("ready"):
                    st["done"][tid] = "not_ready"
                    self.save()
                    if note:
                        note(tid, "not_ready", stats)
                    self.log("ACTION", confirm="skip not ready")
                    continue
                if note:
                    note(tid, "harvest", stats)
                self.log("ACTION", confirm="harvest")
                res = self.b.harvest(tid, stats)
                st["done"][tid] = res
                if res == "ok":
                    st["carry"] += 1
                self.save()
                self.log("VERIFY", confirm=res)
            if st["carry"] or not self.p.order():
                self._unload(stats)
            else:
                self.target = self.p.storage
                self._goto(self.p.stop(self.p.storage), "home")
                self.b.face(self.p.compass(self.p.face(self.p.storage)))
                self.log("FACE", confirm="home")
            st["finished"] = True
            self.save()
            self.log("DONE", confirm=f"{sum(1 for v in st['done'].values() if v == 'ok')} harvested")
            return {"status": "done"}
        except Paused as e:
            self.save()
            self.log("PAUSE", reason=e.reason)
            return {"status": "paused", "reason": e.reason, "detail": e.detail}


# ==================================================================== справжня гра
class GameBody:
    """Тіло для гри: поворот за компасом, ходьба за часом (клітина = sec_per_cell секунд) з перевіркою,
    що картинка рухається, меню біля прицілу як підтвердження цілі. Координат гра не дає, тому:
    прибуття = пройдений час без застрягання; ціль = меню столу/сховища перед прицілом;
    якщо меню нема — коротка перевірка на кілька клітин уперед/назад (і уточнення швидкості)."""

    def __init__(self, engine, farm, plan, cfg):
        self.a, self.f, self.p = engine, farm, plan
        self.cfg = cfg
        self.lc = cfg.setdefault("layout", {})
        self.last_move = None     # (компас, клітин) останнього відрізка
        self.docked = 0.0         # скільки секунд підходили до сховища впритул (щоб відійти назад)

    @property
    def spc(self):
        return float(self.lc.get("sec_per_cell", 0.06) or 0.06)

    def localize(self, expect):
        L = self.f.look(menu=True, note="layout start")
        kind = L["menu"][0]
        if kind != "storage":
            self.f.face(self.p.compass(self.p.face(self.p.storage)), tol=4)
            kind = self.f.look(menu=True, note="layout start 2")["menu"][0]
        if kind == "storage":
            if self.f.heading is not None:  # компас, коли дивимось на сховище = «вгору на схемі» + кут сховища
                top = (self.f.heading - self.p.face(self.p.storage)) % 360
                snap = round(top / 90) * 90 % 360
                if abs((top - snap + 180) % 360 - 180) <= 25:
                    top = snap
                if abs((top - self.p.top + 180) % 360 - 180) > 2:
                    self.a.emit("cfg_set", "layout", "top", top)
                self.p.top = top
                self.lc["top"] = top
            return "C"
        return "S" if expect == "S" else None

    def face(self, compass):
        return bool(self.f.face(compass, tol=4))

    def move(self, compass, cells):
        total = cells * self.spc
        chunk = float(self.lc.get("chunk_sec", 0.7))
        walked = 0.0
        while walked < total - 1e-3:
            self.a.checkpoint()
            d = min(chunk, total - walked)
            if not self.f.walk("w", d, record=False):
                return "stuck", walked / self.spc
            walked += d
            if walked < total - 1e-3:
                self.f.look()
                if self.f.heading is not None and abs((self.f.heading - compass + 180) % 360 - 180) > 6:
                    self.f.face(compass, tol=4)
        self.last_move = (compass, cells)
        return "ok", cells

    def _menu(self, kind):
        return self.f.look(menu=True, note="layout check")["menu"]

    def check(self, kind, compass):
        m = self._menu(kind)
        if m[0] == kind:
            return {"kind": kind, "ready": m[1], "offset": 0}
        for d in (8, -8, 15, -15):  # трохи вбік камерою
            self.f.face((compass + d) % 360, tol=3, tries=2)
            m = self._menu(kind)
            if m[0] == kind:
                return {"kind": kind, "ready": m[1], "offset": 0}
        self.f.face(compass, tol=4)
        if kind == "storage":  # до сховища — підійти впритул, як у розумному режимі
            for _ in range(int(self.lc.get("dock_steps", 8))):
                if not self.f.walk("w", 0.2, record=False):
                    break
                self.docked += 0.2
                m = self._menu(kind)
                if m[0] == kind:
                    return {"kind": kind, "ready": m[1], "offset": 0}
            return None
        if not self.last_move:
            return None
        # стіл не видно: могли не дійти або пройти далі — перевірити кілька клітин уздовж останнього відрізка
        mc, L = self.last_move
        pos = 0.0
        for off in self.lc.get("probe_cells", [2, -2, 4, -4]):
            step = off - pos
            self.f.face(mc if step > 0 else (mc + 180) % 360, tol=4)
            if not self.f.walk("w", abs(step) * self.spc, record=False):
                break
            pos = off
            self.f.face(compass, tol=4)
            m = self._menu(kind)
            if m[0] == kind:
                if L >= 5:  # швидкість: треба було пройти L+off клітин замість L
                    k = (L + off) / L
                    new = max(0.01, min(1.0, self.spc * (0.5 + 0.5 * k)))
                    self.lc["sec_per_cell"] = round(new, 4)
                    self.a.emit("cfg_set", "layout", "sec_per_cell", round(new, 4))
                return {"kind": kind, "ready": m[1], "offset": off}
        if pos:
            self.f.face(mc if pos < 0 else (mc + 180) % 360, tol=4)
            self.f.walk("w", abs(pos) * self.spc, record=False)
        self.f.face(compass, tol=4)
        return None

    def note(self, tid, what, stats):
        stats["table_i"] = stats.get("table_i", 0) + 1
        self.a.emit("progress", stats["table_i"], stats.get("table_n", 0))
        if what == "not_ready":
            stats["not_ready"] += 1
            stats["tables"][tid] = "not_ready"
            self.a.emit("table", tid, "not_ready")
            self.a.log(self.a_tr("e.not_ready", n=tid))

    @staticmethod
    def a_tr(key, **kw):
        from i18n import table_name, tr
        return tr(key, **{k: table_name(v) if k == "n" else v for k, v in kw.items()})

    def harvest(self, tid, stats):
        ok = self.f.harvest(tid, stats)
        if ok:
            self.a.last_ok[tid] = time.time()
        return "ok" if ok else "not_ready"

    def deposit(self, stats):
        res = self.a.deposit(stats, self.f.storage_name() if self.f.home else None)
        if self.docked:
            self.f.walk("s", self.docked, record=False)
            self.docked = 0.0
        return res or "ok"

    def relocalize(self):
        # точну позицію гра дає лише біля сховища (меню сховища перед прицілом)
        if self._menu("storage")[0] == "storage":
            return self.p.stop(self.p.storage)
        return None


def load_plan(path):
    with open(path, encoding="utf-8") as f:
        data = json.load(f)
    Plan(data)  # перевірка
    return data
