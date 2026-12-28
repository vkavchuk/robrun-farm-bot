"""Офлайн-перевірка розумного режиму (rowfarm): справжній RowFarm + імітація гри з віртуальним годинником.
Запуск: python tests/test_rowfarm.py"""
import os
import sys
import tempfile

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
os.environ.setdefault("APPDATA", tempfile.mkdtemp())
import engine  # noqa: E402
import rowfarm  # noqa: E402


class World:
    """Кімната: столи з часом дозрівання, сховище; де зараз бот (стіл / сховище)."""

    def __init__(self, ripe_at=None, heading=180.0, miss=(), sticky=(), storage_ok=True, deposit="ok"):
        self.t = 1_000_000.0
        self.ripe_at = dict(ripe_at or {})      # назва → коли дозріє (абсолютний час); нема — вже дозрів
        self.harvested = {}                     # назва → скільки разів зібрано
        self.presses = {}
        self.at = "storage"
        self.heading = heading
        self.miss = set(miss)                   # столи, яких «не видно»
        self.sticky = dict.fromkeys(sticky, 1)  # стільки перших натискань не спрацює
        self.storage_ok = storage_ok
        self.deposit_res = deposit
        self.deposits = []

    def ready(self, name):
        return self.t >= self.ripe_at.get(name, 0)


class FakeFarm:
    def __init__(self, w):
        self.w, self.heading, self.home = w, w.heading, None

    def look(self, menu=False, note=""):
        w = self.w
        if w.at == "storage":
            m = ("storage", False, "LARGE WARDROBE") if w.storage_ok else (None, False, "")
        elif w.at in w.miss:
            m = (None, False, "")
        else:
            m = ("table", w.ready(w.at), "GROW TABLE")
        return {"menu": m, "heading": self.heading}

    def face(self, target, tol=3, tries=5):
        return True

    def walk(self, key, sec, record=True):
        return True

    def storage_name(self):
        return "шафа"


class FakeEngine:
    def __init__(self, w):
        self.w, self.logs, self.events, self.last_ok, self.vision = w, [], [], {}, None

    def log(self, m):
        self.logs.append(m)

    def emit(self, *a):
        self.events.append(a)

    def checkpoint(self):
        pass

    def sleep(self, sec, skippable=False):
        self.w.t += sec

    def run_steps(self, steps, stats):
        for s in steps:
            if s["type"] == "move":
                self.w.t += s["hold"]

    def tap(self, k):
        w = self.w
        if w.at.startswith("Стіл") and k == "e":
            w.presses[w.at] = w.presses.get(w.at, 0) + 1
            if w.sticky.get(w.at):
                w.sticky[w.at] -= 1
                return
            if w.ready(w.at):
                w.harvested[w.at] = w.harvested.get(w.at, 0) + 1
                w.ripe_at[w.at] = w.t + 40 * 60      # знову росте 40 хв

    def key_down(self, k):
        pass

    def key_up(self, k):
        pass

    def deposit(self, stats, place=None):
        self.w.deposits.append(self.w.t)
        stats["deposits"] += 1
        return self.w.deposit_res


def make(w, data=None, mirror=False):
    cfg = engine.load_config()
    cfg["settings"].update(grow_wait_min=40, retry_min=5)
    cfg["smart"].update(mirror=mirror, confirm_min=5, max_miss=3)
    cfg["routes"] = {h: [] for h in "NESW"}
    e = FakeEngine(w)
    rf = rowfarm.RowFarm(e, FakeFarm(w), cfg, data or tempfile.mkdtemp(), clock=lambda: w.t)
    orig_h, orig_d = rf.harvest, rf.deposit

    def harvest(name, stats):
        w.at = name
        orig_h(name, stats)

    def deposit(stats):
        w.at = "storage"
        orig_d(stats)
    rf.harvest, rf.deposit = harvest, deposit
    return rf, e


def stats():
    return {"harvested": 0, "not_ready": 0, "missed": 0, "growing": 0, "deposits": 0, "tables": {}, "table_i": 0}


def one_pass(rf, w):
    """Один прохід як у двигуні: старт перед сховищем → маршрут → що далі. Повертає (stats, wait, why)."""
    w.at = "storage"
    assert rf.begin()
    st = stats()
    rf.run_pass(st)
    w.at = "storage"
    wait, why, _ = rf.next_wait()
    return st, wait, why


NAMES = [f"Стіл {i}" for i in range(1, 7)]


def test_six_stops_and_side_by_compass():
    for deg, side in ((180, "S"), (0, "N"), (90, "E"), (270, "W")):
        w = World(heading=deg)
        rf, e = make(w)
        assert rf.begin()
        assert rf.side == side
        assert rf.tables() == NAMES               # 6 окремих зупинок
        assert engine.guess_side(rf.route) == side


def test_all_ready_then_control_pass_then_wait():
    w = World()
    rf, e = make(w)
    st, wait, why = one_pass(rf, w)
    assert st["harvested"] == 6 and len(w.deposits) == 1
    assert why == "rf.why_confirm" and wait == 5 * 60
    w.t += wait
    st, wait, why = one_pass(rf, w)
    assert st["harvested"] == 0 and len(w.deposits) == 1     # нічого не зібрав — шафу не відкривав
    assert st["growing"] == 6 and sum(w.presses.values()) == 6  # жодного зайвого E
    assert why == "rf.why_grow" and 30 * 60 < wait <= 40 * 60


def test_repeats_until_all_harvested():
    w = World(ripe_at={"Стіл 5": 1_000_000 + 7 * 60, "Стіл 6": 1_000_000 + 12 * 60})
    rf, e = make(w)
    whys = []
    for _ in range(8):
        st, wait, why = one_pass(rf, w)
        whys.append((st["harvested"], why))
        if why == "rf.why_grow":
            break
        w.t += wait
    assert all(w.harvested.get(n) == 1 for n in NAMES), w.harvested
    assert whys[0] == (4, "rf.why_pending")
    assert whys[-1][1] == "rf.why_grow" and whys[-2][1] == "rf.why_confirm"


def test_second_press_when_first_did_not_take():
    w = World(sticky=["Стіл 3"])
    rf, e = make(w)
    st, _, _ = one_pass(rf, w)
    assert w.harvested.get("Стіл 3") == 1 and w.presses["Стіл 3"] == 2 and st["harvested"] == 6


def test_harvest_not_confirmed_means_another_pass():
    w = World(sticky={"Стіл 2": 2}.keys())
    w.sticky["Стіл 2"] = 2
    rf, e = make(w)
    st, wait, why = one_pass(rf, w)
    assert st["tables"]["Стіл 2"] == "fail" and why == "rf.why_pending"
    w.t += wait
    st, wait, why = one_pass(rf, w)
    assert st["tables"]["Стіл 2"] == "ok" and why == "rf.why_confirm"


def test_missing_table_does_not_loop_forever():
    w = World(miss=["Стіл 4"])
    rf, e = make(w)
    seq = []
    for _ in range(6):
        st, wait, why = one_pass(rf, w)
        seq.append(why)
        if why == "rf.why_grow":
            break
        w.t += wait
    assert seq[:2] == ["rf.why_pending", "rf.why_pending"]
    assert "rf.why_grow" in seq and len(seq) <= 5
    assert any("Стіл 4" in m for m in e.logs)


def test_no_storage_at_start_stops():
    w = World(storage_ok=False)
    rf, e = make(w)
    w.at = "storage"
    assert not rf.begin()


def test_full_storage_keeps_bags_and_retries():
    w = World(deposit="full")
    rf, e = make(w)
    st, wait, why = one_pass(rf, w)
    assert why == "rf.why_carry" and rf.carrying
    w.deposit_res = "ok"
    w.t += wait
    st, wait, why = one_pass(rf, w)
    assert len(w.deposits) == 2 and not rf.carrying     # склав, хоча цього проходу нічого не зібрав


def test_restart_does_not_double_harvest():
    d = tempfile.mkdtemp()
    w = World()
    rf, e = make(w, data=d)
    one_pass(rf, w)
    rf2, e2 = make(w, data=d)                 # перезапуск програми
    st, wait, why = one_pass(rf2, w)
    assert st["harvested"] == 0 and st["growing"] == 6
    assert all(v == 1 for v in w.harvested.values())


def test_mirror():
    cfg = engine.load_config()
    cfg["routes"] = {h: [] for h in "NESW"}
    for side in "NESW":
        a, _ = rowfarm.side_route(cfg, side, mirror=False)
        b, _ = rowfarm.side_route(cfg, side, mirror=True)
        assert a != b and engine.guess_side(b) == side
        assert rowfarm.mirror_side(b, side) == a
        ka = [s.get("key") for s in a if s["type"] == "move"]
        kb = [s.get("key") for s in b if s["type"] == "move"]
        assert ka.count("a") == kb.count("d") and ka.count("d") == kb.count("a")


def test_own_route_preferred_when_complete():
    cfg = engine.load_config()
    p = rowfarm.presets.find("vito_6")
    cfg["routes"] = {h: [] for h in "NESW"}
    cfg["routes"]["S"] = p["routes"]["S"][:]
    r, src = rowfarm.side_route(cfg, "S")
    assert src == "own"
    cfg["routes"]["S"] = [{"type": "align", "heading": "E"}, {"type": "harvest", "name": "Table 1"}]  # обрізаний
    r, src = rowfarm.side_route(cfg, "S")
    assert src == "preset" and len(rowfarm.table_names(r)) == 6


if __name__ == "__main__":
    fails = 0
    tests = [(k, v) for k, v in globals().items() if k.startswith("test_")]
    for name, fn in tests:
        try:
            fn()
            print("ok   ", name)
        except Exception as ex:  # noqa: BLE001
            import traceback
            fails += 1
            print("FAIL ", name, "-", type(ex).__name__, ex)
            traceback.print_exc(limit=3)
    print(f"\n{len(tests) - fails}/{len(tests)} passed")
    sys.exit(1 if fails else 0)
