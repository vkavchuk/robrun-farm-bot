"""Бібліотека маршрутів: готові набори (вбудовані в програму) і свої (у папці даних).

Набір = один файл JSON з маршрутами для всіх чотирьох сторін будинку:
  {"format": "robrun-preset", "id", "name", "tables", "author", "created", "note", "draft",
   "routes": {"N": [...], "E": [...], "S": [...], "W": [...]}}
Файл можна передати іншій людині — вона додає його кнопкою «Імпорт».
"""

import copy
import hashlib
import json
import os
import re
import time

from engine import DATA, RES, SIDES, link_routes, load_json, rotate_route, save_json

FORMAT = "robrun-preset"
BUILTIN_DIR = os.path.join(RES, "presets")
USER_DIR = os.path.join(DATA, "presets")


def count_tables(route):
    return sum(1 for s in route if s.get("type") == "harvest")


def routes_sig(routes):
    """Відбиток маршрутів — щоб знати, чи змінив користувач обраний набір."""
    data = json.dumps({h: routes.get(h) or [] for h in SIDES}, sort_keys=True, ensure_ascii=False)
    return hashlib.sha1(data.encode("utf-8")).hexdigest()[:16]


def full_routes(routes, base=None):
    """Доповнити відсутні сторони поворотом маршруту base (або першої наявної сторони)."""
    out = {h: copy.deepcopy(routes.get(h) or []) for h in SIDES}
    base = base if base and base in SIDES and out.get(base) else next((h for h in SIDES if out[h]), None)
    if base:
        bi = SIDES.index(base)
        for h in SIDES:
            if not out[h]:
                out[h] = rotate_route(out[base], (SIDES.index(h) - bi) % 4)
    return out


def slug(text):
    s = re.sub(r"[^0-9a-zA-Zа-яА-ЯіїєґІЇЄҐ]+", "_", text).strip("_").lower()
    return s[:40] or "route"


def make(name, routes, author="", note="", draft=False, base=None):
    r = full_routes(routes, base)
    t = max((count_tables(v) for v in r.values()), default=0)
    return {"format": FORMAT, "id": f"{slug(name)}_{int(time.time())}", "name": name, "tables": t,
            "author": author, "created": time.strftime("%Y-%m-%d"), "note": note, "draft": draft, "routes": r}


def valid(p):
    """Набір маршрутів. Свій щойно створений (format = robrun-preset) може бути ще порожнім."""
    return isinstance(p, dict) and isinstance(p.get("routes"), dict) and \
        (any(isinstance(p["routes"].get(h), list) and p["routes"].get(h) for h in SIDES) or
         (p.get("format") == FORMAT and bool(p.get("name"))))


def _load_dir(d, builtin):
    out = []
    if not os.path.isdir(d):
        return out
    for f in sorted(os.listdir(d)):
        if not f.endswith(".json"):
            continue
        p = load_json(os.path.join(d, f), None)
        if not valid(p):
            continue
        try:
            p.setdefault("id", f[:-5])
            p.setdefault("name", f[:-5])
            p["routes"] = full_routes(p["routes"])
            p.setdefault("tables", max((count_tables(v) for v in p["routes"].values()), default=0))
        except (TypeError, ValueError, KeyError, AttributeError):
            continue  # пошкоджений файл набору — пропустити, а не впасти
        p["_path"], p["_builtin"] = os.path.join(d, f), builtin
        out.append(p)
    return out


def list_all():
    """Свої набори + вбудовані. Вбудована чернетка ховається, якщо є свій набір з такою ж кількістю столів."""
    mine = _load_dir(USER_DIR, False)
    builtin = [p for p in _load_dir(BUILTIN_DIR, True) if p["id"] not in {m["id"] for m in mine}]
    have = {m["tables"] for m in mine}
    builtin = [p for p in builtin if not (p.get("draft") and p["tables"] in have)]
    allp = builtin + mine
    return sorted(allp, key=lambda p: (-int(p.get("tables") or 0), bool(p.get("draft")), not p["_builtin"],
                                       str(p.get("name"))))


def find(pid):
    return next((p for p in list_all() if p["id"] == pid), None)


def clean(p):
    return {k: v for k, v in p.items() if not k.startswith("_")}


def touched(p):
    """Коли набір востаннє змінювали (для сортування «Нові»)."""
    return str(p.get("updated") or p.get("created") or "")


def save_user(p):
    os.makedirs(USER_DIR, exist_ok=True)
    p["updated"] = time.strftime("%Y-%m-%d %H:%M:%S")
    path = os.path.join(USER_DIR, f"{p['id']}.json")
    save_json(path, clean(p))
    return path


def import_file(path):
    p = load_json(path, None)
    if not valid(p):
        return None
    p.setdefault("name", os.path.splitext(os.path.basename(path))[0])
    p.setdefault("id", f"{slug(p['name'])}_{int(time.time())}")
    p["routes"] = full_routes(p["routes"])
    p["tables"] = max((count_tables(v) for v in p["routes"].values()), default=0)
    p["format"] = FORMAT
    save_user(p)
    return p


def delete_user(p):
    if not p.get("_builtin") and p.get("_path") and os.path.exists(p["_path"]):
        os.remove(p["_path"])


def apply(cfg, p):
    """Поставити набір у конфіг: маршрути всіх сторін; активна сторона лишається."""
    cfg["routes"] = full_routes(p["routes"])
    if cfg.get("route_side") not in SIDES:
        cfg["route_side"] = "N"
    cfg["route"] = cfg["routes"][cfg["route_side"]]
    link_routes(cfg)
    cfg["preset"] = {"id": p["id"], "name": p.get("name"), "sig": routes_sig(cfg["routes"])}


def state(cfg):
    """('none' | 'clean' | 'modified', назва)"""
    info = cfg.get("preset") or {}
    if not info.get("id"):
        return "none", None
    cur = dict(cfg["routes"])
    cur[cfg["route_side"]] = cfg["route"]
    return ("clean" if routes_sig(cur) == info.get("sig") else "modified"), info.get("name")


def backup_routes(cfg, reason="before-preset"):
    d = os.path.join(DATA, "backups")
    os.makedirs(d, exist_ok=True)
    path = os.path.join(d, f"routes_{time.strftime('%Y-%m-%d_%H-%M-%S')}_{reason}.json")
    save_json(path, clean(make(f"backup {time.strftime('%d.%m %H:%M')}", cfg["routes"], note=reason)))
    return path


def draft_from(route, n):
    """Чернетка для n столів з повного маршруту: той самий шлях, але збирає лише перші n столів."""
    out, k = [], 0
    for s in route:
        if s.get("type") == "harvest":
            k += 1
            if k > n:
                continue
        out.append(copy.deepcopy(s))
    return out
