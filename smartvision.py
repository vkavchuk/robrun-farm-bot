"""Зір «розумного» режиму: що бот бачить на кадрі гри.

- іконки над столами: листок з галочкою (дозрів) і листок з годинником (росте);
- напрямок камери з компаса вгорі (OCR цифр і букв);
- меню взаємодії праворуч від прицілу: GROW TABLE / LARGE SAFE / WARDROBE…;
- «фото місця» біля сховища (ORB), щоб повертатися до нього по картинці, а не по кроках;
- чи рухається картинка (щоб помітити, що персонаж уперся).

Без Qt і без клавіатури: лише numpy/cv2, тож модуль легко перевіряти на збережених кадрах.
"""
import os
import re
import sys

import cv2
import numpy as np

_HERE = getattr(sys, "_MEIPASS", os.path.dirname(os.path.abspath(__file__)))
_LEAF_N = 24


def _load_leaves():
    out = []
    for name in ("smart_leaf.png", "smart_leaf2.png"):
        p = os.path.join(_HERE, "templates", name)
        img = cv2.imdecode(np.fromfile(p, dtype=np.uint8), cv2.IMREAD_GRAYSCALE) if os.path.exists(p) else None
        if img is not None:
            out.append(cv2.resize((img > 127).astype(np.uint8), (_LEAF_N, _LEAF_N), interpolation=cv2.INTER_NEAREST))
    return out


def _leaf_score(mask, leaves):
    """Наскільки біла пляма схожа на листок з іконки (IoU 0..1)."""
    if not leaves:
        return 1.0
    m = cv2.resize(mask.astype(np.uint8), (_LEAF_N, _LEAF_N), interpolation=cv2.INTER_NEAREST)
    best = 0.0
    for t in leaves:
        inter = float((m & t).sum())
        union = float((m | t).sum()) or 1.0
        best = max(best, inter / union)
    return best

LABELS = {"N": 0, "NE": 45, "E": 90, "SE": 135, "S": 180, "SW": 225, "W": 270, "NW": 315}


# ----------------------------------------------------------------------------- іконки над столами
def _masks(bgr):
    b, g, r = (bgr[..., i].astype(np.int16) for i in range(3))
    mx = np.maximum(np.maximum(b, g), r)
    mn = np.minimum(np.minimum(b, g), r)
    white = (mn > 185) & (mx - mn < 60)            # білий листок / годинник
    # салатова галочка; на стиснених скрінах вона бліда, тому межа м'яка
    lime = (g - np.maximum(r, b) > 12) & (g > 150)
    return white, lime


class MarkerFinder:
    """Шукає іконки столів. Спершу кандидати — білі плями відповідного розміру,
    далі перевірка: поруч рамка іконки, салатова галочка (дозрів) або білий годинник (росте)."""

    def __init__(self, min_leaf=17, max_leaf=170, hud=None):
        self.min_leaf, self.max_leaf = min_leaf, max_leaf
        self.leaves = _load_leaves()
        self.min_shape = 0.38
        self.max_y = 0.5
        # частки екрану, де ігровий інтерфейс (компас, мінікарта, чат, панель знизу) — там іконок столів не буває
        self.hud = hud if hud is not None else [
            (0.0, 0.0, 1.0, 0.085),    # верх: компас, FPS
            (0.0, 0.0, 0.15, 0.22),    # мінікарта
            (0.0, 0.64, 0.2, 1.0),     # чат і список гравців
            (0.0, 0.88, 1.0, 1.0),     # нижня панель: зброя, кнопки
            (0.94, 0.7, 1.0, 1.0),     # кнопки праворуч
            (0.5, 0.53, 0.72, 0.78),   # меню взаємодії біля прицілу
        ]

    def find(self, bgr):
        H, W = bgr.shape[:2]
        k = 1.0
        if W > 1400:  # для швидкості шукаємо на зменшеному кадрі
            k = 1400.0 / W
            small = cv2.resize(bgr, None, fx=k, fy=k, interpolation=cv2.INTER_AREA)
        else:
            small = bgr
        white, lime = _masks(small)
        h, w = white.shape
        for (x0, y0, x1, y1) in self.hud:
            white[int(y0 * h):int(y1 * h), int(x0 * w):int(x1 * w)] = False
        wm = cv2.morphologyEx(white.astype(np.uint8), cv2.MORPH_CLOSE, np.ones((3, 3), np.uint8))
        n, lab, st, _ = cv2.connectedComponentsWithStats(wm, 8)
        out = []
        lo, hi = self.min_leaf * k * 1.4, self.max_leaf * k * 1.4
        for i in range(1, n):
            x, y, bw, bh, area = st[i]
            size = max(bw, bh)
            if size < lo * 0.7 or size > hi or area < 12:
                continue
            fill = area / float(bw * bh)
            if fill > 0.75 or fill < 0.12 or bw > bh * 2.2 or bh > bw * 2.2:
                continue  # суцільна лампа / текст / лінія
            shape = _leaf_score(lab[y:y + bh, x:x + bw] == i, self.leaves)
            if shape < self.min_shape:
                continue  # біла пляма, але не листок (папір, лампа, текст)
            if y + bh / 2 > h * self.max_y:
                continue  # іконки висять високо над столами — нижче середини екрану їх не буває
            m = self._classify(small, white, lime, x, y, bw, bh)
            if m:
                m["shape"] = round(shape, 2)
                m = {kk: (v / k if kk in ("x", "y", "w", "h") else v) for kk, v in m.items()}
                out.append(m)
        out = self._dedupe(out)
        out.sort(key=lambda m: -m["h"])
        return out

    @staticmethod
    def _classify(img, white, lime, x, y, bw, bh):
        s = max(bw, bh)
        # іконка: квадрат ~1.7 розміру листка, листок у верхній лівій частині, значок — праворуч знизу
        x0, y0 = max(0, int(x - s * 0.35)), max(0, int(y - s * 0.35))
        x1, y1 = min(img.shape[1], int(x + s * 1.45)), min(img.shape[0], int(y + s * 1.45))
        if x1 - x0 < 8 or y1 - y0 < 8:
            return None
        # значок праворуч знизу від центру листка
        cx, cy = x + bw * 0.5, y + bh * 0.5
        bx0, by0 = int(cx), int(cy)
        bx1, by1 = min(img.shape[1], int(cx + s * 0.95)), min(img.shape[0], int(cy + s * 0.95))
        badge_lime = lime[by0:by1, bx0:bx1].sum()
        area_badge = max(1, (bx1 - bx0) * (by1 - by0))
        # галочка салатова, годинник білий, листок рожево-білий. На стиснених кадрах галочка бліда,
        # тому порівнюємо «зеленість» світлих пікселів значка з листком.
        def greenness(px):
            px = px.reshape(-1, 3).astype(np.int16)
            if len(px) == 0:
                return None
            bright = px[px.max(axis=1) > 170]
            if len(bright) < 4:
                return None
            return float((bright[:, 1] - np.maximum(bright[:, 0], bright[:, 2])).mean())
        g_badge = greenness(img[by0:by1, bx0:bx1])
        g_leaf = greenness(img[y:int(cy), x:int(cx)])
        ready = badge_lime >= max(4, area_badge * 0.012) or (
            g_badge is not None and g_leaf is not None and g_badge - g_leaf > 9 and g_badge > 3)
        lime_all = lime[y0:y1, x0:x1].sum()
        if lime_all > (x1 - x0) * (y1 - y0) * 0.35:
            return None  # велика салатова пляма — це не іконка
        # рамка іконки: темніша за листок, порівняно однорідна
        patch = cv2.cvtColor(img[y0:y1, x0:x1], cv2.COLOR_BGR2GRAY)
        wpatch = white[y0:y1, x0:x1]
        bg = patch[~wpatch]
        if bg.size < 10 or bg.mean() > 165:
            return None
        growing = False
        if not ready:
            # годинник: біле кільце з темним центром праворуч знизу
            ring = white[by0:by1, bx0:bx1]
            dens = ring.mean() if ring.size else 0
            growing = 0.12 < dens < 0.7
            if not growing:
                return None
        conf = min(1.0, 0.5 + (badge_lime / area_badge) * 4 if ready else 0.55)
        return {"x": (x0 + x1) / 2.0, "y": (y0 + y1) / 2.0, "w": float(x1 - x0), "h": float(y1 - y0),
                "ready": bool(ready), "conf": round(float(conf), 2)}

    @staticmethod
    def _dedupe(ms):
        out = []
        for m in sorted(ms, key=lambda m: (-m["ready"], -m["h"])):
            if any(abs(m["x"] - o["x"]) < max(m["w"], o["w"]) * 0.6 and abs(m["y"] - o["y"]) < max(m["h"], o["h"]) * 0.6
                   for o in out):
                continue
            out.append(m)
        return out


# ----------------------------------------------------------------------------- ромбики ◇
class DiamondFinder:
    """Білі ромбики ◇, якими гра позначає предмети для взаємодії (стіл, сейф, шафа, полиця).
    Видно навіть тоді, коли над столом нема іконки. Пошук — шаблон справжнього ромбика по карті
    локального контрасту (світліше за околицю), кілька масштабів."""

    HUD = [(0, 0, 1, 0.085), (0, 0, 0.15, 0.22), (0, 0.6, 0.22, 1), (0, 0.88, 1, 1), (0.94, 0.55, 1, 1)]

    def __init__(self, thr=0.7, y_range=(0.25, 0.88)):
        p = os.path.join(_HERE, "templates", "smart_diamond.png")
        base = cv2.imdecode(np.fromfile(p, dtype=np.uint8), cv2.IMREAD_GRAYSCALE) if os.path.exists(p) else None
        self.tpl = []
        if base is not None:
            base = base.astype(np.float32)
            self.tpl = [cv2.resize(base, None, fx=f, fy=f, interpolation=cv2.INTER_LINEAR) for f in (0.8, 1.0, 1.25, 1.55)]
        self.thr, self.y_range = thr, y_range

    def find(self, bgr):
        """[{'x', 'y'}] у координатах кадру; ромбики на стелі (вище y_range) відкидаються."""
        if not self.tpl:
            return []
        H, W = bgr.shape[:2]
        k = 1600.0 / W
        s = cv2.resize(bgr, None, fx=k, fy=k, interpolation=cv2.INTER_AREA) if abs(k - 1) > 1e-3 else bgr
        g = cv2.cvtColor(s, cv2.COLOR_BGR2GRAY).astype(np.float32)
        c = np.clip(g - cv2.blur(g, (13, 13)), 0, None)
        h, w = c.shape
        for x0, y0, x1, y1 in self.HUD:
            c[int(y0 * h):int(y1 * h), int(x0 * w):int(x1 * w)] = 0
        best = np.zeros_like(c)
        for t in self.tpl:
            r = cv2.matchTemplate(c, t, cv2.TM_CCOEFF_NORMED)
            th, tw = t.shape
            sl = (slice(th // 2, th // 2 + r.shape[0]), slice(tw // 2, tw // 2 + r.shape[1]))
            best[sl] = np.maximum(best[sl], r)
        mx = cv2.dilate(best, np.ones((11, 11), np.uint8))
        ys, xs = np.where((best >= self.thr) & (best == mx))
        out = []
        for y, x in zip(ys, xs):
            if not (self.y_range[0] * h < y < self.y_range[1] * h):
                continue
            pk = c[max(0, y - 6):y + 7, max(0, x - 6):x + 7]
            if pk.max() < 35 or c[y - 1:y + 2, x - 1:x + 2].mean() > pk.max() * 0.45:
                continue  # тьмяне або з повним центром — не ромбик
            out.append({"x": x / k, "y": y / k, "score": round(float(best[y, x]), 2)})
        return out


# ----------------------------------------------------------------------------- компас
COMPASS_REGION = (0.33, 0.035, 0.34, 0.04)   # частки екрану: смуга з градусами


def parse_heading(words, strip_w):
    """Слова OCR зі смуги компаса → напрямок камери в градусах (0 = N, 90 = E).
    words: [(текст, x, y, w, h)] у координатах смуги шириною strip_w."""
    pts = []
    for t, x, y, w, h in words:
        t = t.strip().upper().replace("O", "0")
        val = None
        if t in LABELS:
            val = LABELS[t]
        elif re.fullmatch(r"\d{2,3}", t):
            v = int(t)
            if v % 15 == 0 and 0 < v < 360:
                val = v
        if val is not None:
            pts.append((x + w / 2.0, val))
    if len(pts) < 2:
        return None, 0.0
    pts.sort()
    # розгорнути через 0/360 (… 330, 345, N(0), 15 …)
    xs, ds = [pts[0][0]], [pts[0][1]]
    for x, d in pts[1:]:
        prev = ds[-1]
        while d < prev - 180:
            d += 360
        while d > prev + 180:
            d -= 360
        xs.append(x)
        ds.append(d)
    xs, ds = np.array(xs), np.array(ds, dtype=float)
    if len(xs) >= 3:
        a, b = np.polyfit(xs, ds, 1)
        resid = np.abs(ds - (a * xs + b))
        keep = resid < 6
        if keep.sum() >= 2 and keep.sum() < len(xs):
            a, b = np.polyfit(xs[keep], ds[keep], 1)
    else:
        a = (ds[1] - ds[0]) / max(1e-6, xs[1] - xs[0])
        b = ds[0] - a * xs[0]
    if not (0.05 < a < 2.0):  # градусів на піксель смуги — неправдоподібно
        return None, 0.0
    heading = (a * (strip_w / 2.0) + b) % 360
    return float(heading), float(a)


def angle_diff(a, b):
    """Найкоротша різниця b - a у градусах (-180..180]."""
    d = (b - a) % 360
    return d - 360 if d > 180 else d


# ----------------------------------------------------------------------------- меню взаємодії
MENU_REGION = (0.5, 0.52, 0.2, 0.2)   # праворуч і нижче прицілу: «GROW TABLE / Harvest»

# назви сховищ, у які можна скласти мішки (заголовок меню біля прицілу)
STORAGE_WORDS = ("SAFE", "WARDROBE", "CLOSET", "CABINET", "LOCKER", "STORAGE", "CHEST", "DRAWER", "DRESSER",
                 "CUPBOARD", "STASH", "NIGHTSTAND", "NIGHT STAND", "BEDSIDE", "COMMODE", "SIDEBOARD")
# меню з пунктом Open, яке НЕ сховище (двері, ворота, авто…)
NOT_STORAGE = ("DOOR", "GATE", "GARAGE", "HATCH", "WINDOW", "CAR", "VEHICLE", "TRUCK", "VAN", "SHUTTER",
               "FRIDGE", "LAPTOP", "COMPUTER", "PHONE", "SHIPMENT", "MAP")


def menu_title(words):
    """Перший рядок меню (заголовок): 'LARGE SAFE', 'GROW TABLE', 'WARDROBE'…"""
    ws = [w for w in words if w[0].strip()]
    if not ws:
        return ""
    top = min(w[2] for w in ws)
    hh = max(4, max(w[4] for w in ws if w[2] <= top + 2))
    line = sorted((w for w in ws if w[2] <= top + hh * 0.6), key=lambda w: w[1])
    return " ".join(w[0].strip().upper() for w in line)


def parse_menu(words, extra=()):
    """Що за меню біля прицілу: ('table' | 'storage' | None, чи є пункт Harvest, заголовок).
    extra — назви сховищ, яких бот навчився (наприклад, заголовок меню, перед яким стартували)."""
    text = " ".join(w[0] for w in words).upper()
    title = menu_title(words)
    kind = None
    if "GROW" in text or "TABLE" in text or "HARVEST" in text:
        kind = "table"
    elif any(k in text for k in STORAGE_WORDS) or any(e and e in text for e in extra):
        kind = "storage"
    elif title and any(w[0].strip().upper() == "OPEN" for w in words) and \
            not any(k in text.split() for k in NOT_STORAGE):
        kind = "storage"   # невідома назва, але відкривається — найімовірніше, сховище (тумба, комод…)
    return kind, ("HARVEST" in text), title


def _white_px(bgr):
    """Скільки «білих» пікселів тексту (яскраві і без кольору — рамка вибору лаймова, її не рахуємо)."""
    import cv2
    if bgr is None or bgr.size == 0:
        return 0
    hsv = cv2.cvtColor(bgr, cv2.COLOR_BGR2HSV)
    return int(((hsv[..., 2] > 200) & (hsv[..., 1] < 70)).sum())


def harvest_state(crop, words):
    """Меню столу біля прицілу: 'ready' (пункт Harvest яскравий), 'growing' (Harvest сірий — ще росте),
    'other' (меню, але не стола), None (меню не видно). crop — картинка, з якої взяті words."""
    text = " ".join(w[0] for w in words).upper()
    if not words:
        return None, {}
    if not ("GROW" in text or "TABLE" in text or "HARVEST" in text):
        return "other", {"text": text}
    def find(name):
        for w in words:
            if w[0].strip().upper().startswith(name):
                return w
        return None
    hv, op, mo = find("HARVEST"), find("OPEN"), find("MODIF")
    info = {"text": text}
    # рядок Harvest: або знайдене слово, або рядок над «Open» (OCR іноді не читає пункт у рамці вибору)
    if op is not None:
        lh = (mo[2] - op[2]) if mo is not None and mo[2] > op[2] else op[4] * 1.9
        ref = op
    elif mo is not None:
        lh, ref = mo[4] * 1.9, mo
    else:
        ref, lh = None, 0
    if hv is not None:
        x, y, w, h = hv[1], hv[2], hv[3], hv[4]
    elif ref is not None:
        x, y, w, h = ref[1], ref[2] - lh, max(ref[3], ref[4] * 4.5), ref[4]
    else:
        return None, info
    H, W = crop.shape[:2]
    def box(x, y, w, h):
        return crop[max(0, int(y)):min(H, int(y + h) + 1), max(0, int(x)):min(W, int(x + w) + 1)]
    hpx = _white_px(box(x, y, w, h))
    if ref is not None:
        rpx = _white_px(box(ref[1], ref[2], ref[3], ref[4])) / max(1.0, ref[3]) * max(1.0, w)
    else:
        rpx = h * w * 0.18
    info.update(harvest_px=hpx, ref_px=round(rpx, 1))
    if rpx <= 0:
        return None, info
    return ("ready" if hpx >= rpx * 0.45 else "growing"), info


def storage_label(title):
    """Як показувати сховище людям: 'сейф' / 'шафа' / заголовок як є."""
    t = (title or "").upper()
    if "SAFE" in t:
        return "safe"
    if any(k in t for k in ("NIGHTSTAND", "NIGHT STAND", "BEDSIDE")):
        return "nightstand"
    if any(k in t for k in ("WARDROBE", "CLOSET", "CABINET", "LOCKER", "CUPBOARD", "DRESSER", "DRAWER")):
        return "wardrobe"
    return "storage"


# ----------------------------------------------------------------------------- «фото місця»
class Landmark:
    """Як виглядає місце біля сховища — щоб знайти його з будь-якої точки кімнати.
    Особливі точки ORB на кадрі без інтерфейсу і без персонажа; збіг рахується через RANSAC,
    тож випадкові збіги (до ~10) відсікаються порогом min_inliers."""

    W = 1280
    MASK = [(0, 0, 1, 0.085), (0, 0, 0.15, 0.22), (0, 0.64, 0.2, 1), (0, 0.88, 1, 1), (0.94, 0.6, 1, 1),
            (0.27, 0.35, 0.6, 1.0)]  # компас, мінікарта, чат, панель знизу, кнопки, персонаж

    def __init__(self, min_inliers=15):
        self.orb = cv2.ORB_create(2000, scaleFactor=1.2, nlevels=10)
        self.clahe = cv2.createCLAHE(2.0, (8, 8))
        self.bf = cv2.BFMatcher(cv2.NORM_HAMMING)
        self.min_inliers = min_inliers
        self.kp = self.des = None
        self.size = None

    def _feats(self, bgr):
        k = self.W / float(bgr.shape[1])
        s = cv2.resize(bgr, None, fx=k, fy=k, interpolation=cv2.INTER_AREA)
        g = self.clahe.apply(cv2.cvtColor(s, cv2.COLOR_BGR2GRAY))
        H, W = g.shape
        m = np.full((H, W), 255, np.uint8)
        for x0, y0, x1, y1 in self.MASK:
            m[int(y0 * H):int(y1 * H), int(x0 * W):int(x1 * W)] = 0
        kp, des = self.orb.detectAndCompute(g, m)
        return kp, des, g.shape

    def fit(self, bgr):
        self.kp, self.des, self.size = self._feats(bgr)
        return self.des is not None and len(self.kp) >= 40

    @property
    def ok(self):
        return self.des is not None

    def locate(self, bgr):
        """Де на кадрі точка, на яку дивився бот, коли знімав «фото» (центр кадру).
        Повертає {'x': частка ширини, 'scale': >1 — ми ближче, ніж були, 'inliers'} або None."""
        if self.des is None:
            return None
        kp, des, shape = self._feats(bgr)
        if des is None or len(kp) < 10:
            return None
        good = [m for m, n in (p for p in self.bf.knnMatch(self.des, des, k=2) if len(p) == 2)
                if m.distance < 0.75 * n.distance]
        if len(good) < self.min_inliers:
            return None
        a = np.float32([self.kp[m.queryIdx].pt for m in good])
        b = np.float32([kp[m.trainIdx].pt for m in good])
        M, inl = cv2.estimateAffinePartial2D(a, b, method=cv2.RANSAC, ransacReprojThreshold=6)
        if M is None:
            return None
        n = int(inl.sum())
        scale = float(np.hypot(M[0, 0], M[1, 0]))
        if n < self.min_inliers or not 0.3 < scale < 3.5:
            return None
        cx, cy = self.size[1] / 2.0, self.size[0] / 2.0
        x, y = M @ np.array([cx, cy, 1.0])
        return {"x": float(x) / shape[1], "y": float(y) / shape[0], "scale": scale, "inliers": n}

    def save(self, path, bgr):
        small = cv2.resize(bgr, (self.W, int(bgr.shape[0] * self.W / bgr.shape[1])), interpolation=cv2.INTER_AREA)
        ok, buf = cv2.imencode(".png", small)
        if ok:
            buf.tofile(path)

    @classmethod
    def load(cls, path, min_inliers=15):
        if not path or not os.path.exists(path):
            return None
        img = cv2.imdecode(np.fromfile(path, dtype=np.uint8), cv2.IMREAD_COLOR)
        if img is None:
            return None
        lm = cls(min_inliers)
        return lm if lm.fit(img) else None


# ----------------------------------------------------------------------------- рух
def motion(prev, cur):
    """Наскільки змінився кадр (0..255). Маленьке значення під час ходьби — персонаж уперся."""
    if prev is None or cur is None:
        return 255.0
    a = cv2.resize(cv2.cvtColor(prev, cv2.COLOR_BGR2GRAY), (160, 90), interpolation=cv2.INTER_AREA)
    b = cv2.resize(cv2.cvtColor(cur, cv2.COLOR_BGR2GRAY), (160, 90), interpolation=cv2.INTER_AREA)
    # середня частина кадру: без інтерфейсу і без самого персонажа знизу
    return float(np.abs(a[12:60].astype(np.int16) - b[12:60].astype(np.int16)).mean())


def frac_box(shape, frac):
    H, W = shape[:2]
    x, y, w, h = frac
    return int(W * x), int(H * y), int(W * (x + w)), int(H * (y + h))


def draw(bgr, markers, heading=None, menu=None, target=None, dias=()):
    """Картинка «що бачить бот» — для вікна перевірки і для журналу."""
    out = bgr.copy()
    H, W = out.shape[:2]
    t = max(2, W // 900)
    for d in dias or ():
        cv2.circle(out, (int(d["x"]), int(d["y"])), 9 * t, (255, 200, 80), t)
    for i, m in enumerate(markers):
        c = (80, 230, 160) if m["ready"] else (60, 170, 255)
        x0, y0 = int(m["x"] - m["w"] / 2), int(m["y"] - m["h"] / 2)
        x1, y1 = int(m["x"] + m["w"] / 2), int(m["y"] + m["h"] / 2)
        cv2.rectangle(out, (x0, y0), (x1, y1), c, t + (2 if target is i else 0))
        cv2.putText(out, ("READY" if m["ready"] else "GROW"), (x0, max(12, y0 - 6)), cv2.FONT_HERSHEY_SIMPLEX,
                    0.45 * t, c, t)
    cv2.line(out, (W // 2, int(H * 0.1)), (W // 2, int(H * 0.9)), (255, 255, 255), 1)
    lines = []
    if heading is not None:
        lines.append(f"heading {heading:.0f}")
    if menu:
        lines.append(f"menu {menu}")
    for i, s in enumerate(lines):
        cv2.putText(out, s, (W // 2 + 12, int(H * 0.14) + i * 22 * t), cv2.FONT_HERSHEY_SIMPLEX, 0.6 * t,
                    (255, 255, 255), t)
    return out
