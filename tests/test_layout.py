"""Офлайн-перевірка режиму «План кімнати»: справжній Runner + імітоване тіло з точною позицією.
Запуск: python tests/test_layout.py   (або pytest, якщо встановлений)."""
import copy
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
import layout as L  # noqa: E402

PLAN = L.DEFAULT_PLAN
# з файлу GrowRoom_Claude.md — еталон, з яким звіряється те, що будує планувальник
DOC_CYCLE = [[[26, 7], [14, 7], [14, 18]], [[14, 18]], [[14, 18], [14, 32]], [[14, 32]],
             [[14, 32], [14, 41], [28, 41], [28, 32]], [[28, 32], [28, 18]], [[28, 18], [28, 7], [26, 7]]]
DOC_FIRST0 = [[21, 43], [14, 43], [14, 18]]
DOC_UNLOAD = {"T1": [[14, 32], [14, 7], [26, 7]], "T2": [[14, 32], [14, 7], [26, 7]],
              "T3": [[28, 32], [28, 7], [26, 7]], "T4": [[14, 18], [14, 7], [26, 7]],
              "T5": [[14, 18], [14, 7], [26, 7]], "T6": [[28, 18], [28, 7], [26, 7]]}


class Crash(Exception):
    pass


class SimBody:
    """Імітація гри: знає справжню позицію (світ може відрізнятися від плану бота)."""

    def __init__(self, plan_data=PLAN, at="C", ready=None, deposit="ok", reloc=True, drift=None,
                 blocks=(), crash_after=None):
        self.world = L.Plan(plan_data)
        for b in blocks:
            self.world.extra.append(b)
        self.pos = self.world.start if at == "S" else self.world.stop(self.world.storage)
        self.local = self.world.face(self.world.storage)
        self.ready = set(self.world.tables if ready is None else ready)
        self.deposit_res = deposit
        self.reloc = reloc
        self.drift = dict(drift or {})   # № відрізка → скільки клітин насправді пройдено
        self.crash_after = crash_after
        self.harvests, self.deposits, self.cells, self.moves = {}, [], 0, 0
        self.trace = [self.pos]
        self.bag = 0

    def _local(self, compass):
        return (compass - self.world.top) % 360

    def localize(self, expect):
        if self.pos == self.world.stop(self.world.storage):
            return "C"
        if expect == "S" and self.pos == self.world.start:
            return "S"
        return None

    def face(self, compass):
        self.local = self._local(compass)
        return True

    def move(self, compass, cells):
        d = {0: (0, -1), 90: (1, 0), 180: (0, 1), 270: (-1, 0)}[round(self._local(compass)) % 360]
        want = self.drift.pop(self.moves, cells)
        self.moves += 1
        done = 0
        for _ in range(want):
            n = (self.pos[0] + d[0], self.pos[1] + d[1])
            if not self.world.free(n):
                return "stuck", done
            self.pos = n
            done += 1
            self.cells += 1
            self.trace.append(n)
        return "ok", cells   # таймер «каже», що дійшли, навіть якщо насправді ні (дрейф)

    def _ahead(self):
        d = {0: (0, -1), 90: (1, 0), 180: (0, 1), 270: (-1, 0)}[round(self.local) % 360]
        for k in range(1, 6):
            x, y = self.pos[0] + d[0] * k, self.pos[1] + d[1] * k
            for oid, o in self.world.objects.items():
                if o["x"] <= x <= o["x"] + o["w"] and o["y"] <= y <= o["y"] + o["h"]:
                    return oid
        return None

    def check(self, kind, compass):
        oid = self._ahead()
        if oid is None:
            return None
        k = self.world._kind(self.world.objects[oid])
        return {"kind": k, "id": oid, "ready": oid in self.ready}

    def harvest(self, tid, stats):
        self.harvests[tid] = self.harvests.get(tid, 0) + 1
        if tid in self.ready:
            self.ready.discard(tid)
            self.bag += 1
            stats["harvested"] = stats.get("harvested", 0) + 1
            if self.crash_after == tid:
                raise Crash(tid)
            return "ok"
        return "not_ready"

    def deposit(self, stats):
        self.deposits.append((self.pos, self.bag))
        if self.deposit_res == "ok":
            self.bag = 0
        return self.deposit_res

    def relocalize(self):
        return self.pos if self.reloc else None


def run(body, start="C", per_trip=0, state=None, plan=None, lines=None):
    st = {} if state is None else state
    r = L.Runner(L.Plan(plan or PLAN), body, state=st, per_trip=per_trip,
                 log=(lambda line, rec: lines.append(line)) if lines is not None else None)
    res = r.run_lap({}, start=start)
    return res, r, st


# --------------------------------------------------------------------------- геометрія
def test_compass_and_headings():
    p = L.Plan()
    assert [p.compass(a) for a in (0, 90, 180, 270)] == [270, 0, 90, 180]
    assert [L.seg_heading((5, 5), q) for q in ((5, 1), (9, 5), (5, 9), (1, 5))] == [0, 90, 180, 270]


def test_stops_from_geometry():
    p = L.Plan()
    for oid, s in PLAN["stops"].items():
        if oid == "S":
            continue
        assert p.stop(oid) == tuple(s["at"]), oid
        assert p.face(oid) == s["heading"], oid
    assert not p.warnings


def test_cycle_matches_document():
    p = L.Plan()
    legs = p.legs()
    assert [l["via"] for l in legs] == DOC_CYCLE
    assert [l["face"] for l in legs] == [270, 90, 270, 90, 90, 90, 0]
    s = p.summary()
    assert s["cells"] == 96 and s["stops"] == 4 and s["ids"] == PLAN["cycle"]["ids"]


def test_first_from_stairs():
    p = L.Plan()
    legs = p.legs("S")
    assert legs[0]["via"] == DOC_FIRST0
    assert p.summary("S")["cells"] == 105


def test_unload_paths_match_document():
    p = L.Plan()
    for tid, via in DOC_UNLOAD.items():
        assert [list(q) for q in p.path(p.stop(tid), p.stop("C"))] == via, tid
        back = p.path(p.stop("C"), p.stop(tid))
        assert L.path_len(back) == L.path_len(via), tid  # назад — та сама довжина


def test_every_segment_clear():
    p = L.Plan()
    for l in p.legs() + p.legs("S"):
        for a, b in zip(l["via"], l["via"][1:]):
            assert p.seg_ok(tuple(a), tuple(b)), (a, b)


def test_order_without_file_order():
    d = copy.deepcopy(PLAN)
    d.pop("cycle")
    p = L.Plan(d)
    assert p.summary()["cells"] == 96   # найкоротше коло знаходиться саме


def test_geometry_edit_recomputes_routes():
    d = copy.deepcopy(PLAN)
    for o in d["map"]["objects"]:
        if o["id"] == "T2":
            o["gap"] = 3      # T2 тепер має окрему точку підходу
    p = L.Plan(d)
    assert p.stop("T2") == (15, 32) and p.stop("T1") == (14, 32)
    assert p.summary()["stops"] == 5
    assert p.warnings     # у файлі стара точка — попередження, береться геометрія


# --------------------------------------------------------------------------- захід
def test_full_cycle():
    b = SimBody()
    res, r, st = run(b)
    assert res["status"] == "done", res
    assert b.harvests == {t: 1 for t in L.Plan().tables}
    assert b.cells == 96 and len(b.deposits) == 1 and b.deposits[0][1] == 6
    assert b.pos == (26, 7) and st["finished"] and st["carry"] == 0


def test_start_from_stairs():
    b = SimBody(at="S")
    res, r, st = run(b, start="S")
    assert res["status"] == "done" and b.cells == 105 and b.pos == (26, 7)
    assert sum(b.harvests.values()) == 6


def test_turn_without_step():
    b = SimBody()
    res, r, _ = run(b)
    # між VERIFY T4 і CHECK_TARGET T5 — жодного MOVE/STOP, лише поворот
    j = r.journal
    i4 = next(i for i, e in enumerate(j) if e["state"] == "VERIFY" and e["target"] == "T4")
    i5 = next(i for i, e in enumerate(j) if e["state"] == "CHECK_TARGET" and e["target"] == "T5")
    assert not [e for e in j[i4:i5] if e["state"] in ("MOVE", "STOP")]
    assert [e["state"] for e in j[i4 + 1:i5]] == ["PLAN", "FACE"]


def test_full_bag_at_each_table():
    order = L.Plan().order()
    for k in range(1, 7):
        b = SimBody()
        res, r, st = run(b, per_trip=k)
        assert res["status"] == "done", (k, res)
        assert b.harvests == {t: 1 for t in order}, k
        assert len(b.deposits) == -(-6 // k), (k, b.deposits)
        assert all(pos == (26, 7) for pos, _ in b.deposits)
    # рюкзак повний біля кожного столу: після кожного — до шафи і назад до наступного
    b = SimBody()
    run(b, per_trip=1)
    tr = b.trace
    for tid in order:
        s = L.Plan().stop(tid)
        assert s in tr, tid


def test_unload_trip_uses_unload_path():
    b = SimBody()
    lines = []
    res, r, _ = run(b, per_trip=1, lines=lines)
    p = L.Plan()
    # після T1 (рюкзак повний) шлях до шафи = unload["T1"] з документа
    j = r.journal
    i = next(i for i, e in enumerate(j) if e["state"] == "VERIFY" and e["target"] == "T1")
    stops = [tuple(e["pos"]) for e in j[i:] if e["state"] == "STOP"]
    want = [tuple(q) for q in DOC_UNLOAD["T1"][1:]]
    assert stops[:len(want)] == want, stops[:4]


def test_blocked_passage_replans():
    blk = (13, 9, 2, 2)   # хтось стоїть у проході x=14 біля верстака
    b = SimBody(blocks=[blk])
    res, r, _ = run(b)
    assert res["status"] == "done", res
    assert b.harvests == {t: 1 for t in L.Plan().tables}
    assert any(e["state"] == "LOCALIZE" and e["confirm"] == "relocalized" for e in r.journal)


def test_blocked_passage_without_localization_pauses():
    b = SimBody(blocks=[(13, 9, 2, 2)], reloc=False)
    res, r, st = run(b)
    assert res["status"] == "paused" and res["reason"] == "stuck"
    assert sum(b.harvests.values()) == 0


def test_blocked_twice_pauses():
    b = SimBody(blocks=[(13, 9, 2, 2), (27, 9, 2, 2), (13, 38, 2, 2)])
    res, r, _ = run(b)
    assert res["status"] == "paused", res


def test_full_storage_pauses():
    b = SimBody(deposit="full")
    res, r, st = run(b)
    assert res == {"status": "paused", "reason": "storage_full", "detail": ""}
    assert st["carry"] == 6 and not st["finished"]


def test_unclear_deposit_pauses():
    b = SimBody(deposit="closed")
    res, _, _ = run(b)
    assert res["reason"] == "storage_closed"


def test_position_loss_recovers_once():
    # на останньому відрізку до T3 насправді пройшли 2 клітини з 9 — стіл не видно
    b = SimBody(drift={5: 2})   # відрізки: 0-1 до T4, 2 до T1, 3-5 до T3
    res, r, _ = run(b)
    assert res["status"] == "done", res
    assert b.harvests["T3"] == 1
    assert any(e["reason"] == "target_unknown" for e in r.journal)


def test_position_loss_without_localization_pauses():
    b = SimBody(drift={5: 2}, reloc=False)
    res, r, st = run(b)
    assert res["status"] == "paused" and res["reason"] == "target_unknown"
    assert set(st["done"]) == {"T4", "T5", "T1", "T2"}   # прогрес до втрати збережено


def test_not_at_storage_pauses():
    b = SimBody()
    b.pos = (14, 41)
    res, _, _ = run(b)
    assert res["reason"] == "no_position"


def test_restart_without_double_action():
    st = {}
    b = SimBody(crash_after="T1")
    try:
        run(b, state=st)
    except Crash:
        pass
    assert set(st["done"]) == {"T4", "T5"} and st["carry"] == 2   # T1 зібрано, але не підтверджено
    # людина ставить бота назад до шафи і запускає знову
    b2 = SimBody(ready=set(b.ready))
    b2.bag = b.bag                     # мішки T4, T5, T1 ще в рюкзаку
    res, r, st = run(b2, state=st)
    assert res["status"] == "done"
    assert "T4" not in b2.harvests and "T5" not in b2.harvests   # підтверджені — не підходимо вдруге
    assert "T1" not in b2.harvests      # T1 уже порожній: меню без Harvest → E не натискаємо
    assert st["done"]["T1"] == "not_ready"
    assert b2.harvests == {"T2": 1, "T3": 1, "T6": 1}
    assert b2.deposits[-1][1] == 6 and st["carry"] == 0   # усі мішки складено один раз


def test_second_lap_after_finish():
    st = {}
    b = SimBody()
    run(b, state=st)
    b2 = SimBody(ready=set())          # нічого не дозріло
    res, r, st = run(b2, state=st)
    assert res["status"] == "done" and not b2.deposits
    assert all(v == "not_ready" for v in st["done"].values())
    assert sum(b2.harvests.values()) == 0  # E не натискали жодного разу


def test_log_format():
    lines = []
    run(SimBody(), lines=lines)
    assert lines[0].split()[1] == "LOCALIZE"
    assert "pos=(26,7)" in lines[0] and "confirm=C" in lines[0]
    states = {ln.split()[1] for ln in lines}
    assert {"LOCALIZE", "PLAN", "STOP", "FACE", "CHECK_TARGET", "ACTION", "VERIFY", "DONE"} <= states


if __name__ == "__main__":
    fails = 0
    tests = [(k, v) for k, v in sorted(globals().items()) if k.startswith("test_")]
    for name, fn in tests:
        try:
            fn()
            print("ok   ", name)
        except Exception as e:  # noqa: BLE001
            fails += 1
            print("FAIL ", name, "-", type(e).__name__, e)
    print(f"\n{len(tests) - fails}/{len(tests)} passed")
    sys.exit(1 if fails else 0)
