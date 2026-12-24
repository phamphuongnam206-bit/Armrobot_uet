import cv2
import numpy as np

from bg import arm_mask

STEP = 8
HALF = 2
PAPER_IN = 1.17
PAPER_OUT = 1.62
LIGHT_ON = 0.45
LIGHT_OFF = 0.36
SWITCH_N = 6
FIT_EVERY = 12
BINS = 64
INK_RANGE = (0.12, 0.6)
CAST_MAX = 0.035
FIT_N = 8
FIT_UP = 0.05
FIT_DOWN = 0.03
BACK_LIM = (0.55, 1.35)
MIX = np.array([[0.8660, -0.8660, 0.0], [0.5, 0.5, -1.0], [1 / 3, 1 / 3, 1 / 3]], np.float32)
DARK_FROM = (0.22, 0.34)
DARK_SPAN = 0.15
PLAIN = (0.13, 0.25)
TOP = 200.0
LIT = 250.0
FLOOR = 0.13
CAP = 0.42
MASK_K = 0.38
MASK_MIN = 0.085
GAIN_MM = 11.0
LIT_MIN = 0.04
NOISE_STEP = 6
NOISE_MIN = 0.005
PX_MM = 2.96
CLIP_LEVEL = 250
DEEP = 0.36
BLACK_INK = 0.3
ARM_TOUCH = 6
ARM_MIN_MM2 = 150.0


def basis(h, w):
    y, x = np.mgrid[0:h, 0:w].astype(np.float32)
    u, v = (x + 0.5) / w * 2 - 1, (y + 0.5) / h * 2 - 1
    return np.stack([np.ones_like(u), u, v, u * u, u * v, v * v], 2)


def table_ink(small, ok):
    v = small[ok]
    s = v.sum(1)
    keep = s > 60
    v, s = v[keep], s[keep]
    if len(v) < 50:
        return None
    a = v[:, :2] / s[:, None]
    lo, hi = INK_RANGE
    ij = np.clip(((a - lo) / (hi - lo) * BINS).astype(int), 0, BINS - 1)
    h = np.bincount(ij[:, 0] * BINS + ij[:, 1], (s / 765.0) ** 1.5, BINS * BINS).reshape(BINS, BINS).astype(np.float32)
    h = cv2.GaussianBlur(h, (0, 0), 1.0)
    i, j = np.unravel_index(int(h.argmax()), h.shape)
    c = np.array([lo + (i + 0.5) / BINS * (hi - lo), lo + (j + 0.5) / BINS * (hi - lo)])
    near = np.abs(a - c).max(1) < CAST_MAX
    return np.median(a[near], 0) if near.sum() > 30 else c


def back_fit(small, ok):
    ink = table_ink(small, ok)
    if ink is None:
        return None
    s = small.sum(2)
    a = small[..., :2] / np.maximum(s, 1.0)[..., None]
    same = ok & (np.abs(a - ink).max(2) < CAST_MAX)
    if same.sum() < 50:
        return None
    mid = float(np.percentile(s[same], 70))
    same &= (s > 0.55 * mid) & (small.max(2) < CLIP_LEVEL)
    if same.sum() < 50:
        return None
    b = basis(*s.shape)
    m, v, t = b[same], small[same], s[same]
    fit = np.full(len(t), mid, np.float32)
    ridge = np.diag([0.0, 1.0, 1.0, 3.0, 3.0, 3.0]) * 0.002 * len(t)
    for _ in range(FIT_N):
        r = t / np.maximum(fit, 1.0) - 1.0
        w = 1.0 / (1.0 + (r / np.where(r > 0, FIT_UP, FIT_DOWN)) ** 2) ** 2
        mw = m * w[:, None]
        k = np.linalg.solve(m.T @ mw + ridge, mw.T @ v)
        fit = (m @ k).sum(1)
    back = b @ k
    level = np.median(back[ok], 0)
    return np.minimum(np.clip(back, level * BACK_LIM[0], level * BACK_LIM[1]), 255.0).astype(np.float32)


class Table:
    def __init__(self):
        self.reset()

    def reset(self):
        self.light = None
        self.votes = 0
        self.age = 0
        self.inv = None
        self.key = None
        self.level = 0.0
        self.burn = 0.0
        self.gain = (1.0, 1.0, 1.0, 1.0)

    def state(self):
        if self.light is None:
            return None
        return {"light": bool(self.light), "level": round(self.level) if self.light else None, "burn": round(self.burn, 2) if self.light else 0.0}

    def ratio(self, gray, quads):
        out = []
        h, w = gray.shape
        for q in quads:
            q = np.asarray(q, np.float32).reshape(-1, 2)
            c = q.mean(0)
            t = np.linspace(0, 1, 9)[:-1, None]
            ring = np.vstack([q[i] * (1 - t) + q[(i + 1) % 4] * t for i in range(4)]) - c
            v = []
            for s in (PAPER_IN, PAPER_OUT):
                p = np.round(ring * s + c).astype(int)
                p = p[(p[:, 0] >= 0) & (p[:, 0] < w) & (p[:, 1] >= 0) & (p[:, 1] < h)]
                v.append(float(np.median(gray[p[:, 1], p[:, 0]])) if len(p) > 8 else 0.0)
            if v[0] > 20:
                out.append(v[1] / v[0])
        return float(np.median(out)) if out else None

    def is_light(self, gray, quads):
        r = self.ratio(gray, quads)
        if r is None:
            return bool(self.light)
        if self.light is None:
            self.light = r > (LIGHT_ON + LIGHT_OFF) / 2
        want = r > (LIGHT_OFF if self.light else LIGHT_ON)
        self.votes = self.votes + 1 if want != self.light else 0
        if self.votes >= SWITCH_N:
            self.light, self.votes, self.inv = want, 0, None
        return self.light

    def split(self, frame, area, block, k):
        h, w = frame.shape[:2]
        ys, xs = np.nonzero(area.any(1))[0], np.nonzero(area.any(0))[0]
        x0, y0 = int(xs[0]) * HALF // STEP * STEP, int(ys[0]) * HALF // STEP * STEP
        x1, y1 = min(w, (int(xs[-1]) + 1) * HALF), min(h, (int(ys[-1]) + 1) * HALF)
        x1, y1 = x0 + (x1 - x0) // STEP * STEP, y0 + (y1 - y0) // STEP * STEP
        crop = cv2.GaussianBlur(frame[y0:y1, x0:x1], (0, 0), 1.0 * max(k, 0.5))
        lw, lh = (x1 - x0) // STEP, (y1 - y0) // STEP
        low = lambda img: cv2.resize(img, (lw, lh), interpolation=cv2.INTER_AREA)
        half = (slice(y0 // HALF, y1 // HALF), slice(x0 // HALF, x1 // HALF))
        size = ((x1 - x0) // HALF, (y1 - y0) // HALF)
        key = (x0, y0, x1, y1)
        self.age += 1
        small = low(crop).astype(np.float32)
        ok = (low((area[half] & (1 - block[half])).astype(np.float32)) > 0.99)
        if self.inv is None or self.key != key or self.age >= FIT_EVERY:
            back = back_fit(small, ok)
            if back is None:
                back = np.full(small.shape, max(60.0, float(np.percentile(small, 80))), np.float32)
            self.level = float(np.median(back.mean(2)))
            white = np.maximum(np.median(back.reshape(-1, 3), 0), 1.0)
            self.gain = (*(float(v) for v in white.mean() / white), 1.0)
            self.burn = float((small.min(2) > CLIP_LEVEL)[ok].mean()) if ok.any() else 0.0
            self.inv = cv2.resize(1.0 / back, (x1 - x0, y1 - y0), interpolation=cv2.INTER_LINEAR)
            self.key, self.age = key, 0
        q = cv2.multiply(crop.astype(np.float32), self.inv)
        mean = cv2.transform(q, MIX[2:])
        t = cv2.transform(cv2.min(q, (1.0, 1.0, 1.0, 1.0)), MIX)
        ink = cv2.magnitude(t[..., 0], t[..., 1])
        if (small.min(2) > CLIP_LEVEL - 25).any():
            glare = cv2.inRange(crop, (CLIP_LEVEL,) * 3, (255,) * 3)
            ink = cv2.bitwise_and(ink, ink, mask=cv2.bitwise_not(glare))
        r = max(1, int(round(GAIN_MM * PX_MM * k / STEP)))
        disk = cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (2 * r + 1, 2 * r + 1))
        core = np.ones((2, 2), np.uint8)
        inside = low(area[half].astype(np.float32)) > 0.5
        clear = low(block[half].astype(np.float32)) < 0.01

        def peak(v):
            v = cv2.erode(np.where(inside & clear, v, 0.0).astype(np.float32), core)
            return cv2.dilate(v, disk)

        big = lambda v: cv2.resize(v, (x1 - x0, y1 - y0), interpolation=cv2.INTER_LINEAR)
        need = np.clip((PLAIN[1] - peak(low(ink))) / (PLAIN[1] - PLAIN[0]), 0.0, 1.0)
        limit = cv2.GaussianBlur(DARK_FROM[0] + (DARK_FROM[1] - DARK_FROM[0]) * need, (0, 0), 1.0)
        dark = cv2.min(cv2.max(cv2.subtract(big(limit), mean) * (1.0 / DARK_SPAN), 0.0), 1.0)
        diff = cv2.magnitude(ink, dark)
        top = cv2.GaussianBlur(np.clip(peak(low(diff)), FLOOR, CAP), (0, 0), 1.0)
        soft = np.zeros((h, w), np.float32)
        tone = np.zeros((h, w), np.float32)
        soft[y0:y1, x0:x1] = cv2.min(cv2.multiply(diff, big(TOP / top)), TOP)
        tone[y0:y1, x0:x1] = mean
        a, b = mean[::NOISE_STEP, ::NOISE_STEP], mean[::NOISE_STEP, 4::NOISE_STEP]
        n = min(a.shape[1], b.shape[1])
        noise = max(NOISE_MIN, 1.05 * float(np.median(np.abs(a[:, :n] - b[:, :n]))))
        d = cv2.resize(diff, size, interpolation=cv2.INTER_AREA)
        cut = cv2.resize(np.maximum(MASK_K * top, MASK_MIN), size, interpolation=cv2.INTER_LINEAR)
        mask = np.zeros(area.shape, np.uint8)
        mask[half] = (d > cut) & (area[half] > 0) & (block[half] == 0)
        deep = np.zeros(area.shape, bool)
        grey = cv2.resize(mean, size, interpolation=cv2.INTER_AREA)
        deep[half] = (grey < DEEP) & (cv2.resize(ink, size, interpolation=cv2.INTER_AREA) < BLACK_INK * (grey + 0.05))
        return {"soft": soft, "tone": tone, "mask": mask, "deep": deep, "box": (x0, y0, x1, y1), "ink": t, "noise": noise}

    def arm(self, calm, mask, deep, area, k):
        purple = arm_mask(cv2.multiply(calm, self.gain)) & (area > 0)
        busy = cv2.morphologyEx(((mask & deep) | purple).astype(np.uint8), cv2.MORPH_CLOSE, np.ones((3, 3), np.uint8))
        n, lab, st, _ = cv2.connectedComponentsWithStats(busy)
        rim = (area > 0) & (cv2.erode(area, np.ones((2 * ARM_TOUCH + 1,) * 2, np.uint8), borderValue=0) == 0)
        least = ARM_MIN_MM2 * (PX_MM * k / HALF) ** 2
        body = np.zeros(area.shape, bool)
        for i in np.unique(lab[rim & (busy > 0)]):
            if i == 0:
                continue
            x, y, w, h = (int(v) for v in st[i][:4])
            s = (slice(y, y + h), slice(x, x + w))
            me = lab[s] == i
            if (me & purple[s]).sum() >= least:
                body[s] |= me & (purple[s] | deep[s])
        return body, purple & ~body
