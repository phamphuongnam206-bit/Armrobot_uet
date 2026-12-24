import math

import cv2
import numpy as np

F = 0.9880
K1 = -0.1172
K2 = -0.3899
CAM_H = 640.0
MARK_MM = 30.0
PAPER_MM = 40.0
PRINT_MM = 29.86
PAPER_DROP = 0.8
CELLS = 6
CELL_AT = (-0.24, -0.12, 0.0, 0.12, 0.24)
CELL_REACH = 0.3
CELL_STEP = 0.0167
CELL_N = 6
CELL_SD = 0.018
CELL_FLAT = 4.0
CORNER = np.array([[-0.5, -0.5], [0.5, -0.5], [0.5, 0.5], [-0.5, 0.5]]) * CELLS
TILT_SD = math.radians(4.0)
HEIGHT_SD = 40.0
BLEED = 1.0
BLEED_MAX = 2.5
KEEP_PX = 1.5
AVG_N = 30
SOLVE_AT = (1, 3, 8, 15, 30)
SQUARE = np.array([[-0.5, 0.5], [0.5, 0.5], [0.5, -0.5], [-0.5, -0.5]]) * MARK_MM


def solve_lsq(fun, x0, scale, iters=25, huber=None, tol=1e-6):
    x = np.asarray(x0, np.float64).copy()
    s = np.asarray(scale, np.float64)

    def loss(f):
        if huber is None:
            return float(f @ f)
        a = np.abs(f)
        return float(np.where(a <= huber, a * a, 2 * huber * a - huber * huber).sum())

    f = fun(x)
    c = loss(f)
    lam = 1e-3
    for _ in range(iters):
        jac = np.empty((len(f), len(x)))
        for k in range(len(x)):
            d = np.zeros_like(x)
            d[k] = 1e-3 * s[k]
            jac[:, k] = (fun(x + d) - f) / 1e-3
        if huber is None:
            jw, fw = jac, f
        else:
            a = np.abs(f)
            w = np.where(a <= huber, 1.0, np.sqrt(huber / np.maximum(a, 1e-12)))
            jw, fw = jac * w[:, None], f * w
        a, b = jw.T @ jw, jw.T @ fw
        gain = 0.0
        for _ in range(8):
            try:
                step = -np.linalg.solve(a + lam * np.diag(np.diag(a) + 1e-9), b)
            except np.linalg.LinAlgError:
                lam *= 6
                continue
            xn = x + step * s
            fn = fun(xn)
            cn = loss(fn)
            if cn < c:
                gain = c - cn
                x, f, c = xn, fn, cn
                lam = max(lam / 6, 1e-9)
                break
            lam *= 6
        if gain <= tol * max(c, 1e-9):
            break
    return x, f, c


def turn(a):
    return np.array([[math.cos(a), -math.sin(a)], [math.sin(a), math.cos(a)]])


def sample(img, pts):
    p = np.asarray(pts, np.float32)
    return cv2.remap(img, p[:, 0].reshape(1, -1), p[:, 1].reshape(1, -1), cv2.INTER_LINEAR,
                     borderMode=cv2.BORDER_REPLICATE).ravel()


def sharpen(gray, pts):
    c = np.asarray(pts, np.float32).reshape(-1, 1, 2).copy()
    crit = (cv2.TERM_CRITERIA_EPS + cv2.TERM_CRITERIA_MAX_ITER, 40, 0.005)
    r = max(3, int(round(0.08 * np.linalg.norm(c[1] - c[0]))))
    out = cv2.cornerSubPix(gray, c, (r, r), (-1, -1), crit).reshape(-1, 2).astype(np.float64)
    raw = np.asarray(pts, np.float64).reshape(-1, 2)
    return out if np.abs(out - raw).max() < r else raw


def cell_edges(ident, memo={}):
    if ident not in memo:
        book = cv2.aruco.getPredefinedDictionary(cv2.aruco.DICT_4X4_50)
        c = np.pad(cv2.aruco.generateImageMarker(book, int(ident), CELLS) > 127, 1, constant_values=True)
        out = [(k, r - 0.5, 1, 0, 1.0 if c[r, k] else -1.0) for r in range(1, CELLS + 1) for k in range(CELLS + 1) if c[r, k] != c[r, k + 1]]
        out += [(k - 0.5, r, 0, 1, 1.0 if c[r, k] else -1.0) for k in range(1, CELLS + 1) for r in range(CELLS + 1) if c[r, k] != c[r + 1, k]]
        memo[ident] = np.array(out, np.float64)
    return memo[ident]


def cell_quad(gray, quad, ident):
    q = np.asarray(quad, np.float64)
    g = cell_edges(ident)
    p, way, sign = g[:, :2], g[:, 2:4], g[:, 4:]
    to = cv2.getPerspectiveTransform((CORNER + CELLS / 2).astype(np.float32), q.astype(np.float32))
    at = lambda v: cv2.perspectiveTransform(v.reshape(-1, 1, 2), to).reshape(-1, 2)
    side = float(np.mean(np.linalg.norm(np.roll(q, -1, 0) - q, axis=1)))
    base = np.stack([at(p + way[:, ::-1] * w) for w in CELL_AT], 1)[:, :, None]
    step = np.stack([at(p + way[:, ::-1] * w + way * 0.1) for w in CELL_AT], 1)[:, :, None] / 0.1 - base / 0.1
    c = p - CELLS / 2
    f = np.hstack([sign, way, way[:, :1] * c, way[:, 1:] * c, (c * way).sum(1, keepdims=True) * c])
    hold = np.diag([1e-6] * 7 + [CELL_FLAT] * 2)
    s = np.arange(-CELL_REACH, CELL_REACH + 1e-6, CELL_STEP)
    lens = np.exp(-0.5 * (s / (0.57 * CELL_REACH)) ** 2)
    r, k = np.arange(len(g)), np.zeros(f.shape[1])
    for _ in range(CELL_N):
        mid = f @ k
        v = (base + step * (mid[:, None] + s)[:, None, :, None]).astype(np.float32).reshape(-1, len(s), 2)
        prof = cv2.remap(gray, v[..., 0], v[..., 1], cv2.INTER_LINEAR, borderMode=cv2.BORDER_REPLICATE).reshape(len(g), -1, len(s)).sum(1)
        m = -np.gradient(prof, axis=1) * sign * lens
        i = np.clip(m.argmax(1), 1, len(s) - 2)
        a, b, e = m[r, i - 1], m[r, i], m[r, i + 1]
        off = mid + s[i] + CELL_STEP * np.clip(0.5 * (a - e) / np.minimum(a - 2 * b + e, -1e-6), -1, 1)
        w = np.ones(len(g))
        for _ in range(6):
            k = np.linalg.solve(f.T @ (f * w[:, None]) + hold, f.T @ (w * off))
            w = 1.0 / (1.0 + ((off - f @ k) / CELL_SD) ** 2)
    d = np.column_stack([k[1] + CORNER @ k[3:5], k[2] + CORNER @ k[5:7]]) + CORNER * (CORNER @ k[7:])[:, None]
    if np.abs(d).max() > CELL_REACH:
        return q.mean(0) + (q - q.mean(0)) * (1 + 2 * BLEED / 80.0)
    q = at(CORNER + CELLS / 2 + d)
    return q.mean(0) + (q - q.mean(0)) * MARK_MM / PRINT_MM


def true_quad(gray, quad, ident=None):
    q = np.asarray(quad, np.float64)
    c = q.mean(0)
    side = float(np.mean(np.linalg.norm(np.roll(q, -1, 0) - q, axis=1)))
    k = side / 80.0
    inn, out, drop = [], [], []
    for i in range(4):
        a, b = q[i], q[(i + 1) % 4]
        d = (b - a) / np.linalg.norm(b - a)
        n = np.array([d[1], -d[0]])
        if (c - a) @ n > 0:
            n = -n
        t = np.linspace(0.15, 0.85, 24)[:, None]
        base = a * (1 - t) + b * t
        s = np.arange(-6.0, 24.0, 0.5) * k
        prof = np.median(np.stack([sample(gray, base + n * v) for v in s], 1), 0)
        g = np.gradient(prof, s)
        near, far = np.nonzero(s < 5 * k)[0], np.nonzero(s > 7 * k)[0]
        inn.append(s[near[np.argmax(g[near])]])
        out.append(s[far[np.argmin(g[far])]])
        drop.append(-float(g[far].min()) / max(1e-6, float(g[near].max())))
    if ident is not None and np.median(drop) < PAPER_DROP:
        return cell_quad(gray, q, ident)
    small, big = side + 2 * float(np.median(inn)), side + 2 * float(np.median(out))
    px = (small + big) / (MARK_MM + PAPER_MM)
    bleed = (MARK_MM * px - small) / 2
    if not 0.0 <= bleed <= BLEED_MAX * k or not 1.25 < big / small < 1.5:
        bleed = BLEED * k
        px = (small + 2 * bleed) / MARK_MM
    return c + (q - c) * (MARK_MM * px / side)


class Camera:
    def __init__(self, w=1920, h=1080):
        self.size(w, h)
        self.avg = {}
        self.solved = {}
        self.ready = False
        self.err = None
        self.base = None
        self.version = 0
        self.set(0.0, 0.0, CAM_H)

    def size(self, w, h):
        self.w, self.h = w, h
        self.f = F * w
        self.c = np.array([(w - 1) / 2.0, (h - 1) / 2.0])

    def set(self, rx, ry, height):
        self.rx, self.ry, self.height = float(rx), float(ry), float(height)
        r, _ = cv2.Rodrigues(np.array([self.rx, self.ry, 0.0]))
        self.rot = r @ np.diag([1.0, -1.0, -1.0])

    def project(self, pts, z=None):
        p = np.asarray(pts, np.float64)
        if z is not None:
            p = p.reshape(-1, 2)
            p = np.column_stack([p, np.full(len(p), float(z))])
        q = (p.reshape(-1, 3) - [0.0, 0.0, self.height]) @ self.rot.T
        x = q[:, :2] / q[:, 2:3]
        r2 = (x * x).sum(1, keepdims=True)
        return x * (1 + K1 * r2 + K2 * r2 * r2) * self.f + self.c

    def lift(self, px, z=0.0):
        d = (np.asarray(px, np.float64).reshape(-1, 2) - self.c) / self.f
        x = d.copy()
        for _ in range(15):
            r2 = (x * x).sum(1, keepdims=True)
            x = d / (1 + K1 * r2 + K2 * r2 * r2)
        v = np.column_stack([x, np.ones(len(x))]) @ self.rot
        return v[:, :2] * ((z - self.height) / v[:, 2])[:, None]

    def scale(self, z=0.0):
        return self.f / (self.height - z)

    def fit(self, quads):
        ids = sorted(quads)
        x0, xs = [self.rx, self.ry, self.height], [0.01, 0.01, 10.0]
        for i in ids:
            q = quads[i]
            xy = self.lift([q.mean(0)])[0]
            a, b = self.lift([q[0], q[1]])
            x0 += [xy[0], xy[1], math.atan2(b[1] - a[1], b[0] - a[0])]
            xs += [10.0, 10.0, 0.05]
        k = self.w / 1920.0

        def fun(p):
            self.set(*p[:3])
            out = [np.array([p[0] / TILT_SD, p[1] / TILT_SD, (p[2] - CAM_H) / HEIGHT_SD]) * 0.5]
            for j, i in enumerate(ids):
                x, y, a = p[3 + 3 * j:6 + 3 * j]
                out.append(((self.project(SQUARE @ turn(a).T + [x, y], 0.0) - quads[i]) / k).ravel())
            return np.concatenate(out)

        x, f, _ = solve_lsq(fun, x0, xs, huber=2.0)
        self.set(*x[:3])
        self.err = float(np.sqrt(np.mean(np.sum(f[3:].reshape(-1, 2) ** 2, 1))))
        self.quads = {i: np.asarray(quads[i], np.float64).copy() for i in ids}
        self.mark_xy = {i: x[3 + 3 * j:6 + 3 * j].copy() for j, i in enumerate(ids)}
        self.ready = True
        self.version += 1
        self.set_base()

    def set_base(self):
        m = self.mark_xy
        if 1 in m and 2 in m:
            d = m[2][:2] - m[1][:2]
            self.base = (m[1][:2].copy(), math.atan2(d[1], d[0]))
        elif self.base is None and m:
            i = min(m)
            self.base = (m[i][:2].copy(), 0.0)

    def table(self, xy):
        if self.base is None:
            return np.asarray(xy, np.float64)
        o, a = self.base
        return (np.asarray(xy, np.float64) - o) @ turn(a)

    def world(self, xy):
        if self.base is None:
            return np.asarray(xy, np.float64)
        o, a = self.base
        return o + np.asarray(xy, np.float64) @ turn(a).T

    def update(self, found, gray):
        if gray.shape[1] != self.w or gray.shape[0] != self.h:
            self.size(gray.shape[1], gray.shape[0])
            self.avg, self.solved, self.ready = {}, {}, False
        k = self.w / 1920.0
        fresh = [m for m in found if not m.get("held")]
        if not fresh:
            return False
        need = False
        gf = None
        for m in fresh:
            raw = np.asarray(m["pts"], np.float64)
            a = self.avg.get(m["id"])
            if a is not None and np.abs(raw.mean(0) - a["raw"]).max() > KEEP_PX * k:
                a = None
            if a is None:
                a = self.avg[m["id"]] = {"sum": np.zeros((4, 2)), "n": 0, "raw": raw.mean(0)}
                need = need or m["id"] in self.solved or len(self.solved) < 4
            if a["n"] >= AVG_N:
                continue
            if gf is None:
                gf = cv2.GaussianBlur(gray, (0, 0), 0.7).astype(np.float32)
            a["sum"] += true_quad(gf, sharpen(gray, raw), m["id"])
            a["n"] += 1
            a["raw"] += (raw.mean(0) - a["raw"]) / a["n"]
        have = {i: a["n"] for i, a in self.avg.items() if any(m["id"] == i for m in found)}
        self.avg = {i: a for i, a in self.avg.items() if i in have}
        due = any(n in SOLVE_AT and self.solved.get(i) != n for i, n in have.items())
        if not (need or due or set(have) != set(self.solved)):
            return False
        if len(have) < 3 and self.ready and not need and set(have) <= set(self.solved):
            return False
        self.fit({i: a["sum"] / a["n"] for i, a in self.avg.items()})
        self.solved = dict(have)
        return True
