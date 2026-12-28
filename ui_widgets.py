"""Віджети інтерфейсу: картки, перемикачі, плитки, діалоги, графіки, карта маршруту. Усе малюється Qt —
швидко і без «прогрузки»."""

import math

from PySide6.QtCore import (QEasingCurve, QPointF, QPropertyAnimation, QRectF, QSize, Qt, QTimer,
                            QVariantAnimation, Signal)
from PySide6.QtGui import QColor, QFontMetrics, QPainter, QPainterPath, QPen
from PySide6.QtWidgets import (QDialog, QFrame, QGraphicsOpacityEffect, QHBoxLayout, QLabel, QLineEdit,
                               QPushButton, QVBoxLayout, QWidget)

import ui_theme as th
from ui_theme import P, font, icon, num_font


def lab(text="", role="body", wrap=False, parent=None):
    w = QLabel(text, parent)
    w.setProperty("role", role)
    if wrap:
        w.setWordWrap(True)
    return w


def hbox(*items, spacing=8, margins=(0, 0, 0, 0)):
    l = QHBoxLayout()
    l.setSpacing(spacing)
    l.setContentsMargins(*margins)
    for it in items:
        if it == "stretch":
            l.addStretch(1)
        elif isinstance(it, int):
            l.addSpacing(it)
        elif isinstance(it, QWidget):
            l.addWidget(it)
        else:
            l.addLayout(it)
    return l


def vbox(*items, spacing=8, margins=(0, 0, 0, 0)):
    l = QVBoxLayout()
    l.setSpacing(spacing)
    l.setContentsMargins(*margins)
    for it in items:
        if it == "stretch":
            l.addStretch(1)
        elif isinstance(it, int):
            l.addSpacing(it)
        elif isinstance(it, QWidget):
            l.addWidget(it)
        else:
            l.addLayout(it)
    return l


def button(text="", icon_name=None, kind=None, cb=None, tip=None, icon_color=None, size=16):
    b = QPushButton(text)
    if kind:
        b.setProperty("kind", kind)
    if icon_name:
        col = icon_color or {"primary": P["on_accent"], "danger": P["red"], "ghost": P["muted"]}.get(kind, P["text"])
        b.setIcon(icon(icon_name, col, size))
        b.setIconSize(QSize(size, size))
    if cb:
        b.clicked.connect(cb)
    if tip:
        b.setToolTip(tip)
    b.setCursor(Qt.PointingHandCursor)
    return b


def hline():
    f = QFrame()
    f.setObjectName("hline")
    return f


class Card(QFrame):
    def __init__(self, title=None, icon_name=None, pad=20, spacing=10):
        super().__init__()
        self.setObjectName("card")
        self.lay = QVBoxLayout(self)
        self.lay.setContentsMargins(pad, pad - 2, pad, pad)
        self.lay.setSpacing(spacing)
        self.head = None
        if title:
            self.head = QHBoxLayout()
            self.head.setSpacing(10)
            if icon_name:
                ic = QLabel()
                ic.setPixmap(icon(icon_name, P["muted"], 16).pixmap(16, 16))
                self.head.addWidget(ic)
            self.title = lab(title, "h3")
            self.head.addWidget(self.title)
            self.head.addStretch(1)
            self.lay.addLayout(self.head)

    def add(self, w, stretch=0):
        if isinstance(w, QWidget):
            self.lay.addWidget(w, stretch)
        else:
            self.lay.addLayout(w, stretch)
        return w


# ----------------------------------------------------------------------------- перемикачі
class Segmented(QFrame):
    changed = Signal(str)

    def __init__(self, values, labels=None, value=None, min_w=0):
        super().__init__()
        self.setObjectName("segBox")
        l = QHBoxLayout(self)
        l.setContentsMargins(3, 3, 3, 3)
        l.setSpacing(2)
        self.btns = {}
        for v, t in zip(values, labels or values):
            b = QPushButton(t)
            b.setObjectName("seg")
            b.setCheckable(True)
            b.setCursor(Qt.PointingHandCursor)
            if min_w:
                b.setMinimumWidth(min_w)
            b.clicked.connect(lambda _=False, v=v: self._click(v))
            l.addWidget(b)
            self.btns[v] = b
        self.value = None
        self.set(value if value is not None else values[0])

    def _click(self, v):
        if v == self.value:
            self.btns[v].setChecked(True)
            return
        self.set(v)
        self.changed.emit(v)

    def set(self, v):
        self.value = v
        for k, b in self.btns.items():
            b.setChecked(k == v)


class Switch(QWidget):
    toggled = Signal(bool)

    def __init__(self, checked=False):
        super().__init__()
        self.setFixedSize(42, 24)
        self.setCursor(Qt.PointingHandCursor)
        self._checked = bool(checked)
        self._pos = 1.0 if checked else 0.0
        self.anim = QVariantAnimation(self, duration=140, easingCurve=QEasingCurve.OutCubic)
        self.anim.valueChanged.connect(self._set_pos)

    def _set_pos(self, v):
        self._pos = v
        self.update()

    def isChecked(self):
        return self._checked

    def setChecked(self, v, animate=False):
        v = bool(v)
        if v == self._checked:
            return
        self._checked = v
        if animate:
            self.anim.stop()
            self.anim.setStartValue(self._pos)
            self.anim.setEndValue(1.0 if v else 0.0)
            self.anim.start()
        else:
            self._pos = 1.0 if v else 0.0
            self.update()

    def mouseReleaseEvent(self, e):
        if e.button() == Qt.LeftButton and self.isEnabled():
            self.setChecked(not self._checked, animate=True)
            self.toggled.emit(self._checked)

    def paintEvent(self, _):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        r = QRectF(1, 2, 40, 20)
        on, off = QColor(P["accent"]), QColor(P["line2"])
        col = QColor(int(off.red() + (on.red() - off.red()) * self._pos),
                     int(off.green() + (on.green() - off.green()) * self._pos),
                     int(off.blue() + (on.blue() - off.blue()) * self._pos))
        p.setPen(Qt.NoPen)
        p.setBrush(col)
        p.drawRoundedRect(r, 10, 10)
        x = 4 + 20 * self._pos
        p.setBrush(QColor("#ffffff"))
        p.drawEllipse(QRectF(x, 5, 14, 14))


class Dot(QWidget):
    """Кольорова крапка; pulse=True — м'яке «дихання» (коли бот працює)."""

    def __init__(self, color, size=10):
        super().__init__()
        self.color, self.size_ = color, size
        self.setFixedSize(size + 10, size + 10)
        self._t = 0.0
        self.timer = QTimer(self, interval=40)
        self.timer.timeout.connect(self._tick)

    def set(self, color, pulse=False):
        self.color = color
        if pulse and not self.timer.isActive():
            self.timer.start()
        elif not pulse:
            self.timer.stop()
            self._t = 0
        self.update()

    def _tick(self):
        self._t = (self._t + 0.04) % 1.6
        self.update()

    def paintEvent(self, _):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        c = QRectF(self.rect()).center()
        if self.timer.isActive():
            k = min(1.0, self._t)
            halo = QColor(self.color)
            halo.setAlphaF(0.35 * (1 - k))
            rr = self.size_ / 2 + 5 * k
            p.setPen(Qt.NoPen)
            p.setBrush(halo)
            p.drawEllipse(c, rr, rr)
        p.setPen(Qt.NoPen)
        p.setBrush(QColor(self.color))
        p.drawEllipse(c, self.size_ / 2, self.size_ / 2)


class Bar(QWidget):
    """Тонкий прогрес-бар."""

    def __init__(self, color=None, h=6):
        super().__init__()
        self.v, self.color = 0.0, color
        self.setFixedHeight(h)

    def set(self, v, color=None):
        self.v = max(0.0, min(1.0, v))
        if color:
            self.color = color
        self.update()

    def paintEvent(self, _):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        r = QRectF(self.rect())
        rad = r.height() / 2
        p.setPen(Qt.NoPen)
        p.setBrush(QColor(P["surface2"] if P["dark"] else P["hover"]))
        p.drawRoundedRect(r, rad, rad)
        if self.v > 0.003:
            p.setBrush(QColor(self.color or P["accent"]))
            p.drawRoundedRect(QRectF(r.x(), r.y(), max(r.height(), r.width() * self.v), r.height()), rad, rad)


class Badge(QLabel):
    def __init__(self, text="", color=None, soft=None):
        super().__init__()
        self.set(text, color, soft)

    def set(self, text, color=None, soft=None):
        self.setText(text)
        self.setVisible(bool(text))
        self.setStyleSheet(f"QLabel {{ background: {soft or P['surface2']}; color: {color or P['muted']};"
                           f" border-radius: 8px; padding: 3px 9px; font-size: 12px; font-weight: 600; }}")


class IconBadge(QLabel):
    def __init__(self, name, color, soft, size=34):
        super().__init__()
        self.setFixedSize(size, size)
        self.setAlignment(Qt.AlignCenter)
        self.setPixmap(icon(name, color, 17).pixmap(17, 17))
        self.setStyleSheet(f"QLabel {{ background: {soft}; border-radius: {size // 2 - 6}px; }}")


class Stat(QFrame):
    """Плитка: назва, велике число, підпис."""

    def __init__(self, title, icon_name, color, soft):
        super().__init__()
        self.setObjectName("card")
        l = QVBoxLayout(self)
        l.setContentsMargins(20, 16, 20, 16)
        l.setSpacing(2)
        l.addLayout(hbox(lab(title, "muted"), "stretch", IconBadge(icon_name, color, soft)))
        self.value = QLabel("—")
        self.value.setFont(num_font(30, 600))
        l.addWidget(self.value)
        self.sub = lab(" ", "dim")
        l.addWidget(self.sub)
        self.extra = l

    def set(self, value, sub=None, color=None):
        self.value.setText(value)
        self.value.setStyleSheet(f"color: {color or P['text']};")
        if sub is not None:
            self.sub.setText(sub)


class BagsStat(QFrame):
    """Плитка «Мішки»: три кольори поруч і вартість."""
    BAGS = ("green", "purple", "gold")

    def __init__(self, title, names):
        super().__init__()
        self.setObjectName("card")
        l = QVBoxLayout(self)
        l.setContentsMargins(20, 16, 20, 16)
        l.setSpacing(2)
        l.addLayout(hbox(lab(title, "muted"), "stretch", IconBadge("bag", P["purple"], P["purple_soft"])))
        row = QHBoxLayout()
        row.setSpacing(6)
        self.vals = {}
        for b in self.BAGS:
            col = QVBoxLayout()
            col.setSpacing(0)
            v = QLabel("0")
            v.setFont(num_font(30, 600))
            d = Dot(P[b], 8)
            col.addLayout(hbox(v, d, "stretch", spacing=2))
            col.addWidget(lab(names[b], "dim"))
            row.addLayout(col, 1)
            self.vals[b] = v
        l.addLayout(row)
        self.sub = lab(" ", "dim")
        l.addWidget(self.sub)

    def set(self, counts, sub):
        for b in self.BAGS:
            n = counts.get(b, 0)
            self.vals[b].setText(str(n))
            self.vals[b].setStyleSheet(f"color: {P['text'] if n else P['dim']};")
        self.sub.setText(sub)


class Chip(QWidget):
    """Стіл у поточному заході: назва + стан кольором."""
    STYLES = {"ok": ("accent", "accent_soft", "check"), "not_ready": ("amber", "amber_soft", "hourglass"),
              "growing": ("blue", "blue_soft", "leaf"), "miss": ("red", "red_soft", "warn"),
              None: ("muted", "surface2", "leaf")}

    def __init__(self, name):
        super().__init__()
        self.name, self.state = name, None
        self.setFixedHeight(38)
        self.setMinimumWidth(110)

    def set(self, name, state):
        self.name, self.state = name, state
        self.update()

    def paintEvent(self, _):
        fg, bg, ic = self.STYLES.get(self.state, self.STYLES[None])
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        r = QRectF(self.rect()).adjusted(0.5, 0.5, -0.5, -0.5)
        p.setPen(Qt.NoPen)
        p.setBrush(QColor(P[bg]))
        p.drawRoundedRect(r, 10, 10)
        p.drawPixmap(12, 11, th.icon_pixmap(ic, P[fg], 16, self.devicePixelRatioF()))
        p.setPen(QColor(P[fg] if self.state else P["muted"]))
        p.setFont(font(13, 600 if self.state else 500))
        p.drawText(QRectF(36, 0, r.width() - 40, r.height()), Qt.AlignVCenter | Qt.AlignLeft, self.name)


# ----------------------------------------------------------------------------- діалоги і сповіщення
class Dialog(QDialog):
    def __init__(self, parent, title, text, buttons, entry=None, icon_name="info", icon_color=None, require=None,
                 placeholder="", image=None):
        super().__init__(parent)
        self.setWindowTitle(title)
        self.setModal(True)
        self.result_value = None
        self.setMinimumWidth(480)
        l = QVBoxLayout(self)
        l.setContentsMargins(26, 24, 26, 22)
        l.setSpacing(14)
        ic = IconBadge(icon_name, icon_color or P["blue"], P["surface2"], 40)
        t = lab(title, "h2")
        l.addLayout(hbox(ic, t, "stretch", spacing=12))
        body = lab(text, "muted", wrap=True)
        body.setMaximumWidth(520)
        body.setStyleSheet("font-size: 14px;")
        l.addWidget(body)
        if image is not None and not image.isNull():
            pic = QLabel()
            pic.setPixmap(image.scaledToWidth(min(image.width(), 860), Qt.SmoothTransformation))
            pic.setStyleSheet(f"border-radius: 10px; border: 1px solid {P['line']};")
            l.addWidget(pic)
            body.setMaximumWidth(860)
        self.edit = None
        if entry is not None:
            self.edit = QLineEdit(str(entry))
            self.edit.setPlaceholderText(placeholder)
            self.edit.selectAll()
            l.addWidget(self.edit)
        self.main_btn = None
        row = QHBoxLayout()
        row.addStretch(1)
        for val, text_, kind in buttons:
            b = button(text_, kind=kind, cb=lambda _=False, v=val: self.finish(v))
            b.setMinimumWidth(104)
            row.addWidget(b)
            if kind in ("primary", "danger"):
                b.setDefault(True)
                self.main_btn = b
        l.addSpacing(6)
        l.addLayout(row)
        if require and self.edit is not None and self.main_btn is not None:
            ok = lambda t: t.strip().casefold() == str(require).casefold()  # noqa: E731
            self.main_btn.setEnabled(ok(self.edit.text()))
            self.edit.textChanged.connect(lambda t: self.main_btn.setEnabled(ok(t)))
            self.edit.setFocus()
        if parent is not None and hasattr(parent, "style_titlebar"):
            parent.style_titlebar(self)

    def finish(self, v):
        self.result_value = (self.edit.text() if (self.edit is not None and v) else v)
        self.accept()

    @classmethod
    def run(cls, parent, *a, **kw):
        d = cls(parent, *a, **kw)
        d.exec()
        return d.result_value


class Toast(QLabel):
    def __init__(self, parent, text):
        super().__init__(text, parent)
        self.setStyleSheet(f"QLabel {{ background: {P['text']}; color: {P['surface']}; border-radius: 12px;"
                           f" padding: 10px 18px; font-size: 13px; font-weight: 600; }}")
        self.adjustSize()
        self.move((parent.width() - self.width()) // 2 + 110, parent.height() - self.height() - 28)
        eff = QGraphicsOpacityEffect(self)
        self.setGraphicsEffect(eff)
        self.anim = QPropertyAnimation(eff, b"opacity", self, duration=160)
        self.anim.setStartValue(0.0)
        self.anim.setEndValue(1.0)
        self.show()
        self.raise_()
        self.anim.start()
        QTimer.singleShot(1500, self._out)

    def _out(self):
        self.anim.setDirection(QPropertyAnimation.Backward)
        self.anim.finished.connect(self.deleteLater)
        self.anim.start()


# ----------------------------------------------------------------------------- графіки
def nice_top(v):
    if v <= 0:
        return 1
    e = 10 ** int(math.floor(math.log10(v)))
    for m in (1, 1.5, 2, 2.5, 3, 4, 5, 6, 8, 10):
        if m * e >= v:
            return m * e
    return 10 * e


class RunsChart(QWidget):
    """Стовпчики по заходах (поділені на кольори мішків) або наростаючий підсумок. Підказка при наведенні."""

    def __init__(self, fmt_money, fmt_short, tip_lines):
        super().__init__()
        self.setMouseTracking(True)
        self.setMinimumHeight(190)
        self.data, self.mode, self.hover = [], "runs", None
        self.fmt_money, self.fmt_short, self.tip_lines = fmt_money, fmt_short, tip_lines
        self.empty_text = ""
        self.bars = []

    def set_data(self, data, mode=None, empty_text=""):
        """data: [(index, cycle, money, {green, purple, gold: value $}, unknown)]"""
        self.data = data
        if mode:
            self.mode = mode
        self.empty_text = empty_text
        self.hover = None
        self.update()

    def leaveEvent(self, _):
        self.hover = None
        self.update()

    def mouseMoveEvent(self, e):
        h = None
        for i, (x0, x1) in enumerate(self.bars):
            if x0 - 3 <= e.position().x() <= x1 + 3:
                h = i
                break
        if h != self.hover:
            self.hover = h
            self.update()

    def paintEvent(self, _):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        W, H = self.width(), self.height()
        self.bars = []
        if not self.data:
            p.setPen(QColor(P["dim"]))
            p.setFont(font(13))
            p.drawText(self.rect(), Qt.AlignCenter, self.empty_text)
            return
        pl, pr_, pt, pb = 58, 8, 10, 26
        ch = H - pt - pb
        vals = [d[2] for d in self.data]
        if self.mode == "total":
            acc, cum = 0, []
            for v in vals:
                acc += v
                cum.append(acc)
            vals = cum
        top = nice_top(max(vals) * 1.08 if vals else 1)
        p.setFont(num_font(11, 400))
        for i in range(5):
            y = pt + ch * i / 4
            p.setPen(QPen(QColor(P["line"]), 1, Qt.SolidLine if i == 4 else Qt.DashLine))
            p.drawLine(QPointF(pl, y), QPointF(W - pr_, y))
            p.setPen(QColor(P["dim"]))
            p.drawText(QRectF(0, y - 9, pl - 10, 18), Qt.AlignRight | Qt.AlignVCenter, self.fmt_short(top * (1 - i / 4)))
        n = len(self.data)
        slot = (W - pl - pr_) / max(n, 12)
        bw = max(6.0, min(28.0, slot * 0.58))
        base = pt + ch
        if self.mode == "total":
            path, area = QPainterPath(), QPainterPath()
            pts = []
            for i, v in enumerate(vals):
                x = pl + slot * i + slot / 2
                y = base - ch * v / top
                pts.append(QPointF(x, y))
                self.bars.append((x - slot / 2, x + slot / 2))
            path.moveTo(pts[0])
            for q in pts[1:]:
                path.lineTo(q)
            area.addPath(path)
            area.lineTo(pts[-1].x(), base)
            area.lineTo(pts[0].x(), base)
            area.closeSubpath()
            fill = QColor(P["accent"])
            fill.setAlphaF(0.12)
            p.fillPath(area, fill)
            p.setPen(QPen(QColor(P["accent"]), 2.4, Qt.SolidLine, Qt.RoundCap, Qt.RoundJoin))
            p.drawPath(path)
            for i, q in enumerate(pts):
                if i == self.hover or i == len(pts) - 1:
                    p.setBrush(QColor(P["surface"]))
                    p.setPen(QPen(QColor(P["accent"]), 2.4))
                    p.drawEllipse(q, 4.5, 4.5)
        else:
            for i, (idx, c, money, parts, unknown) in enumerate(self.data):
                x = pl + slot * i + (slot - bw) / 2
                h = max(3.0, ch * money / top)
                self.bars.append((x, x + bw))
                hov = self.hover == i
                r = QRectF(x, base - h, bw, h)
                clip = QPainterPath()
                clip.addRoundedRect(r, min(5, bw / 2), min(5, bw / 2))
                p.save()
                p.setClipPath(clip)
                if unknown or not sum(parts.values()):
                    col = QColor(P["line2"])
                    p.fillRect(r, col)
                else:
                    tot = sum(parts.values())
                    y = base
                    for b in ("green", "purple", "gold"):
                        if parts.get(b):
                            hh = h * parts[b] / tot
                            col = QColor(P[b])
                            if self.hover is not None and not hov:
                                col.setAlphaF(0.55)
                            p.fillRect(QRectF(x, y - hh, bw, hh + 0.5), col)
                            y -= hh
                p.restore()
        # підписи номерів заходів
        p.setFont(num_font(10, 400))
        p.setPen(QColor(P["dim"]))
        step = 1 if n <= 16 else (2 if n <= 32 else 4)
        for i, (idx, *_r) in enumerate(self.data):
            if i % step == 0 or i == n - 1:
                cx = pl + slot * i + slot / 2
                p.drawText(QRectF(cx - 20, base + 6, 40, 16), Qt.AlignCenter, str(idx))
        if self.hover is not None and self.hover < n:
            self._tip(p, self.hover, vals[self.hover] if self.mode == "total" else None)

    def _tip(self, p, i, total):
        lines = self.tip_lines(self.data[i], total)
        fm_b, fm = QFontMetrics(font(13, 600)), QFontMetrics(font(12))
        w = max(fm_b.horizontalAdvance(lines[0][0]), *(fm.horizontalAdvance(t) for t, _c, _b in lines[1:])) + 28
        h = 14 + 20 * len(lines)
        x0, x1 = self.bars[i]
        x = x1 + 12 if x1 + 12 + w < self.width() else x0 - 12 - w
        y = 8
        r = QRectF(x, y, w, h)
        sh = QColor(0, 0, 0, 40 if not P["dark"] else 120)
        p.setPen(Qt.NoPen)
        p.setBrush(sh)
        p.drawRoundedRect(r.translated(0, 3), 10, 10)
        p.setBrush(QColor(P["surface"]))
        p.setPen(QPen(QColor(P["line2"]), 1))
        p.drawRoundedRect(r, 10, 10)
        for k, (t, col, bold) in enumerate(lines):
            p.setFont(font(13, 600) if bold else font(12))
            p.setPen(QColor(col))
            p.drawText(QRectF(x + 14, y + 8 + 20 * k, w - 20, 20), Qt.AlignVCenter | Qt.AlignLeft, t)


class Donut(QWidget):
    """Частка мішків за кольором."""

    def __init__(self):
        super().__init__()
        self.setFixedSize(120, 120)
        self.parts, self.center = {}, ""

    def set(self, parts, center):
        self.parts, self.center = parts, center
        self.update()

    def paintEvent(self, _):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        r = QRectF(10, 10, 100, 100)
        tot = sum(self.parts.values())
        pen = QPen(QColor(P["surface2"] if P["dark"] else P["hover"]), 14, Qt.SolidLine, Qt.FlatCap)
        p.setPen(pen)
        p.drawArc(r, 0, 360 * 16)
        if tot:
            a = 90 * 16
            for b in ("green", "purple", "gold"):
                v = self.parts.get(b, 0)
                if v:
                    span = -int(360 * 16 * v / tot)
                    p.setPen(QPen(QColor(P[b]), 14, Qt.SolidLine, Qt.FlatCap))
                    p.drawArc(r, a, span)
                    a += span
        p.setPen(QColor(P["text"]))
        p.setFont(num_font(22, 600))
        p.drawText(QRectF(0, 0, 120, 120), Qt.AlignCenter, self.center)


class HistoryStrip(QWidget):
    """Останні N станів столу квадратиками: зібрано / не дозрів / не знайдено / ріс."""
    COL = {"ok": "accent", "not_ready": "amber", "miss": "red", "growing": "blue"}

    def __init__(self, n=24):
        super().__init__()
        self.n, self.items = n, []
        self.setFixedHeight(18)
        self.setMinimumWidth(120)

    def set(self, items):
        self.items = items[-self.n:]
        self.update()

    def paintEvent(self, _):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        gap = 3
        s = min(16.0, (self.width() - gap * (self.n - 1)) / self.n)
        p.setPen(Qt.NoPen)
        start = self.n - len(self.items)
        for i in range(self.n):
            x = i * (s + gap)
            st = self.items[i - start] if i >= start else None
            col = QColor(P[self.COL[st]]) if st in self.COL else QColor(P["surface2"] if P["dark"] else P["hover"])
            p.setBrush(col)
            p.drawRoundedRect(QRectF(x, 1, s, 16), 3, 3)


class RouteMap(QWidget):
    """Схема маршруту «згори»: за напрямком компаса і часом руху. Неточна, але видно форму маршруту,
    де столи і сейф, і де виділений крок."""
    DIRS = {"N": (0, -1), "E": (1, 0), "S": (0, 1), "W": (-1, 0)}

    def __init__(self):
        super().__init__()
        self.setMinimumSize(260, 260)
        self.route, self.sel = [], None
        self.empty_text = ""
        self.names = lambda s: ""

    def set(self, route, sel=None, empty_text=""):
        self.route, self.sel, self.empty_text = route, sel, empty_text
        self.update()

    def trace(self):
        """Точки шляху: [(x, y, крок_індекс, тип)]."""
        x = y = 0.0
        ang = 0.0  # 0 = N, 90 = E
        pts = [(x, y, -1, "start")]
        for i, s in enumerate(self.route):
            t = s.get("type")
            if t == "align" and s.get("heading") in self.DIRS:
                ang = "NESW".index(s["heading"]) * 90.0
                pts.append((x, y, i, "align"))
            elif t == "turn" and "deg" in s:
                ang = (ang + float(s["deg"])) % 360
            elif t == "move":
                keys = s.get("keys") or [s.get("key")]
                dx = dy = 0.0
                for k in keys:
                    off = {"w": 0, "d": 90, "s": 180, "a": 270}.get(k)
                    if off is None:
                        continue
                    a = math.radians(ang + off)
                    dx += math.sin(a)
                    dy -= math.cos(a)
                d = float(s.get("hold", 0))
                if dx or dy:
                    norm = math.hypot(dx, dy)
                    x += dx / norm * d
                    y += dy / norm * d
                pts.append((x, y, i, "move"))
            elif t in ("harvest", "deposit"):
                pts.append((x, y, i, t))
        return pts

    def paintEvent(self, _):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        W, H = self.width(), self.height()
        # сітка
        gc = QColor(P["line"])
        gc.setAlphaF(0.55)
        p.setPen(QPen(gc, 1))
        for gx in range(0, W, 24):
            p.drawLine(gx, 0, gx, H)
        for gy in range(0, H, 24):
            p.drawLine(0, gy, W, gy)
        pts = self.trace()
        if len(pts) < 2:
            p.setPen(QColor(P["dim"]))
            p.setFont(font(13))
            p.drawText(self.rect(), Qt.AlignCenter | Qt.TextWordWrap, self.empty_text)
            return
        xs, ys = [q[0] for q in pts], [q[1] for q in pts]
        minx, maxx, miny, maxy = min(xs), max(xs), min(ys), max(ys)
        span = max(maxx - minx, maxy - miny, 0.5)
        pad = 34
        k = min((W - 2 * pad) / max(maxx - minx, 0.3 * span), (H - 2 * pad) / max(maxy - miny, 0.3 * span))
        ox = (W - (maxx - minx) * k) / 2 - minx * k
        oy = (H - (maxy - miny) * k) / 2 - miny * k
        pos = [QPointF(ox + q[0] * k, oy + q[1] * k) for q in pts]
        # компас
        p.setFont(num_font(12, 600))
        p.setPen(QColor(P["dim"]))
        p.drawText(QRectF(W - 34, 6, 28, 18), Qt.AlignCenter, "N")
        p.drawLine(QPointF(W - 20, 26), QPointF(W - 20, 44))
        # лінія шляху
        path = QPainterPath(pos[0])
        for q in pos[1:]:
            path.lineTo(q)
        p.setPen(QPen(QColor(P["line2"]), 6, Qt.SolidLine, Qt.RoundCap, Qt.RoundJoin))
        p.drawPath(path)
        p.setPen(QPen(QColor(P["accent"]), 2.2, Qt.SolidLine, Qt.RoundCap, Qt.RoundJoin))
        p.drawPath(path)
        # виділений крок
        if self.sel is not None:
            for q, (x, y, i, t) in zip(pos, pts):
                if i == self.sel:
                    hl = QColor(P["lime"] if not P["dark"] else P["accent"])
                    hl.setAlphaF(0.55)
                    p.setPen(Qt.NoPen)
                    p.setBrush(hl)
                    p.drawEllipse(q, 13, 13)
                    break
        n_tab = 0
        for q, (x, y, i, t) in zip(pos, pts):
            if t == "harvest":
                n_tab += 1
                p.setPen(QPen(QColor(P["surface"]), 2))
                p.setBrush(QColor(P["accent"]))
                p.drawEllipse(q, 10, 10)
                p.setPen(QColor(P["on_accent"]))
                p.setFont(num_font(11, 700))
                p.drawText(QRectF(q.x() - 10, q.y() - 10, 20, 20), Qt.AlignCenter, str(n_tab))
            elif t == "deposit":
                p.setPen(QPen(QColor(P["surface"]), 2))
                p.setBrush(QColor(P["gold"]))
                p.drawRoundedRect(QRectF(q.x() - 10, q.y() - 10, 20, 20), 5, 5)
                p.drawPixmap(int(q.x() - 7), int(q.y() - 7), th.icon_pixmap("lock", "#ffffff", 14,
                                                                             self.devicePixelRatioF()))
            elif t == "start":
                p.setPen(QPen(QColor(P["text"]), 2))
                p.setBrush(QColor(P["surface"]))
                p.drawEllipse(q, 6, 6)


# ----------------------------------------------------------------------------- план кімнати
class PlanView(QWidget):
    """Схема кімнати згори для режиму «План»: столи, сховище, перешкоди, шлях і зупинки по порядку."""

    def __init__(self):
        super().__init__()
        self.setMinimumSize(280, 300)
        self.plan, self.legs, self.err = None, [], ""
        self.names = {}

    def set(self, plan, legs, err="", names=None):
        self.plan, self.legs, self.err = plan, legs or [], err
        self.names = names or {}
        self.update()

    def paintEvent(self, _):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        r = self.rect().adjusted(26, 22, -26, -22)
        if self.plan is None:
            p.setPen(QColor(P["dim"]))
            p.setFont(font(13))
            p.drawText(self.rect(), Qt.AlignCenter | Qt.TextWordWrap, self.err or "—")
            return
        pl = self.plan
        k = min(r.width() / pl.W, r.height() / pl.H)
        ox = r.x() + (r.width() - pl.W * k) / 2
        oy = r.y() + (r.height() - pl.H * k) / 2

        def pt(x, y):
            return QPointF(ox + x * k, oy + y * k)

        room = QRectF(pt(0, 0), pt(pl.W, pl.H))
        p.setPen(QPen(QColor(P["line2"]), 1.5))
        p.setBrush(QColor(P["surface2"]))
        p.drawRoundedRect(room, 6, 6)
        # сторони світу: що на компасі, коли дивишся вгору / праворуч / вниз / ліворуч на схемі
        p.setFont(font(11, 600))
        p.setPen(QColor(P["dim"]))
        for loc, (ax, ay, al) in {0: (0.5, -1, Qt.AlignHCenter | Qt.AlignBottom),
                                  90: (1, 0.5, Qt.AlignLeft | Qt.AlignVCenter),
                                  180: (0.5, 1, Qt.AlignHCenter | Qt.AlignTop),
                                  270: (0, 0.5, Qt.AlignRight | Qt.AlignVCenter)}.items():
            c = pl.compass(loc)
            lbl = "NESW"[int(round(c / 90)) % 4] if abs(c - round(c / 90) * 90) < 1 else f"{c:.0f}°"
            cx, cy = room.x() + room.width() * ax, room.y() + room.height() * max(0, min(1, ay))
            box = QRectF(cx - 40, cy - 20, 80, 20) if ay < 0 else QRectF(cx - 40, cy + 2, 80, 20) if ay > 1 else \
                QRectF(cx + 4, cy - 10, 20, 20) if ax >= 1 else QRectF(cx - 24, cy - 10, 20, 20)
            p.drawText(box, al, lbl)
        for o in pl.objects.values():
            kind = pl._kind(o)
            rr = QRectF(pt(o["x"], o["y"]), pt(o["x"] + o["w"], o["y"] + o["h"]))
            if kind == "table":
                p.setPen(QPen(QColor(P["purple"]), 1.2))
                p.setBrush(QColor(P["purple_soft"]))
            elif kind == "storage":
                p.setPen(QPen(QColor(P["gold"]), 1.6))
                p.setBrush(QColor(P["gold_soft"]))
            else:
                p.setPen(Qt.NoPen)
                p.setBrush(QColor(P["line2"]))
            p.drawRoundedRect(rr, 3, 3)
            if kind in ("table", "storage"):
                p.setPen(QColor(P["purple"] if kind == "table" else P["gold"]))
                p.setFont(font(max(9, min(13, int(k * 2.6))), 700))
                p.drawText(rr, Qt.AlignCenter, self.names.get(o["id"], o["id"]))
        # шлях
        pen = QPen(QColor(P["accent"]), 2.2)
        pen.setCapStyle(Qt.RoundCap)
        pen.setJoinStyle(Qt.RoundJoin)
        p.setPen(pen)
        for leg in self.legs:
            v = leg["via"]
            for a, b in zip(v, v[1:]):
                p.drawLine(pt(*a), pt(*b))
        # зупинки: номер — порядок фізичних зупинок біля столів
        seen = {}
        for leg in self.legs:
            s = tuple(leg["via"][-1])
            if leg["to"] != pl.storage and s not in seen:
                seen[s] = len(seen) + 1
        rad = max(7.0, k * 1.5)
        p.setFont(num_font(max(9, int(rad * 1.1)), 700))
        for s, n in seen.items():
            p.setPen(Qt.NoPen)
            p.setBrush(QColor(P["accent"]))
            p.drawEllipse(pt(*s), rad, rad)
            p.setPen(QColor(P["on_accent"]))
            p.drawText(QRectF(pt(*s).x() - rad, pt(*s).y() - rad, rad * 2, rad * 2), Qt.AlignCenter, str(n))
        hs = pl.stop(pl.storage)
        for xy, col, t in ((hs, P["gold"], "C"), (pl.start, P["blue"], "S")):
            if not xy:
                continue
            p.setPen(Qt.NoPen)
            p.setBrush(QColor(col))
            p.drawEllipse(pt(*xy), rad, rad)
            p.setPen(QColor("#ffffff"))
            p.drawText(QRectF(pt(*xy).x() - rad, pt(*xy).y() - rad, rad * 2, rad * 2), Qt.AlignCenter, t)
