import math

import cv2
import numpy as np

from bg import arm_mask
from camera import sample, solve_lsq, turn
from dims import OBJ_H, OBJ_R, PERIOD, SIDES, ring
from seg import split_parts
from table import LIT, LIT_MIN, TOP, Table

HALF = 2
MAT_K = 4
MAT_WIN = 27
MAT_BLUR = 3.0
ARM_GAP = 15.0
ARM_OPEN = 5
LIFT_K = 0.25
LIFT_MIN = 32.0
LIFT_MAX = 60.0
SAT_MAX = 70
ROI_GROW = 80
MARK_GROW = 1.5
NEAR_PX = 4
AREA_MIN = 0.45
AREA_MAX = 1.35
AREA_SPLIT = 5.0
SOLID_MIN = 0.8
IOU_MIN = 0.62
LOW_LIFT = 0.5
GROW_PX = 60
STEP_PX = 3.0
REACH_PX = 5.0
EDGE_MIN = 6.0
BLEED = 1.0
BLEED_SD = 0.7
R_SD = 0.05
LEAN_SD = 2.0
CLIP_PX = 4.0
GOOD_PX = 0.9
MIX_COST = 1.15
RIM_IN = 1.5
RIM_MIN = 4.0
RIM_W = 0.5
TRIM_PX = 7.0
TRIM_K = 0.2
DROP_PX = 2.5
SEEK_PX = (5.0, 4.0, 3.5)
MISS_PX = 1.5
HIT_PX = 1.8
FINE_MAX = 1.45
HIT_MIN = 0.55
SEEN_MIN = 0.5
ARM_HIDE = 0.12
CUT_MAX = 0.2
SURE = 1.25
LIGHT_BLEED = -0.4
LIGHT_LOOSE = 1.6
LIGHT_STEP = 1.0
LIGHT_THR = 0.4 * TOP
DOUBT_MAX = 0.5
TINT_SOFT = 0.05
TINT_COS = 0.85
TINT_LOW = 0.16
TINT_HIGH = 0.27
TINT_AREA = 0.3
TINT_N = 1200
SAME_PX = 0.8
SAME_AREA = 0.015
REFRESH_N = 12


def outline(cam, shape, x, y, a, r, h=OBJ_H, lean=None, z0=0.0):
    if shape == "cau":
        c = np.array([x, y, z0 + r])
        v = np.array([0.0, 0.0, cam.height]) - c
        d = float(np.linalg.norm(v))
        v /= d
        e = np.array([v[2], 0.0, -v[0]])
        e /= np.linalg.norm(e)
        f = np.cross(v, e)
        q = ring(0, 1.0)
        k = r * math.sqrt(max(0.0, 1.0 - (r / d) ** 2))
        return cam.project(c + v * (r * r / d) + k * (q[:, :1] * e + q[:, 1:] * f))
    p = ring(SIDES[shape], r) @ turn(a).T + [x, y]
    low, high = cam.project(p, z0), cam.project(p, z0 + h)
    if lean is not None:
        low = low + lean
    return cv2.convexHull(np.vstack([low, high]).astype(np.float32)).reshape(-1, 2).astype(np.float64)


def top_poly(cam, shape, x, y, a, r, h=OBJ_H, z0=0.0):
    if shape == "cau":
        return outline(cam, shape, x, y, a, r, z0=z0)
    return cam.project(ring(SIDES[shape], r) @ turn(a).T + [x, y], z0 + h)


def area2(a):
    return float((a[:, 0] * np.roll(a[:, 1], -1) - np.roll(a[:, 0], -1) * a[:, 1]).sum())


def signed_dist(pts, poly):
    a = np.asarray(poly, np.float64)
    ab = np.roll(a, -1, 0) - a
    side = 1.0 if area2(a) > 0 else -1.0
    ap = pts[:, None] - a[None]
    t = np.clip((ap * ab[None]).sum(2) / np.maximum((ab * ab).sum(1), 1e-12), 0.0, 1.0)
    v = ap - t[..., None] * ab[None]
    d2 = (v * v).sum(2)
    k = d2.argmin(1)
    i = np.arange(len(pts))
    cross = ab[k, 0] * ap[i, k, 1] - ab[k, 1] * ap[i, k, 0]
    return np.sqrt(d2[i, k]) * np.where(cross * side < 0, 1.0, -1.0)


def iou(a, b):
    a = np.asarray(a, np.float32)
    b = np.asarray(b, np.float32)
    inter, _ = cv2.intersectConvexConvex(a, b)
    union = cv2.contourArea(a) + cv2.contourArea(b) - inter
    return inter / union if union > 0 else 0.0


def peak(m, s):
    i = np.clip(m.argmax(1), 1, len(s) - 2)
    r = np.arange(len(m))
    a, b, c = m[r, i - 1], m[r, i], m[r, i + 1]
    den = a - 2 * b + c
    off = np.where(np.abs(den) > 1e-6, 0.5 * (a - c) / np.where(np.abs(den) > 1e-6, den, 1.0), 0.0)
    return s[i] + np.clip(off, -1.0, 1.0) * (s[1] - s[0]), b


def edge_points(gray, contour, step=STEP_PX, reach=REACH_PX):
    c = np.asarray(contour, np.float64).reshape(-1, 2)
    cc = np.vstack([c, c[:1]])
    d = np.r_[0.0, np.cumsum(np.linalg.norm(np.diff(cc, axis=0), axis=1))]
    n = max(24, int(d[-1] / step))
    t = np.linspace(0.0, d[-1], n, endpoint=False)
    w = max(2.0, 1.5 * step)
    at = lambda v: np.stack([np.interp(np.mod(v, d[-1]), d, cc[:, k]) for k in (0, 1)], 1)
    p = (at(t - 1.0) + at(t) + at(t + 1.0)) / 3.0
    tan = at(t + w) - at(t - w)
    nrm = np.stack([tan[:, 1], -tan[:, 0]], 1)
    nrm /= np.maximum(np.linalg.norm(nrm, axis=1, keepdims=True), 1e-9)
    s = np.arange(-reach, reach + 0.01, 0.5)
    prof = np.stack([sample(gray, p + nrm * v) for v in s], 1)
    m = np.abs(np.gradient(prof, 0.5, axis=1)) * np.exp(-0.5 * (s / (0.7 * reach)) ** 2)[None]
    off, power = peak(m, s)
    return p + nrm * off[:, None], power > EDGE_MIN


def walk(poly, step, trim):
    a = np.asarray(poly, np.float64)
    d = np.roll(a, -1, 0) - a
    size = np.maximum(np.linalg.norm(d, axis=1), 1e-9)
    n = np.maximum(1, (size / step).astype(int))
    i = np.repeat(np.arange(len(a)), n)
    j = np.arange(int(n.sum())) - np.repeat(np.cumsum(n) - n, n)
    t = (j + 0.5) / n[i]
    keep = np.minimum(t, 1 - t) * size[i] > np.minimum(trim, TRIM_K * size[i])
    nrm = np.stack([d[:, 1], -d[:, 0]], 1) / size[:, None] * (1.0 if area2(a) > 0 else -1.0)
    return (a[i] + t[:, None] * d[i])[keep], nrm[i][keep]


def seek(img, pts, nrm, reach, sign=-1.0):
    s = np.arange(-reach, reach + 1e-6, 0.5)
    q = pts[:, None] + nrm[:, None] * s[None, :, None]
    prof = cv2.remap(img, q[..., 0].astype(np.float32), q[..., 1].astype(np.float32), cv2.INTER_LINEAR,
                     borderMode=cv2.BORDER_REPLICATE)
    return peak(sign * np.gradient(prof, 0.5, axis=1) * np.exp(-0.5 * (s / (0.6 * reach)) ** 2)[None], s)


def same_tint(a, b):
    s, t = float(np.linalg.norm(a)), float(np.linalg.norm(b))
    if min(s, t) < TINT_LOW:
        return max(s, t) < TINT_HIGH
    return float(a @ b) > TINT_COS * s * t


def two_tints(p):
    q = p[::max(1, len(p) // TINT_N)]
    c = np.median(q, 0)
    d = ((q - c) ** 2).sum(1)
    c = np.stack([c, q[int(np.argpartition(d, int(0.9 * (len(d) - 1)))[int(0.9 * (len(d) - 1))])]])
    if same_tint(*c):
        return None
    for _ in range(5):
        one = ((q - c[0]) ** 2).sum(1) <= ((q - c[1]) ** 2).sum(1)
        if one.all() or not one.any():
            return None
        c = np.stack([np.median(q[one], 0), np.median(q[~one], 0)])
    return None if same_tint(*c) else c


class Shot:
    def __init__(self, soft, shut, arm, k, tone=None):
        self.soft, self.shut, self.arm, self.k = soft, shut, arm, k
        self.light = tone is not None
        self.tone = tone if self.light else soft
        self.bleed, self.loose, self.step = (LIGHT_BLEED, LIGHT_LOOSE, LIGHT_STEP) if self.light else (BLEED, 1.0, 0.0)
        self.doubt = self.ink = None
        self.box = (0, 0, 0, 0)
        self.noise = 0.0

    def like(self, shut):
        s = Shot(self.soft, shut, self.arm, self.k, self.tone if self.light else None)
        s.doubt, s.ink, s.box, s.noise = self.doubt, self.ink, self.box, self.noise
        return s

    def lift(self, pts):
        return LIT / max(LIT_MIN, float(np.median(sample(self.tone, pts)))) if self.light else 1.0

    def edge(self, pts, nrm, reach, rim, top):
        off, power = seek(self.soft, pts, nrm, reach)
        if self.light and rim.any():
            mid = top.mean(0)
            off[rim], v = seek(self.tone, pts[rim], nrm[rim], reach)
            power[rim] = v * self.lift(np.vstack([mid + (top - mid) * u for u in (0.0, 0.4, 0.7)]))
        return off, power

    def color(self, pts):
        x0, y0 = self.box[:2]
        p = np.asarray(pts, np.float32) - np.float32([x0, y0])
        return cv2.remap(self.ink, p[:, 0].reshape(1, -1), p[:, 1].reshape(1, -1), cv2.INTER_LINEAR,
                         borderMode=cv2.BORDER_REPLICATE)[0]

    def at(self, mask, pts):
        ij = np.round(pts / HALF).astype(int)
        return mask[np.clip(ij[:, 1], 0, mask.shape[0] - 1), np.clip(ij[:, 0], 0, mask.shape[1] - 1)]


def refine(cam, shape, pts, start, k, iters=12, mix=False, loose=1.0):
    r0 = OBJ_R[shape]
    b0, b1 = start[4], 2.0 / (BLEED_SD * loose)
    spin = shape in PERIOD

    def res(p):
        a = p[2] if spin else 0.0
        d = signed_dist(pts, outline(cam, shape, p[0], p[1], a, p[3]))
        if mix:
            e = signed_dist(pts, top_poly(cam, shape, p[0], p[1], a, p[3]))
            d = np.where(np.abs(e) < np.abs(d), e, d)
        d = d / k - p[4]
        return np.r_[np.clip(d, -3 * CLIP_PX, 3 * CLIP_PX), b1 * (p[4] - b0), 2.0 * (p[3] / r0 - 1.0) / R_SD]

    x, f, _ = solve_lsq(res, start, [1.0, 1.0, 0.05, 0.5, 0.3], iters=iters, huber=1.0, tol=1e-4)
    rms = float(np.sqrt(np.mean(np.minimum(np.abs(f[:-2]), CLIP_PX) ** 2)))
    return x, math.hypot(rms, 0.35 * abs(f[-1]))


def model_edges(cam, shape, q, lean, k):
    sil = outline(cam, shape, *q[:4], lean=lean)
    pts, nrm = walk(sil, STEP_PX * k, TRIM_PX * k)
    if shape == "cau":
        return pts, nrm, np.zeros(len(pts), bool)
    rp, rn = walk(top_poly(cam, shape, *q[:4]), STEP_PX * k, TRIM_PX * k)
    deep = -signed_dist(rp, sil) > RIM_IN * k
    return np.vstack([pts, rp[deep]]), np.vstack([nrm, rn[deep]]), np.r_[np.zeros(len(pts), bool), np.ones(int(deep.sum()), bool)]


def polish(cam, shape, p, shot, lean=(0.0, 0.0), rounds=len(SEEK_PX)):
    k = max(shot.k, 0.5)
    r0 = OBJ_R[shape]
    spin = shape in PERIOD
    q = np.r_[np.asarray(p[:5], np.float64), np.asarray(lean, np.float64) / k]

    def gaps(v, hs, hr):
        w = np.r_[v[:2], v[2] if spin else 0.0, v[3]]
        a = signed_dist(hs, outline(cam, shape, *w, lean=v[5:] * k)) / k - v[4] if len(hs) else np.zeros(0)
        b = signed_dist(hr, top_poly(cam, shape, *w)) / k - v[4] - shot.step if len(hr) else np.zeros(0)
        return a, b

    for i in range(rounds):
        pts, nrm, rim = model_edges(cam, shape, q, q[5:] * k, k)
        open_ = ~(shot.at(shot.shut, pts) | shot.at(shot.arm, pts))
        off, power = shot.edge(pts, nrm, SEEK_PX[i] * k, rim, top_poly(cam, shape, *q[:4]) if shot.light else None)
        ok = open_ & (power > RIM_MIN)
        if ok.sum() < 10:
            return None
        hit = pts + nrm * off[:, None]
        hs, hr = hit[ok & ~rim], hit[ok & rim]
        us, ur = hs, hr
        if i or rounds < len(SEEK_PX):
            a, b = gaps(q, hs, hr)
            na, nb = np.abs(a) < DROP_PX, np.abs(b) < DROP_PX
            if na.sum() + nb.sum() > 0.5 * (len(a) + len(b)):
                us, ur = hs[na], hr[nb]

        def res(v):
            a, b = gaps(v, us, ur)
            lim = 3 * CLIP_PX
            return np.r_[np.clip(a, -lim, lim), RIM_W * np.clip(b, -lim, lim), 2.0 * (v[4] - shot.bleed) / (BLEED_SD * shot.loose),
                         2.0 * (v[3] / r0 - 1.0) / R_SD, 2.0 * v[5] / LEAN_SD, 2.0 * v[6] / LEAN_SD]

        q, _, _ = solve_lsq(res, q, [1.0, 1.0, 0.05, 0.5, 0.3, 1.0, 1.0], iters=6, huber=1.0, tol=1e-3)
    e = np.minimum(np.abs(np.concatenate(gaps(q, hs, hr))), CLIP_PX)
    w = np.r_[np.ones(len(hs)), np.full(len(hr), RIM_W)]
    lost = np.where(rim, RIM_W, 1.0)[open_ & ~ok].sum()
    total = w.sum() + lost
    err = math.sqrt(((w * e * e).sum() + lost * MISS_PX ** 2) / total)
    err = math.hypot(err, 0.7 * abs(q[3] / r0 - 1.0) / R_SD)
    return {"p": q[:5], "lean": q[5:] * k, "fine": err, "hit": float((w * (e < HIT_PX)).sum() / total),
            "open": float(open_.mean()), "rim": len(hr)}


def starts(cam, shape, hull, c, high):
    z = OBJ_H if high else OBJ_R[shape] if shape == "cau" else 0.53 * OBJ_H
    x, y = cam.lift([c], z)[0]
    form = top_poly if high else outline
    if shape not in PERIOD:
        return iou(hull, form(cam, shape, x, y, 0.0, OBJ_R[shape])), [(x, y, 0.0)]
    per = math.radians(PERIOD[shape])
    rows = sorted(((iou(hull, form(cam, shape, x, y, a, OBJ_R[shape])), a) for a in np.arange(0.0, per, per / 9)), reverse=True)
    return rows[0][0], [(x, y, v[1]) for v in rows[:2]]


def fit_block(cam, pts, hull, k, shapes=None, bleed=BLEED, loose=1.0):
    hull = np.asarray(hull, np.float32).reshape(-1, 2)
    m = cv2.moments(hull)
    if m["m00"] <= 0 or len(pts) < 12:
        return []
    c = [m["m10"] / m["m00"], m["m01"] / m["m00"]]
    shapes = list(shapes or OBJ_R)
    best = {}
    for mix in (False, True):
        cands = []
        for shape in shapes:
            if mix and shape == "cau":
                continue
            v, a = starts(cam, shape, hull, c, False)
            if mix:
                u, b = starts(cam, shape, hull, c, True)
                v, a = max(v, u), a[:1] + b[:1]
            cands.append((v, shape, a))
        top = max(v[0] for v in cands)
        for v, shape, a in cands:
            if v < max(IOU_MIN, top - 0.15):
                continue
            for s in a:
                p, err = refine(cam, shape, pts, [*s, OBJ_R[shape], bleed], k, mix=mix, loose=loose)
                err *= MIX_COST if mix else 1.0
                if shape not in best or err < best[shape]["err"]:
                    best[shape] = {"shape": shape, "p": p, "err": err, "mix": mix}
        if best and min(f["err"] for f in best.values()) < GOOD_PX:
            break
    return sorted(best.values(), key=lambda f: f["err"])


def mat_level(g):
    h, w = g.shape
    s = cv2.resize(g, (max(8, w // MAT_K), max(8, h // MAT_K)), interpolation=cv2.INTER_AREA)
    n = max(5, int(round(MAT_WIN * s.shape[1] / 240.0)) | 1)
    s = cv2.morphologyEx(s, cv2.MORPH_OPEN, cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (n, n)))
    s = cv2.GaussianBlur(s.astype(np.float32), (0, 0), MAT_BLUR)
    return cv2.resize(s, (w, h), interpolation=cv2.INTER_LINEAR)


def region_mask(shape, scale, roi, grow):
    if roi is None:
        return np.ones(shape, np.uint8)
    m = np.zeros(shape, np.uint8)
    cv2.fillPoly(m, [np.round(np.asarray(roi, np.float32).reshape(-1, 2) / scale).astype(np.int32)], 1)
    r = max(1, int(grow / scale))
    return cv2.dilate(m, cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (2 * r + 1, 2 * r + 1)))


class Finder:
    def __init__(self):
        self.memo = []
        self.keep = []
        self.mask = None
        self.area = (None, None)
        self.table = Table()

    def region(self, shape, roi, grow):
        key = (shape, None if roi is None else np.asarray(roi, np.float32).round().tobytes())
        if self.area[0] != key:
            self.area = (key, region_mask(shape, HALF, roi, grow))
        return self.area[1]

    def reset(self):
        self.memo = []
        self.table.reset()

    def blocked(self, shape, quads):
        block = np.zeros(shape, np.uint8)
        for q in quads:
            q = np.asarray(q, np.float32).reshape(-1, 2)
            c = q.mean(0)
            cv2.fillPoly(block, [np.round(((q - c) * MARK_GROW + c) / HALF).astype(np.int32)], 1)
        return block

    def look_light(self, frame, gray, roi, quads, k):
        small = cv2.resize(frame, (frame.shape[1] // HALF, frame.shape[0] // HALF), interpolation=cv2.INTER_AREA)
        area = self.region(small.shape[:2], roi, ROI_GROW * k)
        block = self.blocked(area.shape, quads)
        got = self.table.split(frame, area, block, k)
        body, doubt = self.table.arm(cv2.GaussianBlur(small, (0, 0), 1.5), got["mask"], got["deep"], area, k)
        near = np.ones((NEAR_PX + 1, NEAR_PX + 1), np.uint8)
        shot = Shot(got["soft"], cv2.dilate(block | (area == 0).astype(np.uint8), near) > 0, cv2.dilate(body.astype(np.uint8), near) > 0, k, got["tone"])
        shot.white = got["mask"] * (1 - body.astype(np.uint8))
        shot.thr, shot.mat, shot.gray = np.full(area.shape, LIGHT_THR, np.float32), np.zeros(area.shape, np.float32), gray
        shot.doubt, shot.ink, shot.box, shot.noise = doubt, got["ink"], got["box"], got["noise"]
        return shot

    def look(self, frame, roi=None, quads=()):
        k = frame.shape[1] / 1920.0
        gray = cv2.cvtColor(frame, cv2.COLOR_BGR2GRAY)
        if self.table.is_light(gray, quads):
            return self.look_light(frame, gray, roi, quads, k)
        soft = cv2.GaussianBlur(gray, (0, 0), 1.0 * max(k, 0.5)).astype(np.float32)
        small = cv2.resize(frame, (frame.shape[1] // HALF, frame.shape[0] // HALF), interpolation=cv2.INTER_AREA)
        g = cv2.GaussianBlur(cv2.cvtColor(small, cv2.COLOR_BGR2GRAY), (0, 0), 0.8)
        area = self.region(g.shape, roi, ROI_GROW * k)
        mat = mat_level(g)
        thr = mat + np.clip(LIFT_K * (255.0 - mat), LIFT_MIN, LIFT_MAX)
        calm = cv2.GaussianBlur(small, (0, 0), 1.5)
        hi, lo = calm.max(2).astype(np.int32), calm.min(2).astype(np.int32)
        pale = (hi - lo) * 255 <= SAT_MAX * np.maximum(hi, 1)
        arm = (arm_mask(calm) & (g > mat + ARM_GAP)).astype(np.uint8)
        arm = cv2.morphologyEx(arm, cv2.MORPH_OPEN, np.ones((ARM_OPEN, ARM_OPEN), np.uint8))
        block = self.blocked(g.shape, quads)
        near = np.ones((NEAR_PX + 1, NEAR_PX + 1), np.uint8)
        shot = Shot(soft, cv2.dilate(block | (area == 0).astype(np.uint8), near) > 0, cv2.dilate(arm, near) > 0, k)
        shot.white = ((g > thr) & pale & (arm == 0) & (area > 0) & (block == 0)).astype(np.uint8)
        shot.thr, shot.mat, shot.gray = thr, mat, gray
        return shot

    def detect(self, frame, cam, roi=None, quads=(), trays=(), shot=None):
        shot = self.look(frame, roi, quads) if shot is None else shot
        k, white, shut = shot.k, shot.white, shot.shut
        if len(trays):
            block = np.zeros(white.shape, np.uint8)
            for t in trays:
                p = np.round(np.asarray(t, np.float32).reshape(-1, 2) / HALF).astype(np.int32)
                cv2.fillPoly(block, [p], 1)
                cv2.polylines(block, [p], True, 1, 5)
            white = white * (1 - block)
            shut = shut | (cv2.dilate(block, np.ones((NEAR_PX + 1, NEAR_PX + 1), np.uint8)) > 0)
        white = cv2.morphologyEx(white, cv2.MORPH_OPEN, np.ones((3, 3), np.uint8))
        own = shot.like(shut)
        one = math.pi * (12.5 * cam.scale(OBJ_H)) ** 2
        most = math.pi * (23.0 * cam.scale(2 * 23.0)) ** 2
        n, lab, st, _ = cv2.connectedComponentsWithStats(white)
        self.mask = np.zeros(shot.soft.shape, np.uint8)
        self.keep = []
        out = []
        for i in range(1, n):
            x, y, w, h, a = (int(v) for v in st[i])
            a *= HALF * HALF
            if a < AREA_MIN * one or a > AREA_SPLIT * most:
                continue
            blob = (lab[y:y + h, x:x + w] == i).astype(np.uint8)
            level = [float(np.median(v[y:y + h, x:x + w][blob > 0])) for v in (shot.thr, shot.mat)]
            parts = self.tints(shot, blob, (x, y, w, h), one) if shot.light else [blob]
            if len(parts) > 1:
                whole = self.blob(own, cam, blob, (x, y, w, h), level, one, most)
                if len(whole) == 1 and whole[0]["shape"] and whole[0]["err"] < GOOD_PX:
                    out.extend(whole)
                    continue
            for part in parts:
                mine = own
                if len(parts) > 1:
                    rest = np.zeros(white.shape, np.uint8)
                    rest[y:y + h, x:x + w] = np.maximum.reduce([v for v in parts if v is not part])
                    mine = own.like(shut | (cv2.dilate(rest, np.ones((NEAR_PX + 1, NEAR_PX + 1), np.uint8)) > 0))
                out.extend(self.blob(mine, cam, part, (x, y, w, h), level, one, most))
        self.unique(out)
        out.sort(key=lambda o: (o["cy"], o["cx"]))
        if roi is not None:
            r = np.asarray(roi, np.float32).reshape(-1, 1, 2)
            out = [o for o in out if cv2.pointPolygonTest(r, (float(o["cx"]), float(o["cy"])), False) >= 0]
        for o in out:
            cv2.drawContours(self.mask, [np.round(o["hull"]).astype(np.int32)], -1, 255, -1)
        self.memo = self.keep
        return out, self.mask

    def tints(self, shot, blob, box, one, depth=2):
        least = TINT_AREA * one / HALF ** 2
        if depth == 0 or blob.sum() < 2 * least:
            return [blob]
        x, y, w, h = box
        x0, y0 = x * HALF - shot.box[0], y * HALF - shot.box[1]
        v = shot.ink[y0:y0 + h * HALF:HALF, x0:x0 + w * HALF:HALF]
        if v.shape[:2] != blob.shape:
            return [blob]
        few = blob[::2, ::2] > 0
        c = two_tints(v[::2, ::2, :2][few] / (v[::2, ::2, 2:][few] + TINT_SOFT)) if few.sum() > 20 else None
        if c is None:
            return [blob]
        f = v[..., :2] / (v[..., 2:] + TINT_SOFT)
        first = ((f - c[0]) ** 2).sum(2) <= ((f - c[1]) ** 2).sum(2)
        parts = [cv2.morphologyEx((blob * side).astype(np.uint8), cv2.MORPH_OPEN, np.ones((3, 3), np.uint8)) for side in (first, ~first)]
        if min(int(p.sum()) for p in parts) < least:
            return [blob]
        return [q for p in parts for q in self.tints(shot, p, box, one, depth - 1)]

    def contour(self, shot, blob, box, thr, grow=3):
        x, y, w, h = box
        soft = shot.soft
        H, W = soft.shape
        x0, y0 = max(0, x - grow), max(0, y - grow)
        x1, y1 = min(W // HALF, x + w + grow), min(H // HALF, y + h + grow)
        seed = np.zeros((y1 - y0, x1 - x0), np.uint8)
        seed[y - y0:y - y0 + h, x - x0:x - x0 + w] = blob
        if grow > 3:
            keep = (~(shot.shut | shot.arm)[y0:y1, x0:x1]).astype(np.uint8)
            keep[seed > 0] = 1
        else:
            keep = cv2.dilate(seed, np.ones((3, 3), np.uint8))
        size = ((x1 - x0) * HALF, (y1 - y0) * HALF)
        keep = cv2.resize(keep, size, interpolation=cv2.INTER_NEAREST)
        m = ((soft[y0 * HALF:y1 * HALF, x0 * HALF:x1 * HALF] > thr) & (keep > 0)).astype(np.uint8)
        if grow > 3:
            m = cv2.morphologyEx(m, cv2.MORPH_OPEN, np.ones((3, 3), np.uint8))
            n, lab = cv2.connectedComponents(m)
            if n < 2:
                return None
            hits = np.bincount(lab[cv2.resize(seed, size, interpolation=cv2.INTER_NEAREST) > 0], minlength=n)
            m = (lab == 1 + int(np.argmax(hits[1:]))).astype(np.uint8)
        cs, _ = cv2.findContours(m, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_NONE)
        if not cs:
            return None
        c = max(cs, key=cv2.contourArea)
        return c + np.array([x0, y0]) * HALF if len(c) >= 20 else None

    def trace(self, cam, shot, c, one, most):
        k = max(shot.k, 0.5)
        hull = cv2.convexHull(c)
        area = cv2.contourArea(hull)
        pts, ok = edge_points(shot.soft, c, STEP_PX * k, REACH_PX * k)
        cut, hid = shot.at(shot.shut, pts), shot.at(shot.arm, pts)
        good = ok & ~cut & ~hid
        info = {"seen": float((~cut & ~hid).mean()), "arm": float(hid.mean()), "cut": float(cut.mean())}
        o = None
        if AREA_MIN * one <= area <= AREA_MAX * most and cv2.contourArea(c) > SOLID_MIN * area and info["seen"] >= SEEN_MIN:
            o = self.choose(cam, shot, fit_block(cam, pts[good], hull, shot.k, bleed=shot.bleed, loose=shot.loose), hull, info)
        return o, hull, pts, good, info

    def blob(self, shot, cam, blob, box, level, one, most):
        c = self.contour(shot, blob, box, level[0])
        if c is None:
            return []
        hull = cv2.convexHull(c)
        m = cv2.moments(hull)
        if m["m00"] < AREA_MIN * one:
            return []
        key = (m["m10"] / m["m00"], m["m01"] / m["m00"], m["m00"])
        out, age = self.recall(cam, shot, key), 2 * len(self.keep) % REFRESH_N
        if out is None:
            out = self.solve(shot, cam, blob, box, level, c, hull, one, most)
            if shot.doubt is not None and shot.doubt[box[1]:box[1] + box[3], box[0]:box[0] + box[2]][blob > 0].mean() > DOUBT_MAX:
                out = [o for o in out if o["shape"]]
        else:
            out, age = out
        self.keep.append({"key": key, "objs": out, "age": age, "cam": cam.version})
        return [dict(o) for o in out]

    def recall(self, cam, shot, key):
        for m in self.memo:
            x, y, a = m["key"]
            if math.hypot(x - key[0], y - key[1]) >= SAME_PX or abs(a - key[2]) >= SAME_AREA * a:
                continue
            if m["cam"] == cam.version and m["age"] + 1 < REFRESH_N:
                return m["objs"], m["age"] + 1
            got = [self.again(cam, shot, o) for o in m["objs"]]
            return (got, 0) if got and all(o is not None for o in got) else None
        return None

    def again(self, cam, shot, o):
        if o["p"] is None:
            return None
        f = polish(cam, o["shape_fit"], o["p"], shot, o["lean"], rounds=2)
        if f is None or f["fine"] > FINE_MAX or f["fine"] > 1.3 * o["err"] + 0.2:
            return None
        info = {"seen": o["seen"], "arm": o["arm"], "cut": o["cut"], "touch": o["touch"]}
        return self.pack(cam, dict(f, shape=o["shape_fit"]), o["hull"], info, prev=o)

    def solve(self, shot, cam, blob, box, level, c, hull, one, most):
        thr, mat = level
        area = cv2.contourArea(hull)
        best, hull, pts, good, info = self.trace(cam, shot, c, one, most)
        if best is not None and best["shape"] and best["err"] < GOOD_PX:
            return [best]
        solid = cv2.contourArea(c) / area
        x, y, w, h = cv2.boundingRect(c)
        bright = float(np.percentile(shot.soft[y:y + h, x:x + w], 90))
        if area < AREA_MAX * most:
            for v, grow in ((mat + LOW_LIFT * (thr - mat), int(GROW_PX * max(shot.k, 0.5) / HALF)), (0.5 * (mat + bright), 3)):
                d = self.contour(shot, blob, box, v, grow)
                if d is None:
                    continue
                o = self.trace(cam, shot, d, one, most)[0]
                if o is not None and o["shape"] and (best is None or not best["shape"] or o["err"] < best["err"]):
                    best = o
        if best is not None and best["shape"]:
            return [best]
        parts = split_parts(c.astype(np.int32)) if solid < 0.985 or area > 1.2 * one else []
        got = []
        if len(parts) > 1:
            for part, cuts in parts:
                o = self.part(cam, shot, part, cuts, pts, good, info, one)
                if o is not None:
                    got.append(o)
        if any(o["shape"] for o in got):
            return got
        if best is not None:
            return [best]
        if info["arm"] > ARM_HIDE or info["cut"] > CUT_MAX or area > AREA_MAX * most:
            return []
        return [self.pack(cam, None, hull, info)]

    def part(self, cam, shot, part, cuts, pts, good, info, one):
        k = shot.k
        hull = cv2.convexHull(part)
        if cv2.contourArea(hull) < AREA_MIN * one:
            return None
        use = good.copy()
        poly = part.astype(np.float32).reshape(-1, 1, 2)
        for i in np.nonzero(use)[0]:
            use[i] = abs(cv2.pointPolygonTest(poly, (float(pts[i][0]), float(pts[i][1])), True)) <= 4.0 * k
        for a, b in cuts:
            a, b = np.asarray(a, np.float64), np.asarray(b, np.float64)
            d = (b - a) / max(1e-6, np.linalg.norm(b - a))
            t = np.clip((pts - a) @ d, 0.0, np.linalg.norm(b - a))
            use &= np.linalg.norm(pts - a - t[:, None] * d, axis=1) > 5.0 * k
        info = dict(info, touch=True)
        o = None
        if use.sum() * STEP_PX * k >= SEEN_MIN * cv2.arcLength(hull, True):
            o = self.choose(cam, shot, fit_block(cam, pts[use], hull, k, bleed=shot.bleed, loose=shot.loose), hull, info)
        return o or self.pack(cam, None, hull, info)

    def choose(self, cam, shot, fits, hull, info):
        if not fits:
            return None
        done = []
        for f in fits[:3]:
            if done and f["err"] > 1.8 * fits[0]["err"] + 0.3:
                break
            g = polish(cam, f["shape"], f["p"], shot)
            if g is not None:
                done.append(dict(f, **g))
        if not done:
            return None
        done.sort(key=lambda f: f["fine"])
        f = done[0]
        if f["fine"] > FINE_MAX or f["hit"] < HIT_MIN or f["open"] < SEEN_MIN:
            return None
        if len(done) > 1 and done[1]["fine"] < SURE * f["fine"]:
            return self.pack(cam, None, hull, info, done)
        return self.pack(cam, f, hull, info, done)

    def pack(self, cam, f, hull, info, fits=None, prev=None):
        if f is not None:
            hull = outline(cam, f["shape"], *(float(v) for v in f["p"][:4]), lean=f["lean"])
        hull = np.asarray(hull, np.float32).reshape(-1, 1, 2)
        m = cv2.moments(hull)
        (_, _), (rw, rh), ang = cv2.minAreaRect(hull)
        cx, cy = m["m10"] / m["m00"], m["m01"] / m["m00"]
        o = {"hull": hull, "cx": cx, "cy": cy, "area": m["m00"], "angle": ang, "size": max(rw, rh),
             "box": tuple(int(v) for v in cv2.boundingRect(np.round(hull).astype(np.int32))), "cuts": [],
             "shape": None, "family": None, "score": 0.0, "rot": 0.0, "model": True, "face": hull, "fx": cx, "fy": cy,
             "seen": info["seen"], "arm": info["arm"], "touch": bool(info.get("touch")),
             "p": None, "occluded": info["arm"] > ARM_HIDE, "cut": info["cut"]}
        if fits:
            o["scores"] = {v["shape"]: round(v["fine"], 2) for v in fits}
        elif prev is not None:
            o["scores"] = prev.get("scores", {})
        if f is None:
            return o
        x, y, a, r = (float(v) for v in f["p"][:4])
        shape = f["shape"]
        fx, fy = cam.project([[x, y]], r if shape == "cau" else OBJ_H)[0]
        bx, by = cam.project([[x, y]], 0.0)[0] + f["lean"]
        gx, gy = (x, y) if shape == "cau" else cam.lift([[bx, by]], 0.0)[0]
        mm = cam.table([gx, gy])
        o.update(shape=shape, shape_fit=shape, family="tron" if shape in ("tru_tron", "cau") else shape,
                 score=max(0.0, 1.0 - f["fine"] / 10.0), err=f["fine"], hit=f["hit"], rim=f["rim"],
                 p=np.asarray(f["p"], np.float64), lean=np.asarray(f["lean"]), xy=(float(gx), float(gy)), r=r,
                 fx=float(fx), fy=float(fy), bx=float(bx), by=float(by), mx=float(mm[0]), my=float(mm[1]),
                 face=top_poly(cam, shape, x, y, a, r).astype(np.float32).reshape(-1, 1, 2))
        if shape in PERIOD:
            base = cam.base[1] if cam.base is not None else 0.0
            o["rot"] = math.degrees(a - base) % PERIOD[shape]
        return o

    def unique(self, objs):
        best = {}
        for o in objs:
            s = o.get("shape")
            if s is None:
                continue
            if s in best and best[s]["err"] <= o["err"]:
                o["twin"] = True
            else:
                if s in best:
                    best[s]["twin"] = True
                best[s] = o
                o["twin"] = False
