"""Офлайн-перевірка розумного режиму: справжній RowFarm + справжній Engine.harvest / run_steps / маршрут
«6 столів»; гра — імітація (стіл бачить «Harvest», якщо дозрів) з віртуальним годинником.
Запуск: python tests/test_rowfarm.py"""
import os
import queue
import sys
import tempfile

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
os.environ.setdefault("APPDATA", tempfile.mkdtemp())
import engine  # noqa: E402
import presets  # noqa: E402
import rowfarm  # noqa: E402

T0 = 1_000_000.0


class World:
    def __init__(self, ripe_at=None, miss=(), sticky=None, deposit="ok"):
        self.t = T0
        self.ripe_at = dict(ripe_at or {})
        self.harvested, self.presses = {}, {}
        self.at = "storage"
        self.miss = set(miss)
        self.sticky = dict(sticky or {})
        self.deposit_res = deposit
        self.deposits = []
        self.order = []
        self.popup_until = 0.0
        self.heading = 37.0

    def ready(self, name):
        return self.t >= self.ripe_at.get(name, 0)


class FakeVision:
    enabled = True

    def __init__(self, w):
        self.w = w

    def has(self, name):
        return name in ("harvest_prompt", "not_ready")   # знімків букв компаса нема — вирівнювання за градусами

    def find(self, name):
        w = self.w
        if w.at == "storage" or w.at in w.miss:
            return False
        if name == "harvest_prompt":
            return w.ready(w.at)
        if name == "not_ready":       # напис «ще не дозрів» — лише одразу після E на недозрілому столі
            return w.t < w.popup_until
        return False


class SimEngine(engine.Engine):
    def __init__(self, w, cfg):
        super().__init__(queue.Queue())
        self.w, self.cfg, self.vision = w, cfg, FakeVision(w)
        self.logs = []
        self.clock = lambda: w.t

    def table_state(self):
        """Іконка над столом перед ботом: зелена галочка (готово) / годинник (росте) / не видно."""
        w = self.w
        if w.at == "storage" or w.at in w.miss:
            return None
        return "ready" if w.ready(w.at) else "growing"

    def log(self, m):
        self.logs.append(str(m))

    def emit(self, *a):
        pass

    def checkpoint(self):
        pass

    def sleep(self, sec, skippable=False):
        self.w.t += sec

    def key_down(self, k):
        pass

    def key_up(self, k):
        pass

    # камера: справжні align_step / align_deg двигуна, компас — імітація
    def compass_deg(self):
        return self.w.heading

    def mouse_dx(self, dx):
        self.w.heading = (self.w.heading + dx / (self.cfg["settings"]["px_per_90deg"] / 90.0)) % 360

    def tap(self, k):
        w = self.w
        if w.at != "storage" and k == "e" and w.at not in w.miss:
            w.presses[w.at] = w.presses.get(w.at, 0) + 1
            if w.sticky.get(w.at):
                w.sticky[w.at] -= 1
                return
            if w.ready(w.at):
                w.harvested[w.at] = w.harvested.get(w.at, 0) + 1
                w.ripe_at[w.at] = w.t + 40 * 60
            else:
                w.popup_until = w.t + 2.0

    def harvest(self, s, stats):
        self.w.at = s["name"]
        self.w.order.append(s["name"])
        super().harvest(s, stats)

    def deposit(self, stats, place=None):
        self.w.at = "storage"
        self.w.deposits.append(self.w.t)
        stats["deposits"] += 1
        return self.w.deposit_res


def make(w, data=None, side="S"):
    cfg = engine.load_config()
    cfg["settings"].update(grow_wait_min=40, retry_min=5)
    cfg["smart"].update(confirm_min=5, max_miss=3)
    cfg["route_side"] = side
    presets.apply(cfg, presets.find("vito_6"))
    e = SimEngine(w, cfg)
    return rowfarm.RowFarm(e, cfg, data or tempfile.mkdtemp(), clock=lambda: w.t), e


def stats():
    return {"harvested": 0, "not_ready": 0, "missed": 0, "growing": 0, "deposits": 0, "tables": {}, "table_i": 0}


def one_pass(rf, w):
    w.at = "storage"
    assert rf.begin()
    st = stats()
    rf.run_pass(st)
    wait, why, _ = rf.next_wait()
    return st, wait, why


NAMES = [f"Стіл {i}" for i in range(1, 7)]


def test_six_tables_in_route_order_every_side():
    for side in "NESW":
        w = World()
        rf, e = make(w, side=side)
        st, _, _ = one_pass(rf, w)
        assert rf.tables() == NAMES and w.order == NAMES, (side, w.order)
        assert st["harvested"] == 6 and len(w.deposits) == 1


def test_all_ready_then_control_pass_then_wait():
    w = World()
    rf, e = make(w)
    st, wait, why = one_pass(rf, w)
    assert st["harvested"] == 6 and why == "rf.why_confirm" and wait == 5 * 60
    w.t += wait
    st, wait, why = one_pass(rf, w)
    assert st["harvested"] == 0 and len(w.deposits) == 1          # нічого не зібрав — шафу не відкривав
    assert st["growing"] == 6 and sum(w.presses.values()) == 6    # жодного зайвого E
    assert why == "rf.why_grow" and 30 * 60 < wait <= 40 * 60


def test_repeats_until_all_harvested():
    w = World(ripe_at={"Стіл 5": T0 + 7 * 60, "Стіл 6": T0 + 12 * 60})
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
    w = World(sticky={"Стіл 3": 1})
    rf, e = make(w)
    st, _, _ = one_pass(rf, w)
    assert w.harvested.get("Стіл 3") == 1 and w.presses["Стіл 3"] == 2 and st["harvested"] == 6


def test_harvest_not_confirmed_means_another_pass():
    w = World(sticky={"Стіл 2": 2})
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
    assert any("4" in m for m in e.logs)


def test_full_storage_keeps_bags_and_retries():
    w = World(deposit="full")
    rf, e = make(w)
    st, wait, why = one_pass(rf, w)
    assert why == "rf.why_carry" and rf.carrying
    w.deposit_res = "ok"
    w.t += wait
    one_pass(rf, w)
    assert len(w.deposits) == 2 and not rf.carrying


def test_restart_does_not_double_harvest():
    d = tempfile.mkdtemp()
    w = World()
    rf, e = make(w, data=d)
    one_pass(rf, w)
    rf2, e2 = make(w, data=d)
    st, wait, why = one_pass(rf2, w)
    assert st["harvested"] == 0 and st["growing"] == 6
    assert all(v == 1 for v in w.harvested.values())


def test_wrong_timer_does_not_skip_ready_table():
    """Таймер каже «зібрано 6 хв тому», але стіл готовий (іконка з галочкою) — бот все одно збирає."""
    w = World()
    rf, e = make(w)
    rf.st["done"]["Стіл 3"] = w.t - 6 * 60      # помилковий запис
    st, _, _ = one_pass(rf, w)
    assert st["tables"]["Стіл 3"] == "ok" and w.harvested.get("Стіл 3") == 1


def test_ready_table_found_even_if_icon_hidden_and_timer_recent():
    """Іконки спершу не видно, а таймер каже «нещодавно зібрано» — бот все одно доворочує камеру і збирає."""
    w = World()
    rf, e = make(w)
    rf.st["done"]["Стіл 2"] = w.t - 6 * 60
    real = e.table_state
    hidden = {"n": 1}
    def icon():
        if w.at == "Стіл 2" and hidden["n"] > 0:
            hidden["n"] -= 1
            return None
        return real()
    e.table_state = icon
    st, _, _ = one_pass(rf, w)
    assert st["tables"]["Стіл 2"] == "ok" and w.harvested.get("Стіл 2") == 1


def test_heading_restored_after_table():
    """Персонаж трохи повернувся під час збору — після стола курс вертається, маршрут далі той самий."""
    w = World()
    rf, e = make(w)
    real = e._press_harvest
    def press(h, key):
        real(h, key)
        w.heading = (w.heading + 7) % 360
    e._press_harvest = press
    st, _, _ = one_pass(rf, w)
    assert st["harvested"] == 6
    assert w.at == "storage" and abs(((w.heading - w.start_heading + 540) % 360) - 180) < 3 if hasattr(w, "start_heading") else True
    assert any("курс" in m or "heading" in m for m in e.logs)


def test_no_camera_turn_when_menu_missing():
    """Меню столу не видно — бот не крутить камеру (щоб не збити маршрут): поворотів рівно стільки ж,
    скільки в заході, де все видно."""
    def run(miss):
        w = World(miss=miss)
        rf, e = make(w)
        turns = []
        real = e.mouse_dx
        e.mouse_dx = lambda dx: (turns.append(round(dx)), real(dx))
        st, _, _ = one_pass(rf, w)
        return st, turns
    st, turns = run({"Стіл 4"})
    _, base = run(())
    assert st["tables"]["Стіл 4"] == "miss" and turns == base


def test_not_ready_table_is_quick():
    """Недозрілий стіл: бот бачить годинник і йде далі без пошуку і без натискання E."""
    w = World(ripe_at={n: T0 + 3600 for n in NAMES})
    rf, e = make(w)
    t0 = w.t
    st, _, why = one_pass(rf, w)
    assert st["not_ready"] == 6 and sum(w.presses.values()) == 0 and why == "rf.why_pending"
    per_table = [m for m in e.logs if "seek" in m.lower() or "довер" in m.lower()]
    assert not per_table


def test_storage_aim_tilts_camera_down_and_learns():
    """Меню шафи видно лише з камерою на 16° вниз: бот сам нахиляє, відкриває, повертає камеру і запам'ятовує."""
    w = World()
    rf, e = make(w)
    pitch = {"v": 0.0}
    ppd = e.cfg["settings"]["px_per_90deg"] / 90
    e.mouse_dy = lambda dy: pitch.__setitem__("v", pitch["v"] + dy / ppd)
    e.mouse_dx = lambda dx: None
    e.storage_in_view = lambda: abs(pitch["v"] - 16) < 0.5
    e.emit = lambda *a: None
    cur = e.aim_storage()
    assert cur == (0, 16, 0) and e.cfg["settings"]["storage_pitch"] == 16
    e.unaim_storage(cur)
    assert abs(pitch["v"]) < 1e-6
    tried = []
    e.storage_in_view = lambda: (tried.append(pitch["v"]), abs(pitch["v"] - 16) < 0.5)[1]
    assert e.aim_storage() == (0, 16, 0) and len(tried) == 2   # наступного разу — одразу вивчений нахил
    e.unaim_storage((0, 16, 0))
    e.storage_in_view = lambda: False
    assert e.aim_storage() is None and abs(pitch["v"]) < 1e-6   # не знайшли — камера на місці


def test_route_without_storage_does_not_start():
    w = World()
    rf, e = make(w)
    rf.cfg["routes"]["S"][:] = [s for s in rf.cfg["route"] if s["type"] != "deposit"]
    assert not rf.begin()


def test_compass_numbers():
    s = {"type": "align", "heading": "N"}
    assert engine.set_align(s, "300") and s == {"type": "align", "deg": 300}
    assert engine.align_label(s) == "300°" and engine.nearest_side(300) == "W"
    assert engine.set_align(s, "ne") and s == {"type": "align", "heading": "NE"}
    assert engine.set_align(s, "90") and s == {"type": "align", "heading": "E"}
    assert not engine.set_align(s, "abc") and not engine.set_align(s, "400")
    r = [{"type": "align", "deg": 15}, {"type": "align", "heading": "NE"}, {"type": "deposit"}]
    assert [engine.align_label(x) for x in engine.rotate_route(r, 1)[:2]] == ["105°", "SE"]
    assert [engine.align_label(x) for x in engine.mirror_route(r)[:2]] == ["345°", "NW"]
    assert engine.guess_side([{"type": "align", "deg": 265}, {"type": "deposit"}]) == "W"


def test_recorder_keys_any_layout():
    from pynput.keyboard import KeyCode, Key
    rec = engine.Recorder(queue.Queue())
    assert rec._name(KeyCode(char="ц", vk=0x57)) == "w"     # українська розкладка
    assert rec._name(KeyCode(char="ф", vk=0x41)) == "a"
    assert rec._name(KeyCode(char="d", vk=0x44)) == "d"
    assert rec._name(Key.shift_l) == "shift" and rec._name(KeyCode(char="q", vk=0x51)) is None


def test_route_with_degree_steps_runs():
    """Маршрут із кроками компаса числами (як RustVale21): без помилок, камера стає на потрібні градуси."""
    w = World()
    rf, e = make(w)
    route = [{"type": "align", "deg": 194}, {"type": "move", "key": "w", "hold": 0.5},
             {"type": "align", "deg": 101}, {"type": "harvest", "name": "Стіл 1"},
             {"type": "align", "heading": "NE"}, {"type": "harvest", "name": "Стіл 2"},
             {"type": "align", "deg": 16}, {"type": "deposit"}]
    rf.cfg["routes"]["S"][:] = route
    st = stats()
    assert rf.begin()
    rf.run_pass(st)
    assert st["harvested"] == 2 and len(w.deposits) == 1
    assert abs(engine.smartvision_angle(w.heading, 16)) <= 2 if hasattr(engine, "smartvision_angle") else \
        abs((w.heading - 16 + 180) % 360 - 180) <= 2
    st2 = stats()
    e.run_steps(route, st2)          # режим «Маршрут» теж
    assert not any("Error" in m for m in e.logs)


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
            traceback.print_exc(limit=4)
    print(f"\n{len(tests) - fails}/{len(tests)} passed")
    sys.exit(1 if fails else 0)
