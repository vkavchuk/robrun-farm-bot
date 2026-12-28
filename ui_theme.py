"""Тема інтерфейсу: кольори, шрифти, іконки, QSS.

Стиль «Grow room»: теплий папір, темно-зелена бічна панель, Bahnschrift для цифр і заголовків
(вузький «технічний» шрифт Windows), Segoe UI Variable для тексту.
"""

from PySide6.QtCore import QRectF, Qt
from PySide6.QtGui import QColor, QFont, QIcon, QPainter, QPainterPath, QPixmap

THEMES = {
    "light": {
        "bg": "#f3efe6", "surface": "#fffdf8", "surface2": "#f2ede3", "hover": "#e9e3d6", "press": "#dfd7c7",
        "line": "#e6dfd1", "line2": "#d3cbba", "text": "#1c211b", "muted": "#596052", "dim": "#8e9283",
        "side": "#17392c", "side_text": "#eef3ec", "side_muted": "#a2b6a9", "side_hover": "#1f4737",
        "side_active": "#255541", "side_line": "#22493a", "lime": "#bde571",
        "accent": "#1f6b4c", "accent_h": "#185b40", "accent_soft": "#e2efe5", "on_accent": "#ffffff",
        "money": "#1d6a4a",
        "green": "#5c9f2c", "green_soft": "#e8f2da", "purple": "#7451cf", "purple_soft": "#eee8fa",
        "gold": "#c98c0c", "gold_soft": "#f9eed2",
        "red": "#c0443a", "red_soft": "#f7e3df", "amber": "#c27011", "amber_soft": "#f8ead6",
        "blue": "#3464c2", "blue_soft": "#e3eaf7", "shadow": "#20000000", "caption": 0x00E6EFF3, "dark": 0,
    },
    "dark": {
        "bg": "#111412", "surface": "#181c19", "surface2": "#20251f", "hover": "#283027", "press": "#30392f",
        "line": "#252b25", "line2": "#353d34", "text": "#e9ede6", "muted": "#a8b1a3", "dim": "#737c70",
        "side": "#0b0e0c", "side_text": "#e9ede6", "side_muted": "#8a9688", "side_hover": "#151a16",
        "side_active": "#1b2a20", "side_line": "#171d18", "lime": "#b6e06b",
        "accent": "#a3d567", "accent_h": "#93c757", "accent_soft": "#202e1d", "on_accent": "#0d160b",
        "money": "#a3d567",
        "green": "#8fcc4f", "green_soft": "#23301c", "purple": "#a68cf4", "purple_soft": "#29233d",
        "gold": "#e9b54a", "gold_soft": "#332a19",
        "red": "#ec7a6f", "red_soft": "#382220", "amber": "#eca44d", "amber_soft": "#372a19",
        "blue": "#7aa6f3", "blue_soft": "#1c273d", "shadow": "#50000000", "caption": 0x000C0E0B, "dark": 1,
    },
}
P = dict(THEMES["light"])


def set_theme(name):
    P.clear()
    P.update(THEMES.get(name, THEMES["light"]))
    _icon_cache.clear()


UI = "Segoe UI Variable Text"
UI_SEMI = "Segoe UI Variable Text"
NUM = "Bahnschrift"
MONO = "Cascadia Mono"
ICONS = "Segoe Fluent Icons"


def setup_fonts():
    global UI, UI_SEMI, NUM, MONO, ICONS
    from PySide6.QtGui import QFontDatabase
    fams = set(QFontDatabase.families())

    def pick(*names):
        return next((n for n in names if n in fams), names[-1])
    UI = pick("Segoe UI Variable Text", "Segoe UI")
    UI_SEMI = UI
    NUM = pick("Bahnschrift", "Segoe UI Variable Display", "Segoe UI")
    MONO = pick("Cascadia Mono", "Consolas")
    ICONS = pick("Segoe Fluent Icons", "Segoe MDL2 Assets")


def font(px, weight=400, family=None):
    f = QFont(family or UI)
    f.setPixelSize(px)
    f.setWeight(QFont.Weight(weight))
    f.setHintingPreference(QFont.PreferNoHinting)
    return f


def num_font(px, weight=600):
    return font(px, weight, NUM)


GLYPH = {"home": 0xE80F, "route": 0xE707, "chart": 0xE9D2, "settings": 0xE713, "play": 0xE768, "pause": 0xE769,
         "stop": 0xE71A, "skip": 0xEB9D, "record": 0xE7C8, "timer": 0xE916, "lock": 0xE72E, "delete": 0xE74D,
         "edit": 0xE70F, "up": 0xE70E, "down": 0xE70D, "add": 0xE710, "save": 0xE74E, "camera": 0xE722,
         "rotate": 0xE7AD, "compass": 0xE81D, "walk": 0xE805, "leaf": 0xEC0A, "check": 0xE73E, "info": 0xE946,
         "warn": 0xE7BA, "import": 0xE8B5, "export": 0xEDE1, "keyboard": 0xE765, "calendar": 0xE787, "bag": 0xE719,
         "clear": 0xE894, "file": 0xE8A5, "mouse": 0xE962, "repeat": 0xE8EE, "list": 0xEA37, "folder": 0xE8B7,
         "globe": 0xE909, "money": 0xEAFC, "sun": 0xE706, "moon": 0xE708, "copy": 0xE8C8, "mirror": 0xE8AB,
         "grid": 0xF0E2, "map": 0xE826, "target": 0xE9D9, "clock": 0xE823, "trophy": 0xE734, "flag": 0xE7C1,
         "close": 0xE711, "duplicate": 0xE8C8, "wait": 0xE916, "error": 0xE783, "hourglass": 0xEC92,
         "eye": 0xE890, "refresh": 0xE72C, "spark": 0xE945,
         "download": 0xE896, "door_open": 0xE785, "door_close": 0xE72E}


_icon_cache = {}


def icon_pixmap(name, color, size=16, dpr=2.0):
    key = (name, color, size, dpr)
    if key in _icon_cache:
        return _icon_cache[key]
    pm = QPixmap(int(size * dpr), int(size * dpr))
    pm.setDevicePixelRatio(dpr)
    pm.fill(Qt.transparent)
    p = QPainter(pm)
    p.setRenderHint(QPainter.Antialiasing)
    p.setRenderHint(QPainter.TextAntialiasing)
    f = QFont(ICONS)
    f.setPixelSize(int(size * 0.92))
    p.setFont(f)
    p.setPen(QColor(color))
    p.drawText(QRectF(0, 0, size, size), Qt.AlignCenter, chr(GLYPH.get(name, 0xE946)))
    p.end()
    _icon_cache[key] = pm
    return pm


def icon(name, color=None, size=16):
    color = color or P["text"]
    ic = QIcon()
    for dpr in (1.0, 1.25, 1.5, 2.0):
        ic.addPixmap(icon_pixmap(name, color, size, dpr))
    return ic


def app_icon_pixmap(size=64):
    """Іконка програми: лаймовий листок на темно-зеленому заокругленому квадраті."""
    pm = QPixmap(size, size)
    pm.fill(Qt.transparent)
    p = QPainter(pm)
    p.setRenderHint(QPainter.Antialiasing)
    path = QPainterPath()
    path.addRoundedRect(QRectF(0, 0, size, size), size * 0.26, size * 0.26)
    p.fillPath(path, QColor("#1f6b4c"))
    f = QFont(ICONS)
    f.setPixelSize(int(size * 0.58))
    p.setFont(f)
    p.setPen(QColor("#d4f28f"))
    p.drawText(QRectF(0, 0, size, size), Qt.AlignCenter, chr(GLYPH["leaf"]))
    p.end()
    return pm


def qss():
    c = P
    return f"""
QWidget {{ color: {c['text']}; }}
QWidget#root, QStackedWidget#pages, QWidget#page {{ background: {c['bg']}; }}
QScrollArea, QScrollArea > QWidget > QWidget#scrollBody {{ background: transparent; border: none; }}
QFrame#card {{ background: {c['surface']}; border: 1px solid {c['line']}; border-radius: 14px; }}
QFrame#cell {{ background: {c['surface2']}; border: none; border-radius: 10px; }}
QFrame#side {{ background: {c['side']}; border: none; }}
QFrame#sideCard {{ background: {c['side_hover']}; border: none; border-radius: 12px; }}
QFrame#hline {{ background: {c['line']}; border: none; max-height: 1px; min-height: 1px; }}

QLabel {{ background: transparent; }}
QLabel[role="h1"] {{ font-family: "{NUM}"; font-size: 27px; font-weight: 600; color: {c['text']}; }}
QLabel[role="h2"] {{ font-family: "{NUM}"; font-size: 19px; font-weight: 600; color: {c['text']}; }}
QLabel[role="h3"] {{ font-size: 15px; font-weight: 600; color: {c['text']}; }}
QLabel[role="body"] {{ font-size: 14px; color: {c['text']}; }}
QLabel[role="muted"] {{ font-size: 13px; color: {c['muted']}; }}
QLabel[role="dim"] {{ font-size: 12px; color: {c['dim']}; }}
QLabel[role="caps"] {{ font-size: 11px; font-weight: 600; color: {c['dim']}; }}
QLabel[role="sideTitle"] {{ font-family: "{NUM}"; font-size: 18px; font-weight: 600; color: {c['side_text']}; }}
QLabel[role="sideMuted"] {{ font-size: 12px; color: {c['side_muted']}; }}
QLabel[role="sideState"] {{ font-size: 14px; font-weight: 600; color: {c['side_text']}; }}
QLabel[role="kbd"] {{ font-size: 12px; font-weight: 600; color: {c['text']}; background: {c['surface2']};
    border: 1px solid {c['line2']}; border-bottom-width: 2px; border-radius: 6px; padding: 2px 7px; }}

QPushButton {{ font-size: 14px; font-weight: 600; border-radius: 10px; padding: 0 14px; min-height: 36px;
    background: {c['surface']}; color: {c['text']}; border: 1px solid {c['line2']}; }}
QPushButton:hover {{ background: {c['hover']}; }}
QPushButton:pressed {{ background: {c['press']}; }}
QPushButton:disabled {{ color: {c['dim']}; background: {c['surface2']}; border-color: {c['line']}; }}
QPushButton[kind="primary"] {{ background: {c['accent']}; color: {c['on_accent']}; border: none; }}
QPushButton[kind="primary"]:hover {{ background: {c['accent_h']}; }}
QPushButton[kind="primary"]:disabled {{ background: {c['line2']}; color: {c['surface']}; }}
QPushButton[kind="soft"] {{ background: {c['surface2']}; border: none; }}
QPushButton[kind="soft"]:hover {{ background: {c['hover']}; }}
QPushButton[kind="ghost"] {{ background: transparent; border: none; color: {c['muted']}; }}
QPushButton[kind="ghost"]:hover {{ background: {c['surface2']}; color: {c['text']}; }}
QPushButton[kind="danger"] {{ background: {c['red_soft']}; color: {c['red']}; border: none; }}
QPushButton[kind="danger"]:hover {{ background: {c['red']}; color: #ffffff; }}
QPushButton[kind="big"] {{ min-height: 44px; font-size: 15px; padding: 0 22px; border-radius: 12px; }}
QPushButton[kind="tool"] {{ background: transparent; border: none; min-height: 32px; padding: 0 10px; font-size: 13px;
    color: {c['text']}; border-radius: 8px; text-align: left; }}
QPushButton[kind="tool"]:hover {{ background: {c['surface2']}; }}
QPushButton[kind="tool"]:disabled {{ color: {c['dim']}; }}

QPushButton#nav {{ background: transparent; border: none; color: {c['side_muted']}; text-align: left;
    padding-left: 16px; min-height: 42px; font-size: 14px; font-weight: 600; border-radius: 10px; }}
QPushButton#nav:hover {{ background: {c['side_hover']}; color: {c['side_text']}; }}
QPushButton#nav:checked {{ background: {c['side_active']}; color: {c['side_text']}; }}

QPushButton#seg {{ background: transparent; border: none; border-radius: 8px; min-height: 28px; padding: 0 12px;
    font-size: 13px; font-weight: 600; color: {c['muted']}; }}
QPushButton#seg:hover {{ color: {c['text']}; }}
QPushButton#seg:checked {{ background: {c['surface']}; color: {c['text']}; border: 1px solid {c['line2']}; }}
QPushButton#seg:disabled {{ color: {c['dim']}; }}
QFrame#segBox {{ background: {c['surface2']}; border: 1px solid {c['line']}; border-radius: 11px; }}

QLineEdit, QDoubleSpinBox, QSpinBox, QComboBox {{ background: {c['surface']}; border: 1px solid {c['line2']};
    border-radius: 9px; padding: 0 10px; min-height: 34px; font-size: 14px; selection-background-color: {c['accent_soft']};
    selection-color: {c['text']}; }}
QLineEdit:focus, QDoubleSpinBox:focus, QSpinBox:focus, QComboBox:focus {{ border: 1px solid {c['accent']}; }}
QLineEdit[bad="true"] {{ border: 1px solid {c['red']}; background: {c['red_soft']}; }}
QComboBox::drop-down {{ border: none; width: 22px; }}
QComboBox QAbstractItemView {{ background: {c['surface']}; border: 1px solid {c['line2']}; border-radius: 8px;
    selection-background-color: {c['accent_soft']}; selection-color: {c['text']}; padding: 4px; outline: none; }}
QDoubleSpinBox::up-button, QDoubleSpinBox::down-button, QSpinBox::up-button, QSpinBox::down-button {{ width: 0; border: none; }}

QPlainTextEdit {{ background: {c['surface']}; border: none; font-family: "{MONO}"; font-size: 12px; color: {c['muted']};
    selection-background-color: {c['accent_soft']}; selection-color: {c['text']}; }}
QPlainTextEdit#code {{ background: {c['surface2']}; border-radius: 10px; padding: 8px; }}

QTableView {{ background: {c['surface']}; alternate-background-color: {c['surface2']}; border: none; outline: none;
    gridline-color: transparent; font-size: 13px; selection-background-color: {c['accent_soft']}; selection-color: {c['text']}; }}
QTableView::item {{ padding: 0 8px; border: none; }}
QTableView::item:selected {{ background: {c['accent_soft']}; color: {c['text']}; }}
QHeaderView {{ background: {c['surface']}; border: none; }}
QHeaderView::section {{ background: {c['surface']}; color: {c['dim']}; border: none; border-bottom: 1px solid {c['line']};
    font-size: 11px; font-weight: 600; padding: 0 20px 0 8px; min-height: 32px; }}
QTableCornerButton::section {{ background: {c['surface']}; border: none; }}

QScrollBar:vertical {{ background: transparent; width: 10px; margin: 2px; }}
QScrollBar::handle:vertical {{ background: {c['line2']}; border-radius: 3px; min-height: 30px; margin: 0 2px; }}
QScrollBar::handle:vertical:hover {{ background: {c['dim']}; margin: 0 1px; }}
QScrollBar:horizontal {{ background: transparent; height: 10px; margin: 2px; }}
QScrollBar::handle:horizontal {{ background: {c['line2']}; border-radius: 3px; min-width: 30px; margin: 2px 0; }}
QScrollBar::add-line, QScrollBar::sub-line {{ width: 0; height: 0; }}
QScrollBar::add-page, QScrollBar::sub-page {{ background: transparent; }}

QToolTip {{ background: {c['surface']}; color: {c['text']}; border: 1px solid {c['line2']}; border-radius: 6px;
    padding: 6px 8px; font-size: 12px; }}
QMenu {{ background: {c['surface']}; border: 1px solid {c['line2']}; border-radius: 10px; padding: 6px; }}
QMenu::item {{ padding: 7px 18px 7px 12px; border-radius: 6px; font-size: 13px; }}
QMenu::item:selected {{ background: {c['surface2']}; }}
QDialog {{ background: {c['surface']}; }}
QSplitter::handle {{ background: transparent; }}
"""
