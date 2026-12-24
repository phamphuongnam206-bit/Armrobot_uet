import math
import pathlib
import sys

import cv2
import numpy as np

ROOT = pathlib.Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "vision"))

from camera import Camera, turn
from dims import FLOORS, OBJ_H, OBJ_R, SIDES, SLOT_R, SLOT_ROT, SLOT_X, SLOT_Y, TRAY_H, TRAY_L, TRAY_W, rect, ring
from markers import Markers
from trayfit import lay, slot_ring

REAL = ROOT / "tests" / "vision" / "data" / "real"
UP = 3


def load(name):
    p = REAL / name
    return cv2.imread(str(p if p.exists() else REAL / "live" / name))


def solve(img):
    mk = Markers()
    found = mk.detect(img)
    cam = Camera(img.shape[1], img.shape[0])
    cam.update(found, cv2.cvtColor(img, cv2.COLOR_BGR2GRAY))
    return mk, found, cam


class Scene:
    def __init__(self, img, cam, seed=0, blur=0.9, top=360.0, noise=2.0, light=(0.5, 0.6), wall=(148.0, 75.0),
                 tint=(1.0, 1.0, 1.0)):
        self.img = img.astype(np.float32)
        self.cam = cam
        self.rng = np.random.default_rng(seed)
        self.blur, self.top, self.noise = blur, top, noise
        n = np.array([light[0], light[1], 1.0])
        self.light = n / np.linalg.norm(n)
        self.wall = wall
        self.tint = np.array(tint, np.float32)
        self.dim = 0.45
        self.items = []
        self.trays = []

    def tray(self, kind, x, y, deg, slot=0.8, full=(), floor=0):
        p = np.array([x, y, math.radians(deg)])
        self.trays.append({"kind": kind, "p": p, "slot": slot})
        for s in full:
            c = lay(p, np.array([[SLOT_X[s], SLOT_Y[kind][s]]]))[0]
            z = FLOORS[kind][floor % len(FLOORS[kind])]
            if s == "cau":
                z = TRAY_H[kind] - OBJ_R[s] + math.sqrt(max(0.0, OBJ_R[s] ** 2 - SLOT_R[kind][s] ** 2))
            self.add(s, c[0], c[1], deg + SLOT_ROT.get(s, 0.0), z0=z)["inside"] = True
        return self.trays[-1]

    def side_level(self, n):
        flat = self.light[:2] / max(1e-9, float(np.linalg.norm(self.light[:2])))
        return self.wall[0] + self.wall[1] * max(0.0, float(n @ flat))

    def add(self, shape, x, y, deg=0.0, r=None, h=OBJ_H, z0=0.0):
        self.items.append(dict(z0=float(z0), inside=False, shape=shape, x=float(x), y=float(y), a=math.radians(deg), r=float(r or OBJ_R[shape]), h=float(h)))
        return self.items[-1]

    def window(self, pts, pad=14):
        x0, y0 = np.floor(pts.min(0)).astype(int) - pad
        x1, y1 = np.ceil(pts.max(0)).astype(int) + pad
        return max(0, x0), max(0, y0), min(self.cam.w, x1), min(self.cam.h, y1)

    def draw(self):
        out = self.img.copy()
        eye = np.array([0.0, 0.0, self.cam.height])
        for t in self.trays:
            self.box(out, t, eye)
        for o in sorted(self.items, key=lambda v: -math.hypot(v["x"], v["y"])):
            self.one(out, o, eye)
        if self.noise:
            out += self.rng.normal(0.0, self.noise, out.shape).astype(np.float32)
        return np.clip(out, 0, 255).astype(np.uint8)

    def walls(self, buf, wgt, q, low, high, eye, c, ox, oy):
        for i in range(len(q)):
            j = (i + 1) % len(q)
            mid, e = (q[i] + q[j]) / 2, q[j] - q[i]
            n = np.array([e[1], -e[0]]) / max(np.linalg.norm(e), 1e-9)
            if n @ (mid - c) < 0:
                n = -n
            if n @ (eye[:2] - mid) > 0:
                self.fill(buf, wgt, np.array([low[i], low[j], high[j], high[i]]), self.side_level(n), ox, oy)

    def blend(self, out, buf, wgt, x0, y0, x1, y1):
        back = cv2.resize(out[y0:y1, x0:x1], (buf.shape[1], buf.shape[0]), interpolation=cv2.INTER_LINEAR)
        soft = cv2.GaussianBlur(np.where(wgt[..., None] > 0, buf, back), (0, 0), self.blur * UP)
        near = cv2.dilate(wgt, np.ones((8 * UP + 1, 8 * UP + 1), np.uint8))
        small = cv2.resize(soft, (x1 - x0, y1 - y0), interpolation=cv2.INTER_AREA)
        near = cv2.resize(near, (x1 - x0, y1 - y0), interpolation=cv2.INTER_AREA)[..., None]
        out[y0:y1, x0:x1] = np.where(near > 0.99, small, out[y0:y1, x0:x1])

    def box(self, out, t, eye):
        kind, p = t["kind"], t["p"]
        q = lay(p, rect(TRAY_L, TRAY_W))
        low, high = self.cam.project(q, 0.0), self.cam.project(q, TRAY_H[kind])
        x0, y0, x1, y1 = self.window(np.vstack([low, high]))
        size = ((y1 - y0) * UP, (x1 - x0) * UP)
        buf, wgt = np.zeros(size + (3,), np.float32), np.zeros(size, np.float32)
        self.walls(buf, wgt, q, low, high, eye, p[:2], x0, y0)
        self.fill(buf, wgt, high, self.top, x0, y0)
        for s in SLOT_X:
            self.hole(buf, wgt, kind, s, p, t["slot"], x0, y0)
        self.blend(out, buf, wgt, x0, y0, x1, y1)

    def hole(self, buf, wgt, kind, s, p, slot, ox, oy):
        ring_ = lay(p, slot_ring(kind, s, 90))
        rim = self.cam.project(ring_, TRAY_H[kind])
        flat = self.light[:2] / max(1e-9, float(np.linalg.norm(self.light[:2])))
        cut = np.zeros(wgt.shape, np.uint8)
        cv2.fillPoly(cut, [self.fine(rim, ox, oy)], 1, cv2.LINE_8, 4)
        yy, xx = np.nonzero(cut)
        mid = rim.mean(0)
        far = float(np.linalg.norm(rim - mid, axis=1).max())
        g = (((xx + 0.5) / UP - 0.5 + ox - mid[0]) * -flat[0] + ((yy + 0.5) / UP - 0.5 + oy - mid[1]) * flat[1]) / far
        level = np.full(len(xx), 255.0 * slot)
        if s == "cau":
            level += 60.0 * (g + 0.6)
        else:
            low = np.zeros(wgt.shape, np.uint8)
            cv2.fillPoly(low, [self.fine(self.cam.project(ring_, TRAY_H[kind] - 12.0), ox, oy)], 1, cv2.LINE_8, 4)
            level = np.where(low[yy, xx] > 0, level * 1.1 + 45.0 * g, level)
        buf[yy, xx] = np.clip(level, 0, 255)[:, None] * self.tint

    def fine(self, poly, ox, oy):
        return np.round(((poly - [ox, oy] + 0.5) * UP - 0.5) * 16).astype(np.int32)

    def fill(self, buf, wgt, poly, level, ox, oy):
        p = self.fine(poly, ox, oy)
        cv2.fillPoly(buf, [p], [float(level * t) for t in self.tint], cv2.LINE_8, 4)
        cv2.fillPoly(wgt, [p], 1.0, cv2.LINE_8, 4)

    def one(self, out, o, eye):
        cam = self.cam
        r, h, z0 = o["r"], o["h"], o["z0"]
        dark = -self.light[:2] / self.light[2]
        if o["shape"] == "cau":
            c = np.array([o["x"], o["y"], z0 + r])
            v = eye - c
            d = np.linalg.norm(v)
            v = v / d
            e = np.array([v[2], 0.0, -v[0]])
            e /= np.linalg.norm(e)
            f = np.cross(v, e)
            rim = cam.project(c + v * (r * r / d) + r * math.sqrt(1 - (r / d) ** 2) * (ring(0, 1.0, count=180)[:, :1] * e + ring(0, 1.0, count=180)[:, 1:] * f))
            shade = cam.project(ring(0, r * 0.9, count=90) + [o["x"], o["y"]] + dark * r, z0)
            pts = np.vstack([rim, shade])
        else:
            q = ring(SIDES[o["shape"]], r, count=120) @ turn(o["a"]).T + [o["x"], o["y"]]
            low, high = cam.project(q, z0), cam.project(q, z0 + h)
            shade = cam.project(q + dark * h * 0.45, z0)
            pts = np.vstack([low, high, shade])
        x0, y0, x1, y1 = self.window(pts)
        if x1 - x0 < 4 or y1 - y0 < 4:
            return
        size = ((y1 - y0) * UP, (x1 - x0) * UP)
        dim = np.zeros(size, np.float32)
        hull = cv2.convexHull((pts if o["shape"] == "cau" else np.vstack([low, shade])).astype(np.float32)).reshape(-1, 2)
        cv2.fillPoly(dim, [np.round(((hull - [x0, y0] + 0.5) * UP - 0.5) * 16).astype(np.int32)], 1.0, cv2.LINE_8, 4)
        dim = cv2.resize(cv2.GaussianBlur(dim, (0, 0), 3.5 * UP), (x1 - x0, y1 - y0), interpolation=cv2.INTER_AREA)
        out[y0:y1, x0:x1] *= (1.0 - self.dim * dim)[..., None]
        buf = np.zeros(size + (3,), np.float32)
        wgt = np.zeros(size, np.float32)
        if o["shape"] == "cau":
            self.fill(buf, wgt, rim, 1.0, x0, y0)
            m = wgt > 0
            yy, xx = np.nonzero(m)
            px = np.stack([(xx + 0.5) / UP - 0.5 + x0, (yy + 0.5) / UP - 0.5 + y0], 1)
            g = cam.lift(px, 0.0)
            ray = np.column_stack([g, np.zeros(len(g))]) - eye
            ray /= np.linalg.norm(ray, axis=1, keepdims=True)
            b = ray @ (eye - c)
            t = -b - np.sqrt(np.maximum(b * b - (d * d - r * r), 0.0))
            n = (eye + t[:, None] * ray - c) / r
            flat = self.light[:2] / max(1e-9, float(np.linalg.norm(self.light[:2])))
            side = self.wall[0] + self.wall[1] * np.maximum(0.0, n[:, :2] @ flat)
            up = np.clip(n[:, 2], 0.0, 1.0)
            lit = side * (1 - up) + self.top * up
            buf[yy, xx] = lit[:, None] * self.tint
        else:
            self.walls(buf, wgt, q, low, high, eye, np.array([o["x"], o["y"]]), x0, y0)
            self.fill(buf, wgt, high, self.top, x0, y0)
        self.blend(out, buf, wgt, x0, y0, x1, y1)
        o["px"] = cam.project([[o["x"], o["y"]]], z0 + (r if o["shape"] == "cau" else h))[0]
        o["mm"] = cam.table([o["x"], o["y"]])


def area(found, cam, shrink=45.0):
    pts = np.array([np.asarray(m["pts"], np.float64).mean(0) for m in found])
    g = cam.lift(pts, 0.0)
    h = cv2.convexHull(g.astype(np.float32)).reshape(-1, 2)
    c = h.mean(0)
    return h, c


def scatter(rng, cam, found, shapes, gap=62.0, avoid=(), edge=40.0, tries=4000):
    hull, _ = area(found, cam)
    marks = [cam.lift([np.asarray(m["pts"], np.float64).mean(0)])[0] for m in found]
    lo, hi = hull.min(0), hull.max(0)
    out = []
    for s in shapes:
        for _ in range(tries):
            p = rng.uniform(lo, hi)
            if cv2.pointPolygonTest(hull.reshape(-1, 1, 2), (float(p[0]), float(p[1])), True) < edge * 0.5:
                continue
            if any(np.linalg.norm(p - m) < 60 for m in marks) or any(np.linalg.norm(p - np.array(v[1:3])) < gap for v in out):
                continue
            if any(cv2.pointPolygonTest(np.asarray(a, np.float32).reshape(-1, 1, 2), (float(p[0]), float(p[1])), True) > -edge for a in avoid):
                continue
            out.append((s, float(p[0]), float(p[1]), float(rng.uniform(0, 360))))
            break
    return out


ARM = np.array([[740.0, 370.0], [1080.0, 370.0], [1080.0, 1080.0], [740.0, 1080.0]])


def inside(poly, p):
    return cv2.pointPolygonTest(np.asarray(poly, np.float32).reshape(-1, 1, 2), (float(p[0]), float(p[1])), False) >= 0


def place(rng, cam, found, kinds=("khit", "rong"), arm=ARM, tries=3000):
    hull, _ = area(found, cam)
    lo, hi = hull.min(0), hull.max(0)
    block = [cam.lift(arm, 0.0)]
    marks = [cam.lift([np.asarray(m["pts"], np.float64).mean(0)])[0] for m in found]
    t = np.linspace(0, 1, 12)[:, None]
    out = []
    for kind in rng.permutation(list(kinds)):
        for _ in range(tries):
            p, deg = rng.uniform(lo, hi), float(rng.uniform(0, 360))
            q = lay([p[0], p[1], math.radians(deg)], rect(TRAY_L + 8, TRAY_W + 8))
            edge = np.vstack([q[i] * (1 - t) + q[(i + 1) % 4] * t for i in range(4)])
            if not all(inside(hull, a) for a in q) or any(inside(b, a) for b in block for a in edge):
                continue
            if any(inside(q, b.mean(0)) for b in block) or any(np.linalg.norm(m - a) < 32 for m in marks for a in edge):
                continue
            block.append(q)
            out.append((str(kind), float(p[0]), float(p[1]), deg))
            break
    return out


def mixed(img, cam, found, seed, kinds=("khit", "rong"), most=5):
    rng = np.random.default_rng(seed)
    sc = Scene(img, cam, seed, blur=rng.uniform(0.7, 1.2), top=rng.uniform(245, 380), noise=rng.uniform(1, 3),
               light=rng.uniform(-0.8, 0.8, 2), wall=(rng.uniform(135, 165), rng.uniform(40, 80)))
    names = [str(s) for s in rng.permutation(list(OBJ_R))]
    seated = names[:int(rng.integers(0, most + 1))]
    trays = place(rng, cam, found, kinds)
    cut = int(rng.integers(0, len(seated) + 1)) if seed % 2 else len(seated)
    for k, (kind, x, y, deg) in enumerate(trays):
        sc.tray(kind, x, y, deg, slot=rng.uniform(0.6, 0.9), full=seated[:cut] if k == 0 else seated[cut:], floor=int(rng.integers(0, 2)))
    block = [cam.lift(ARM, 0.0)] + [lay(t["p"], rect(TRAY_L, TRAY_W)) for t in sc.trays]
    for s, x, y, deg in scatter(rng, cam, found, [n for n in names if n not in seated], gap=50, avoid=block, edge=22):
        sc.add(s, x, y, deg)
    return sc


class Eyes:
    def __init__(self, img, cam, mk, found):
        from blocks import Finder
        from trayfit import TrayEye
        self.cam, self.roi, self.quads = cam, mk.region(), [m["pts"] for m in found]
        self.finder, self.eye, self.now = Finder(), TrayEye(), 0.0

    def step(self, img, dt=0.1):
        shot = self.finder.look(img, self.roi, self.quads)
        trays = self.eye.update(self.cam, shot, self.now)
        objs, mask = self.finder.detect(img, self.cam, self.roi, self.quads, [t["hull"] for t in trays], shot)
        self.now += dt
        return objs, trays
