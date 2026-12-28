"""
ROB RUN Farm Bot — вікно програми (Qt).

  F6  — старт / пауза        F10 — стоп
  Запис маршруту: F8 стіл · F9 сейф · F5 камера по компасу · F7 клітинка сейфа · F12 кінець
"""

import csv
import html
import json
import os
import queue
import sys
import threading
import time

from PySide6.QtCore import (QAbstractTableModel, QByteArray, QModelIndex, QPropertyAnimation, QRect, QRectF, QSize,
                            Qt, QTimer, Signal)
from PySide6.QtGui import QColor, QGuiApplication, QIcon, QKeySequence, QPainter, QPen, QPixmap, QShortcut
from PySide6.QtWidgets import (QAbstractItemView, QApplication, QComboBox, QDoubleSpinBox, QFileDialog, QFrame,
                               QGraphicsOpacityEffect, QGridLayout, QHBoxLayout, QHeaderView, QLabel, QLineEdit,
                               QMainWindow, QMenu, QPushButton,
                               QPlainTextEdit, QScrollArea, QSizePolicy, QSplitter, QStackedWidget,
                               QStyledItemDelegate, QTableView, QVBoxLayout, QWidget)

import ui_theme as th
from ui_theme import P, font, icon, num_font
from ui_widgets import (Badge, BagsStat, Bar, Card, Chip, Dialog, Donut, Dot, HistoryStrip, RouteMap, RunsChart,
                        Segmented, Stat, Switch, Toast, button, hbox, hline, lab, vbox)

import i18n  # noqa: E402
import presets
import updater
import engine
from engine import (INSTALLED, APP_AUTHOR, APP_BUILT, APP_NAME, APP_SIGN, APP_VERSION, BASE, CONFIG_PATH, DATA, RES, SIDES, STATS_PATH,
                    UPDATE_REPO, Engine, Recorder,
                    Vision, di, fix_deposit_slots, link_routes, load_config, load_json, mirror_route,
                    renumber_tables, rotate_route, save_json, step_text)
from i18n import money, plural, retr, table_name, tr

BAGS = ("green", "purple", "gold")
PAGES = ("home", "stats", "tables", "route", "settings", "help")
PAGE_ICON = {"home": "home", "stats": "chart", "tables": "grid", "route": "route", "settings": "settings",
             "help": "info"}
PAGE_SUB = {"home": "home.sub", "stats": "stats.sub", "tables": "tp.sub", "route": "route.sub", "help": "help.sub",
            "settings": "set.sub"}
LOG_DIR = os.path.join(DATA, "logs")
OB_STEPS = (("route", "route"), ("compass", "settings"), ("bag", "settings"), ("safe", "settings"), ("trial", "home"))


# ----------------------------------------------------------------------------- дрібниці
def num(v):
    if isinstance(v, bool) or not isinstance(v, (int, float)):
        return str(v)
    return str(int(v)) if float(v).is_integer() else f"{v:g}"


def dur(sec):
    sec = int(max(0, sec))
    h, m, s = sec // 3600, sec % 3600 // 60, sec % 60
    return f"{h}:{m:02}:{s:02}" if h else f"{m:02}:{s:02}"


def ago(sec):
    sec = max(0, sec)
    if sec < 90:
        return tr("ago.now")
    if sec < 3600 * 1.5:
        return tr("ago.min", n=int(sec // 60))
    if sec < 86400 * 1.5:
        return tr("ago.h", n=int(round(sec / 3600)))
    return tr("ago.d", n=int(round(sec / 86400)))


def short_money(v):
    if v >= 1e6:
        return f"${v / 1e6:.1f}M".replace(".0M", "M")
    if v >= 1000:
        return f"${v / 1000:.0f}k"
    return money(v)


def app_icon_image(size=256):
    """PIL-версія іконки (для assets/app.ico під час збірки)."""
    from PIL import Image, ImageDraw, ImageFont
    s = size
    img = Image.new("RGBA", (s, s), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    d.rounded_rectangle((0, 0, s - 1, s - 1), radius=int(s * 0.26), fill=(31, 107, 76, 255))
    fp = os.path.join(os.environ.get("WINDIR", r"C:\Windows"), "Fonts", "SegoeIcons.ttf")
    try:
        f = ImageFont.truetype(fp, int(s * 0.58))
        ch = chr(th.GLYPH["leaf"])
        l, t, r, b = d.textbbox((0, 0), ch, font=f)
        d.text(((s - (r - l)) / 2 - l, (s - (b - t)) / 2 - t), ch, font=f, fill=(212, 242, 143, 255))
    except Exception:
        pass
    return img


def app_icon_path():
    for p in (os.path.join(RES, "assets", "app.ico"),
              os.path.join(os.path.dirname(os.path.abspath(__file__)), "assets", "app.ico")):
        if os.path.exists(p):
            return p
    return None


# ----------------------------------------------------------------------------- дані заходів
def cyc_tables(c):
    ok = c.get("harvested", 0)
    total = c.get("n_tables") or (ok + c.get("not_ready", 0) + c.get("missed", c.get("skipped", 0)) +
                                  c.get("growing", 0))
    return ok, total


def cyc_counted(c):
    return bool("gold" in c and c.get("deposits") and not c.get("safe_fail") and
                (c.get("money") or any(c.get(b) for b in BAGS)))


def cyc_status(c):
    """(текст, колір, фон)"""
    if c.get("safe_fail") and not c.get("deposits"):
        return tr("b.safe_fail"), P["red"], P["red_soft"]
    if "gold" not in c:
        return tr("b.old"), P["dim"], P["surface2"]
    if not c.get("deposits"):
        return (tr("b.stopped"), P["amber"], P["amber_soft"]) if c.get("stopped") else \
            (tr("b.no_safe"), P["dim"], P["surface2"])
    if not cyc_counted(c):
        return tr("b.uncounted"), P["amber"], P["amber_soft"]
    if c.get("unknown_bags"):
        return tr("b.unknown_bags"), P["blue"], P["blue_soft"]
    if c.get("money_exact") and not c.get("estimated"):
        return tr("b.exact"), P["accent"], P["accent_soft"]
    if c.get("stopped"):
        return tr("b.stopped"), P["amber"], P["amber_soft"]
    return tr("b.approx"), P["muted"], P["hover"]


def bag_sum(cycles):
    out = {b: 0 for b in BAGS}
    for c in cycles:
        if cyc_counted(c) and not c.get("unknown_bags"):
            for b in BAGS:
                out[b] += c.get(b, 0) or 0
    return out


def table_stats(cycles, order):
    """Детальна статистика по кожному столу."""
    out = {}

    def get(n):
        return out.setdefault(n, {"ok": 0, "not_ready": 0, "miss": 0, "growing": 0, "fail": 0, "hist": [], "seek_n": 0,
                                  "seek_sum": 0.0, "times": [], "money": 0.0, "last": None})
    for c in cycles:
        tabs = c.get("tables") or {}
        harvested = [n for n, s in tabs.items() if s == "ok"]
        share = (c.get("money") or 0) / len(harvested) if cyc_counted(c) and harvested else 0
        for n, s in tabs.items():
            a = get(n)
            a[s] = a.get(s, 0) + 1
            a["hist"].append(s)
            if s == "ok":
                a["money"] += share
                t = (c.get("tt") or {}).get(n) or c.get("end")
                a["times"].append(t)
                a["last"] = t
        for n, d in (c.get("seek") or {}).items():
            a = get(n)
            if d is not None:
                a["seek_n"] += 1
                a["seek_sum"] += abs(d)
    for n in order:
        get(n)
    for a in out.values():
        tries = a["ok"] + a["not_ready"] + a["miss"] + a.get("fail", 0)
        a["tries"] = tries
        a["reach"] = (a["ok"] + a["not_ready"]) / tries if tries else None
        ts = sorted(a["times"])
        gaps = [b - x for x, b in zip(ts, ts[1:]) if 0 < b - x < 6 * 3600]
        a["interval"] = sum(gaps) / len(gaps) if gaps else None
    rank = {n: i for i, n in enumerate(order)}
    return dict(sorted(out.items(), key=lambda kv: (rank.get(kv[0], 999), str(kv[0]))))


def _dot_pixmap(color, size=10):
    pm = QPixmap(size * 2, size * 2)
    pm.setDevicePixelRatio(2)
    pm.fill(Qt.transparent)
    p = QPainter(pm)
    p.setRenderHint(QPainter.Antialiasing)
    p.setPen(Qt.NoPen)
    p.setBrush(QColor(color))
    p.drawEllipse(QRectF(1, 1, size - 2, size - 2))
    p.end()
    return pm


# ----------------------------------------------------------------------------- таблиця заходів
class RunsModel(QAbstractTableModel):
    COLS = ("n", "when", "side", "tables", "green", "purple", "gold", "money", "status")

    def __init__(self):
        super().__init__()
        self.rows, self.index_of, self.dots = [], {}, {}

    def set(self, rows, index_of):
        self.beginResetModel()
        self.rows, self.index_of = rows, index_of
        self.dots = {b: QIcon(_dot_pixmap(P[b])) for b in BAGS}
        self.endResetModel()

    def rowCount(self, parent=QModelIndex()):
        return 0 if parent.isValid() else len(self.rows)

    def columnCount(self, parent=QModelIndex()):
        return len(self.COLS)

    def sort(self, col, order=Qt.AscendingOrder):
        key = self.COLS[col]

        def k(c):
            counted = cyc_counted(c)
            if key == "n":
                return self.index_of.get(id(c), 0)
            if key == "when":
                return c.get("start", 0)
            if key == "side":
                return c.get("side") or "~"
            if key == "tables":
                return cyc_tables(c)
            if key in BAGS:
                return (c.get(key) or 0) if counted and not c.get("unknown_bags") else -1
            if key == "money":
                return (c.get("money") or 0) if counted else -1
            return str(cyc_status(c)[0])
        self.layoutAboutToBeChanged.emit()
        self.rows.sort(key=k, reverse=order == Qt.DescendingOrder)
        self.layoutChanged.emit()

    def headerData(self, sec, orient, role=Qt.DisplayRole):
        if orient != Qt.Horizontal:
            return None
        key = self.COLS[sec]
        if role == Qt.DisplayRole:
            if key == "n":
                return "#"
            if key == "side":
                return str(tr("runs.side")).upper()
            return str(tr("col." + key)).upper()
        if role == Qt.DecorationRole and key in BAGS:
            return self.dots.get(key)
        if role == Qt.TextAlignmentRole:
            return int((Qt.AlignRight if key == "money" else Qt.AlignLeft) | Qt.AlignVCenter)
        return None

    def data(self, idx, role=Qt.DisplayRole):
        c = self.rows[idx.row()]
        key = self.COLS[idx.column()]
        counted = cyc_counted(c)
        unknown = c.get("unknown_bags") or not counted
        if role == Qt.DisplayRole:
            if key == "n":
                return str(self.index_of.get(id(c), "?"))
            if key == "when":
                return time.strftime("%d.%m  %H:%M", time.localtime(c["start"]))
            if key == "side":
                return c.get("side") or "—"
            if key == "tables":
                ok, total = cyc_tables(c)
                return f"{ok} / {total}" if total else "—"
            if key in BAGS:
                return "—" if unknown else str(c.get(key, 0) or 0)
            if key == "money":
                if not counted:
                    return "—"
                return ("" if c.get("money_exact") else "≈ ") + money(c.get("money") or 0)
            return None
        if role == Qt.TextAlignmentRole:
            return int((Qt.AlignRight if key == "money" else Qt.AlignLeft) | Qt.AlignVCenter)
        if role == Qt.ForegroundRole:
            if key == "money" and counted and c.get("money"):
                return QColor(P["money"])
            if key in ("n", "side") or (key in BAGS and unknown) or (key == "money" and not counted):
                return QColor(P["dim"])
        if role == Qt.FontRole and key in ("money", "n") + BAGS:
            return num_font(14, 600 if key == "money" else 500)
        if role == Qt.UserRole:
            return c
        return None


class StatusDelegate(QStyledItemDelegate):
    """Позначка заходу — кольорова «пігулка»."""

    def paint(self, p, opt, idx):
        c = idx.data(Qt.UserRole)
        if c is None:
            return
        text, col, soft = cyc_status(c)
        p.save()
        p.setRenderHint(QPainter.Antialiasing)
        p.setFont(font(12, 600))
        w = p.fontMetrics().horizontalAdvance(text) + 30
        r = QRectF(opt.rect.x() + 6, opt.rect.center().y() - 11, min(w, opt.rect.width() - 10), 22)
        p.setPen(Qt.NoPen)
        p.setBrush(QColor(soft))
        p.drawRoundedRect(r, 11, 11)
        p.setBrush(QColor(col))
        p.drawEllipse(QRectF(r.x() + 9, r.center().y() - 3, 6, 6))
        p.setPen(QColor(col))
        p.drawText(r.adjusted(21, 0, -6, 0), Qt.AlignVCenter | Qt.AlignLeft, text)
        p.restore()


# ----------------------------------------------------------------------------- редактор кроків
STEP_ICON = {"move": ("walk", "muted"), "turn": ("rotate", "blue"), "align": ("compass", "blue"),
             "harvest": ("leaf", "accent"), "deposit": ("lock", "gold"), "wait": ("timer", "dim"),
             "press": ("keyboard", "muted"), "hover_key": ("mouse", "muted"), "click": ("mouse", "muted"),
             "stash_bags": ("bag", "gold"), "log": ("info", "dim"), "door": ("door_open", "purple")}
MOVE_KEYS = ["w", "a", "s", "d", "shift", "space"]


def step_param(s):
    t = s.get("type")
    if t == "move":
        return " + ".join(str(k).upper() for k in (s.get("keys") or [s.get("key", "?")]))
    if t == "align":
        return engine.align_label(s)
    if t == "harvest":
        return table_name(s.get("name"))
    if t == "press":
        return str(s.get("key", "")).upper()
    if t == "door":
        return f"{tr('door.' + ('close' if s.get('action') == 'close' else 'open'))}  ·  {str(s.get('key', 'e')).upper()}"
    if t == "hover_key":
        return f"{s.get('x', '?')}, {s.get('y', '?')}  ·  {str(s.get('key', 'g')).upper()}"
    return ""


def step_value(s):
    t = s.get("type")
    if t == "move":
        return f"{float(s.get('hold', 0)):.2f} {tr('u.s')}"
    if t == "turn":
        return f"{float(s.get('deg', 0)):+.0f}°" if "deg" in s else f"{s.get('dx', 0):+} px"
    if t == "wait":
        return f"{num(s.get('sec', 0))} {tr('u.s')}"
    if t == "door":
        return f"{num(s.get('wait', 1.0))} {tr('u.s')}"
    if t == "press" and s.get("times", 1) > 1:
        return f"× {s['times']}"
    return ""


class StepsModel(QAbstractTableModel):
    def __init__(self, app):
        super().__init__()
        self.app = app

    @property
    def route(self):
        return self.app.cfg["route"]

    def reset(self):
        self.beginResetModel()
        self.endResetModel()

    def rowCount(self, parent=QModelIndex()):
        return 0 if parent.isValid() else len(self.route)

    def columnCount(self, parent=QModelIndex()):
        return 4

    def headerData(self, sec, orient, role=Qt.DisplayRole):
        if orient == Qt.Horizontal and role == Qt.DisplayRole:
            return ("#", str(tr("col.type")).upper(), str(tr("col.param")).upper(), str(tr("col.value")).upper())[sec]
        if role == Qt.TextAlignmentRole:
            return int(Qt.AlignLeft | Qt.AlignVCenter)
        return None

    def editable(self, row, col):
        s = self.route[row]
        t = s.get("type")
        if col == 2:
            return (t == "move" and "keys" not in s) or t in ("align", "harvest", "press", "door")
        if col == 3:
            return t in ("move", "wait", "door") or (t == "turn" and "deg" in s)
        return False

    def flags(self, idx):
        f = Qt.ItemIsEnabled | Qt.ItemIsSelectable
        if idx.isValid() and self.editable(idx.row(), idx.column()):
            f |= Qt.ItemIsEditable
        return f

    def data(self, idx, role=Qt.DisplayRole):
        if not idx.isValid() or idx.row() >= len(self.route):
            return None
        s = self.route[idx.row()]
        col = idx.column()
        t = s.get("type")
        if role in (Qt.DisplayRole, Qt.EditRole):
            if col == 0:
                return str(idx.row() + 1)
            if col == 1:
                return tr("type." + t) if ("type." + str(t)) in i18n.T else str(t)
            if col == 2:
                return step_param(s)
            if col == 3:
                if role == Qt.EditRole:
                    return float(s.get({"move": "hold", "wait": "sec", "turn": "deg", "door": "wait"}.get(t, "x"), 0) or 0)
                return step_value(s)
        if role == Qt.DecorationRole and col == 1:
            ic, c = STEP_ICON.get(t, ("info", "dim"))
            return icon(ic, P[c], 16)
        if role == Qt.ForegroundRole:
            if col == 0:
                return QColor(P["dim"])
            if col == 2 and t == "align":
                return QColor(P["blue"])
            if col == 2 and t == "harvest":
                return QColor(P["accent"])
            if col == 1 and t == "deposit":
                return QColor(P["gold"])
            if col == 3:
                return QColor(P["muted"])
        if role == Qt.FontRole:
            if col in (0, 3) or (col == 2 and t in ("align", "move")):
                return num_font(14, 600 if col == 2 else 500)
            if col == 1:
                return font(13, 600)
        if role == Qt.ToolTipRole:
            if col == 2 and t == "align":
                return step_text(s) + "\n" + tr("st.align_tip")
            return step_text(s) + ("\n" + tr("st.edit_tip") if self.editable(idx.row(), col) else "")
        return None

    def setData(self, idx, value, role=Qt.EditRole):
        s = self.route[idx.row()]
        t = s.get("type")
        try:
            if idx.column() == 2:
                v = str(value).strip()
                if t == "move":
                    if v.lower() not in MOVE_KEYS:
                        return False
                    s["key"] = v.lower()
                elif t == "align":
                    if not engine.set_align(s, v):
                        return False
                elif t == "harvest":
                    if not v:
                        return False
                    if v != table_name(s.get("name")):
                        s["name"] = v
                elif t == "press":
                    if not v:
                        return False
                    s["key"] = v.lower()
                elif t == "door":
                    low = v.lower()
                    s["action"] = "close" if low.startswith(("close", "закр")) else "open"
            elif idx.column() == 3:
                v = float(value)
                if t == "move":
                    s["hold"] = round(max(0.01, v), 2)
                elif t == "wait":
                    s["sec"] = round(max(0.0, v), 2)
                elif t == "door":
                    s["wait"] = round(max(0.0, v), 2)
                elif t == "turn":
                    s["deg"] = v
        except (TypeError, ValueError):
            return False
        self.dataChanged.emit(self.index(idx.row(), 0), self.index(idx.row(), 3))
        self.app.route_changed(select=None, reset=False)
        return True


class StepDelegate(QStyledItemDelegate):
    def __init__(self, model, parent):
        super().__init__(parent)
        self.model = model

    def createEditor(self, parent, opt, idx):
        s = self.model.route[idx.row()]
        t = s.get("type")
        if idx.column() == 2 and t == "align":
            # буква або будь-яке число 0–359: вибрати зі списку або вписати (Enter — зберегти)
            cb = QComboBox(parent)
            cb.setEditable(True)
            cb.addItems(engine.COMPASS_ORDER + ["15", "30", "60", "120", "150", "210", "240", "300", "330"])
            cb.setToolTip(tr("st.align_tip"))
            cb.lineEdit().setPlaceholderText("N / 300")
            cb.activated.connect(lambda _=0, cb=cb: (self.commitData.emit(cb), self.closeEditor.emit(cb)))
            return cb
        if idx.column() == 2 and t == "door":
            cb = QComboBox(parent)
            cb.addItems([str(tr("door.open")), str(tr("door.close"))])
            cb.activated.connect(lambda _=0, cb=cb: (self.commitData.emit(cb), self.closeEditor.emit(cb)))
            return cb
        if idx.column() == 2 and t == "move":
            cb = QComboBox(parent)
            cb.addItems([k.upper() for k in MOVE_KEYS])
            cb.activated.connect(lambda _=0, cb=cb: (self.commitData.emit(cb), self.closeEditor.emit(cb)))
            return cb
        if idx.column() == 3:
            sp = QDoubleSpinBox(parent)
            if t == "move":
                sp.setRange(0.01, 30)
                sp.setSingleStep(0.05)
                sp.setDecimals(2)
                sp.setSuffix(" " + tr("u.s"))
            elif t in ("wait", "door"):
                sp.setRange(0, 3600)
                sp.setSingleStep(0.5)
                sp.setDecimals(1)
                sp.setSuffix(" " + tr("u.s"))
            else:
                sp.setRange(-360, 360)
                sp.setSingleStep(5)
                sp.setDecimals(0)
                sp.setSuffix("°")
            return sp
        return QLineEdit(parent)

    def setEditorData(self, ed, idx):
        v = idx.data(Qt.EditRole)
        if isinstance(ed, QComboBox):
            first = str(v).split(" ")[0]
            i = next((k for k in range(ed.count()) if ed.itemText(k).casefold() == first.casefold()), -1)
            if i >= 0:
                ed.setCurrentIndex(i)
            else:
                ed.setCurrentText(first.upper())
            if ed.isEditable():
                QTimer.singleShot(0, ed.lineEdit().selectAll)
            else:
                QTimer.singleShot(0, ed.showPopup)
        elif isinstance(ed, QDoubleSpinBox):
            ed.setValue(float(v or 0))
            QTimer.singleShot(0, ed.selectAll)
        else:
            ed.setText(str(v))
            ed.selectAll()

    def setModelData(self, ed, model, idx):
        if isinstance(ed, QComboBox):
            model.setData(idx, ed.currentText().lower())
        elif isinstance(ed, QDoubleSpinBox):
            model.setData(idx, ed.value())
        else:
            model.setData(idx, ed.text())

    def updateEditorGeometry(self, ed, opt, idx):
        ed.setGeometry(opt.rect.adjusted(2, 3, -2, -3))


# ----------------------------------------------------------------------------- рядок налаштувань
class Field(QWidget):
    def __init__(self, label, hint="", right=None):
        super().__init__()
        l = QHBoxLayout(self)
        l.setContentsMargins(0, 6, 0, 6)
        l.setSpacing(16)
        left = QVBoxLayout()
        left.setSpacing(1)
        left.addWidget(lab(label, "body"))
        if hint:
            left.addWidget(lab(hint, "dim", wrap=True))
        l.addLayout(left, 1)
        if right is not None:
            l.addWidget(right, 0, Qt.AlignVCenter)


class NavItem(QWidget):
    """Пункт бічного меню: іконка + текст + лаймова смужка зліва, коли активний."""
    clicked = Signal()

    def __init__(self, text, icon_name):
        super().__init__()
        self.text, self.icon_name, self.checked, self.hover = text, icon_name, False, False
        self.setFixedHeight(44)
        self.setCursor(Qt.PointingHandCursor)

    def setChecked(self, v):
        self.checked = v
        self.update()

    def enterEvent(self, e):
        self.hover = True
        self.update()

    def leaveEvent(self, e):
        self.hover = False
        self.update()

    def mousePressEvent(self, e):
        if e.button() == Qt.LeftButton:
            self.clicked.emit()

    def paintEvent(self, _):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        r = QRectF(self.rect())
        if self.checked or self.hover:
            p.setPen(Qt.NoPen)
            p.setBrush(QColor(P["side_active"] if self.checked else P["side_hover"]))
            p.drawRoundedRect(r, 10, 10)
        if self.checked:
            p.setPen(Qt.NoPen)
            p.setBrush(QColor(P["lime"]))
            p.drawRoundedRect(QRectF(0, 12, 4, r.height() - 24), 2, 2)
        col = P["side_text"] if (self.checked or self.hover) else P["side_muted"]
        p.drawPixmap(18, int(r.height() / 2 - 9),
                     th.icon_pixmap(self.icon_name, P["lime"] if self.checked else col, 18, self.devicePixelRatioF()))
        p.setPen(QColor(col))
        p.setFont(font(14, 600))
        p.drawText(QRectF(50, 0, r.width() - 54, r.height()), Qt.AlignVCenter | Qt.AlignLeft, self.text)


# ============================================================================= головне вікно
class Main(QMainWindow):
    PERIODS = (("today", "p.today"), ("week", "p.week"), ("all", "p.all"))
    STATES = {"running": ("accent", "accent_soft"), "waiting": ("blue", "blue_soft"),
              "paused": ("amber", "amber_soft"), "focus": ("amber", "amber_soft"), "stopped": ("muted", "surface2")}

    def __init__(self):
        super().__init__()
        self.cfg = load_config()
        ui = self.cfg.setdefault("ui", {})
        th.set_theme(ui.get("theme", "light"))
        i18n.set_lang(ui.get("lang", "uk"))
        self.stats = load_json(STATS_PATH, {"cycles": [], "tables": {}})
        self.stats.setdefault("cycles", [])
        self.events = queue.Queue()
        self.engine = Engine(self.events)
        self.recorder = Recorder(self.events)
        self.session_t0 = self.next_at = self.wait_total = None
        self.bot_state = "stopped"
        self.cur_tables = {}
        self.log_lines, self.step_line = [], None
        self.page = "home"
        self.once = False
        self.period = ui.get("period", "all")
        self.chart_mode = ui.get("chart", "runs")
        self.side_filter = ui.get("side_filter", "all")
        self.tsort = ui.get("tsort", "route")
        self._fade = None
        self.upd_info, self.upd_busy = None, False   # до build(): сторінка налаштувань показує стан оновлень
        self._pending_log = None
        self._stats_dirty = set()
        self._prune_logs()
        self._migrate_tables()
        self._migrate_routes()

        self.setWindowTitle(APP_NAME)
        p = app_icon_path()
        self.setWindowIcon(QIcon(p) if p else QIcon(th.app_icon_pixmap(64)))
        self.setMinimumSize(1180, 760)
        geo = ui.get("geometry")
        if geo:
            self.restoreGeometry(QByteArray.fromBase64(geo.encode()))
        else:
            self.resize(1400, 900)
        self.build()
        self.add_log(tr("log.ready"))
        if self._pending_log:
            self.add_log(self._pending_log)

        self.hotkeys = None
        try:
            from pynput import keyboard as pk
            self.pk = pk
            self.hotkeys = pk.Listener(on_press=self.on_hotkey)
            self.hotkeys.daemon = True
            self.hotkeys.start()
        except Exception:
            pass
        for i, pg in enumerate(PAGES[:9], 1):
            QShortcut(QKeySequence(f"Ctrl+{i}"), self, activated=lambda pg=pg: self.show_page(pg))
        self.timer = QTimer(self, interval=100)
        self.timer.timeout.connect(self.poll)
        self.timer.start()
        self.clock = QTimer(self, interval=1000)
        self.clock.timeout.connect(self.tick)
        self.clock.start()
        if self.cfg["update"].get("auto", True) and self.upd_repo():
            QTimer.singleShot(4000, lambda: self.check_updates(auto=True))

    # ------------------------------------------------------------------ службове
    def style_titlebar(self, w=None):
        """Колір заголовка вікна Windows 11 у тон теми."""
        w = w or self
        try:
            import ctypes
            hwnd = int(w.winId())
            val = ctypes.c_int(P["dark"])
            ctypes.windll.dwmapi.DwmSetWindowAttribute(hwnd, 20, ctypes.byref(val), 4)
            q = QColor(P["bg"])
            col = ctypes.c_int(q.blue() << 16 | q.green() << 8 | q.red())
            ctypes.windll.dwmapi.DwmSetWindowAttribute(hwnd, 35, ctypes.byref(col), 4)
        except Exception:
            pass

    def _migrate_routes(self):
        """Старі версії могли записати однаковий маршрут на всі 4 сторони — тоді E/S/W повертаю з активної.
        Якщо маршрути збігаються з готовим набором — позначаю, що обрано саме його."""
        r = self.cfg["routes"]
        vals = [r[h] for h in SIDES]
        if not self.cfg.get("preset") and vals[0] and all(v == vals[0] for v in vals) and \
                any(s.get("type") == "align" for s in vals[0]):
            base = self.cfg["route_side"]
            self.cfg["routes"] = presets.full_routes({base: r[base]}, base)
            link_routes(self.cfg)
            self._pending_log = tr("side.fixed", h=base)
        if not self.cfg.get("preset"):
            sig = presets.routes_sig(self.cfg["routes"])
            for p in presets.list_all():
                if presets.routes_sig(p["routes"]) == sig:
                    self.cfg["preset"] = {"id": p["id"], "name": p.get("name"), "sig": sig}
                    break
        self.persist()

    def _migrate_tables(self):
        mapping = renumber_tables(self.cfg)
        if not mapping:
            return
        for c in self.stats["cycles"]:
            for k in ("tables", "seek", "tt"):
                t = c.get(k)
                if isinstance(t, dict):
                    c[k] = {mapping.get(n, n): v for n, v in t.items()}
        self.persist()
        save_json(STATS_PATH, self.stats)
        self._pending_log = tr("log.renumber", a=", ".join(f"{table_name(a)} → {table_name(b)}"
                                                           for a, b in mapping.items()))

    def persist(self):
        self.cfg["routes"][self.cfg["route_side"]] = self.cfg["route"]
        try:
            save_json(CONFIG_PATH, self.cfg)
        except OSError:
            pass

    def set_route(self, steps):
        self.cfg["route"] = steps
        self.cfg["routes"][self.cfg["route_side"]] = steps

    def toast(self, text):
        Toast(self, text)

    def info(self, title, text, warn=False):
        Dialog.run(self, title, text, [(True, tr("ok"), "primary")], icon_name="warn" if warn else "info",
                   icon_color=P["amber"] if warn else P["blue"])

    def confirm(self, title, text, danger=False):
        return Dialog.run(self, title, text, [(False, tr("cancel"), "ghost"),
                                              (True, tr("ok"), "danger" if danger else "primary")],
                          icon_name="warn" if danger else "info",
                          icon_color=P["red"] if danger else P["blue"]) is True

    # ------------------------------------------------------------------ каркас
    def build(self):
        QApplication.instance().setStyleSheet(th.qss())
        root = QWidget()
        root.setObjectName("root")
        lay = QHBoxLayout(root)
        lay.setContentsMargins(0, 0, 0, 0)
        lay.setSpacing(0)
        lay.addWidget(self.build_sidebar())
        content = QVBoxLayout()
        content.setContentsMargins(30, 22, 30, 24)
        content.setSpacing(18)
        content.addLayout(self.build_topbar())
        self.stack = QStackedWidget()
        self.stack.setObjectName("pages")
        self.pages = {}
        for name in PAGES:
            w = QWidget()
            w.setObjectName("page")
            getattr(self, "build_" + name)(w)
            self.stack.addWidget(w)
            self.pages[name] = w
        content.addWidget(self.stack, 1)
        lay.addLayout(content, 1)
        old = self.centralWidget()
        self.setCentralWidget(root)
        if old is not None:
            old.deleteLater()
        for line in self.log_lines[-300:]:
            self._log_insert(line)
        self.refresh_all()
        self.set_state(self.bot_state)
        if self.step_line:
            self.lbl_step.setText(retr(self.step_line))
        self.show_page(self.page)
        self.style_titlebar()

    def refresh_all(self):
        self.refresh_onboard()
        self.refresh_stats()
        self.refresh_route()
        self.render_chips()
        self.refresh_sides()

    def build_sidebar(self):
        side = QFrame()
        side.setObjectName("side")
        side.setFixedWidth(236)
        l = QVBoxLayout(side)
        l.setContentsMargins(14, 24, 14, 16)
        l.setSpacing(4)
        logo = QLabel()
        pm = th.app_icon_pixmap(84)
        pm.setDevicePixelRatio(2)
        logo.setPixmap(pm)
        txt = vbox(lab("ROB RUN", "sideTitle"), lab(tr("app.sub2"), "sideMuted"), spacing=0)
        l.addLayout(hbox(logo, txt, "stretch", spacing=12, margins=(8, 0, 0, 0)))
        l.addSpacing(28)
        self.nav = {}
        for key in PAGES:
            b = NavItem(tr("nav." + key), PAGE_ICON[key])
            b.clicked.connect(lambda k=key: self.show_page(k))
            l.addWidget(b)
            self.nav[key] = b
        l.addStretch(1)
        card = QFrame()
        card.setObjectName("sideCard")
        cl = QVBoxLayout(card)
        cl.setContentsMargins(14, 12, 14, 12)
        cl.setSpacing(4)
        self.side_dot = Dot(P["side_muted"], 9)
        self.side_state = lab("", "sideState")
        self.side_route = QLabel("N")
        self.side_route.setStyleSheet(f"QLabel {{ color: {P['lime']}; background: {P['side_active']};"
                                      f" border-radius: 6px; padding: 2px 8px; font-family: '{th.NUM}';"
                                      f" font-size: 13px; font-weight: 600; }}")
        self.side_route.setToolTip(tr("side.short"))
        cl.addLayout(hbox(self.side_dot, self.side_state, "stretch", self.side_route, spacing=6))
        self.side_sub = lab(tr("hotkeys"), "sideMuted")
        cl.addWidget(self.side_sub)
        l.addWidget(card)
        ver = lab(f"{tr('version', v=APP_VERSION)}  ·  {APP_SIGN}", "sideMuted")
        ver.setAlignment(Qt.AlignCenter)
        l.addSpacing(8)
        l.addWidget(ver)
        return side

    def build_topbar(self):
        self.top_title = lab("", "h1")
        self.top_sub = lab("", "muted")
        left = vbox(self.top_title, self.top_sub, spacing=0)
        self.saved_flash = Badge("", P["accent"], P["accent_soft"])
        self.top_actions = QStackedWidget()
        self.top_actions.setSizePolicy(QSizePolicy.Maximum, QSizePolicy.Preferred)
        self.top_actions.addWidget(QWidget())
        w = QWidget()
        w.setLayout(hbox(button(tr("hist.csv"), "export", "soft", self.export_csv),
                         button("", "delete", "ghost", self.reset_stats, tip=tr("reset.t"))))
        self.top_actions.addWidget(w)
        self.top_actions_idx = {"stats": 1}
        self.seg_lang = Segmented(list(i18n.LANGS), list(i18n.LANGS.values()), i18n.lang(), min_w=40)
        self.seg_lang.changed.connect(self.switch_lang)
        theme = button("", "sun" if P["dark"] else "moon", None, self.toggle_theme,
                       tip=tr("theme.light" if P["dark"] else "theme.dark"))
        theme.setFixedSize(40, 38)
        return hbox(left, "stretch", self.saved_flash, self.top_actions, self.seg_lang, theme, spacing=10)

    def flash_saved(self, text=None):
        self.saved_flash.set("✓  " + (text or tr("saved")), P["accent"], P["accent_soft"])
        QTimer.singleShot(1600, lambda: self.saved_flash.set("", None, None))

    def _fade_out_old(self):
        """Короткий перехід: знімок старої сторінки плавно зникає поверх нової (150 мс)."""
        if not self.isVisible() or self.stack.width() < 10:
            return
        if self._fade is not None:
            self._fade.deleteLater()
        ov = QLabel(self.stack)
        ov.setPixmap(self.stack.grab())
        ov.setGeometry(self.stack.rect())
        eff = QGraphicsOpacityEffect(ov)
        ov.setGraphicsEffect(eff)
        anim = QPropertyAnimation(eff, b"opacity", ov, duration=150)
        anim.setStartValue(1.0)
        anim.setEndValue(0.0)
        anim.finished.connect(ov.deleteLater)
        anim.finished.connect(lambda: setattr(self, "_fade", None))
        ov.show()
        ov.raise_()
        anim.start()
        self._fade = ov

    def show_page(self, name):
        if name != self.page and getattr(self, "stack", None) is not None and \
                self.stack.currentWidget() is self.pages.get(self.page):
            self._fade_out_old()
        self.page = name
        if name in self._stats_dirty:
            self._stats_dirty.discard(name)
            (self.refresh_tables if name == "tables" else self.refresh_stats)()
        self.stack.setCurrentWidget(self.pages[name])
        self.top_title.setText(tr("nav." + name))
        self.top_sub.setText(tr(PAGE_SUB[name]))
        self.top_actions.setCurrentIndex(self.top_actions_idx.get(name, 0))
        for k, b in self.nav.items():
            b.setChecked(k == name)

    def rebuild(self):
        self.persist()
        self.build()

    def switch_lang(self, code):
        if code == i18n.lang():
            return
        i18n.set_lang(code)
        self.cfg.setdefault("ui", {})["lang"] = code
        QTimer.singleShot(0, self.rebuild)

    def toggle_theme(self):
        name = "light" if P["dark"] else "dark"
        self.cfg.setdefault("ui", {})["theme"] = name
        th.set_theme(name)
        QTimer.singleShot(0, self.rebuild)

    # ================================================================== Панель
    def build_home(self, page):
        l = QVBoxLayout(page)
        l.setContentsMargins(0, 0, 0, 0)
        l.setSpacing(16)
        hero = Card(pad=22)
        self.hero_dot = Dot(P["line2"], 12)
        self.lbl_title = lab("", "h2")
        self.pill = Badge("")
        self.lbl_step = lab(tr("home.hint"), "muted")
        self.seg_side_home = Segmented(list(SIDES), value=self.cfg["route_side"], min_w=36)
        self.seg_side_home.changed.connect(self.set_side)
        self.lbl_side_home = lab("", "dim")
        self.cb_preset = QComboBox()
        self.cb_preset.setMinimumWidth(230)
        self.cb_preset.setToolTip(tr("lib.combo_tip"))
        self.cb_preset.activated.connect(self._combo_preset)
        self.seg_mode = Segmented(["route", "smart"], [tr("mode.route"), tr("mode.smart")],
                                  self.cfg.get("mode", "route"))
        self.seg_mode.changed.connect(self.set_mode)
        self.route_row = QWidget()
        self.seg_side_home.setVisible(False)
        rr = hbox(lab(tr("lib.short"), "muted"), self.cb_preset, 10, self.lbl_side_home, "stretch", spacing=10)
        rr.setContentsMargins(0, 0, 0, 0)
        self.route_row.setLayout(rr)
        self.smart_row = lab(tr("mode.smart.h2", n=6), "dim", wrap=True)
        left = vbox(hbox(self.hero_dot, self.lbl_title, self.pill, "stretch", spacing=8), self.lbl_step, 6,
                    hbox(lab(tr("mode.l"), "muted"), self.seg_mode, 10, self.route_row, "stretch",
                         spacing=10), self.smart_row, spacing=6)
        self.apply_mode_ui()
        self.sw_once = Switch(self.once)
        self.sw_once.toggled.connect(lambda v: setattr(self, "once", v))
        self.btn_play = button(tr("btn.start"), "play", "primary", self.toggle)
        self.btn_play.setMinimumWidth(160)
        self.btn_play.setProperty("kind", "primary")
        self.btn_play.setStyleSheet("QPushButton { min-height: 46px; font-size: 15px; border-radius: 12px; }")
        right = hbox(self.sw_once, lab(tr("once"), "muted"), 12,
                     button(tr("btn.now"), "skip", None, self.engine.harvest_now, tip=tr("btn.now.tip")),
                     button(tr("btn.stop"), "stop", "danger", self.stop), self.btn_play, spacing=8)
        hero.add(hbox(left, "stretch", right, spacing=16))
        l.addWidget(hero)

        self.onboard = Card(tr("ob.title"), "flag", pad=18, spacing=10)
        self.onboard.head.addWidget(lab(tr("ob.sub"), "dim"))
        self.onboard.head.addSpacing(8)
        self.onboard.head.addWidget(button(tr("ob.hide"), "close", "ghost", self.hide_onboard))
        row = QHBoxLayout()
        row.setSpacing(8)
        self.ob_btns = []
        for i, (key, pg) in enumerate(OB_STEPS):
            b = QPushButton()
            b.setProperty("kind", "soft")
            b.setCursor(Qt.PointingHandCursor)
            b.setIconSize(QSize(16, 16))
            b.clicked.connect(lambda _=False, pg=pg: self.show_page(pg))
            b.setToolTip(tr("ob." + key + ".tip"))
            row.addWidget(b, 1)
            self.ob_btns.append(b)
        self.onboard.add(row)
        l.addWidget(self.onboard)

        tiles = QHBoxLayout()
        tiles.setSpacing(16)
        self.t_money = Stat(tr("t.session"), "money", P["money"], P["accent_soft"])
        self.t_bags = BagsStat(tr("t.bags"), {b: tr("bag." + b) for b in BAGS})
        self.t_next = Stat(tr("t.next"), "timer", P["blue"], P["blue_soft"])
        self.next_bar = Bar(P["blue"], 4)
        self.t_next.extra.addWidget(self.next_bar)
        tiles.addWidget(self.t_money, 4)
        tiles.addWidget(self.t_bags, 5)
        tiles.addWidget(self.t_next, 4)
        l.addLayout(tiles)

        low = QHBoxLayout()
        low.setSpacing(16)
        col = QVBoxLayout()
        col.setSpacing(16)
        cur = Card(tr("cur.title"), "leaf")
        self.lbl_prog = lab(tr("cur.tables0"), "muted")
        self.prog = Bar(P["accent"], 6)
        cur.add(self.lbl_prog)
        cur.add(self.prog)
        self.chips_grid = QGridLayout()
        self.chips_grid.setSpacing(8)
        self.chips = []
        self.chips_empty = lab(tr("cur.no_route"), "dim", wrap=True)
        cur.add(self.chips_grid)
        cur.add(self.chips_empty)
        cur.lay.addStretch(1)
        col.addWidget(cur, 1)

        last = Card(tr("last.title"), "calendar")
        self.last_badge = Badge("")
        last.head.addWidget(self.last_badge)
        g = QHBoxLayout()
        g.setSpacing(8)
        self.last_vals = {}
        for key in list(BAGS) + ["money"]:
            cell = QFrame()
            cell.setObjectName("cell")
            cl = QVBoxLayout(cell)
            cl.setContentsMargins(12, 10, 12, 10)
            cl.setSpacing(0)
            cl.addLayout(hbox(Dot(P[key], 7), lab(tr("last.sum") if key == "money" else tr("bag." + key), "dim"),
                              "stretch", spacing=0))
            v = QLabel("—")
            v.setFont(num_font(22, 600))
            cl.addWidget(v)
            self.last_vals[key] = v
            g.addWidget(cell, 2 if key == "money" else 1)
        last.add(g)
        self.last_when = lab(tr("last.empty"), "dim")
        last.add(self.last_when)
        col.addWidget(last)
        low.addLayout(col, 5)

        logc = Card(tr("log.title"), "list")
        self.txt_log = QPlainTextEdit()
        self.txt_log.setReadOnly(True)
        self.txt_log.setMaximumBlockCount(600)
        self.txt_log.setFrameShape(QFrame.NoFrame)
        logc.add(self.txt_log, 1)
        low.addWidget(logc, 6)
        l.addLayout(low, 1)

    def onboard_state(self):
        r = self.cfg["route"]
        tpl = self.cfg["vision"]["templates"]

        def has(k):
            return bool(tpl.get(k)) and os.path.exists(self.tpl_path(tpl[k]))
        heads = {s.get("heading") for s in r if s.get("type") == "align"} & set(SIDES) or {self.cfg["route_side"]}
        runs = bool(self.stats["cycles"])
        smart_on = self.cfg.get("mode") == "smart"
        return {"route": smart_on or (any(s["type"] == "harvest" for s in r) and any(s["type"] == "deposit" for s in r)),
                "compass": all(has("compass_" + h) for h in heads),
                "bag": has("harvest_bag"),
                "safe": bool(self.cfg.get("ui", {}).get("safe_tested")) or runs,
                "trial": runs}

    def refresh_storages(self):
        """Розумний режим: який маршрут візьме бот (сторона будинку, свій чи з бібліотеки, дзеркально)."""
        w = getattr(self, "storages_lab", None)
        if w is None:
            return
        n = self.count_tables()
        w.setText(tr("rf.info2", s=self.cfg["route_side"], n=n))
        if hasattr(self, "smart_row"):
            self.smart_row.setText(tr("mode.smart.h2", n=n))

    def request_survey(self):
        """Наступний старт розумного режиму почнеться з розвідки кімнати."""
        self.cfg.setdefault("smart", {})["survey_req"] = True
        self.persist()
        self.toast(tr("survey.req"))

    def refresh_onboard(self):
        if not hasattr(self, "onboard"):
            return
        st = self.onboard_state()
        done = sum(st.values())
        self.onboard.setVisible(not self.cfg["ui"].get("onboard_hidden") and done < len(st))
        self.onboard.title.setText(f"{tr('ob.title')}  ·  {done} / {len(st)}")
        nxt = next((k for k, _ in OB_STEPS if not st[k]), None)
        for i, ((k, _), b) in enumerate(zip(OB_STEPS, self.ob_btns)):
            ok = st[k]
            b.setText(f"{i + 1}.  {tr('ob.' + k)}")
            b.setIcon(icon("check" if ok else ("flag" if k == nxt else "info"),
                           P["accent"] if ok else (P["amber"] if k == nxt else P["dim"]), 16))
            b.setStyleSheet(f"QPushButton {{ color: {P['dim'] if ok else P['text']}; text-align: left;"
                            f" padding-left: 12px; min-height: 38px;"
                            + (f" background: {P['amber_soft']};" if k == nxt else "") + " }")

    def hide_onboard(self):
        self.cfg["ui"]["onboard_hidden"] = True
        self.persist()
        self.refresh_onboard()

    def set_tsort(self, v):
        self.tsort = v
        self.cfg.setdefault("ui", {})["tsort"] = v
        self.refresh_tables()

    def render_chips(self):
        names = [s.get("name") for s in self.cfg["route"] if s["type"] == "harvest"]
        if len(self.chips) != len(names):
            for c in self.chips:
                c.hide()
                self.chips_grid.removeWidget(c)
                c.deleteLater()
            self.chips = []
            for i, n in enumerate(names):
                c = Chip(n)
                self.chips_grid.addWidget(c, i // 3, i % 3)
                self.chips.append(c)
        for c, n in zip(self.chips, names):
            c.set(table_name(n), self.cur_tables.get(n))
        self.chips_empty.setVisible(not names)

    # --- журнал
    def _prune_logs(self):
        try:
            os.makedirs(LOG_DIR, exist_ok=True)
            old = time.time() - 14 * 86400
            for f in os.listdir(LOG_DIR):
                p = os.path.join(LOG_DIR, f)
                if f.endswith(".log") and os.path.getmtime(p) < old:
                    os.remove(p)
        except OSError:
            pass

    def add_log(self, m):
        line = (time.strftime("%H:%M:%S"), m)
        self.log_lines.append(line)
        if len(self.log_lines) > 800:
            del self.log_lines[:200]
        self._log_insert(line)
        try:
            with open(os.path.join(LOG_DIR, time.strftime("%Y-%m-%d") + ".log"), "a", encoding="utf-8") as f:
                f.write(f"{line[0]}  {m}\n")
        except OSError:
            pass

    def _log_insert(self, line):
        raw = str(retr(line[1]))
        low = raw.lower()
        col = P["muted"] if raw.startswith("  ") else P["text"]
        if any(w in low for w in ("помилк", "error", "не відкрився", "didn't open", "не знайдено", "not found")):
            col = P["red"]
        elif raw.startswith("✓") or "зібрано" in low or "harvested" in low:
            col = P["accent"]
        text = html.escape(raw).replace("  ", "&nbsp;&nbsp;")
        self.txt_log.appendHtml(f'<span style="color:{P["dim"]}">{line[0]}</span>&nbsp;&nbsp;'
                                f'<span style="color:{col}">{text}</span>')

    # ================================================================== Статистика
    def period_cycles(self):
        cyc = self.stats["cycles"]
        if self.side_filter != "all":
            cyc = [c for c in cyc if c.get("side") == self.side_filter]
        if self.period == "today":
            lt = time.localtime()
            t0 = time.mktime((lt.tm_year, lt.tm_mon, lt.tm_mday, 0, 0, 0, 0, 0, -1))
            return [c for c in cyc if c.get("end", 0) >= t0]
        if self.period == "week":
            return [c for c in cyc if c.get("end", 0) >= time.time() - 7 * 86400]
        return list(cyc)

    def set_period(self, v):
        self.period = v
        self.cfg.setdefault("ui", {})["period"] = v
        self.seg_period.set(v)
        self.seg_period_t.set(v)
        self.refresh_stats()

    def set_side_filter(self, v):
        self.side_filter = v
        self.cfg.setdefault("ui", {})["side_filter"] = v
        self.seg_sidef.set(v)
        self.seg_sidef_t.set(v)
        self.refresh_stats()

    def side_seg(self):
        s = Segmented(["all"] + list(SIDES), [tr("f.all_sides")] + list(SIDES), self.side_filter, min_w=34)
        s.changed.connect(self.set_side_filter)
        s.setToolTip(tr("f.side_tip"))
        return s

    def build_stats(self, page):
        l = QVBoxLayout(page)
        l.setContentsMargins(0, 0, 0, 0)
        l.setSpacing(16)
        self.seg_period = Segmented([k for k, _ in self.PERIODS], [tr(t) for _, t in self.PERIODS], self.period)
        self.seg_period.changed.connect(self.set_period)
        self.lbl_period = lab("", "dim")
        self.seg_sidef = self.side_seg()
        l.addLayout(hbox(self.seg_period, self.seg_sidef, self.lbl_period, "stretch", spacing=14))

        tiles = QHBoxLayout()
        tiles.setSpacing(16)
        self.s_money = Stat(tr("s.total"), "money", P["money"], P["accent_soft"])
        self.s_bags = BagsStat(tr("s.bags"), {b: tr("bag." + b) for b in BAGS})
        self.s_runs = Stat(tr("s.runs_t"), "repeat", P["blue"], P["blue_soft"])
        self.s_best = Stat(tr("s.best"), "trophy", P["gold"], P["gold_soft"])
        for w, k in ((self.s_money, 4), (self.s_bags, 5), (self.s_runs, 3), (self.s_best, 3)):
            tiles.addWidget(w, k)
        l.addLayout(tiles)

        mid = QHBoxLayout()
        mid.setSpacing(16)
        chart = Card(tr("chart.title"), "chart")
        self.seg_chart = Segmented(["runs", "total"], [tr("chart.m_runs"), tr("chart.m_total")], self.chart_mode)
        self.seg_chart.changed.connect(self.set_chart_mode)
        for b in BAGS:
            chart.head.addWidget(Dot(P[b], 8))
            chart.head.addWidget(lab(tr("bag." + b), "dim"))
            chart.head.addSpacing(6)
        chart.head.addSpacing(8)
        chart.head.addWidget(self.seg_chart)
        self.chart = RunsChart(money, short_money, self.chart_tip)
        chart.add(self.chart, 1)
        mid.addWidget(chart, 3)
        share = Card(tr("share.title"), "bag")
        self.donut = Donut()
        share.add(hbox("stretch", self.donut, "stretch"))
        self.share_rows = {}
        for b in BAGS:
            v = QLabel("—")
            v.setFont(num_font(15, 600))
            pct = lab("", "dim")
            pct.setMinimumWidth(34)
            pct.setAlignment(Qt.AlignRight | Qt.AlignVCenter)
            share.add(hbox(Dot(P[b], 8), lab(tr("bag." + b), "muted"), "stretch", v, pct, spacing=6))
            self.share_rows[b] = (v, pct)
        share.lay.addStretch(1)
        mid.addWidget(share, 1)
        l.addLayout(mid, 4)

        runs = Card(tr("runs.title"), "calendar")
        self.lbl_shown = lab("", "dim")
        runs.head.addWidget(self.lbl_shown)
        self.runs_model = RunsModel()
        tv = QTableView()
        tv.setModel(self.runs_model)
        self._style_table(tv, 38)
        tv.setItemDelegateForColumn(8, StatusDelegate(tv))
        tv.setSelectionMode(QAbstractItemView.NoSelection)
        tv.setFocusPolicy(Qt.NoFocus)
        tv.horizontalHeader().setSectionsClickable(True)
        tv.setSortingEnabled(True)
        tv.sortByColumn(0, Qt.DescendingOrder)
        tv.horizontalHeader().setToolTip(tr("runs.sort_tip"))
        tv.setContextMenuPolicy(Qt.CustomContextMenu)
        tv.customContextMenuRequested.connect(self.runs_menu)
        hh = tv.horizontalHeader()
        for i, w in enumerate((56, 140, 70, 84, 92, 92, 92, 140, 210)):
            hh.resizeSection(i, w)
        hh.setSectionResizeMode(1, QHeaderView.Stretch)
        self.runs_view = tv
        self.runs_empty = lab("", "dim", wrap=True)
        self.runs_empty.setAlignment(Qt.AlignCenter)
        runs.add(tv, 1)
        runs.add(self.runs_empty)
        l.addWidget(runs, 5)

    @staticmethod
    def _style_table(tv, row_h):
        tv.setAlternatingRowColors(True)
        tv.setShowGrid(False)
        tv.setSelectionBehavior(QAbstractItemView.SelectRows)
        tv.verticalHeader().setVisible(False)
        tv.verticalHeader().setDefaultSectionSize(row_h)
        tv.verticalHeader().setSectionResizeMode(QHeaderView.Fixed)
        tv.horizontalHeader().setHighlightSections(False)
        tv.horizontalHeader().setDefaultAlignment(Qt.AlignLeft | Qt.AlignVCenter)
        tv.horizontalHeader().setSectionsClickable(False)
        tv.setFrameShape(QFrame.NoFrame)
        tv.setVerticalScrollMode(QAbstractItemView.ScrollPerPixel)
        tv.verticalScrollBar().setSingleStep(18)
        tv.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        tv.setWordWrap(False)
        tv.setIconSize(QSize(16, 16))

    def set_chart_mode(self, v):
        self.chart_mode = v
        self.cfg.setdefault("ui", {})["chart"] = v
        self.refresh_stats()

    def chart_tip(self, d, total):
        idx, c, m, parts, unknown = d
        ok, tt = cyc_tables(c)
        lines = [(tr("chart.tip1", n=idx, t=time.strftime("%d.%m %H:%M", time.localtime(c["start"]))),
                  P["text"], True)]
        if unknown:
            lines.append((tr("chart.unknown"), P["muted"], False))
        else:
            lines.append((tr("chart.tip2", gr=c.get("green", 0), p=c.get("purple", 0), g=c.get("gold", 0)),
                          P["muted"], False))
        lines.append((tr("chart.tip_tables", h=ok, t=tt), P["muted"], False))
        lines.append((tr("chart.tip3", m=("" if c.get("money_exact") else "≈ ") + money(m)), P["money"], True))
        if total is not None:
            lines.append((tr("chart.tip_total", m=money(total)), P["text"], True))
        return lines

    def refresh_stats(self):
        """Оновлює сторінку «Статистика» (і «Столи»), або позначає їх для оновлення при показі."""
        self.refresh_session()
        if self.page not in ("stats",):
            self._stats_dirty.add("stats")
        else:
            self._refresh_stats_page()
        if self.page != "tables":
            self._stats_dirty.add("tables")
        else:
            self.refresh_tables()

    def _refresh_stats_page(self):
        cyc = self.period_cycles()
        allc = self.stats["cycles"]
        index_of = {id(c): i + 1 for i, c in enumerate(allc)}
        counted = [c for c in cyc if cyc_counted(c)]
        tot = sum(c.get("money") or 0 for c in counted)
        bags = bag_sum(cyc)
        pr = self.cfg["prices"]
        self.lbl_period.setText(plural(len(cyc), "n.runs") if cyc else "")
        hours = (max(c["end"] for c in cyc) - min(c["start"] for c in cyc)) / 3600 if len(cyc) > 1 else 0
        if hours >= 0.5 and tot:
            sub = tr("s.hour", m=money(tot / hours))
        elif counted:
            sub = tr("s.per_run2", m=money(tot / len(counted)))
        else:
            sub = tr("s.no_data")
        self.s_money.set(money(tot), sub, P["money"] if tot else None)
        val = sum(bags[b] * float(pr.get(b) or 0) for b in BAGS)
        self.s_bags.set(bags, tr("bags.val", m=money(val)) if val else tr("bags.none"))
        self.s_runs.set(str(len(cyc)), tr("s.avg_run", m=money(tot / len(counted))) if counted else tr("s.no_data"))
        best = max(counted, key=lambda c: c.get("money") or 0, default=None)
        if best and best.get("money"):
            self.s_best.set(money(best["money"]), tr("s.best_sub", n=index_of.get(id(best)),
                                                     t=time.strftime("%d.%m %H:%M", time.localtime(best["start"]))))
        else:
            self.s_best.set("—", tr("s.no_data"))
        data = []
        for c in counted[-40:]:
            parts = {b: (c.get(b, 0) or 0) * float(pr.get(b) or 0) for b in BAGS}
            data.append((index_of.get(id(c), 0), c, c.get("money") or 0, parts, bool(c.get("unknown_bags"))))
        self.chart.set_data(data, self.chart_mode, tr("chart.empty"))
        nb = sum(bags.values())
        self.donut.set(bags, str(nb) if nb else "—")
        for b in BAGS:
            v, pct = self.share_rows[b]
            v.setText(str(bags[b]))
            pct.setText(f"{bags[b] / nb * 100:.0f}%" if nb else "")
        show = list(reversed(cyc[-500:]))
        self.runs_model.set(show, index_of)
        hh = self.runs_view.horizontalHeader()
        self.runs_model.sort(hh.sortIndicatorSection(), hh.sortIndicatorOrder())
        self.lbl_shown.setText(tr("runs.shown", a=len(show), b=len(cyc)) if len(cyc) > len(show) else "")
        self.runs_view.setVisible(bool(show))
        self.runs_empty.setVisible(not show)
        self.runs_empty.setText(tr("runs.empty") if not allc else tr("runs.empty_p"))

    # ================================================================== Столи
    def build_tables(self, page):
        l = QVBoxLayout(page)
        l.setContentsMargins(0, 0, 0, 0)
        l.setSpacing(16)
        self.seg_period_t = Segmented([k for k, _ in self.PERIODS], [tr(t) for _, t in self.PERIODS], self.period)
        self.seg_period_t.changed.connect(self.set_period)
        self.lbl_tp = lab("", "dim")
        legend = QHBoxLayout()
        legend.setSpacing(4)
        for k, c in (("chip.ok", "accent"), ("chip.not_ready", "amber"), ("chip.miss", "red"),
                     ("chip.growing", "blue")):
            legend.addWidget(Dot(P[c], 8))
            legend.addWidget(lab(tr(k), "dim"))
            legend.addSpacing(8)
        self.seg_sidef_t = self.side_seg()
        self.seg_tsort = Segmented(["route", "reach", "money", "miss"],
                                   [tr("ts.route"), tr("ts.reach"), tr("ts.money"), tr("ts.miss")], self.tsort)
        self.seg_tsort.changed.connect(self.set_tsort)
        self.seg_sidef_t.setVisible(False)
        l.addLayout(hbox(self.seg_period_t, self.lbl_tp, "stretch", lab(tr("ts.title"), "dim"),
                         self.seg_tsort, button(tr("tp.reset"), "refresh", "ghost", self.reset_tables), spacing=14))
        l.addLayout(hbox("stretch", legend))
        tiles = QHBoxLayout()
        tiles.setSpacing(16)
        self.tp_reach = Stat(tr("tp.reach"), "target", P["accent"], P["accent_soft"])
        self.tp_best = Stat(tr("tp.best"), "trophy", P["gold"], P["gold_soft"])
        self.tp_worst = Stat(tr("tp.worst"), "warn", P["red"], P["red_soft"])
        self.tp_interval = Stat(tr("tp.interval"), "clock", P["blue"], P["blue_soft"])
        for w in (self.tp_reach, self.tp_best, self.tp_worst, self.tp_interval):
            tiles.addWidget(w, 1)
        l.addLayout(tiles)
        sc = QScrollArea()
        sc.setWidgetResizable(True)
        sc.setFrameShape(QFrame.NoFrame)
        sc.verticalScrollBar().setSingleStep(24)
        body = QWidget()
        body.setObjectName("scrollBody")
        self.tp_grid = QGridLayout(body)
        self.tp_grid.setContentsMargins(0, 0, 6, 0)
        self.tp_grid.setSpacing(16)
        sc.setWidget(body)
        l.addWidget(sc, 1)
        self.tp_cards = []

    def refresh_tables(self):
        cyc = self.period_cycles()
        order = [s.get("name") for s in self.cfg["route"] if s["type"] == "harvest"]
        ts = table_stats(cyc, order)
        if self.tsort == "reach":
            ts = dict(sorted(ts.items(), key=lambda kv: -1 if kv[1]["reach"] is None else kv[1]["reach"]))
        elif self.tsort == "money":
            ts = dict(sorted(ts.items(), key=lambda kv: -kv[1]["money"]))
        elif self.tsort == "miss":
            ts = dict(sorted(ts.items(), key=lambda kv: (-kv[1]["miss"], -kv[1]["seek_n"])))
        pos = {n: i + 1 for i, n in enumerate(order)}
        for w in self.tp_cards:
            w.hide()
            self.tp_grid.removeWidget(w)
            w.deleteLater()
        self.tp_cards = []
        self.lbl_tp.setText(plural(len(cyc), "n.runs") if cyc else "")
        tries = sum(a["tries"] for a in ts.values())
        reach = sum(a["ok"] + a["not_ready"] for a in ts.values()) / tries if tries else None
        self.tp_reach.set(f"{reach * 100:.0f}%" if reach is not None else "—",
                          tr("tp.reach_sub", n=tries) if tries else tr("s.no_data"),
                          (P["accent"] if reach >= 0.85 else P["amber"]) if reach is not None else None)
        rated = [(n, a) for n, a in ts.items() if a["tries"]]
        best = max(rated, key=lambda kv: kv[1]["money"], default=None)
        worst = min(rated, key=lambda kv: (kv[1]["reach"], -kv[1]["miss"]), default=None)
        if best and best[1]["money"]:
            self.tp_best.set(table_name(best[0]), tr("tp.best_sub", m=money(best[1]["money"])))
        else:
            self.tp_best.set("—", tr("s.no_data"))
        if worst and worst[1]["reach"] < 0.999:
            self.tp_worst.set(table_name(worst[0]), tr("tp.worst_sub", p=f"{worst[1]['reach'] * 100:.0f}",
                                                       m=worst[1]["miss"]), P["red"])
        else:
            self.tp_worst.set("—", tr("tp.worst_none") if rated else tr("s.no_data"))
        ivs = [a["interval"] for a in ts.values() if a["interval"]]
        self.tp_interval.set(f"{sum(ivs) / len(ivs) / 60:.0f} {tr('u.min')}" if ivs else "—",
                             tr("tp.interval_sub") if ivs else tr("s.no_data"))
        if not ts:
            e = lab(tr("tables.empty_long"), "dim", wrap=True)
            e.setAlignment(Qt.AlignCenter)
            self.tp_grid.addWidget(e, 0, 0, 1, 3)
            self.tp_cards.append(e)
            return
        cols = 3
        now = time.time()
        for i, (name, a) in enumerate(ts.items()):
            self.tp_grid.addWidget(self._table_card(pos.get(name, i + 1) - 1, name, a, now), i // cols, i % cols)
        for k in range(cols):
            self.tp_grid.setColumnStretch(k, 1)
        self.tp_grid.setRowStretch(len(ts) // cols + 1, 1)

    def _table_card(self, i, name, a, now):
        c = Card(pad=18, spacing=8)
        self.tp_cards.append(c)
        num_lbl = QLabel(str(i + 1))
        num_lbl.setFixedSize(30, 30)
        num_lbl.setAlignment(Qt.AlignCenter)
        num_lbl.setStyleSheet(f"QLabel {{ background: {P['accent']}; color: {P['on_accent']}; border-radius: 15px;"
                              f" font-family: '{th.NUM}'; font-size: 14px; font-weight: 700; }}")
        r = a["reach"]
        if r is None:
            colr = P["dim"]
        elif r >= 0.85:
            colr = P["accent"]
        elif r >= 0.6:
            colr = P["amber"]
        else:
            colr = P["red"]
        pc = QLabel(f"{r * 100:.0f}%" if r is not None else "—")
        pc.setFont(num_font(26, 600))
        pc.setStyleSheet(f"color: {colr};")
        pc.setToolTip(tr("tp.reach_tip"))
        sub = tr("tp.last", t=ago(now - a["last"])) if a["last"] else tr("tp.never")
        c.add(hbox(num_lbl, vbox(lab(table_name(name), "h3"), lab(sub, "dim"), spacing=0), "stretch", pc,
                   spacing=10))
        bar = Bar(colr, 5)
        bar.set(r or 0)
        c.add(bar)
        strip = HistoryStrip(24)
        strip.set(a["hist"])
        strip.setToolTip(tr("tp.hist_tip"))
        c.add(strip)
        grid = QGridLayout()
        grid.setHorizontalSpacing(12)
        grid.setVerticalSpacing(5)
        seek_bad = a["seek_n"] > max(1, a["ok"] // 3)
        rows = [(tr("tp.ok"), str(a["ok"]), P["accent"] if a["ok"] else P["dim"]),
                (tr("tp.nr"), str(a["not_ready"]), P["amber"] if a["not_ready"] else P["dim"]),
                (tr("tp.miss"), str(a["miss"]), P["red"] if a["miss"] else P["dim"]),
                (tr("tp.seek"), tr("tp.seek_v", n=a["seek_n"], d=f"{a['seek_sum'] / a['seek_n']:.0f}")
                 if a["seek_n"] else "0", P["amber"] if seek_bad else (P["text"] if a["seek_n"] else P["dim"])),
                (tr("tp.interval_one"), f"{a['interval'] / 60:.0f} {tr('u.min')}" if a["interval"] else "—",
                 P["text"] if a["interval"] else P["dim"]),
                (tr("tp.money"), ("≈ " + money(a["money"])) if a["money"] else "—",
                 P["money"] if a["money"] else P["dim"])]
        for k, (t, v, col) in enumerate(rows):
            grid.addWidget(lab(t, "muted"), k, 0)
            vl = QLabel(v)
            vl.setFont(num_font(14, 600))
            vl.setStyleSheet(f"color: {col};")
            vl.setAlignment(Qt.AlignRight | Qt.AlignVCenter)
            grid.addWidget(vl, k, 1)
        c.add(grid)
        if seek_bad or a["miss"] > max(1, a["tries"] // 5):
            tip = lab(tr("tp.tip_fix"), "dim", wrap=True)
            tip.setStyleSheet(f"color: {P['amber']}; font-size: 12px;")
            c.add(tip)
        c.lay.addStretch(1)
        return c

    # ================================================================== Маршрути
    def build_route(self, page):
        l = QVBoxLayout(page)
        l.setContentsMargins(0, 0, 0, 0)
        l.setSpacing(16)
        top = Card(pad=20)
        self.seg_side = Segmented(list(SIDES), value=self.cfg["route_side"], min_w=50)
        self.seg_side.changed.connect(self.set_side)
        self.lbl_sides = lab("", "dim")
        self.btn_rec = button(tr("rec.btn"), "record", "danger", self.record)
        self.rt_name = lab("", "h2")
        self.rt_meta = lab("", "dim")
        head = vbox(lab(tr("rt.title").upper(), "dim"), self.rt_name, self.rt_meta, spacing=2)
        top.add(hbox(head, "stretch",
                     button(tr("rt.new"), "add", "soft", self.new_route, tip=tr("rt.new.tip")),
                     button(tr("lib.save"), "save", "ghost", self.save_preset, tip=tr("lib.save.tip")),
                     button("", "mirror", "ghost", self.mirror_side, tip=tr("side.mirror.tip")),
                     self.btn_rec, spacing=8))
        keys = QHBoxLayout()
        keys.setSpacing(6)
        for k, t in (("W A S D", "k.walk"), ("F5", "k.f5"), ("F8", "k.f8"), ("F9", "k.f9"), ("F3", "k.f3"),
                     ("F4", "k.f4"), ("F7", "k.f7"), ("F12", "k.f12")):
            keys.addWidget(lab(k, "kbd"))
            keys.addWidget(lab(tr(t), "dim"))
            keys.addSpacing(10)
        keys.addStretch(1)
        top.add(hline())
        top.add(keys)
        l.addWidget(top)

        split = QSplitter(Qt.Horizontal)
        split.setHandleWidth(16)
        lst = Card(pad=14, spacing=8)
        tb = QHBoxLayout()
        tb.setSpacing(2)
        adds = ((tr("a.table"), "leaf", lambda: {"type": "harvest", "name": f"Стіл {self.count_tables() + 1}"}),
                (tr("a.safe"), "lock", lambda: {"type": "deposit"}),
                (tr("a.move"), "walk", lambda: {"type": "move", "key": "w", "hold": 0.5}),
                (tr("a.compass"), "compass", lambda: {"type": "align", "heading": self.cfg["route_side"]}),
                (tr("a.turn"), "rotate", lambda: {"type": "turn", "deg": 90}),
                (tr("a.wait"), "timer", lambda: {"type": "wait", "sec": 1}),
                (tr("a.door_open"), "door_open", lambda: {"type": "door", "action": "open", "key": "e", "wait": 1.0}),
                (tr("a.door_close"), "door_close", lambda: {"type": "door", "action": "close", "key": "e",
                                                           "wait": 1.0}))
        for text, ic, mk in adds:
            ic_col = {"leaf": P["accent"], "lock": P["gold"], "compass": P["blue"], "rotate": P["blue"],
                      "door_open": P["purple"], "door_close": P["purple"]}.get(ic)
            b = button(text, ic, "tool", lambda _=False, mk=mk: self.add_step(mk()), icon_color=ic_col,
                       tip=tr("a.add_tip"))
            tb.addWidget(b)
        tb.addStretch(1)
        self.step_tools = []
        for ic, cmd, tip in (("up", lambda: self.move_sel(-1), "tb.up"), ("down", lambda: self.move_sel(1), "tb.down"),
                             ("duplicate", self.dup_sel, "tb.dup"), ("delete", self.del_sel, "tb.del")):
            b = button("", ic, "tool", cmd, tip=tr(tip), icon_color=P["red"] if ic == "delete" else None)
            b.setFixedWidth(36)
            tb.addWidget(b)
            self.step_tools.append(b)
        clr = button("", "clear", "tool", self.clear_route, tip=tr("a.clear_all"))
        clr.setFixedWidth(36)
        tb.addWidget(clr)
        lst.add(tb)
        lst.add(hline())
        self.steps_model = StepsModel(self)
        tv = QTableView()
        tv.setModel(self.steps_model)
        self._style_table(tv, 40)
        tv.setSelectionMode(QAbstractItemView.ExtendedSelection)
        tv.setEditTriggers(QAbstractItemView.DoubleClicked | QAbstractItemView.EditKeyPressed |
                           QAbstractItemView.SelectedClicked)
        tv.setItemDelegate(StepDelegate(self.steps_model, tv))
        hh = tv.horizontalHeader()
        for i, w in enumerate((50, 180, 200, 120)):
            hh.resizeSection(i, w)
        hh.setSectionResizeMode(2, QHeaderView.Stretch)
        tv.selectionModel().selectionChanged.connect(self.on_step_select)
        self.steps_view = tv
        for seq, fn in (("Delete", self.del_sel), ("Ctrl+Up", lambda: self.move_sel(-1)),
                        ("Ctrl+Down", lambda: self.move_sel(1)), ("Ctrl+D", self.dup_sel)):
            QShortcut(QKeySequence(seq), tv, activated=fn, context=Qt.WidgetWithChildrenShortcut)
        lst.add(tv, 1)
        self.route_info = lab("", "dim")
        lst.add(hbox(self.route_info, "stretch", lab(tr("route.edit_hint"), "dim")))
        split.addWidget(lst)

        side = QWidget()
        sl = QVBoxLayout(side)
        sl.setContentsMargins(0, 0, 0, 0)
        sl.setSpacing(16)
        libc = Card(tr("lib.title"), "list", pad=16, spacing=8)
        libc.head.addWidget(button("", "import", "ghost", self.import_route, tip=tr("lib.import.tip")))
        self.seg_lib_sort = Segmented(["recent", "name", "tables"],
                                      [tr("rt.sort.recent"), tr("rt.sort.name"), tr("rt.sort.tables")],
                                      self.cfg["ui"].get("lib_sort", "recent"))
        self.seg_lib_sort.changed.connect(self.set_lib_sort)
        self.lib_state = lab("", "dim", wrap=True)
        libc.add(hbox(lab(tr("rt.sort"), "muted"), self.seg_lib_sort, "stretch", spacing=8))
        libc.add(self.lib_state)
        sc = QScrollArea()
        sc.setWidgetResizable(True)
        sc.setFrameShape(QFrame.NoFrame)
        sc.setMinimumHeight(250)
        body = QWidget()
        body.setObjectName("scrollBody")
        self.lib_list = QVBoxLayout(body)
        self.lib_list.setContentsMargins(0, 0, 4, 0)
        self.lib_list.setSpacing(8)
        sc.setWidget(body)
        libc.add(sc, 1)
        self.lib_rows = []
        sl.addWidget(libc, 6)
        mapc = Card(tr("map.title"), "map", pad=16)
        self.route_map = RouteMap()
        mapc.add(self.route_map, 1)
        mapc.add(lab(tr("map.hint"), "dim", wrap=True))
        sl.addWidget(mapc, 4)
        split.addWidget(side)
        split.setStretchFactor(0, 3)
        split.setStretchFactor(1, 2)
        split.setChildrenCollapsible(False)
        split.setSizes([700, 460])
        l.addWidget(split, 1)

    def count_tables(self):
        return sum(1 for s in self.cfg["route"] if s["type"] == "harvest")

    def route_seconds(self):
        t = 0.0
        for s in self.cfg["route"]:
            if s["type"] == "move":
                t += s.get("hold", 0) + self.cfg["settings"].get("after_move_pause", 0.15)
            elif s["type"] == "harvest":
                t += self.cfg["harvest"].get("duration", 5.5) + 0.5
            elif s["type"] == "deposit":
                t += 12
            elif s["type"] in ("align", "turn"):
                t += 1.0
            elif s["type"] == "wait":
                t += s.get("sec", 0)
            elif s["type"] == "door":
                t += s.get("wait", 1.0) + 0.1
        return t

    def sel_rows(self):
        return sorted({i.row() for i in self.steps_view.selectionModel().selectedRows()})

    def on_step_select(self, *_):
        rows = self.sel_rows()
        self.route_map.set(self.cfg["route"], rows[0] if rows else None, tr("map.empty"))
        for b in self.step_tools:
            b.setEnabled(bool(rows))

    def route_changed(self, select=None, reset=True):
        """Будь-яка зміна маршруту: зберегти (і в іменований маршрут), оновити список, карту, плитки."""
        self.autosave_route()
        self.persist()
        if reset:
            self.steps_model.reset()
        if select is not None and 0 <= select < len(self.cfg["route"]):
            self.steps_view.selectRow(select)
            self.steps_view.scrollTo(self.steps_model.index(select, 0))
        self.refresh_route(update_model=False)
        self.render_chips()
        self.refresh_sides()
        self.refresh_onboard()
        self.flash_saved()

    def refresh_route(self, update_model=True):
        if update_model:
            self.steps_model.reset()
        self.route_info.setText(tr("route.info", s=len(self.cfg["route"]), t=self.count_tables(),
                                   d=dur(self.route_seconds())))
        self.on_step_select()

    def add_step(self, s):
        rows = self.sel_rows()
        i = rows[-1] + 1 if rows else len(self.cfg["route"])
        self.cfg["route"].insert(i, s)
        self.route_changed(select=i)
        self.steps_view.setFocus()

    def move_sel(self, d):
        rows = self.sel_rows()
        if not rows:
            return
        r = self.cfg["route"]
        lo, hi = rows[0], rows[-1]
        if d < 0 and lo > 0:
            r.insert(hi, r.pop(lo - 1))
            sel = [x - 1 for x in rows]
        elif d > 0 and hi < len(r) - 1:
            r.insert(lo, r.pop(hi + 1))
            sel = [x + 1 for x in rows]
        else:
            return
        self.route_changed()
        self._select_rows(sel)

    def _select_rows(self, rows):
        from PySide6.QtCore import QItemSelection, QItemSelectionModel
        sm = self.steps_view.selectionModel()
        selection = QItemSelection()
        for r in rows:
            selection.select(self.steps_model.index(r, 0), self.steps_model.index(r, 3))
        sm.select(selection, QItemSelectionModel.ClearAndSelect)
        if rows:
            sm.setCurrentIndex(self.steps_model.index(rows[0], 0), QItemSelectionModel.NoUpdate)
            self.steps_view.scrollTo(self.steps_model.index(rows[0], 0))

    def dup_sel(self):
        rows = self.sel_rows()
        if not rows:
            return
        items = [json.loads(json.dumps(self.cfg["route"][i])) for i in rows]
        at = rows[-1] + 1
        self.cfg["route"][at:at] = items
        self.route_changed()
        self._select_rows(list(range(at, at + len(items))))

    def del_sel(self):
        rows = self.sel_rows()
        if not rows:
            return
        for i in reversed(rows):
            del self.cfg["route"][i]
        self.route_changed(select=min(rows[0], len(self.cfg["route"]) - 1))

    def clear_route(self):
        if self.cfg["route"] and self.confirm(tr("q.clear_t"), tr("q.clear"), danger=True):
            del self.cfg["route"][:]
            self.route_changed()

    # --- сторони
    def refresh_sides(self):
        n = self.count_tables()
        self.lbl_side_home.setText(plural(n, "n.tables") if self.cfg["route"] else tr("rt.empty_short"))
        self.side_route.setText(str(n))
        self.side_route.setToolTip(tr("rt.tables_tip"))
        self.refresh_storages()
        self.refresh_library()

    # --- бібліотека маршрутів
    @staticmethod
    def pname(p):
        return (p.get("name_en") if i18n.lang() == "en" else None) or p.get("name") or "?"

    @staticmethod
    def pnote(p):
        return (p.get("note_en") if i18n.lang() == "en" else None) or p.get("note") or ""

    def autosave_route(self):
        """Зміни в кроках одразу йдуть у свій іменований маршрут. Вбудований не змінюється — на першій зміні
        створюється твоя копія, і далі зберігається в неї."""
        info = self.cfg.get("preset") or {}
        st, _ = presets.state(self.cfg)
        if st != "modified" or not info.get("id"):
            return
        self.cfg["routes"][self.cfg["route_side"]] = self.cfg["route"]
        p = presets.find(info["id"])
        if p is None:
            return
        if p.get("_builtin"):
            name = str(tr("rt.copy_name", n=self.pname(p)))
            np_ = presets.make(name, {h: self.cfg["routes"][h] for h in SIDES},
                               author=self.cfg["ui"].get("author", "").strip())
            presets.save_user(np_)
            self.cfg["preset"] = {"id": np_["id"], "name": name, "sig": presets.routes_sig(self.cfg["routes"])}
            self.add_log(tr("rt.copy_made", n=name))
            self.toast(tr("rt.copy_made", n=name))
            return
        p["routes"] = {h: json.loads(json.dumps(self.cfg["routes"][h])) for h in SIDES}
        p["tables"] = max((presets.count_tables(v) for v in p["routes"].values()), default=0)
        presets.save_user(presets.clean(p))
        info["sig"] = presets.routes_sig(self.cfg["routes"])

    def set_lib_sort(self, v):
        self.cfg["ui"]["lib_sort"] = v
        self.persist()
        self.refresh_library()

    def sorted_routes(self, allp):
        mode = self.cfg["ui"].get("lib_sort", "recent")
        if mode == "name":
            return sorted(allp, key=lambda p: str(self.pname(p)).casefold())
        if mode == "tables":
            return sorted(allp, key=lambda p: (-int(p.get("tables") or 0), str(self.pname(p)).casefold()))
        # свої — зверху, найсвіжіші першими; вбудовані — нижче
        return sorted(allp, key=lambda p: (not p.get("_builtin", False), presets.touched(p)), reverse=True)

    def refresh_route_head(self):
        if not hasattr(self, "rt_name"):
            return
        info = self.cfg.get("preset") or {}
        p = presets.find(info["id"]) if info.get("id") else None
        self.rt_name.setText(self.pname(p) if p else (tr("lib.own") if self.cfg["route"] else tr("lib.pick")))
        meta = [plural(self.count_tables(), "n.tables")]
        if p and not p.get("_builtin"):
            meta.append(tr("rt.autosave"))
        elif p:
            meta.append(tr("lib.builtin"))
        self.rt_meta.setText("   ·   ".join(str(m) for m in meta))

    def refresh_library(self):
        if not hasattr(self, "lib_list"):
            return
        self.refresh_route_head()
        allp = self.sorted_routes(presets.list_all())
        st, name = presets.state(self.cfg)
        cur = (self.cfg.get("preset") or {}).get("id")
        if st == "clean":
            name = self.pname(presets.find(self.cfg["preset"]["id"]) or {"name": name})
            self.lib_state.setText(tr("lib.st_clean", n=name))
        elif st == "modified":
            name = self.pname(presets.find(self.cfg["preset"]["id"]) or {"name": name})
            self.lib_state.setText(tr("lib.st_mod", n=name))
        else:
            self.lib_state.setText(tr("lib.st_none") if self.cfg["route"] else tr("lib.st_empty"))
        for w in self.lib_rows:
            w.hide()
            self.lib_list.removeWidget(w)
            w.deleteLater()
        self.lib_rows = []
        for p in allp:
            row = self._lib_row(p, p["id"] == cur, st)
            self.lib_list.addWidget(row)
            self.lib_rows.append(row)
        if not allp:
            e = lab(tr("lib.none"), "dim", wrap=True)
            self.lib_list.addWidget(e)
            self.lib_rows.append(e)
        stretch = QWidget()
        stretch.setSizePolicy(QSizePolicy.Preferred, QSizePolicy.Expanding)
        self.lib_list.addWidget(stretch)
        self.lib_rows.append(stretch)
        # комбо на Панелі
        cb = self.cb_preset
        cb.blockSignals(True)
        cb.clear()
        if not cur or st == "none":
            cb.addItem(tr("lib.own") if self.cfg["route"] else tr("lib.pick"), None)
        for p in allp:
            label = self.pname(p) + (f"  ·  {tr('lib.draft')}" if p.get("draft") else "")
            if p["id"] == cur and st == "modified":
                label += f"  ·  {tr('lib.modified')}"
            cb.addItem(icon("leaf", P["gold"] if p.get("draft") else P["accent"], 14), label, p["id"])
        i = cb.findData(cur) if cur and st != "none" else 0
        cb.setCurrentIndex(max(0, i))
        cb.blockSignals(False)

    def _lib_row(self, p, active, st):
        f = QFrame()
        f.setObjectName("cell")
        if active:
            f.setStyleSheet(f"QFrame#cell {{ background: {P['accent_soft']}; border: 1px solid {P['accent']}; }}")
        l = QHBoxLayout(f)
        l.setContentsMargins(14, 10, 10, 10)
        l.setSpacing(10)
        n = QLabel(str(p.get("tables", "?")))
        n.setFixedSize(34, 34)
        n.setAlignment(Qt.AlignCenter)
        n.setStyleSheet(f"QLabel {{ background: {P['gold'] if p.get('draft') else P['accent']}; color: #ffffff;"
                        f" border-radius: 10px; font-family: '{th.NUM}'; font-size: 16px; font-weight: 700; }}")
        n.setToolTip(tr("lib.tables_tip"))
        title = lab(self.pname(p), "h3")
        badges = []
        if p.get("draft"):
            badges.append(Badge(tr("lib.draft"), P["gold"], P["gold_soft"]))
        if p.get("_builtin"):
            badges.append(Badge(tr("lib.builtin"), P["blue"], P["blue_soft"]))
        else:
            badges.append(Badge(tr("lib.mine"), P["purple"], P["purple_soft"]))
        if active and st == "modified":
            badges.append(Badge(tr("lib.modified"), P["amber"], P["amber_soft"]))
        meta = [plural(int(p.get("tables") or 0), "n.tables")]
        if p.get("author"):
            meta.append(f"by {p['author']}")
        stamp = str(p.get("updated") or p.get("created") or "")
        for fmt, out in (("%Y-%m-%d %H:%M:%S", "%d.%m.%Y %H:%M"), ("%Y-%m-%d", "%d.%m.%Y")):
            try:
                meta.append(time.strftime(out, time.strptime(stamp, fmt)))
                break
            except ValueError:
                continue
        info = vbox(hbox(title, *badges, "stretch", spacing=6), lab("  ·  ".join(meta), "dim"), spacing=1)
        if self.pnote(p):
            info.addWidget(lab(self.pnote(p), "dim", wrap=True))
        if active and st != "modified":
            use = button(tr("lib.active"), "check", "ghost", None)
            use.setEnabled(False)
        else:
            use = button(tr("lib.use"), "play", "primary" if not active else "soft",
                         lambda _=False, p=p: self.choose_preset(p))
        more = button("", "list", "ghost", lambda _=False, p=p: self._lib_menu(p), tip=tr("lib.more"))
        more.setFixedWidth(36)
        l.addWidget(n, 0, Qt.AlignTop)
        l.addLayout(info, 1)
        l.addWidget(use, 0, Qt.AlignVCenter)
        l.addWidget(more, 0, Qt.AlignVCenter)
        return f

    def _lib_menu(self, p):
        from PySide6.QtGui import QCursor
        m = QMenu(self)
        a_ren = None if p.get("_builtin") else m.addAction(icon("edit", P["text"]), tr("rt.rename"))
        a_dup = m.addAction(icon("copy", P["text"]), tr("rt.duplicate"))
        a_exp = m.addAction(icon("export", P["text"]), tr("lib.export"))
        a_del = None
        if not p.get("_builtin"):
            m.addSeparator()
            a_del = m.addAction(icon("delete", P["red"]), tr("lib.delete"))
        a = m.exec(QCursor.pos())
        if a is None:
            return
        if a_ren is not None and a is a_ren:
            r = Dialog.run(self, tr("rt.rename"), tr("rt.rename.q"), [(None, tr("cancel"), "ghost"),
                                                                      (True, tr("save"), "primary")],
                           entry=self.pname(p), icon_name="edit", icon_color=P["accent"])
            if isinstance(r, str) and r.strip():
                q = presets.clean(p)
                q["name"] = r.strip()
                q.pop("name_en", None)
                presets.save_user(q)
                if (self.cfg.get("preset") or {}).get("id") == p["id"]:
                    self.cfg["preset"]["name"] = q["name"]
                    self.persist()
                self.refresh_library()
                self.toast(tr("rt.renamed", n=q["name"]))
            return
        if a is a_dup:
            name = str(tr("rt.copy_name", n=self.pname(p)))
            q = presets.make(name, p["routes"], author=p.get("author", ""), note=self.pnote(p))
            presets.save_user(q)
            self.refresh_library()
            self.toast(tr("rt.duplicated", n=name))
            return
        if a is a_exp:
            path, _ = QFileDialog.getSaveFileName(self, tr("lib.export"), f"robrun_{presets.slug(p['name'])}.json",
                                                  "JSON (*.json)")
            if path:
                save_json(path, presets.clean(p))
                self.toast(tr("lib.exported"))
        elif a_del is not None and a is a_del:
            if self.confirm(tr("lib.delete"), tr("lib.delete.q", n=p.get("name")), danger=True):
                presets.delete_user(p)
                if (self.cfg.get("preset") or {}).get("id") == p["id"]:
                    self.cfg["preset"] = None
                    self.persist()
                self.refresh_library()

    def _combo_preset(self, i):
        pid = self.cb_preset.itemData(i)
        p = presets.find(pid) if pid else None
        if p is None:
            self.refresh_library()
            return
        self.choose_preset(p)

    def choose_preset(self, p):
        if self.engine.alive or self.recorder.active:
            self.info(tr("lib.title"), tr("side.busy"), warn=True)
            self.refresh_library()
            return
        st, _ = presets.state(self.cfg)
        cur = (self.cfg.get("preset") or {}).get("id")
        if cur == p["id"] and st == "clean":
            return
        has = any(self.cfg["routes"][h] for h in SIDES) or bool(self.cfg["route"])
        if has and not (st == "clean"):
            if not self.confirm(tr("lib.use_t"), tr("lib.use_q", n=self.pname(p))):
                self.refresh_library()
                return
            path = presets.backup_routes(self.cfg)
            self.add_log(tr("lib.backup", p=path))
        presets.apply(self.cfg, p)
        self.cur_tables = {}
        self.route_changed()
        self.refresh_stats()
        self.add_log(tr("lib.applied", n=self.pname(p), t=p.get("tables")))
        self.toast(tr("lib.applied", n=self.pname(p), t=p.get("tables")))

    def save_preset(self):
        self.cfg["routes"][self.cfg["route_side"]] = self.cfg["route"]
        if not any(self.cfg["routes"][h] for h in SIDES):
            self.info(tr("lib.save"), tr("side.no_base"), warn=True)
            return
        t = self.count_tables()
        st, name = presets.state(self.cfg)
        default = name if st != "none" and name and not (presets.find(self.cfg["preset"]["id"]) or {}).get(
            "_builtin") else plural(t, "n.tables")
        r = Dialog.run(self, tr("lib.save"), tr("lib.save.q"), [(None, tr("cancel"), "ghost"),
                                                                (True, tr("save"), "primary")],
                       entry=default, icon_name="save", icon_color=P["accent"])
        if not isinstance(r, str) or not r.strip():
            return
        nm = r.strip()
        same = next((x for x in presets.list_all() if not x["_builtin"] and x.get("name") == nm), None)
        # інші сторони: якщо порожні — повернути з активної
        p = presets.make(nm, self.cfg["routes"], author=self.cfg["ui"].get("author", "").strip(),
                         base=self.cfg["route_side"])
        if same:
            if not self.confirm(tr("lib.save"), tr("lib.overwrite", n=nm)):
                return
            p["id"], p["created"] = same["id"], same.get("created", p["created"])
        presets.save_user(p)
        presets.apply(self.cfg, p)
        self.route_changed()
        self.add_log(tr("lib.saved", n=nm))
        self.toast(tr("lib.saved", n=nm))

    def set_side(self, h):
        if h == self.cfg["route_side"]:
            return
        if self.engine.alive or self.recorder.active:
            self.refresh_sides()
            self.info(tr("side.title"), tr("side.busy"), warn=True)
            return
        self.cfg["routes"][self.cfg["route_side"]] = self.cfg["route"]
        self.cfg["route_side"] = h
        link_routes(self.cfg)
        self.cur_tables = {}
        self.route_changed()
        self.refresh_stats()
        self.add_log(tr("side.switched", h=h))

    def generate_sides(self):
        base = self.cfg["route_side"]
        if not self.cfg["route"]:
            self.info(tr("side.gen.t"), tr("side.no_base"), warn=True)
            return
        others = [h for h in SIDES if h != base]
        busy = [h for h in others if self.cfg["routes"][h]]
        text = tr("side.gen.q", o=", ".join(others), h=base) + \
            (tr("side.gen.warn", l=", ".join(busy)) if busy else "")
        if not self.confirm(tr("side.gen.t"), text, danger=bool(busy)):
            return
        bi = SIDES.index(base)
        for h in others:
            self.cfg["routes"][h] = rotate_route(self.cfg["route"], (SIDES.index(h) - bi) % 4)
        self.persist()
        self.refresh_sides()
        self.add_log(tr("side.gen.done", l=", ".join(others), h=base))
        self.toast(tr("side.gen.done", l=", ".join(others), h=base))

    def mirror_side(self):
        h = self.cfg["route_side"]
        if not self.cfg["route"]:
            self.info(tr("side.mirror.t"), tr("side.no_base"), warn=True)
            return
        if not self.confirm(tr("side.mirror.t"), tr("side.mirror.q", h=h)):
            return
        self.set_route(mirror_route(self.cfg["route"]))
        self.route_changed()
        self.add_log(tr("side.mirror.done", h=h))
        self.toast(tr("side.mirror.done", h=h))

    def _new_route_name(self):
        names = {str(self.pname(p)) for p in presets.list_all()}
        n = 1
        while str(tr("rt.new.default", n=n)) in names:
            n += 1
        return str(tr("rt.new.default", n=n))

    def _create_route(self, name):
        """Новий порожній іменований маршрут (усі 4 сторони порожні) і зробити його активним."""
        if self.cfg["route"] and presets.state(self.cfg)[0] == "none":
            self.add_log(tr("lib.backup", p=presets.backup_routes(self.cfg)))
        p = presets.make(name, {h: [] for h in SIDES}, author=self.cfg["ui"].get("author", "").strip())
        presets.save_user(p)
        presets.apply(self.cfg, p)
        self.cur_tables = {}
        self.route_changed()
        self.add_log(tr("rt.created", n=name))
        return p

    def new_route(self):
        if self.recorder.active or self.engine.alive:
            self.info(tr("rt.new"), tr("side.busy"), warn=True)
            return
        r = Dialog.run(self, tr("rt.new"), tr("rt.new.q"), [(None, tr("cancel"), "ghost"),
                                                            (True, tr("rt.new"), "primary")],
                       entry=self._new_route_name(), icon_name="add", icon_color=P["accent"])
        if isinstance(r, str) and r.strip():
            self._create_route(r.strip())
            self.toast(tr("rt.created", n=r.strip()))

    # --- запис
    def record(self):
        if self.recorder.active or self.engine.alive:
            return
        d = Dialog(self, tr("rec.title"), tr("rt.rec.q", h=self.cfg["route_side"]),
                   [(None, tr("cancel"), "ghost"), ("append", tr("rt.rec.append"), "soft"),
                    ("new", tr("rt.rec.new"), "primary")],
                   entry=self._new_route_name(), icon_name="record", icon_color=P["red"])
        d.exec()
        if d.clicked == "new":
            name = (d.result_value or "").strip() or self._new_route_name()
            self._create_route(name)
        elif d.clicked != "append":
            return
        self._rec_count(5)

    def _rec_count(self, n):
        if n > 0:
            self.btn_rec.setText(tr("rec.in", n=n))
            self.btn_rec.setEnabled(False)
            QTimer.singleShot(1000, lambda: self._rec_count(n - 1))
            return
        self.btn_rec.setText(tr("rec.on"))
        self.btn_rec.setEnabled(True)
        self.recorder.start(self.count_tables())
        self.add_log(tr("rec.started"))

    def read_compass(self, vision=None):
        """(градуси з компаса через OCR або None, найближча буква за знімком або None)."""
        v = vision or Vision(self.cfg["vision"], lambda m: None)
        deg = None
        try:
            if getattr(self, "_ocr", None) is None:
                from bagscan import Ocr
                self._ocr = Ocr()
            if self._ocr.ok and v.enabled:
                import smartvision as sv
                img = v.grab_bgr(None)[0]
                x0, y0, x1, y1 = sv.frac_box(img.shape, sv.COMPASS_REGION)
                deg, _ = sv.parse_heading(self._ocr.words(img[y0:y1, x0:x1]), x1 - x0)
        except Exception as e:  # noqa: BLE001
            print("compass ocr:", e)
        best = v.nearest_heading() if v.enabled else None
        return deg, best

    def rec_align(self):
        deg, best = self.read_compass()
        s = {"type": "align"}
        if deg is not None:
            near = min(SIDES, key=lambda h: abs(engine.COMPASS[h] - deg) if abs(engine.COMPASS[h] - deg) <= 180
                       else 360 - abs(engine.COMPASS[h] - deg))
            dist = abs((deg - engine.COMPASS[near] + 180) % 360 - 180)
            if dist <= 6 and best and best[0] == near:
                s["heading"] = near          # біля букви — вирівнювати по знімку букви (найточніше)
            else:
                engine.set_align(s, round(deg) % 360)
        elif best:
            s["heading"] = best[0]
        else:
            self.add_log(tr("rec.no_compass"))
            return
        self.cfg["route"].append(s)
        self.route_changed(select=len(self.cfg["route"]) - 1)
        self.add_log("+ " + step_text(s))

    def import_route(self):
        p, _ = QFileDialog.getOpenFileName(self, tr("a.import"), "", "JSON (*.json)")
        if not p:
            return
        data = load_json(p, {})
        if presets.valid(data):
            np_ = presets.import_file(p)
            self.refresh_library()
            self.toast(tr("lib.imported", n=np_.get("name")))
            if self.confirm(tr("lib.use_t"), tr("lib.import_use", n=np_.get("name"))):
                self.choose_preset(presets.find(np_["id"]) or np_)
            return
        if not isinstance(data.get("route"), list):
            self.info(tr("a.import"), tr("import.bad"), warn=True)
            return
        self.set_route(data["route"])
        if isinstance(data.get("deposit"), list):
            self.cfg["deposit"] = data["deposit"]
        fix_deposit_slots(self.cfg)
        self.set_route(self.cfg["route"])
        self.set_dep_text()
        self.route_changed()

    def export_route(self):
        p, _ = QFileDialog.getSaveFileName(self, tr("a.export"), f"robrun_route_{self.cfg['route_side']}.json",
                                           "JSON (*.json)")
        if p:
            save_json(p, {"route": self.cfg["route"], "deposit": self.cfg["deposit"],
                          "side": self.cfg["route_side"]})
            self.toast(tr("saved"))

    # ================================================================== Налаштування
    @staticmethod
    def fmt_date(d):
        try:
            return time.strftime("%d.%m.%Y", time.strptime(d, "%Y-%m-%d"))
        except (TypeError, ValueError):
            return str(d)

    # ================================================================== Довідка
    def build_help(self, page):
        l = QVBoxLayout(page)
        l.setContentsMargins(0, 0, 0, 0)
        sc = QScrollArea()
        sc.setWidgetResizable(True)
        sc.setFrameShape(QFrame.NoFrame)
        sc.verticalScrollBar().setSingleStep(24)
        body = QWidget()
        body.setObjectName("scrollBody")
        row = QHBoxLayout(body)
        row.setContentsMargins(0, 0, 8, 8)
        row.setSpacing(16)
        sc.setWidget(body)
        l.addWidget(sc)
        cols = [QVBoxLayout(), QVBoxLayout()]
        for c in cols:
            c.setSpacing(16)
            row.addLayout(c, 1)

        start = Card(tr("help.start"), "flag", pad=22, spacing=12)
        for i in range(1, 6):
            num_l = QLabel(str(i))
            num_l.setFixedSize(28, 28)
            num_l.setAlignment(Qt.AlignCenter)
            num_l.setStyleSheet(f"QLabel {{ background: {P['accent_soft']}; color: {P['accent']}; border-radius: 14px;"
                                f" font-family: '{th.NUM}'; font-size: 14px; font-weight: 700; }}")
            start.add(hbox(num_l, vbox(lab(tr(f"help.s{i}"), "h3"), lab(tr(f"help.s{i}.t"), "muted", wrap=True),
                                       spacing=2), spacing=12))
        cols[0].addWidget(start)

        keys = Card(tr("help.keys"), "keyboard", pad=22, spacing=8)
        for k, t in (("F6", "help.k.f6"), ("F10", "help.k.f10"), ("F5", "k.f5"), ("F8", "k.f8"), ("F9", "k.f9"),
                     ("F7", "k.f7"), ("F12", "k.f12"), ("Ctrl+1…6", "help.k.pages"), ("Del", "help.k.del")):
            kl = lab(k, "kbd")
            kl.setMinimumWidth(70)
            kl.setAlignment(Qt.AlignCenter)
            keys.add(hbox(kl, lab(tr(t), "body"), "stretch", spacing=12))
        cols[0].addWidget(keys)

        faq = Card(tr("help.faq"), "info", pad=22, spacing=6)
        for i in range(1, 11):
            if i > 1:
                faq.add(hline())
            faq.add(lab(tr(f"help.q{i}"), "h3", wrap=True))
            faq.add(lab(tr(f"help.a{i}"), "muted", wrap=True))
        cols[1].addWidget(faq)

        about = Card(pad=22, spacing=10)
        logo = QLabel()
        pm = th.app_icon_pixmap(112)
        pm.setDevicePixelRatio(2)
        logo.setPixmap(pm)
        sign = QLabel(f"{APP_SIGN}")
        sign.setFont(num_font(22, 600))
        sign.setStyleSheet(f"color: {P['accent']};")
        about.add(hbox(logo, vbox(lab(APP_NAME, "h2"), sign,
                                  lab(f"{tr('version', v=APP_VERSION)}  ·  {tr('about.built', d=self.fmt_date(APP_BUILT))}",
                                      "dim"), spacing=0), "stretch", spacing=16))
        about.add(lab(tr("help.about"), "muted", wrap=True))
        about.add(hbox(button(tr("share.btn"), "globe", "soft", self.share_help),
                       button(tr("about.open"), "folder", "soft", lambda: self.open_data()),
                       button(tr("about.logs"), "file", "ghost", lambda: self.open_data("logs")), "stretch",
                       spacing=8))
        cols[1].addWidget(about)
        for c in cols:
            c.addStretch(1)

    def build_settings(self, page):
        l = QVBoxLayout(page)
        l.setContentsMargins(0, 0, 0, 0)
        sc = QScrollArea()
        sc.setWidgetResizable(True)
        sc.setFrameShape(QFrame.NoFrame)
        sc.verticalScrollBar().setSingleStep(24)
        body = QWidget()
        body.setObjectName("scrollBody")
        grid = QHBoxLayout(body)
        grid.setContentsMargins(0, 0, 8, 8)
        grid.setSpacing(16)
        sc.setWidget(body)
        l.addWidget(sc)
        cols = [QVBoxLayout(), QVBoxLayout()]
        for c in cols:
            c.setSpacing(16)
            grid.addLayout(c, 1)
        self.inputs = {}

        def section(col, title, ic):
            c = Card(title, ic, pad=20, spacing=2)
            cols[col].addWidget(c)
            return c

        def entry(card, sec, key, label, typ, hint=""):
            e = QLineEdit(num(self.cfg[sec].get(key, "")))
            e.setFixedWidth(120)
            e.setAlignment(Qt.AlignCenter)
            e.editingFinished.connect(lambda e=e, sec=sec, key=key, typ=typ: self.save_field(e, sec, key, typ))
            self.inputs[(sec, key)] = e
            card.add(Field(tr(label), tr(hint) if hint else "", e))

        def switch(card, sec, key, label, hint=""):
            s = Switch(bool(self.cfg[sec].get(key, True)))
            s.toggled.connect(lambda v, sec=sec, key=key: self.save_value(sec, key, bool(v)))
            card.add(Field(tr(label), tr(hint) if hint else "", s))

        c = section(0, tr("sec.cycle"), "repeat")
        entry(c, "settings", "grow_wait_min", "f.grow", float, "f.grow.h")
        entry(c, "settings", "retry_min", "f.retry", float, "f.retry.h")
        entry(c, "settings", "start_delay", "f.delay", float, "f.delay.h")
        switch(c, "settings", "focus_guard", "f.focus", "f.focus.h")

        c = section(0, tr("sec.smart"), "eye")
        c.add(lab(tr("rf.h2"), "dim", wrap=True))
        self.storages_lab = lab("", "body", wrap=True)
        c.add(self.storages_lab)
        entry(c, "smart", "confirm_min", "f.confirm", float, "f.confirm.h")
        c.add(hbox(button(tr("btn.rf_reset"), "refresh", "ghost", self.reset_smart), "stretch", spacing=8,
                   margins=(0, 8, 0, 0)))
        self.refresh_storages()

        c = section(1, tr("sec.prices"), "money")
        entry(c, "prices", "green", "f.green", float, "f.green.h")
        entry(c, "prices", "purple", "f.purple", float, "f.purple.h")
        entry(c, "prices", "gold", "f.gold", float, "f.gold.h")
        switch(c, "prices", "learn", "f.learn", "f.learn.h")

        c = section(0, tr("sec.harvest"), "leaf")
        entry(c, "harvest", "key", "f.key", str)
        mode = Segmented(["press", "hold"], [tr("mode.press"), tr("mode.hold")],
                         self.cfg["harvest"].get("mode", "press"))
        mode.changed.connect(lambda v: self.save_value("harvest", "mode", v))
        c.add(Field(tr("f.mode"), tr("f.mode.h"), mode))
        entry(c, "harvest", "duration", "f.dur", float)
        entry(c, "harvest", "pickup_presses", "f.pickup", int, "f.pickup.h")
        switch(c, "harvest", "check_not_ready", "f.notready", "f.notready.h")

        c = section(1, tr("sec.safe"), "lock")
        for label, first in (("f.open", True), ("f.close", False)):
            e = QLineEdit(self.dep_key(first))
            e.setFixedWidth(120)
            e.setAlignment(Qt.AlignCenter)
            e.editingFinished.connect(lambda e=e, first=first: self.save_dep_key(e, first))
            c.add(Field(tr(label), "", e))
        c.add(Field(tr("f.test"), tr("f.test.h"), button(tr("btn.test"), "bag", "soft", self.test_safe)))
        self.btn_dep = button(tr("btn.record"), "mouse", "soft", self.record_deposit)
        c.add(Field(tr("f.slots"), tr("f.slots.h"), self.btn_dep))
        entry(c, "settings", "storage_pitch", "f.pitch", float, "f.pitch.h")
        switch(c, "settings", "debug_shots", "f.debug", "f.debug.h")

        c = section(0, tr("sec.vision"), "camera")
        self.tpl_rows = {}
        for k in ("harvest_prompt", "not_ready", "harvest_bag", "compass_N", "compass_E", "compass_S", "compass_W"):
            label = tr("tpl.compass", h=k[-1]) if k.startswith("compass") else tr("tpl." + k)
            st = QLabel()
            st.setFixedSize(26, 26)
            st.setAlignment(Qt.AlignCenter)
            snip = button(tr("btn.snip"), "camera", "soft", lambda _=False, k=k: self.snip(k))
            pick = button("", "folder", "ghost", lambda _=False, k=k: self.pick_template(k), tip=tr("tpl.pick"))
            pick.setFixedWidth(38)
            c.add(hbox(st, lab(label, "body"), "stretch", snip, pick, spacing=10, margins=(0, 4, 0, 4)))
            self.tpl_rows[k] = st
        self.refresh_tpl_status()

        c = section(1, tr("sec.camera"), "compass")
        entry(c, "settings", "px_per_90deg", "f.px90", float, "f.px90.h")
        entry(c, "vision", "threshold", "f.thr", float, "f.thr.h")
        c.add(hbox(button(tr("btn.compass"), "compass", "soft", self.test_compass),
                   button(tr("btn.turn500"), "rotate", "soft", self.calibrate), "stretch", spacing=8,
                   margins=(0, 8, 0, 0)))

        c = section(1, tr("sec.data"), "file")
        c.add(Field(tr("bk.save"), tr("bk.save.h"), button(tr("bk.save.btn"), "save", "soft", self.save_backup)))
        c.add(Field(tr("bk.restore"), tr("bk.restore.h"),
                    button(tr("bk.restore.btn"), "import", "soft", self.restore_stats)))
        c.add(Field(tr("hist.csv.l"), tr("hist.csv.h"), button(tr("hist.csv"), "export", "soft", self.export_csv)))
        c.add(Field(tr("reset.t"), tr("reset.h"), button(tr("reset.btn"), "delete", "danger", self.reset_stats)))

        c = section(1, tr("sec.about"), "info")
        c.add(Field(APP_NAME, f"{tr('version', v=APP_VERSION)}  ·  {tr('about.built', d=self.fmt_date(APP_BUILT))}"))
        self.upd_status = lab(self.upd_text(), "dim", wrap=True)
        self.btn_upd = button(tr("upd.check"), "refresh", "soft", lambda: self.check_updates(auto=False))
        c.add(Field(tr("upd.t"), "", self.btn_upd))
        c.add(self.upd_status)
        switch(c, "update", "auto", "upd.auto", "upd.auto.h")
        c.add(Field(tr("about.author"), tr("about.author.h"), lab(f"{APP_AUTHOR} <3", "h3")))
        ea = QLineEdit(self.cfg["ui"].get("author", ""))
        ea.setFixedWidth(160)
        ea.setPlaceholderText(tr("about.me.ph"))
        ea.editingFinished.connect(lambda ea=ea: self.save_value("ui", "author", ea.text().strip()))
        c.add(Field(tr("about.me"), tr("about.me.h"), ea))
        c.add(Field(tr("share.t"), tr("share.h"), button(tr("share.btn"), "globe", "soft", self.share_help)))
        c.add(Field(tr("about.data"), DATA, button(tr("about.open"), "folder", "soft", lambda: self.open_data())))
        c.add(Field(tr("about.logs"), tr("about.logs.h"),
                    button(tr("about.open"), "file", "soft", lambda: self.open_data("logs"))))

        c = section(0, tr("sec.adv"), "keyboard")
        c.add(lab(tr("adv.h"), "dim", wrap=True))
        self.txt_dep = QPlainTextEdit()
        self.txt_dep.setObjectName("code")
        self.txt_dep.setFixedHeight(170)
        self.set_dep_text()
        self.dep_err = lab("", "dim", wrap=True)
        c.add(self.txt_dep)
        c.add(hbox(self.dep_err, "stretch", button(tr("apply"), "check", "soft", self.save_dep_json),
                   margins=(0, 6, 0, 0)))
        for col in cols:
            col.addStretch(1)

    def save_value(self, sec, key, v):
        self.cfg[sec][key] = v
        self.persist()
        self.flash_saved()

    def _mark(self, e, bad, raw=""):
        if bool(e.property("bad")) == bad:
            return
        e.setProperty("bad", bad)
        e.style().unpolish(e)
        e.style().polish(e)
        e.setToolTip(tr("bad_value", v=repr(raw)) if bad else "")

    def save_field(self, e, sec, key, typ):
        raw = e.text().strip()
        try:
            if typ is str:
                if not raw:
                    raise ValueError
                v = raw.lower()
            elif typ is int:
                v = int(float(raw.replace(",", ".")))
                if v < 0:
                    raise ValueError
            else:
                v = float(raw.replace(",", "."))
                if v < 0:
                    raise ValueError
        except ValueError:
            self._mark(e, True, raw)
            return
        self._mark(e, False)
        if self.cfg[sec].get(key) != v:
            self.save_value(sec, key, v)
            if sec == "prices":
                self.refresh_stats()
            if sec in ("harvest", "settings"):
                self.refresh_route()

    def dep_key(self, first):
        presses = [d for d in self.cfg.get("deposit", []) if d.get("type") == "press"]
        if not presses:
            return "e" if first else "escape"
        return presses[0]["key"] if first else presses[-1]["key"]

    def save_dep_key(self, e, first):
        k = e.text().strip().lower()
        presses = [d for d in self.cfg.get("deposit", []) if d.get("type") == "press"]
        if not k or not presses:
            return
        target = presses[0] if first else presses[-1]
        if target.get("key") != k:
            target["key"] = k
            self.set_dep_text()
            self.persist()
            self.flash_saved()

    def set_dep_text(self):
        if hasattr(self, "txt_dep"):
            self.txt_dep.setPlainText(json.dumps(self.cfg["deposit"], ensure_ascii=False, indent=1))

    def save_dep_json(self):
        try:
            dep = json.loads(self.txt_dep.toPlainText())
            if not isinstance(dep, list) or not all(isinstance(d, dict) and "type" in d for d in dep):
                raise ValueError("list of steps expected")
        except (json.JSONDecodeError, ValueError) as e:
            self.dep_err.setText(tr("dep.bad_json", e=e))
            self.dep_err.setStyleSheet(f"color: {P['red']};")
            return
        self.dep_err.setText("")
        self.cfg["deposit"] = dep
        self.persist()
        self.flash_saved()

    @staticmethod
    def open_data(sub=None):
        try:
            p = os.path.join(DATA, sub) if sub else DATA
            os.makedirs(p, exist_ok=True)
            os.startfile(p)
        except OSError:
            pass

    @staticmethod
    def tpl_path(p):
        return p if os.path.isabs(p) else os.path.join(BASE, p)

    def refresh_tpl_status(self):
        self.refresh_onboard()
        for k, st in self.tpl_rows.items():
            v = self.cfg["vision"]["templates"].get(k, "")
            ok = bool(v) and os.path.exists(self.tpl_path(v))
            st.setPixmap(icon("check" if ok else "warn", P["accent"] if ok else P["amber"], 14).pixmap(14, 14))
            st.setStyleSheet(f"QLabel {{ background: {P['accent_soft'] if ok else P['amber_soft']};"
                             f" border-radius: 13px; }}")
            st.setToolTip(v or tr("tpl.missing"))

    def pick_template(self, k):
        p, _ = QFileDialog.getOpenFileName(self, tr("tpl.pick"), "", "PNG (*.png)")
        if p:
            self.cfg["vision"]["templates"][k] = p
            self.persist()
            self.refresh_tpl_status()

    def snip(self, key):
        hint = tr("snip.compass") if key.startswith("compass") else tr("snip." + key)
        if not self.confirm(tr("snip.t"), f"{hint}\n\n{tr('snip.after')}"):
            return
        self.showMinimized()
        QTimer.singleShot(3000, lambda: self._snip_grab(key))

    def _snip_grab(self, key):
        import mss
        import numpy as np
        with (mss.MSS() if hasattr(mss, "MSS") else mss.mss()) as sct:
            mon = sct.monitors[1]
            img = np.ascontiguousarray(np.array(sct.grab(mon))[:, :, :3])
        self._snip = SnipOverlay(img, mon, lambda crop, w: self._snip_done(key, crop, w))

    def _snip_done(self, key, crop, width):
        import cv2
        self.showNormal()
        if crop is None or crop.size == 0:
            return
        rel = f"templates/{key}.png"
        path = self.tpl_path(rel)
        os.makedirs(os.path.dirname(path), exist_ok=True)
        cv2.imencode(".png", crop)[1].tofile(path)
        self.cfg["vision"]["templates"][key] = rel
        self.cfg["vision"].setdefault("template_width", {})[key] = width
        if key == "harvest_bag":
            self.cfg["vision"].pop("bag_scale", None)
        self.persist()
        self.refresh_tpl_status()
        self.add_log(tr("snip.saved", k=key, w=crop.shape[1], h=crop.shape[0]))
        self.toast(tr("snip.toast"))

    def test_compass(self):
        if not self.confirm(tr("compass.t"), tr("snip.after")):
            return

        def go():
            time.sleep(3)
            v = Vision(self.cfg["vision"], lambda m: None)
            res = []
            for h in SIDES:
                off, sc = v.compass_offset(h)
                res.append(tr("compass.seen", h=h, o=off) if off is not None else tr("compass.none", h=h, s=sc))
            deg, _ = self.read_compass(v)
            res.append(tr("compass.deg", d=f"{deg:.0f}°") if deg is not None else tr("compass.deg_none"))
            self.events.put(("log", tr("compass.res", r=" · ".join(res))))
        threading.Thread(target=go, daemon=True).start()

    # --- розумний режим
    def set_mode(self, v):
        if v == self.cfg.get("mode", "route"):
            return
        if self.engine.alive:
            self.seg_mode.set(self.cfg.get("mode", "route"))
            self.info(tr("mode.t"), tr("mode.busy"), warn=True)
            return
        self.cfg["mode"] = v
        self.persist()
        self.cur_tables = {}
        self.apply_mode_ui()
        self.render_chips()
        self.refresh_onboard()
        self.add_log(tr("mode.set", m=tr("mode." + v)))

    def apply_mode_ui(self):
        smart_on = self.cfg.get("mode") == "smart"
        self.route_row.setVisible(True)
        self.smart_row.setVisible(smart_on)
        self.seg_mode.set(self.cfg.get("mode", "route"))
        if hasattr(self, "side_route"):
            self.side_route.setText(str(self.count_tables()))

    def reset_smart(self):
        if not self.confirm(tr("rf.reset.t"), tr("rf.reset.q")):
            return
        try:
            os.remove(os.path.join(DATA, "smart_state.json"))
        except OSError:
            pass
        for k in ("mouse_per_deg", "view_deg_per_px", "tables", "storages", "map", "others", "survey_req", "side"):
            self.cfg["smart"].pop(k, None)
        tdir = os.path.join(DATA, "templates")
        for f in (os.listdir(tdir) if os.path.isdir(tdir) else []):
            if f.startswith("home_") and f.endswith(".png"):  # «фото місця» біля сховищ
                try:
                    os.remove(os.path.join(tdir, f))
                except OSError:
                    pass
        self.persist()
        self.render_chips()
        self.refresh_storages()
        self.toast(tr("smart.reset.done"))

    def test_vision(self):
        if not self.confirm(tr("vis.t"), tr("snip.after")):
            return

        def go():
            time.sleep(3)
            try:
                import cv2
                import smartvision as sv
                from bagscan import Ocr
                v = Vision(self.cfg["vision"], lambda m: None)
                img = v.grab_bgr(None)[0]
                ocr = Ocr()
                ms = sv.MarkerFinder().find(img)
                x0, y0, x1, y1 = sv.frac_box(img.shape, sv.COMPASS_REGION)
                hd = sv.parse_heading(ocr.words(img[y0:y1, x0:x1]), x1 - x0)[0] if ocr.ok else None
                mx0, my0, mx1, my1 = sv.frac_box(img.shape, sv.MENU_REGION)
                menu = sv.parse_menu(ocr.words(img[my0:my1, mx0:mx1]))[0] if ocr.ok else None
                pic = sv.draw(img, ms, hd, menu)
                os.makedirs(os.path.join(DATA, "debug"), exist_ok=True)
                path = os.path.join(DATA, "debug", "vision_test.jpg")
                ok, buf = cv2.imencode(".jpg", cv2.resize(pic, None, fx=0.5, fy=0.5), [cv2.IMWRITE_JPEG_QUALITY, 82])
                if ok:
                    buf.tofile(path)
                ready = sum(1 for m in ms if m["ready"])
                msg = tr("vis.res", r=ready, g=len(ms) - ready,
                         h=f"{hd:.0f}°" if hd is not None else tr("vis.no_hd"),
                         m=tr("vis.menu_" + menu) if menu else "—")
                self.events.put(("log", msg))
                self.events.put(("vision_test", path, msg))
            except Exception as e:
                self.events.put(("log", tr("vis.err", e=repr(e))))
        threading.Thread(target=go, daemon=True).start()

    def show_vision(self, path, msg):
        from PySide6.QtGui import QPixmap
        Dialog.run(self, tr("vis.t"), msg + "\n\n" + tr("vis.legend"), [(True, tr("ok"), "primary")],
                   icon_name="eye", image=QPixmap(path))

    def test_safe(self):
        if not self.confirm(tr("safe.t"), tr("safe.after")):
            return

        def go():
            time.sleep(3)
            try:
                from bagscan import BagScanner, Digits, Ocr, summarize
                eng = Engine(self.events)
                eng.cfg = json.loads(json.dumps(self.cfg))
                eng.running.set()
                eng.vision = Vision(eng.cfg["vision"], lambda m: None)
                eng.scanner = BagScanner(Ocr(), Digits(os.path.join(DATA, "templates", "digits.npz")))
                head = eng._read_header(tries=1)
                bags = eng._bag_scan()
                eng._debug_shot("test")
                eng.scanner.digits.save()
                if bags or head["safe"] is not None or head["bag"] is not None:
                    self.events.put(("cfg_set", "ui", "safe_tested", True))
                s = summarize(bags, self.cfg["prices"])
                unread = sum(1 for b in bags if b["count"] is None)
                m = head["safe"] if head["safe"] is not None else head["bag"]
                msg = tr("safe.res", n=len(bags), gr=s["green"], p=s["purple"], g=s["gold"], v=money(s["value"]),
                         m=money(m) if m is not None else tr("safe.no_money"))
                self.events.put(("log", msg + (tr("safe.unread", n=unread) if unread else "")))
            except Exception as e:
                self.events.put(("log", tr("safe.err", e=repr(e))))
        threading.Thread(target=go, daemon=True).start()

    def calibrate(self):
        if not self.confirm(tr("turn.t"), tr("turn.text")):
            return

        def go():
            time.sleep(5)
            for _ in range(25):
                di.moveRel(20, 0, relative=True)
                time.sleep(0.01)
        threading.Thread(target=go, daemon=True).start()

    def record_deposit(self):
        if self.recorder.active or self.engine.alive:
            return
        if not self.confirm(tr("slots.t"), tr("slots.text")):
            return
        self.btn_dep.setText("5…")
        self.btn_dep.setEnabled(False)

        def go():
            self.btn_dep.setText("F7 / F12")
            self.btn_dep.setEnabled(True)
            self.recorder.next_mode = "deposit"
            self.recorder.start()
            self.add_log(tr("slots.started"))
        QTimer.singleShot(5000, go)

    def finish_deposit_rec(self, slots):
        self.btn_dep.setText(tr("btn.record"))
        if not slots:
            self.add_log(tr("slots.none"))
            return
        dep = [{"type": "press", "key": self.dep_key(True), "times": 1, "gap": 1.2}] + slots
        dep += [{"type": "stash_bags", "key": "g"}, {"type": "wait", "sec": 0.3},
                {"type": "press", "key": self.dep_key(False), "times": 1, "gap": 0.8}]
        self.cfg["deposit"] = dep
        self.set_dep_text()
        self.persist()
        self.add_log(tr("slots.done", n=len(slots)))

    # ================================================================== експорт / скидання
    def export_csv(self):
        p, _ = QFileDialog.getSaveFileName(self, "CSV", "robrun_farm_stats.csv", "CSV (*.csv)")
        if not p:
            return
        with open(p, "w", newline="", encoding="utf-8-sig") as f:
            w = csv.writer(f, delimiter=";")
            w.writerow(tr("csv.head"))
            for i, c in enumerate(self.stats["cycles"], 1):
                w.writerow([i, time.strftime("%Y-%m-%d %H:%M", time.localtime(c["start"])),
                            time.strftime("%Y-%m-%d %H:%M", time.localtime(c["end"])), c.get("harvested", 0),
                            c.get("not_ready", 0), c.get("missed", c.get("skipped", 0)), c.get("green", ""),
                            c.get("purple", ""), c.get("gold", ""), c.get("money", ""),
                            tr("yes") if c.get("money_exact") else tr("no"), c.get("side", "")])
        self.add_log(tr("csv.saved", p=p))
        self.toast(tr("saved"))

    def reset_tables(self):
        """Стерти історію і таймери столів (гроші, мішки, заходи — залишаються)."""
        if self.engine.alive:
            self.info(tr("tp.reset.t"), tr("side.busy"), warn=True)
            return
        if not self.confirm(tr("tp.reset.t"), tr("tp.reset.q"), danger=True):
            return
        self.add_log(tr("lib.backup", p=self.backup_stats("before-table-reset")))
        for c in self.stats.get("cycles", []):
            for k in ("tables", "tt", "seek"):
                c.pop(k, None)
        self.stats["tables"] = {}
        save_json(STATS_PATH, self.stats)
        self.engine.last_ok.clear()
        try:
            os.remove(os.path.join(DATA, "smart_state.json"))
        except OSError:
            pass
        self.cur_tables = {}
        self.render_chips()
        self.refresh_stats()
        self.toast(tr("tp.reset.done"))
        self.add_log(tr("tp.reset.done"))

    def backup_stats(self, reason="manual"):
        d = os.path.join(DATA, "backups")
        os.makedirs(d, exist_ok=True)
        p = os.path.join(d, f"stats_{time.strftime('%Y-%m-%d_%H-%M-%S')}_{reason}.json")
        save_json(p, self.stats)
        old = sorted(f for f in os.listdir(d) if f.startswith("stats_") and f.endswith(".json"))
        for f in old[:-30]:
            try:
                os.remove(os.path.join(d, f))
            except OSError:
                pass
        return p

    def save_backup(self):
        p = self.backup_stats("manual")
        self.add_log(tr("bk.saved", p=p))
        self.toast(tr("bk.toast"))

    def reset_stats(self):
        n = len(self.stats["cycles"])
        if not n:
            self.info(tr("reset.t"), tr("reset.empty"))
            return
        word = str(tr("reset.word"))
        r = Dialog.run(self, tr("reset.t"), tr("reset.q2", n=n, w=word),
                       [(None, tr("cancel"), "ghost"), (True, tr("reset.btn"), "danger")], entry="",
                       icon_name="warn", icon_color=P["red"], require=word, placeholder=word)
        if not isinstance(r, str) or r.strip().casefold() != word.casefold():
            return
        p = self.backup_stats("reset")
        self.stats = {"cycles": [], "tables": {}}
        save_json(STATS_PATH, self.stats)
        self.refresh_stats()
        self.add_log(tr("reset.log", n=n, p=p))
        self.toast(tr("reset.done"))

    def restore_stats(self):
        d = os.path.join(DATA, "backups")
        os.makedirs(d, exist_ok=True)
        p, _ = QFileDialog.getOpenFileName(self, tr("bk.restore"), d, "JSON (*.json)")
        if not p:
            return
        data = load_json(p, None)
        if not isinstance(data, dict) or not isinstance(data.get("cycles"), list):
            self.info(tr("bk.restore"), tr("bk.bad"), warn=True)
            return
        if not self.confirm(tr("bk.restore"), tr("bk.q", n=len(data["cycles"]), c=len(self.stats["cycles"])),
                            danger=True):
            return
        self.backup_stats("before-restore")
        self.stats = data
        save_json(STATS_PATH, self.stats)
        self.refresh_stats()
        self.add_log(tr("bk.restored", n=len(data["cycles"])))
        self.toast(tr("bk.restored", n=len(data["cycles"])))

    def runs_menu(self, pos):
        idx = self.runs_view.indexAt(pos)
        if not idx.isValid():
            return
        c = self.runs_model.rows[idx.row()]
        n = self.runs_model.index_of.get(id(c), "?")
        m = QMenu(self)
        a_del = m.addAction(icon("delete", P["red"]), tr("runs.del", n=n))
        if m.exec(self.runs_view.viewport().mapToGlobal(pos)) != a_del:
            return
        when = time.strftime("%d.%m %H:%M", time.localtime(c["start"]))
        if not self.confirm(tr("runs.del.t"), tr("runs.del.q", n=n, t=when), danger=True):
            return
        self.backup_stats("delete")
        self.stats["cycles"] = [x for x in self.stats["cycles"] if x is not c]
        save_json(STATS_PATH, self.stats)
        self.refresh_stats()
        self.toast(tr("runs.deleted", n=n))

    def share_help(self):
        self.info(tr("share.t"), tr("share.text"))

    # ================================================================== керування
    def toggle(self):
        if self.recorder.active:
            return
        if not self.engine.alive:
            if self.cfg.get("mode") != "smart" and not self.cfg["route"]:
                if any(self.cfg["routes"].values()):
                    self.info(tr("no_route.t"), tr("side.empty_run", h=self.cfg["route_side"]), warn=True)
                else:
                    self.info(tr("no_route.t"), tr("no_route"), warn=True)
                self.show_page("route")
                return
            self.persist()
            self.session_t0 = time.time()
            self.cur_tables = {}
            self.render_chips()
            self.engine.start(self.cfg, once=self.once)
        else:
            self.engine.toggle(self.cfg)

    def stop(self):
        self.engine.stop()

    def on_hotkey(self, key):
        if self.recorder.active:
            return
        if key == self.pk.Key.f6:
            self.events.put(("hk", "toggle"))
        elif key == self.pk.Key.f10:
            self.engine.stop()

    def set_state(self, st):
        if st == "running" and self.next_at:
            st = "waiting"
        self.bot_state = st
        col, soft = self.STATES[st]
        self.pill.set(tr("st." + ("paused" if st == "focus" else st)), P[col], P[soft])
        self.lbl_title.setText(tr(f"st.{st}.t"))
        self.hero_dot.set(P[col] if st != "stopped" else P["line2"], pulse=st == "running")
        self.side_dot.set(P["lime"] if st == "running" else (P[col] if st != "stopped" else P["side_muted"]),
                          pulse=st == "running")
        self.side_state.setText(tr(f"st.{st}.s"))
        active = st in ("running", "waiting")
        self.btn_play.setText(tr("btn.pause") if active else (tr("btn.resume") if st in ("paused", "focus")
                                                              else tr("btn.start")))
        self.btn_play.setIcon(icon("pause" if active else "play", P["on_accent"], 16))
        busy = st != "stopped"
        self.seg_side_home.setEnabled(not busy)
        self.seg_side.setEnabled(not busy)
        if st == "stopped":
            self.side_sub.setText(tr("hotkeys"))

    def refresh_session(self):
        t0 = self.session_t0
        cyc = [c for c in self.stats["cycles"] if t0 and c["end"] >= t0]
        counted = [c for c in cyc if cyc_counted(c)]
        m = sum(c.get("money") or 0 for c in counted)
        bags = bag_sum(cyc)
        pr = self.cfg["prices"]
        self.t_money.set(money(m), plural(len(cyc), "n.runs") if t0 else tr("t.no_session"),
                         P["money"] if m else None)
        val = sum(bags[b] * float(pr.get(b) or 0) for b in BAGS)
        self.t_bags.set(bags, tr("bags.val", m=money(val)) if val else
                        (tr("bags.none") if t0 else tr("t.no_session")))
        last = self.stats["cycles"][-1] if self.stats["cycles"] else None
        if not last:
            for v in self.last_vals.values():
                v.setText("—")
                v.setStyleSheet(f"color: {P['dim']};")
            self.last_when.setText(tr("last.empty"))
            self.last_badge.set("")
            return
        counted = cyc_counted(last)
        unknown = last.get("unknown_bags") or not counted
        for b in BAGS:
            self.last_vals[b].setText("—" if unknown else str(last.get(b, 0) or 0))
            self.last_vals[b].setStyleSheet(f"color: {P['dim'] if unknown else P['text']};")
        self.last_vals["money"].setText((("" if last.get("money_exact") else "≈ ") + money(last.get("money") or 0))
                                        if counted else "—")
        self.last_vals["money"].setStyleSheet(
            f"color: {P['money'] if counted and last.get('money') else P['dim']};")
        ok, total = cyc_tables(last)
        self.last_when.setText(time.strftime("%d.%m  %H:%M", time.localtime(last["end"])) + "   ·   " +
                               tr("last.tables", h=ok, t=total) + "   ·   " + dur(last["end"] - last["start"]))
        self.last_badge.set(*cyc_status(last))

    # ================================================================== події
    def poll(self):
        try:
            for _ in range(200):
                self.handle(self.events.get_nowait())
        except queue.Empty:
            pass
        except Exception as e:
            self.add_log(tr("e.error", e=repr(e)))

    def handle(self, ev):
        kind = ev[0]
        if kind == "log":
            self.add_log(ev[1])
        elif kind == "state":
            self.set_state(ev[1])
        elif kind == "step":
            self.step_line = ev[1]
            self.lbl_step.setText(retr(ev[1]))
        elif kind == "next":
            self.next_at = ev[1]
            self.wait_total = (ev[1] - time.time()) if ev[1] else None
            if self.bot_state in ("running", "waiting"):
                self.set_state("running")
            self.tick()
        elif kind == "cycle_start":
            self.cur_tables = {}
            self.render_chips()
            self.prog.set(0)
        elif kind == "progress":
            self.lbl_prog.setText(tr("cur.tables", i=ev[1], n=ev[2]))
            self.prog.set(ev[1] / ev[2] if ev[2] else 0)
        elif kind == "table":
            self.cur_tables[ev[1]] = ev[2]
            self.render_chips()
        elif kind == "cycle_done":
            rec = dict(ev[1])
            rec.setdefault("side", self.engine.cfg.get("route_side") if self.engine.cfg else None)
            self.stats["cycles"].append(rec)
            save_json(STATS_PATH, self.stats)
            self.prog.set(1)
            self.refresh_onboard()
            self.refresh_stats()
        elif kind == "price":
            self.cfg["prices"][ev[1]] = ev[2]
            e = self.inputs.get(("prices", ev[1]))
            if e is not None:
                e.setText(num(ev[2]))
            self.persist()
        elif kind == "cfg_set":
            self.cfg.setdefault(ev[1], {})[ev[2]] = ev[3]
            self.persist()
            self.refresh_onboard()
            if ev[2] in ("storages", "map", "side"):
                self.refresh_storages()
            if ev[2] == "table_count":
                e = self.inputs.get(("smart", "table_count"))
                if e is not None:
                    e.setText(num(ev[3]))
        elif kind == "survey":
            self.toast(tr("survey.done", n=ev[1], s=ev[2]))
        elif kind == "upd":
            self.on_update_info(ev[1], ev[2], ev[3])
        elif kind == "upd_prog":
            self.set_upd_status(tr("upd.dl", p=int(100 * ev[1] / ev[2]) if ev[2] else 0))
        elif kind == "upd_ready":
            self.finish_update(ev[1])
        elif kind == "upd_fail":
            self.upd_busy = False
            self.set_upd_status(tr("upd.err", e=ev[1]))
            self.info(tr("upd.t"), tr("upd.err", e=ev[1]), warn=True)
        elif kind == "hk":
            self.toggle()
        elif kind == "vision_test":
            self.show_vision(ev[1], ev[2])
        elif kind == "rec_step":
            if ev[2] == "route":
                self.cfg["route"].append(ev[1])
                self.route_changed(select=len(self.cfg["route"]) - 1)
            self.add_log("+ " + step_text(ev[1]))
        elif kind == "rec_align":
            self.rec_align()
        elif kind == "pitch":
            self.cfg["settings"]["storage_pitch"] = ev[1]
            e = self.inputs.get(("settings", "storage_pitch"))
            if e is not None:
                e.setText(num(ev[1]))
            self.persist()
        elif kind == "gain":
            self.cfg["settings"]["compass_gain"] = ev[1]
            self.cfg["settings"]["px_per_90deg"] = ev[2]
            e = self.inputs.get(("settings", "px_per_90deg"))
            if e is not None:
                e.setText(num(ev[2]))
        elif kind == "rec_done" and ev[2] == "deposit":
            self.finish_deposit_rec(ev[1])
        elif kind == "rec_done":
            self.btn_rec.setText(tr("rec.btn"))
            self.btn_rec.setEnabled(True)
            n = fix_deposit_slots(self.cfg)
            if n:
                self.set_route(self.cfg["route"])
                self.set_dep_text()
                self.add_log(tr("rec.slots_moved", n=n))
            self.route_changed()
            self.add_log(tr("rec.done", n=len(ev[1])))
            self.toast(tr("rec.toast"))

    def tick(self):
        if self.next_at:
            left = max(0, self.next_at - time.time())
            self.t_next.set(dur(left), tr("t.at", t=time.strftime("%H:%M", time.localtime(self.next_at))), P["blue"])
            if self.wait_total:
                self.next_bar.set(1 - left / self.wait_total if self.wait_total > 0 else 1)
        elif self.bot_state in ("running", "paused", "focus"):
            self.t_next.set(tr("t.now"), tr("t.running_run"), P["accent"])
            self.next_bar.set(0)
        else:
            self.t_next.set("—", tr("t.not_running"))
            self.next_bar.set(0)
        if self.session_t0 and self.bot_state != "stopped":
            self.side_sub.setText(tr("uptime", t=dur(time.time() - self.session_t0)))

    # ================================================================== оновлення
    def upd_repo(self):
        repo = (self.cfg["update"].get("repo") or UPDATE_REPO or "").strip()
        return repo if updater.valid_repo(repo) else ""

    def upd_text(self):
        if not self.upd_repo():
            return tr("upd.norepo")
        if self.upd_info and updater.newer(self.upd_info["version"], APP_VERSION):
            return tr("upd.avail", v=self.upd_info["version"])
        return tr("upd.repo", r=self.upd_repo())

    def set_upd_status(self, text):
        w = getattr(self, "upd_status", None)
        if w is not None:
            try:
                w.setText(text)
            except RuntimeError:   # сторінку перебудували
                pass

    def check_updates(self, auto=False):
        repo = self.upd_repo()
        if not repo:
            if not auto:
                self.info(tr("upd.t"), tr("upd.norepo"))
            return
        if self.upd_busy:
            return
        self.set_upd_status(tr("upd.checking"))

        def go():
            try:
                self.events.put(("upd", updater.latest(repo), None, auto))
            except Exception as e:
                self.events.put(("upd", None, str(e) or e.__class__.__name__, auto))
        threading.Thread(target=go, daemon=True).start()

    def on_update_info(self, info, err, auto):
        if err or not info:
            self.set_upd_status(tr("upd.err", e=err or "?"))
            if not auto:
                self.info(tr("upd.t"), tr("upd.err", e=err or "?"), warn=True)
            return
        self.upd_info = info
        if not updater.newer(info["version"], APP_VERSION):
            self.set_upd_status(tr("upd.latest", v=APP_VERSION))
            if not auto:
                self.toast(tr("upd.latest", v=APP_VERSION))
            return
        self.set_upd_status(tr("upd.avail", v=info["version"]))
        if not info.get("url"):
            if not auto:
                self.info(tr("upd.t"), tr("upd.noasset", v=info["version"]), warn=True)
            return
        if auto and (self.cfg["update"].get("skip") == info["version"] or self.engine.alive):
            if self.engine.alive:
                self.toast(tr("upd.avail", v=info["version"]))
            return
        self.ask_update(info)

    def ask_update(self, info):
        notes = info.get("notes") or ""
        notes = "\n".join(l for l in notes.splitlines() if not __import__("re").search(r"[0-9a-fA-F]{64}", l))
        text = tr("upd.ask", v=info["version"], c=APP_VERSION) + (("\n\n" + notes[:900]) if notes.strip() else "")
        r = Dialog.run(self, tr("upd.t"), text, [("skip", tr("upd.skip"), "ghost"), (False, tr("upd.later"), "ghost"),
                                                  (True, tr("upd.now"), "primary")],
                       icon_name="download", icon_color=P["accent"])
        if r == "skip":
            self.save_value("update", "skip", info["version"])
        elif r is True:
            self.start_update(info)

    def start_update(self, info):
        if self.engine.alive:
            if not self.confirm(tr("upd.t"), tr("upd.busy")):
                return
            self.engine.stop()
        self.upd_busy = True
        self.set_upd_status(tr("upd.dl", p=0))
        self.toast(tr("upd.dl", p=0))
        last = [0.0]

        def prog(done, total):
            if time.time() - last[0] > 0.25:
                last[0] = time.time()
                self.events.put(("upd_prog", done, total))

        def go():
            try:
                self.events.put(("upd_ready", updater.download(info, prog)))
            except Exception as e:
                self.events.put(("upd_fail", str(e) or e.__class__.__name__))
        threading.Thread(target=go, daemon=True).start()

    def finish_update(self, path):
        self.set_upd_status(tr("upd.install"))
        if not INSTALLED:   # з вихідного коду — лише завантажити
            self.upd_busy = False
            self.info(tr("upd.t"), tr("upd.dev", p=path))
            return
        try:
            updater.apply(path)
        except OSError as e:
            self.upd_busy = False
            self.info(tr("upd.t"), tr("upd.err", e=e), warn=True)
            return
        self.close()
        QApplication.instance().quit()

    def closeEvent(self, e):
        self.engine.stop()
        self.cfg.setdefault("ui", {})["geometry"] = bytes(self.saveGeometry().toBase64()).decode()
        try:
            self.persist()
            save_json(STATS_PATH, self.stats)
        except OSError:
            pass
        try:
            if self.hotkeys:
                self.hotkeys.stop()
        except Exception:
            pass
        e.accept()


class SnipOverlay(QWidget):
    """Знімок екрана на весь екран — обведи мишкою шматок для шаблону."""

    def __init__(self, img, mon, done):
        super().__init__(None, Qt.FramelessWindowHint | Qt.WindowStaysOnTopHint | Qt.Tool)
        from PySide6.QtGui import QImage
        h, w = img.shape[:2]
        self.img, self.mon, self.done = img, mon, done
        self.pm = QPixmap.fromImage(QImage(img.data, w, h, w * 3, QImage.Format_BGR888).copy())
        scr = QGuiApplication.primaryScreen()
        self.dpr = w / max(1, scr.geometry().width())
        self.setGeometry(scr.geometry())
        self.setCursor(Qt.CrossCursor)
        self.a = self.b = None
        self.finished = False
        self.showFullScreen()
        self.activateWindow()

    def paintEvent(self, _):
        p = QPainter(self)
        p.drawPixmap(self.rect(), self.pm)
        p.fillRect(self.rect(), QColor(0, 0, 0, 80))
        if self.a and self.b:
            r = QRect(self.a, self.b).normalized()
            src = QRect(int(r.x() * self.dpr), int(r.y() * self.dpr), int(r.width() * self.dpr),
                        int(r.height() * self.dpr))
            p.drawPixmap(r, self.pm, src)
            p.setPen(QPen(QColor("#bde571"), 2))
            p.drawRect(r)
        p.setRenderHint(QPainter.Antialiasing)
        box = QRectF(self.width() / 2 - 340, self.height() - 84, 680, 48)
        p.setPen(Qt.NoPen)
        p.setBrush(QColor(23, 57, 44, 235))
        p.drawRoundedRect(box, 12, 12)
        p.setPen(QColor("#eef3ec"))
        p.setFont(font(14, 600))
        p.drawText(box, Qt.AlignCenter, tr("snip.overlay"))

    def mousePressEvent(self, e):
        self.a = self.b = e.position().toPoint()
        self.update()

    def mouseMoveEvent(self, e):
        if self.a:
            self.b = e.position().toPoint()
            self.update()

    def _finish(self, crop, w):
        if self.finished:
            return
        self.finished = True
        self.close()
        self.done(crop, w)

    def mouseReleaseEvent(self, e):
        r = QRect(self.a, e.position().toPoint()).normalized() if self.a else QRect()
        if r.width() < 4 or r.height() < 4:
            self._finish(None, 0)
            return
        x0, y0 = int(r.x() * self.dpr), int(r.y() * self.dpr)
        x1, y1 = int((r.x() + r.width()) * self.dpr), int((r.y() + r.height()) * self.dpr)
        self._finish(self.img[y0:y1, x0:x1].copy(), self.mon["width"])

    def keyPressEvent(self, e):
        if e.key() == Qt.Key_Escape:
            self._finish(None, 0)


# ----------------------------------------------------------------------------- запуск
def selftest(path):
    out = []
    try:
        import cv2
        import numpy as np

        from bagscan import Digits, Ocr
        from engine import ensure_data
        img = np.full((60, 260, 3), 40, np.uint8)
        cv2.putText(img, "$158.000", (10, 42), cv2.FONT_HERSHEY_SIMPLEX, 1.2, (220, 220, 220), 2, cv2.LINE_AA)
        o = Ocr()
        out.append(f"ocr_ok={o.ok} err={o.error!r} words={[w[0] for w in o.words(img)] if o.ok else []}")
        ensure_data()
        out.append(f"digits={Digits(os.path.join(DATA, 'templates', 'digits.npz')).known()}")
        out.append(f"templates={sorted(os.listdir(os.path.join(DATA, 'templates')))}")
    except Exception as e:
        out.append(f"fail={e!r}")
    try:
        app = make_app()
        w = QWidget()
        w.setAttribute(Qt.WA_DontShowOnScreen, True)
        w.resize(64, 64)
        w.show()
        app.processEvents()
        ok = not w.grab().isNull()
        w.close()
        out.append(f"qt_ok={ok} platform={QGuiApplication.platformName()} fonts={th.UI}|{th.NUM}|{th.ICONS}")
    except Exception as e:
        out.append(f"qt_fail={e!r}")
    try:
        # справжнє вікно програми (невидиме): усі сторінки будуються без помилок
        Main.style_titlebar = lambda self, w=None: None
        m = Main()
        m.setAttribute(Qt.WA_DontShowOnScreen, True)
        m.show()
        for pg in PAGES:
            m.show_page(pg)
            app.processEvents()
        out.append(f"main_ok=True pages={len(PAGES)} upd={m.upd_text()!r}")
        m.timer.stop()
        m.hide()
    except Exception as e:
        import traceback
        out.append(f"main_fail={e!r} {traceback.format_exc()[-600:]!r}")
    out.append(f"ico={app_icon_path()} data={DATA} res={RES} frozen={getattr(sys, 'frozen', False)}")
    with open(path, "w", encoding="utf-8") as f:
        f.write("\n".join(out))


def single_instance():
    try:
        import ctypes
        h = ctypes.windll.kernel32.CreateMutexW(None, False, "RobRunFarmBot_single_instance")
        if ctypes.windll.kernel32.GetLastError() == 183:
            hwnd = ctypes.windll.user32.FindWindowW(None, APP_NAME)
            if hwnd:
                ctypes.windll.user32.ShowWindow(hwnd, 9)
                ctypes.windll.user32.SetForegroundWindow(hwnd)
            return None
        return h
    except Exception:
        return True


def make_app():
    QGuiApplication.setHighDpiScaleFactorRoundingPolicy(Qt.HighDpiScaleFactorRoundingPolicy.PassThrough)
    app = QApplication.instance() or QApplication(sys.argv)
    app.setStyle("Fusion")
    th.setup_fonts()
    app.setFont(font(14))
    return app


def main():
    if len(sys.argv) > 2 and sys.argv[1] == "--selftest":
        selftest(sys.argv[2])
        return
    try:
        import ctypes
        ctypes.windll.shell32.SetCurrentProcessExplicitAppUserModelID("RobRun.FarmBot")
    except Exception:
        pass
    lock = single_instance()  # noqa: F841
    if lock is None:
        return
    app = make_app()
    w = Main()
    w.show()
    app.exec()


if __name__ == "__main__":
    main()
