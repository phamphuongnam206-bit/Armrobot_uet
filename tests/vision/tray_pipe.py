import pathlib
import sys
import tempfile
import time

import cv2
import numpy as np

HERE = pathlib.Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parents[1] / "vision"))
import app

LIVE = HERE / "data" / "real" / "live"
REAL = HERE / "data" / "real"


class Clock:
    def __init__(self):
        self.t = 1000.0

    def __call__(self):
        return self.t


CLOCK = Clock()
time.monotonic = CLOCK


def live(name, i):
    return cv2.imread(str(LIVE / f"{name}_{i}.png"))


class Pipe:
    def __init__(self, bg_image, first, dt=0.1):
        self.tmp = tempfile.TemporaryDirectory()
        d = pathlib.Path(self.tmp.name)
        cfg = dict(app.DEFAULT_CFG, seg_mode="bg", min_area=1500, bright_only=True, ignore_arm=True, denoise=0)
        self.eng = app.Engine(cfg, d / "data", first, d / "cfg.json", bg_image, d / "none.pt")
        self.eng.tray_watch.sync = True
        self.dt = dt

    def step(self, frame):
        CLOCK.t += self.dt
        self.eng.step(frame, None)
        snap = self.eng.snap
        return snap["objs"], snap.get("trays", [])

    def hold(self, frames, secs):
        out = None
        n = int(round(secs / self.dt))
        for i in range(n):
            out = self.step(frames[i % len(frames)])
        return out

    def confirm(self):
        return self.eng.confirm_trays()


def summary(trays):
    return [{"conf": bool(t.get("confirmed")), "count": t.get("count"), "state": dict(t.get("slot_state", {}))}
            for t in trays]


def full(t):
    return sorted(s for s, v in t.get("slot_state", {}).items() if v in ("occupied", "occupied_unknown"))


STRIP = cv2.imread(str(HERE / "data" / "tray_strip.png"))
MAT = 42.0


def strip_slots():
    from slots import find_slots
    sh, sw = STRIP.shape[:2]
    canvas = np.full((sh + 200, sw + 200, 3), MAT, np.uint8)
    canvas[100:100 + sh, 100:100 + sw] = STRIP
    hull = np.float32([[100, 100], [100 + sw, 100], [100 + sw, 100 + sh], [100, 100 + sh]]).reshape(-1, 1, 2)
    res = find_slots(canvas, hull)
    from tray import tray_pose
    c, _, _, phi = tray_pose(hull)
    from slots import place
    out = {}
    for sl in res["slots"]:
        centre, poly = place(sl, c, phi)
        out[sl["shape"]] = (poly - [100, 100]).astype(np.float32)
    return out


SLOTS = strip_slots()


def blob(poly, seed=3):
    rng = np.random.default_rng(seed)
    c = poly.mean(0)
    r = float(np.linalg.norm(poly - c, axis=1).mean())
    ang = np.linspace(0, 2 * np.pi, 9, endpoint=False)
    rad = r * rng.uniform(0.35, 0.8, len(ang))
    return np.stack([c[0] + rad * np.cos(ang), c[1] + rad * np.sin(ang)], 1).astype(np.float32)


def tray_with(fill, top=236.0, side=170.0, lift=(6, 7), gap=3.0, shift=(0.0, 0.0)):
    img = STRIP.copy()
    for shape, kind in fill.items():
        poly = SLOTS[shape]
        c = poly.mean(0)
        r = float(np.linalg.norm(poly - c, axis=1).mean())
        p = (poly - c) * max(0.3, (r - gap) / r) + c + np.asarray(shift, np.float32) * r
        if kind == "blob":
            p = blob(poly)
        t = top if kind in ("white", "blob") else float(kind)
        cv2.fillPoly(img, [np.round(p + lift).astype(np.int32)], (side, side, side))
        cv2.fillPoly(img, [np.round(p).astype(np.int32)], (t, t, t))
        cv2.polylines(img, [np.round(p).astype(np.int32)], True, (t - 25, t - 25, t - 25), 1, cv2.LINE_AA)
    return img


def scene(trays, seed=None):
    frame = np.full((1080, 1920, 3), MAT, np.float32)
    for img, cx, cy, ang in trays:
        h, w = img.shape[:2]
        big = np.zeros((1080, 1920, 3), np.uint8)
        msk = np.zeros((1080, 1920), np.uint8)
        big[cy - h // 2:cy - h // 2 + h, cx - w // 2:cx - w // 2 + w] = img
        msk[cy - h // 2 + 4:cy - h // 2 + h - 4, cx - w // 2 + 4:cx - w // 2 + w - 4] = 1
        M = cv2.getRotationMatrix2D((cx, cy), ang, 1.0)
        big = cv2.warpAffine(big, M, (1920, 1080))
        msk = cv2.warpAffine(msk, M, (1920, 1080), flags=cv2.INTER_NEAREST)
        frame[msk > 0] = big[msk > 0]
    rng = np.random.default_rng(seed)
    return np.clip(frame + rng.normal(0, 2, frame.shape), 0, 255).astype(np.uint8)


def frames(trays, n=4):
    return [scene(trays, 100 + i) for i in range(n)]


def empty_mat():
    return scene([], 7)
