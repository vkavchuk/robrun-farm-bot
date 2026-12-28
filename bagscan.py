"""
Підрахунок мішків у відкритому сейфі ROB RUN.

* Де мішки — шаблон іконки Harvest Bag (templates/harvest_bag.png).
* Колір — фон клітинки: зелений, фіолетовий або золотий.
* Скільки в стаку — цифра в правому нижньому куті клітинки:
  спершу Windows OCR (вбудований у Windows 10/11), а одиночні цифри, які OCR
  часто не бачить, — за формою: бот запам'ятовує, як виглядає кожна цифра,
  з чисел, які OCR прочитав успішно (templates/digits.npz).
* Сума — лічильник «$158.000» над панеллю LARGE SAFE: до і після складання.
"""

import asyncio
import os
import re

import cv2
import numpy as np

GLYPH = (16, 24)  # розмір, до якого зводиться кожна цифра


# ----------------------------------------------------------------------------- OCR
class Ocr:
    def __init__(self):
        self.ok, self.error = False, ""
        try:
            from winrt.windows.globalization import Language
            from winrt.windows.graphics.imaging import BitmapAlphaMode, BitmapPixelFormat, SoftwareBitmap
            from winrt.windows.media.ocr import OcrEngine
            from winrt.windows.storage.streams import DataWriter
            self._sb, self._fmt, self._alpha, self._dw = SoftwareBitmap, BitmapPixelFormat, BitmapAlphaMode, DataWriter
            eng = None
            for tag in ("en-US", "en-GB"):
                try:
                    eng = OcrEngine.try_create_from_language(Language(tag))
                except Exception:
                    eng = None
                if eng:
                    break
            self.eng = eng or OcrEngine.try_create_from_user_profile_languages()
            self.ok = self.eng is not None
            if not self.ok:
                self.error = "нема мовного пакета OCR"
        except Exception as e:  # pragma: no cover - залежить від Windows
            self.error = repr(e)

    def words(self, bgr, scale=2.0):
        """Слова на картинці: [(текст, x, y, w, h)] у координатах вхідної картинки."""
        if not self.ok or bgr is None or bgr.size == 0:
            return []
        img = cv2.resize(bgr, None, fx=scale, fy=scale, interpolation=cv2.INTER_CUBIC)
        bgra = np.ascontiguousarray(cv2.cvtColor(img, cv2.COLOR_BGR2BGRA))
        h, w = bgra.shape[:2]
        dw = self._dw()
        dw.write_bytes(bytes(bgra.tobytes()))
        bmp = self._sb.create_copy_from_buffer(dw.detach_buffer(), self._fmt.BGRA8, w, h,
                                              self._alpha.PREMULTIPLIED)

        async def run():
            return await self.eng.recognize_async(bmp)

        res = asyncio.run(run())
        out = []
        for ln in res.lines:
            for wd in ln.words:
                b = wd.bounding_rect
                out.append((wd.text, b.x / scale, b.y / scale, b.width / scale, b.height / scale))
        return out


# ----------------------------------------------------------------------------- цифри за формою
def _norm(mask):
    ys, xs = np.nonzero(mask)
    m = mask[ys.min():ys.max() + 1, xs.min():xs.max() + 1]
    h, w = m.shape
    W = max(w, int(round(h * GLYPH[0] / GLYPH[1])))
    pad = (W - w) // 2
    m = cv2.copyMakeBorder(m, 0, 0, pad, W - w - pad, cv2.BORDER_CONSTANT, value=0)
    return cv2.resize(m.astype(np.float32), GLYPH, interpolation=cv2.INTER_AREA)


def glyphs(crop, thr=175):
    """Білі цифри на картинці → список нормалізованих гліфів зліва направо."""
    if crop is None or crop.size == 0:
        return []
    g = cv2.cvtColor(crop, cv2.COLOR_BGR2GRAY) if crop.ndim == 3 else crop
    m = (g > thr).astype(np.uint8)
    n, lab, st, _ = cv2.connectedComponentsWithStats(m, 8)
    H = crop.shape[0]
    comps = [(st[i, 0], i) for i in range(1, n)
             if st[i, 3] >= max(6, H * 0.3) and st[i, 4] >= 10 and st[i, 3] >= st[i, 2] * 0.9]
    return [_norm((lab == i).astype(np.uint8) * 255) for _, i in sorted(comps)]


class Digits:
    MAX_PER_DIGIT = 8

    def __init__(self, path):
        self.path = path
        self.lib = {}
        try:
            data = np.load(path)
            for k in data.files:
                self.lib.setdefault(k.split("_")[0], []).append(data[k].astype(np.float32))
        except Exception:
            pass

    def known(self):
        return "".join(sorted(self.lib))

    def save(self):
        try:
            arrs = {f"{d}_{i}": a for d, lst in self.lib.items() for i, a in enumerate(lst)}
            os.makedirs(os.path.dirname(self.path), exist_ok=True)
            with open(self.path, "wb") as f:
                np.savez_compressed(f, **arrs)
        except Exception:
            pass

    def learn(self, crop, text):
        digits = re.sub(r"\D", "", text)
        if not digits:
            return False
        gl = None
        for thr in (175, 150, 130, 110):  # білі цифри на мішках, сірі — у сумі сейфа
            g = glyphs(crop, thr)
            if text.lstrip().startswith("$") and len(g) == len(digits) + 1:
                g = g[1:]  # знак $
            if len(g) == len(digits):
                gl = g
                break
        if gl is None:
            return False
        changed = False
        for d, g in zip(digits, gl):
            lst = self.lib.setdefault(d, [])
            if len(lst) < self.MAX_PER_DIGIT:
                lst.append(g)
                changed = True
        return changed

    def classify(self, g):
        best, bd = 0.0, None
        for d, lst in self.lib.items():
            for t in lst:
                sc = float(cv2.matchTemplate(g, t, cv2.TM_CCOEFF_NORMED)[0, 0])
                if sc > best:
                    best, bd = sc, d
        return bd, best

    def read(self, crop, min_score=0.72):
        """Число за формою цифр; пробує кілька порогів яскравості, бере найвпевненіше."""
        best = (0.0, None)
        for thr in (175, 150, 200, 130):
            gl = glyphs(crop, thr)
            if not gl or len(gl) > 3:
                continue
            out, worst = "", 1.0
            for g in gl:
                d, sc = self.classify(g)
                if d is None:
                    worst = 0.0
                    break
                out += d
                worst = min(worst, sc)
            if worst >= min_score and worst > best[0]:
                best = (worst, int(out))
        return best[1]


# ----------------------------------------------------------------------------- сейф
COLORS = ("green", "purple", "gold")  # від дешевшого до дорожчого


def bag_color(bgr_patch):
    """Колір фону клітинки: 'green', 'purple', 'gold' або None."""
    if bgr_patch is None or bgr_patch.size == 0:
        return None
    b, g, r = [float(x) for x in bgr_patch.reshape(-1, 3).mean(axis=0)]
    if g - r > 10 and g - b > 12:
        return "green"
    if r - b > 25 and g - b > 15:
        return "gold"
    if b - g > 8 and r - g > 8:
        return "purple"
    return None


OCR_FIX = str.maketrans({"o": "0", "O": "0", "ø": "0", "Ø": "0", "D": "0", "Q": "0", "l": "1", "I": "1",
                         "|": "1", "i": "1", "S": "5", "s": "5", "B": "8", "Z": "2", "z": "2", "g": "9"})


def parse_money(text):
    """«$158.000» → 158000; виправляє типові помилки OCR (o→0, l→1, S→5…)."""
    if "$" not in text:
        return None
    text = "$" + text.split("$", 1)[1].translate(OCR_FIX)
    m = re.search(r"\$\s*([\d][\d.,\s]*)", text)
    if not m:
        return None
    digits = re.sub(r"\D", "", m.group(1))
    return int(digits) if digits else None


class BagScanner:
    """bag_tpl — сірий шаблон іконки мішка; tpl_scale — масштаб шаблону під поточний екран."""

    def __init__(self, ocr, digits):
        self.ocr, self.digits = ocr, digits

    @staticmethod
    def find_icons(gray, tpl, thr=0.8):
        if tpl is None or tpl.shape[0] > gray.shape[0] or tpl.shape[1] > gray.shape[1]:
            return []
        res = cv2.matchTemplate(gray, tpl, cv2.TM_CCOEFF_NORMED)
        th, tw = tpl.shape[:2]
        pts = []
        res = res.copy()
        for _ in range(80):
            _, sc, _, loc = cv2.minMaxLoc(res)
            if sc < thr:
                break
            cx, cy = loc[0] + tw // 2, loc[1] + th // 2
            pts.append((cx, cy, float(sc)))
            x0, y0 = max(0, loc[0] - tw), max(0, loc[1] - th)
            res[y0:loc[1] + th, x0:loc[0] + tw] = -1
        return pts

    def scan(self, bgr, bag_tpl, thr=0.8):
        """bgr — скріншот панелі BAG. Повертає список мішків:
        {x, y (центр у координатах bgr), color, count (int або None), source}."""
        gray = cv2.cvtColor(bgr, cv2.COLOR_BGR2GRAY)
        icons = self.find_icons(gray, bag_tpl, thr)
        if not icons:
            return []
        cell = bag_tpl.shape[1] * 1.975  # клітинка ≈ 2 ширини іконки
        words = []
        try:
            words = [w for w in self.ocr.words(bgr, 2.0) if re.fullmatch(r"\d{1,4}", w[0])]
        except Exception:
            words = []
        bags = []
        H, W = bgr.shape[:2]

        def crop(x0, y0, x1, y1):
            return bgr[max(0, int(y0)):min(H, int(y1)), max(0, int(x0)):min(W, int(x1))]

        for t, x, y, w, h in words:  # вчимо форму цифр з усіх прочитаних чисел (патрони 360, стаки 10…)
            self.digits.learn(crop(x - 2, y - 2, x + w + 2, y + h + 2), t)

        for cx, cy, sc in icons:
            # іконка трохи вище-лівіше центру клітинки; фон видно біля лівого краю
            patch = crop(cx - 0.36 * cell, cy - 0.25 * cell, cx - 0.25 * cell, cy)
            color = bag_color(patch)
            box = (cx - 0.05 * cell, cy + 0.18 * cell, cx + 0.6 * cell, cy + 0.66 * cell)
            num_crop = crop(*box)
            count, source = None, None
            for t, x, y, w, h in words:
                mx, my = x + w / 2, y + h / 2
                if box[0] <= mx <= box[2] and box[1] <= my <= box[3]:
                    count, source = int(t), "ocr"
                    break
            if count is None:
                count = self.digits.read(num_crop)
                source = "shape" if count is not None else None
            if count is not None and not 1 <= count <= 99:
                count, source = None, None
            bags.append({"x": cx, "y": cy, "color": color, "count": count, "source": source, "score": sc})
        return bags

    def read_moneys(self, bgr):
        """Усі суми «$158.000» на картинці: [(значення, x центру в пікселях bgr)]."""
        out = []
        try:
            H, W = bgr.shape[:2]
            for t, x, y, w, h in self.ocr.words(bgr, 2.0):
                v = parse_money(t)
                if v is not None:
                    sub = bgr[max(0, int(y - 2)):min(H, int(y + h + 2)), max(0, int(x - 2)):min(W, int(x + w + 2))]
                    self.digits.learn(sub, t)
                    out.append((v, x + w / 2))
        except Exception:
            return []
        return out

    def read_money(self, bgr):
        """Число «$158.000» з картинки (заголовок панелі сейфа)."""
        vals = self.read_moneys(bgr)
        return vals[-1][0] if vals else None


def bag_value(counts, prices):
    return sum(counts.get(c, 0) * float(prices.get(c) or 0) for c in COLORS)


def summarize(bags, prices, money_diff=None):
    """Підсумок по кольорах. Якщо кількість у якомусь стаку не прочиталась —
    добираємо з різниці суми сейфа (якщо вона є), інакше рахуємо стак як 1."""
    out = {c: 0 for c in COLORS}
    out.update(unknown_stacks=0, estimated=False)
    unknown = []
    for b in bags:
        col = b["color"] if b["color"] in COLORS else "gold"
        if b["count"] is None:
            unknown.append(col)
        else:
            out[col] += b["count"]
    if unknown:
        out["unknown_stacks"] = len(unknown)
        out["estimated"] = True
        known_val = bag_value(out, prices)
        if money_diff and money_diff > known_val and len(set(unknown)) == 1 and prices.get(unknown[0]):
            col = unknown[0]
            n = int(round((money_diff - known_val) / float(prices[col])))
            out[col] += max(len(unknown), n)
        else:
            for col in unknown:
                out[col] += 1
    out["value"] = bag_value(out, prices)
    return out


def split_money(diff, prices, max_n=400):
    """Мішки не розпізнались, але сума відома: якщо є рівно один спосіб скласти її
    з цілих мішків трьох кольорів — повертаємо {'green', 'purple', 'gold'}, інакше None."""
    pr = {c: float(prices.get(c) or 0) for c in COLORS}
    if not diff or any(v <= 0 for v in pr.values()):
        return None
    sols = []
    for gr in range(0, min(max_n, int(diff // pr["green"])) + 1):
        for pu in range(0, min(max_n, int((diff - gr * pr["green"]) // pr["purple"])) + 1):
            rest = diff - gr * pr["green"] - pu * pr["purple"]
            go = round(rest / pr["gold"])
            if go >= 0 and abs(rest - go * pr["gold"]) < 1:
                sols.append({"green": gr, "purple": pu, "gold": go})
                if len(sols) > 1:
                    return None
    return sols[0] if sols else None
