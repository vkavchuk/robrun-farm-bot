"""Розумний режим (3.6): обраний маршрут, ряд за рядом, з підтвердженням кожного столу і повторними проходами.

  * бот іде ТИМ САМИМ маршрутом, що і в режимі «Маршрут» (обраний на сторінці «Маршрути», обрана сторона):
    від шафи — перший ряд, другий, третій — назад до шафи. Власного «пошуку» кімнати нема;
  * біля кожного столу — так само, як у ручному режимі (знімок «Harvest», доворот камери, E),
    плюс перевірка, що «Harvest» зник (якщо ні — ще одне натискання);
  * мішки складає, лише якщо щось зібрав;
  * після проходу: не всі столи зібрані → ще прохід через retry_min хв (скільки треба);
    усі зібрані → контрольний прохід через confirm_min хв; контрольний нічого не знайшов → чекати наступного збору;
  * що вже зібрано в цьому рості — пам'ятає у smart_state.json (після перезапуску не збирає вдруге).
"""
import os
import time

from engine import load_json, save_json
from i18n import table_name, tr


def table_names(route):
    return [s.get("name") for s in route if s.get("type") == "harvest"]


def valid_route(route):
    return any(s.get("type") == "harvest" for s in route) and any(s.get("type") == "deposit" for s in route)


class RowFarm:
    def __init__(self, eng, cfg, data_dir, clock=time.time):
        """eng — двигун (Engine): run_steps, deposit, log, emit, checkpoint, last_ok."""
        self.e, self.cfg = eng, cfg
        self.s = cfg.setdefault("smart", {})
        self.clock = clock
        self.path = os.path.join(data_dir, "smart_state.json") if data_dir else None
        st = load_json(self.path, {}) if self.path else {}
        if not isinstance(st, dict):
            st = {}
        st.setdefault("done", {})
        st.setdefault("miss", {})
        self.st = st
        self.route = cfg.get("route") or []
        self.harvested = 0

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
        """Стіл зібрано в цьому рості (бот бачив, що Harvest зник)."""
        now = self.clock() if now is None else now
        return now - self.st["done"].get(name, 0) < self._grow() * 0.9

    # ------------------------------------------------------------------ старт
    def begin(self):
        self.route = self.cfg.get("route") or []
        if not valid_route(self.route):
            self.e.log(tr("rf.no_route2", h=self.cfg.get("route_side", "?")))
            return False
        self.e.log(tr("rf.begin2", s=self.cfg.get("route_side", "?"), n=len(self.tables())))
        return True

    # ------------------------------------------------------------------ прохід
    def run_pass(self, stats):
        self.harvested = 0
        stats["table_n"] = len(self.tables())
        self.e.verify_harvest = True
        try:
            for s in self.route:
                self.e.checkpoint()
                t = s.get("type")
                if t == "harvest":
                    self.harvest(s, stats)
                elif t == "deposit":
                    self.deposit(stats)
                else:
                    self.e.run_steps([s], stats)
        finally:
            self.e.verify_harvest = False

    def harvest(self, s, stats):
        name = s.get("name") or "?"
        now = self.clock()
        if self.fresh(name, now):
            # зібрано в цьому рості — E не тиснемо
            stats["table_i"] = stats.get("table_i", 0) + 1
            self.e.emit("progress", stats["table_i"], stats.get("table_n", 0))
            stats["growing"] += 1
            stats["tables"][name] = "growing"
            self.e.emit("table", name, "growing")
            return
        self.e.last_ok.pop(name, None)   # рішення «росте/ні» тут приймає розумний режим, не таймер двигуна
        self.e.run_steps([s], stats)
        status = stats["tables"].get(name)
        if status == "ok":
            self.st["done"][name] = self.clock()
            self.st["carry"] = True
            self.st["miss"][name] = 0
            self.harvested += 1
        elif status == "miss":
            self.st["miss"][name] = self.st["miss"].get(name, 0) + 1
        else:
            self.st["miss"][name] = 0
        self.save()

    def deposit(self, stats):
        if not self.carrying:
            self.e.log(tr("rf.no_bags"))
            return
        res = self.e.deposit(stats)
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
            self.st["confirmed"] = False
            self.save()
            return confirm, "rf.why_confirm", {}
        self.st["confirmed"] = True
        self.save()
        due = min((self.st["done"][n] + self._grow() for n in fresh), default=now + self._grow())
        return max(60.0, due - now), "rf.why_grow", {}
