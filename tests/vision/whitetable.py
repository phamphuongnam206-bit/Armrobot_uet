import math
import pathlib
import sys

import cv2
import numpy as np

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
from scene3d import ARM, UP, Markers, Scene, lay, load, place, scatter
from camera import MARK_MM, PAPER_MM, SQUARE, Camera, cell_quad, sharpen, turn
from dims import OBJ_H, OBJ_R, SIDES, TRAY_H, TRAY_L, TRAY_W, rect, ring

COLORS = {"do": (0.80, 0.12, 0.12), "cam": (0.95, 0.45, 0.10), "vang": (0.95, 0.82, 0.10), "xanh_la": (0.10, 0.60, 0.25),
          "la_dam": (0.05, 0.30, 0.15), "xanh_troi": (0.35, 0.70, 0.95), "xanh_duong": (0.05, 0.30, 0.75), "xanh_dam": (0.08, 0.12, 0.35),
          "tim": (0.45, 0.20, 0.65), "hong": (0.95, 0.50, 0.65), "nau": (0.42, 0.25, 0.15), "be": (0.85, 0.72, 0.52), "den": (0.10, 0.10, 0.11)}
GREYS = {"xam": (0.50, 0.50, 0.52), "bac": (0.74, 0.74, 0.76)}
ALL = dict(COLORS, **GREYS)
BODY = np.array([(872, 400), (990, 403), (988, 478), (1003, 480), (1012, 830), (1058, 838), (1052, 1079), (755, 1079), (760, 960), (780, 900),
                 (782, 835), (790, 800), (845, 480), (850, 440), (870, 436)], np.int32)


def bench(name="2026-12-20_nen_trong.png"):
    img = load(name)
    mk = Markers()
    found = mk.detect(img)
    gray = cv2.cvtColor(img, cv2.COLOR_BGR2GRAY)
    calm = cv2.GaussianBlur(gray, (0, 0), 0.7).astype(np.float32)
    cam = Camera(img.shape[1], img.shape[0])
    cam.fit({m["id"]: cell_quad(calm, sharpen(gray, m["pts"]), m["id"]) for m in found})
    return img, found, cam


def white_table(img, found, rng, level=None, glare=2, cam=None, photo=None):
    h, w = img.shape[:2]
    yy, xx = np.mgrid[0:h:8, 0:w:8].astype(np.float32)
    u, v = xx / w - 0.5, yy / h - 0.5
    level = rng.uniform(150, 235) if level is None else level
    a = rng.uniform(-1, 1, 5) * [0.22, 0.22, 0.15, 0.15, 0.15]
    lit = 1.0 + a[0] * u + a[1] * v + a[2] * u * u + a[3] * v * v + a[4] * u * v
    p = rng.uniform(-0.5, 0.5, 2)
    lit *= 1.0 - rng.uniform(0.0, 0.25) * np.exp(-((u - p[0]) ** 2 + (v - p[1]) ** 2) / 0.05)
    tint = np.array([rng.uniform(0.90, 1.0), rng.uniform(0.97, 1.0), 1.0], np.float32)
    out = (lit * level)[..., None] * tint
    for _ in range(glare):
        c, s = rng.uniform(-0.45, 0.45, 2), rng.uniform(0.015, 0.05, 2)
        out += rng.uniform(20, 70) * np.exp(-((u - c[0]) / s[0]) ** 2 - ((v - c[1]) / s[1]) ** 2)[..., None]
    out = cv2.resize(out, (w, h), interpolation=cv2.INTER_CUBIC)
    if photo is not None:
        out = photo.astype(np.float32) * (level / float(np.median(photo)))
    for _ in range(12):
        cv2.circle(out, (int(rng.uniform(0, w)), int(rng.uniform(0, h))), int(rng.integers(1, 3)), (120.0, 120.0, 120.0), -1)
    if cam is not None:
        for x, y, a in cam.mark_xy.values():
            q = cam.project(SQUARE * PAPER_MM / MARK_MM @ turn(a).T + [x, y], 0.0)
            ring_ = np.round(q.mean(0) + (q - q.mean(0)) * 0.9).astype(int)
            white = np.median(img[ring_[:, 1], ring_[:, 0]], 0)
            near = np.zeros((h, w), np.uint8)
            cv2.fillConvexPoly(near, np.round(q * 16).astype(np.int32), 255, cv2.LINE_AA, 4)
            near = cv2.GaussianBlur(near.astype(np.float32) / 255.0, (0, 0), 0.9)[..., None]
            out = out * (1 - near) + white * near
    keep = np.zeros((h, w), np.uint8)
    for m in found:
        q = np.asarray(m["pts"], np.float32)
        c = q.mean(0)
        cv2.fillConvexPoly(keep, np.round((q - c) * (1.24 if cam is not None else 1.30) + c).astype(np.int32), 1)
    cv2.fillPoly(keep, [BODY], 1)
    k = cv2.GaussianBlur(keep.astype(np.float32), (0, 0), 1.0)[..., None]
    body = np.zeros((h, w), np.float32)
    cv2.fillPoly(body, [BODY], 1.0)
    shade = cv2.GaussianBlur(body, (0, 0), 9.0)[..., None]
    return (out * (1 - 0.18 * shade)) * (1 - k) + img.astype(np.float32) * k


class WhiteScene(Scene):
    def __init__(self, img, cam, found, seed=0, level=None, glare=2, quality=90, photo=None):
        rng = np.random.default_rng(seed + 5000)
        level = rng.uniform(150, 235) if level is None else level
        super().__init__(white_table(img, found, rng, level, glare, cam, photo), cam, seed, blur=rng.uniform(0.7, 1.2), top=level * rng.uniform(0.95, 1.2),
                         noise=rng.uniform(1, 3), light=rng.uniform(-0.8, 0.8, 2), wall=(level * rng.uniform(0.42, 0.55), level * rng.uniform(0.1, 0.3)))
        self.dim = rng.uniform(0.1, 0.3)
        self.quality = quality
        self.lamps = [(rng.uniform(-0.8, 0.8, 2), rng.uniform(0.08, 0.25), rng.uniform(2.5, 8.0)) for _ in range(3)]
        self.cast = 1.0 + rng.uniform(-0.12, 0.12, 3)
        self.plain = np.ones(3, np.float32)
        self.lamp = np.ones(3, np.float32)
        self.gamma = 2.2

    def paint(self, item, color):
        item["color"] = color
        item["tint"] = np.array(ALL[color][::-1], np.float32)
        return item

    def blend(self, out, buf, wgt, x0, y0, x1, y1):
        up = lambda v: np.power(np.clip(v, 0, 255) / 255.0, self.gamma).astype(np.float32)
        back = cv2.resize(up(out[y0:y1, x0:x1]), (buf.shape[1], buf.shape[0]), interpolation=cv2.INTER_LINEAR)
        soft = cv2.GaussianBlur(np.where(wgt[..., None] > 0, up(buf), back), (0, 0), self.blur * UP)
        near = cv2.dilate(wgt, np.ones((8 * UP + 1, 8 * UP + 1), np.uint8))
        small = cv2.resize(soft, (x1 - x0, y1 - y0), interpolation=cv2.INTER_AREA)
        near = cv2.resize(near, (x1 - x0, y1 - y0), interpolation=cv2.INTER_AREA)[..., None]
        small = np.power(small, 1.0 / self.gamma) * 255.0
        out[y0:y1, x0:x1] = np.where(near > 0.99, small, out[y0:y1, x0:x1])

    def shadow(self, out, low, high):
        for off, power, soft in self.lamps:
            pts = np.vstack([low, high + off * self.tall])
            self.dimmer(out, self.cam.project(pts, 0.0), power, soft)
        self.dimmer(out, self.cam.project(low, 0.0), 0.35, 5.0)

    def dimmer(self, out, pts, power, soft):
        x0, y0, x1, y1 = self.window(pts, int(4 * soft) + 6)
        if x1 - x0 < 4 or y1 - y0 < 4:
            return
        m = np.zeros((y1 - y0, x1 - x0), np.float32)
        cv2.fillConvexPoly(m, np.round(cv2.convexHull(pts.astype(np.float32)).reshape(-1, 2) - [x0, y0]).astype(np.int32), 1.0)
        m = cv2.GaussianBlur(m, (0, 0), soft)[..., None]
        out[y0:y1, x0:x1] *= 1.0 - power * m * self.cast.astype(np.float32)

    def draw(self):
        out = self.img.copy()
        eye = np.array([0.0, 0.0, self.cam.height])
        for t in self.trays:
            q = lay(t["p"], rect(TRAY_L, TRAY_W))
            self.tall = TRAY_H[t["kind"]]
            self.shadow(out, q, q)
        for o in self.items:
            if not o["inside"]:
                q = ring(SIDES[o["shape"]], o["r"] * (0.8 if o["shape"] == "cau" else 1.0)) @ turn(o["a"]).T + [o["x"], o["y"]]
                self.tall = OBJ_H
                self.shadow(out, q * 1.0, q)
        for t in self.trays:
            self.tint = t.get("tint", self.plain)
            self.box(out, t, eye)
        for o in sorted(self.items, key=lambda v: -math.hypot(v["x"], v["y"])):
            self.tint = o.get("tint", self.plain)
            self.one(out, o, eye)
            if o["shape"] == "cau":
                c = self.cam.project([[o["x"], o["y"]]], o["z0"] + 1.8 * o["r"])[0]
                x0, y0, x1, y1 = self.window(np.array([c - 14, c + 14]), 4)
                yy, xx = np.mgrid[y0:y1, x0:x1]
                g = np.exp(-((xx - c[0]) ** 2 + (yy - c[1]) ** 2) / 40.0)[..., None].astype(np.float32)
                out[y0:y1, x0:x1] += (self.top - out[y0:y1, x0:x1]) * 0.8 * g
        out *= self.lamp
        if self.noise:
            out += self.rng.normal(0.0, self.noise, out.shape).astype(np.float32)
        pic = np.clip(out, 0, 255).astype(np.uint8)
        if self.quality:
            pic = cv2.imdecode(cv2.imencode(".jpg", pic, [cv2.IMWRITE_JPEG_QUALITY, self.quality])[1], cv2.IMREAD_COLOR)
        return pic


def white_mixed(img, cam, found, seed, colors=tuple(COLORS), most=0, trays=("khit", "rong"), **more):
    rng = np.random.default_rng(seed)
    sc = WhiteScene(img, cam, found, seed, **more)
    names = [str(s) for s in rng.permutation(list(OBJ_R))]
    seated = names[:int(rng.integers(0, most + 1))]
    pick = lambda: str(rng.choice(list(colors)))
    for k, (kind, x, y, deg) in enumerate(place(rng, cam, found, trays)):
        a = len(sc.items)
        sc.paint(sc.tray(kind, x, y, deg, slot=rng.uniform(0.45, 0.8) * sc.top / 255.0, full=seated if k == 0 else (), floor=int(rng.integers(0, 2))), pick())
        for o in sc.items[a:]:
            sc.paint(o, pick())
    block = [cam.lift(ARM, 0.0)] + [lay(t["p"], rect(TRAY_L, TRAY_W)) for t in sc.trays]
    for s, x, y, deg in scatter(rng, cam, found, [n for n in names if n not in seated], gap=50, avoid=block, edge=22):
        sc.paint(sc.add(s, x, y, deg), pick())
    return sc
