import math

import cv2
import numpy as np

from blocks import HALF, area2, outline, seek, signed_dist, top_poly, walk
from camera import sample, solve_lsq, turn
from dims import (FLOORS, KIND_NAMES, OBJ_H, OBJ_R, PERIOD, SIDES, SLOT_R, SLOT_ROT, SLOT_X, SLOT_Y, TRAY_H, TRAY_L, TRAY_W, rect,
                  ring)
from tray import tray_pose

STEP_PX = 4.0
TRIM_PX = 8.0
RIM_IN = 1.5
EDGE_MIN = 5.0
RIM_MIN = 2.5
REACH = (7.0, 5.0, 3.5)
RIM_REACH = (4.5, 3.5, 3.0)
BLEED = 1.0
BLEED_SD = 0.5
RIM_BLEED = 0.8
RIM_SD = 0.5
CLIP_PX = 4.0
HIT_PX = 1.6
MISS_PX = 1.5
SLOT_OK = 0.35
ERR_MAX = 1.25
HIT_MIN = 0.55
CHECK_STEP = 10.0
CHECK_PX = 3.0
KEEP_HIT = 0.6
KEEP_OPEN = 0.45
SCAN_N = 5
FIT_N = 3
SLOW_N = 8
DROP_HIT = 0.08
AVG_N = 20
VOTE_N = 6
MOVE_MM = 0.5
MOVE_DEG = 0.35
HOLD_HIT = 0.25
END_HIT = 0.5
END_OPEN = 0.6
END_LOST = 0.34
GAIN_HIT = 0.1
ODD_N = 4
SAME_KIND = (2.0, 1.5)
SAME_ELSE = (5.0, 1.0)
OVER_MIN = 0.03
CROSS_MIN = 0.05
RIM_SURE = 0.15
STILL_S = 0.7
GONE_S = 0.5
GONE_FRAC = 0.15
TURN_SURE = 0.08
TURN_KEEP = 0.9
SEATS = ("tam_giac", "luc_giac", "tru_vuong", "tru_tron")
TINT_AT = (0.0, 0.3, 0.55, 0.75, 0.88)
TINT_SOFT = 0.1
TINT_MIN = 0.26
TINT_UP = 1.4
TINT_DOWN = 0.3
TINT_LIFT = 0.05
TINT_GREY = 0.12
TINT_OUT = 1.22
TINT_OPEN = 0.6
EDGE_MM = 2.4
SEAT_REACH = 7.0
SEAT_FACING = 0.25
SEAT_MIN = 6.0
SEAT_N = 5
FLAT_MAX = 4.5
FLAT_K = 0.02
FLAT_NOISE = 1.3
FLAT_AT = (0.0, 0.3, 0.55, 0.8)
FILL_UP = 0.5
FILL_DOWN = 0.35
FILL_GAP = 0.3
RIM_KEEP = 0.7
FILL_MIN = 0.5
FREE_MAX = 0.25
FREE_RIM = 0.25
MIN_MM2 = 3000.0
LINE_MM = 60.0
LINE_N = 5
LINE_EPS = 3.0
BAND_MM = 3.0
PROBE_STEP = 8.0
PROBE_PX = 7.0
PROBE_OK = 5.0
TRY_N = 2
SAME_MM = 15.0


def lay(p, pts):
    return pts @ turn(p[2]).T + [p[0], p[1]]


def tray_top(cam, kind, p):
    return cam.project(lay(p, rect(TRAY_L, TRAY_W)), TRAY_H[kind])


def tray_outline(cam, kind, p):
    q = lay(p, rect(TRAY_L, TRAY_W))
    both = np.vstack([cam.project(q, 0.0), cam.project(q, TRAY_H[kind])]).astype(np.float32)
    return cv2.convexHull(both).reshape(-1, 2).astype(np.float64)


def slot_ring(kind, shape, count=48):
    return ring(SIDES[shape], SLOT_R[kind][shape], SLOT_ROT.get(shape, 0.0), count) + [SLOT_X[shape], SLOT_Y[kind][shape]]


def slot_rim(cam, kind, shape, p, count=48):
    return cam.project(lay(p, slot_ring(kind, shape, count)), TRAY_H[kind])


def edges(cam, kind, p, k):
    sil = tray_outline(cam, kind, p)
    pts, nrm = walk(sil, STEP_PX * k, TRIM_PX * k)
    top, tn = walk(tray_top(cam, kind, p), STEP_PX * k, TRIM_PX * k)
    deep = -signed_dist(top, sil) > RIM_IN * k
    return pts, nrm, top[deep], tn[deep]


def rims(cam, kind, p, k, shapes=tuple(SLOT_X)):
    return {s: walk(slot_rim(cam, kind, s, p), STEP_PX * k, TRIM_PX * k) for s in shapes}


def strips(cam, kind, p):
    x, y = np.linspace(-TRAY_L / 2 + 4, TRAY_L / 2 - 4, 28), TRAY_W / 2 - EDGE_MM
    return cam.project(lay(p, np.vstack([np.column_stack([x, np.full(28, s * y)]) for s in (-1, 1)])), TRAY_H[kind])


def glow(cam, shot, kind, p):
    return shot.lift(strips(cam, kind, p)) if shot.light else 1.0


def catch(shot, pts, nrm, reach, least, sign, lift=None):
    if not len(pts):
        return np.zeros((0, 2)), np.zeros(0, bool), np.zeros(0, bool)
    open_ = ~(shot.at(shot.shut, pts) | shot.at(shot.arm, pts))
    off, power = seek(shot.soft if lift is None else shot.tone, pts, nrm, reach, sign)
    return pts + nrm * off[:, None], open_ & (power * (lift or 1.0) > least), open_


def rim_score(cam, shot, kind, p, b=RIM_BLEED):
    k = max(shot.k, 0.5)
    out, lift = {}, glow(cam, shot, kind, p)
    for s, (pts, nrm) in rims(cam, kind, p, k).items():
        hit, ok, open_ = catch(shot, pts, nrm, RIM_REACH[0] * k, RIM_MIN, 1.0, lift)
        d = np.abs(signed_dist(hit, slot_rim(cam, kind, s, p)) / k + b) if len(hit) else np.zeros(0)
        n = max(1, int(open_.sum()))
        good = ok & (d < HIT_PX)
        out[s] = (float(good.sum()) / n, float((ok & ~good).sum()) / n, float(open_.mean()))
    return out


def flat(shot, poly, lift=1.0):
    mid = poly.mean(0)
    edge = np.vstack([poly + (np.roll(poly, -1, 0) - poly) * t for t in (0.0, 0.25, 0.5, 0.75)]) if len(poly) < 12 else poly[::2]
    pts, img = np.vstack([mid + (edge - mid) * u for u in FLAT_AT]), shot.tone
    if shot.light:
        h, w = img.shape
        x0, y0 = np.clip(np.floor(pts.min(0)).astype(int) - 6, 0, (w - 8, h - 8))
        x1, y1 = np.clip(np.ceil(pts.max(0)).astype(int) + 6, 8, (w, h))
        img, pts = cv2.blur(img[y0:y1, x0:x1], (7, 7)), pts - [x0, y0]
    v = sample(img, pts)
    lo, mean, hi = np.percentile(v, (10, 50, 90)) * lift
    return hi - lo <= FLAT_MAX + FLAT_K * max(0.0, 255.0 - mean) + FLAT_NOISE * shot.noise * lift


def seat_score(cam, shot, kind, shape, p, lift=1.0):
    k = max(shot.k, 0.5)
    c = lay(p, np.array([[SLOT_X[shape], SLOT_Y[kind][shape]]]))[0]
    a = p[2] + math.radians(SLOT_ROT.get(shape, 0.0))
    best = 0.0
    for floor in FLOORS[kind]:
        z = floor + OBJ_H
        poly = top_poly(cam, shape, c[0], c[1], a, OBJ_R[shape], h=z)
        mid = poly.mean(0)
        to = cam.project([[0.0, 0.0]], z)[0] - mid
        pts, nrm = walk(poly, STEP_PX * k, TRIM_PX * k)
        near = nrm @ (to / max(np.linalg.norm(to), 1e-9)) > SEAT_FACING
        pts, nrm = pts[near], nrm[near]
        if len(pts) < SEAT_N or not flat(shot, poly, lift):
            continue
        open_ = ~(shot.at(shot.shut, pts) | shot.at(shot.arm, pts))
        off, power = seek(shot.tone, pts, nrm, SEAT_REACH * k, -1.0)
        ok = open_ & (power * lift > SEAT_MIN)
        if ok.sum() < SEAT_N:
            continue
        d = (pts - mid) / (40.0 * k)
        m = np.column_stack([nrm, nrm[:, 1] * d[:, 0] - nrm[:, 0] * d[:, 1]])
        t = np.zeros(3)
        for _ in range(4):
            gap = np.abs(off - m @ t)
            w = ok * np.minimum(1.0, HIT_PX * k / np.maximum(gap, 1e-6))
            t = np.linalg.solve(m.T @ (m * w[:, None]) + np.eye(3) * 0.03 * len(pts), m.T @ (w * off))
        if np.linalg.norm(t[:2]) <= SEAT_REACH * k:
            best = max(best, float((ok & (np.abs(off - m @ t) < HIT_PX * k)).sum() / open_.sum()))
    return best


def tray_ink(cam, shot, kind, p):
    return np.median(shot.color(strips(cam, kind, p)), 0)


def other(v, ink):
    m, base = v[:, 2], max(float(ink[2]), 0.02)
    gap = np.linalg.norm(v[:, :2] - ink[:2] * (m / base)[:, None], axis=1) / (m + TINT_SOFT)
    return (gap > TINT_MIN) | (m > TINT_UP * base + TINT_LIFT) | (m < TINT_DOWN * base - TINT_LIFT)


def tint_score(cam, shot, kind, shape, p, ink):
    c = lay(p, np.array([[SLOT_X[shape], SLOT_Y[kind][shape]]]))[0]
    a = p[2] + math.radians(SLOT_ROT.get(shape, 0.0))
    r, best = OBJ_R[shape], 0.0
    if shape == "cau":
        lows = (TRAY_H[kind] - r + math.sqrt(max(0.0, r * r - SLOT_R[kind][shape] ** 2)),)
    else:
        lows = FLOORS[kind]
    for z in lows:
        poly = top_poly(cam, shape, c[0], c[1], a, r, h=OBJ_H, z0=z)
        whole = poly if shape == "cau" else outline(cam, shape, c[0], c[1], a, r, h=z + OBJ_H - TRAY_H[kind], z0=TRAY_H[kind])
        edge = np.vstack([poly + (np.roll(poly, -1, 0) - poly) * t for t in (0.0, 0.25, 0.5, 0.75)]) if len(poly) < 12 else poly[::3]
        mid = poly.mean(0)
        pts = np.vstack([mid + (edge - mid) * u for u in TINT_AT])
        open_ = ~(shot.at(shot.shut, pts) | shot.at(shot.arm, pts))
        if open_.mean() < TINT_OPEN:
            continue
        inside = float(other(shot.color(pts[open_]), ink).mean())
        if inside < 0.5:
            continue
        around, _ = walk(whole, 6.0 * max(shot.k, 0.5), 0.0)
        mid = whole.mean(0)
        v = shot.color(mid + (around - mid) * TINT_OUT)
        table = (np.linalg.norm(v[:, :2], axis=1) < TINT_GREY * v[:, 2]) & (v[:, 2] > 0.4)
        stray = float((other(v, ink) & ~table).mean())
        best = max(best, min(1.0, (inside - 0.4) / 0.5) * min(1.0, max(0.0, (0.75 - stray) / 0.35)))
    return best


def face_score(cam, shot, kind, p):
    rim = rim_score(cam, shot, kind, p)
    lift = glow(cam, shot, kind, p)
    seat = {s: seat_score(cam, shot, kind, s, p, lift) for s in SEATS}
    if shot.light:
        ink = tray_ink(cam, shot, kind, p)
        for s in SLOT_X:
            seat[s] = max(seat.get(s, 0.0), tint_score(cam, shot, kind, s, p, ink))
    v = [max(a - 0.5 * b, seat.get(s, 0.0)) for s, (a, b, o) in rim.items() if o > 0.3]
    return (float(np.mean(v)) if len(v) > 1 else 0.0), rim, seat


def fit_box(cam, shot, kind, start, reach=REACH):
    k = max(shot.k, 0.5)
    q = np.array([start[0], start[1], start[2], shot.bleed])
    sd = BLEED_SD * shot.loose
    for r in reach:
        pts, nrm, top, tn = edges(cam, kind, q, k)
        h1, ok1, op1 = catch(shot, pts, nrm, r * k, EDGE_MIN, -1.0)
        h2, ok2, op2 = catch(shot, top, tn, r * k, EDGE_MIN, -1.0, glow(cam, shot, kind, q))
        if ok1.sum() < 20:
            return None
        a, b = h1[ok1], h2[ok2]

        def res(v):
            d = signed_dist(a, tray_outline(cam, kind, v)) / k - v[3]
            e = signed_dist(b, tray_top(cam, kind, v)) / k - v[3] - shot.step if len(b) else np.zeros(0)
            return np.r_[np.clip(d, -12, 12), 0.5 * np.clip(e, -12, 12), 3.0 * (v[3] - shot.bleed) / sd]

        q, f, _ = solve_lsq(res, q, [1.0, 1.0, 0.01, 0.3], iters=8, huber=1.0, tol=1e-4)
    e = np.minimum(np.abs(f[:-1]), CLIP_PX)
    e[len(a):] = np.minimum(e[len(a):] / 0.5, CLIP_PX)
    w = np.r_[np.ones(len(a)), np.full(len(b), 0.5)]
    lost = (op1 & ~ok1).sum() + 0.5 * (op2 & ~ok2).sum()
    total = max(1.0, w.sum() + lost)
    good = np.zeros(len(pts), bool)
    good[np.nonzero(ok1)[0]] = e[:len(a)] < HIT_PX
    axis = tray_top(cam, kind, q)
    axis = (axis[1] - axis[0]) / np.linalg.norm(axis[1] - axis[0])
    along = nrm @ axis
    ends = max(float(good[m].mean()) if m.any() else 0.0 for m in (along > 0.7, along < -0.7))
    return {"p": q, "ends": ends, "err": math.sqrt(((w * e * e).sum() + lost * MISS_PX ** 2) / total),
            "hit": float((w * (e < HIT_PX)).sum() / total), "open": float((op1.sum() + 0.5 * op2.sum()) / (len(op1) + 0.5 * len(op2)))}


def fit_all(cam, shot, kind, start, rounds=2):
    k = max(shot.k, 0.5)
    q = np.array([start[0], start[1], start[2], start[3] if len(start) > 3 else shot.bleed, RIM_BLEED])
    sd = BLEED_SD * shot.loose
    seen = {}
    for i in range(rounds):
        pts, nrm, top, tn = edges(cam, kind, q, k)
        h1, ok1, _ = catch(shot, pts, nrm, REACH[1 + i] * k, EDGE_MIN, -1.0)
        lift = glow(cam, shot, kind, q)
        h2, ok2, _ = catch(shot, top, tn, REACH[1 + i] * k, EDGE_MIN, -1.0, lift)
        a, b = h1[ok1], h2[ok2]
        if len(a) < 20:
            return None
        used = {}
        for s, (rp, rn) in rims(cam, kind, q, k).items():
            hit, ok, open_ = catch(shot, rp, rn, RIM_REACH[i] * k, RIM_MIN, 1.0, lift)
            if not open_.any():
                continue
            d = np.abs(signed_dist(hit, slot_rim(cam, kind, s, q)) / k + q[4])
            near = ok & (d < 2.5)
            seen[s] = float((ok & (d < HIT_PX)).sum() / max(1, open_.sum()))
            if near.sum() >= 6 and near.sum() > 0.6 * ok.sum() and seen[s] > SLOT_OK:
                used[s] = hit[near]

        def res(v):
            out = [np.clip(signed_dist(a, tray_outline(cam, kind, v)) / k - v[3], -12, 12)]
            if len(b):
                out.append(0.5 * np.clip(signed_dist(b, tray_top(cam, kind, v)) / k - v[3] - shot.step, -12, 12))
            out += [np.clip(signed_dist(h, slot_rim(cam, kind, s, v)) / k + v[4], -12, 12) for s, h in used.items()]
            out.append(np.array([3.0 * (v[3] - shot.bleed) / sd, 3.0 * (v[4] - RIM_BLEED) / RIM_SD]))
            return np.concatenate(out)

        q, f, _ = solve_lsq(res, q, [1.0, 1.0, 0.01, 0.3, 0.3], iters=6, huber=1.0, tol=1e-4)
    return {"p": q, "seen": seen, "used": sorted(used), "rms": float(np.sqrt(np.mean(np.minimum(np.abs(f[:-2]), CLIP_PX) ** 2)))}


def guess(cam, hull, kind):
    c, _, _, phi = tray_pose(np.asarray(hull, np.float32))
    u = np.array([math.cos(phi), math.sin(phi)]) * 60.0
    m, tip = cam.lift([c, c + u], TRAY_H[kind])
    return [m[0], m[1], math.atan2(tip[1] - m[1], tip[0] - m[0])]


def blobs(cam, shot, trays=()):
    white = shot.white
    if trays:
        block = np.zeros(white.shape, np.uint8)
        for t in trays:
            q = np.round(t / HALF).astype(np.int32)
            cv2.fillPoly(block, [q], 1)
            cv2.polylines(block, [q], True, 1, 5)
        white = white * (1 - block)
    n, lab, st, _ = cv2.connectedComponentsWithStats(white)
    least = MIN_MM2 * cam.scale() ** 2 / HALF ** 2
    out = []
    for i in range(1, n):
        x, y, w, h, a = (int(v) for v in st[i])
        if a < least:
            continue
        cs, _ = cv2.findContours((lab[y:y + h, x:x + w] == i).astype(np.uint8), cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_NONE)
        c = max(cs, key=cv2.contourArea)
        out.append((c.reshape(-1, 2) + [x + 0.25, y + 0.25]) * HALF)
    return out


def side_z(n, mid, high):
    return 0.0 if n @ mid < 0 else high


def line_starts(cam, contour, kind):
    c = np.asarray(contour, np.float32).reshape(-1, 1, 2)
    k = max(cam.w / 1920.0, 0.5)
    a = cv2.approxPolyDP(c, LINE_EPS * k, True).reshape(-1, 2).astype(np.float64)
    if len(a) < 3:
        return []
    b = np.roll(a, -1, 0)
    size = np.linalg.norm(b - a, axis=1)
    order = [i for i in np.argsort(-size)[:LINE_N] if size[i] >= LINE_MM * cam.scale()]
    high = TRAY_H[kind]
    pts = c.reshape(-1, 2)[::3].astype(np.float64)
    ground = {z: cam.lift(pts, z) for z in (0.0, high)}
    flip = 1.0 if area2(a) > 0 else -1.0
    out = []
    for i in order:
        p, q = cam.lift([a[i], b[i]], 0.0)
        u = (q - p) / max(np.linalg.norm(q - p), 1e-9)
        n = np.array([-u[1], u[0]]) * flip
        z = side_z(n, (p + q) / 2, high)
        p, q = cam.lift([a[i], b[i]], z)
        u = (q - p) / max(np.linalg.norm(q - p), 1e-9)
        n = np.array([-u[1], u[0]]) * flip
        mid = (p + q) / 2 - n * TRAY_W / 2
        ends = []
        for s in (-1.0, 1.0):
            g = ground[side_z(u * s, mid, high)] - p
            t = g[(g @ -n > -BAND_MM) & (g @ -n < TRAY_W + BAND_MM)] @ u
            ends.append((t.min() if s < 0 else t.max()) if len(t) else (0.0 if s < 0 else float((q - p) @ u)))
        for t in (sum(ends) / 2, ends[0] + TRAY_L / 2, ends[1] - TRAY_L / 2):
            m = p + u * t - n * TRAY_W / 2
            out.append([m[0], m[1], math.atan2(u[1], u[0])])
    return out


def probe(cam, shot, kind, p):
    k = max(shot.k, 0.5)
    pts, nrm = walk(tray_outline(cam, kind, p), PROBE_STEP * k, TRIM_PX * k)
    hit, ok, open_ = catch(shot, pts, nrm, PROBE_PX * k, EDGE_MIN, -1.0)
    near = ok & (np.linalg.norm(hit - pts, axis=1) < PROBE_OK * k)
    return float(near.sum() / max(1, open_.sum())) * min(1.0, float(open_.mean()) / 0.6)


def first_fit(cam, shot, kind, hull, contour=None, extra=()):
    start = [guess(cam, hull, kind)] + [list(p[:3]) for p in extra]
    if contour is None:
        return fit_box(cam, shot, kind, start[0])
    rows = sorted(((probe(cam, shot, kind, p), i, p) for i, p in enumerate(start + line_starts(cam, contour, kind))), reverse=True)
    best, used = None, []
    for _, _, p in rows:
        if any(math.hypot(p[0] - q[0], p[1] - q[1]) < 1.0 for q in used):
            continue
        used.append(p)
        box = fit_box(cam, shot, kind, p)
        if box is not None and (best is None or box["err"] < best["err"]):
            best = box
        if len(used) == TRY_N or (best is not None and best["hit"] > 0.9):
            break
    return best


def identify(cam, shot, hull, kinds=tuple(TRAY_H), contour=None, extra=()):
    out = []
    for kind in kinds:
        box = first_fit(cam, shot, kind, hull, contour, extra)
        if box is None:
            continue
        for turn_ in (0.0, math.pi):
            p = box["p"].copy()
            p[2] += turn_
            score, _, _ = face_score(cam, shot, kind, p)
            out.append({"kind": kind, "p": p, "err": box["err"], "hit": box["hit"], "open": box["open"], "ends": box["ends"],
                        "score": score})
    out.sort(key=lambda t: t["err"] - 2.0 * t["score"])
    return out


def support(cam, shot, kind, p):
    k = max(shot.k, 0.5)
    sil = tray_outline(cam, kind, p)
    pts, nrm = walk(sil, CHECK_STEP * k, TRIM_PX * k)
    hit, ok, open_ = catch(shot, pts, nrm, CHECK_PX * k, EDGE_MIN, -1.0)
    good = ok & (np.abs(signed_dist(hit, sil) / k - p[3]) < HIT_PX)
    axis = tray_top(cam, kind, p)
    along = nrm @ ((axis[1] - axis[0]) / np.linalg.norm(axis[1] - axis[0]))
    ends = []
    for m in (along > 0.7, along < -0.7):
        ends.append(float(good[m].sum() / open_[m].sum()) if m.any() and open_[m].mean() >= END_OPEN else 1.0)
    return float(good.sum() / max(1, open_.sum())), float(open_.mean()), max(ends)


def cross(p, q):
    a, b = (lay(v, rect(TRAY_L, TRAY_W)).astype(np.float32) for v in (p, q))
    return cv2.intersectConvexConvex(a, b)[0] / (TRAY_L * TRAY_W)


def angle_gap(a, b, period=2 * math.pi):
    return abs((a - b + period / 2) % period - period / 2)


class TrayEye:
    def __init__(self):
        self.reset()

    def reset(self):
        self.items = []
        self.tick = 0
        self.fresh = False
        self.version = None

    def update(self, cam, shot, now=0.0):
        self.tick += 1
        if self.version != cam.version:
            for it in self.items:
                self.rebase(it, cam)
            self.version = cam.version
        lost = []
        for it in self.items:
            hit, open_, ends = support(cam, shot, it["kind"], it["p"])
            it["hit"], it["open"] = hit, open_
            slid = ends < END_LOST
            if hit >= KEEP_HIT and open_ >= KEEP_OPEN and not slid:
                self.hold(it, now)
                it["best"] = max(hit, it["best"] - 0.002)
                if it["check"] or hit < it["best"] - DROP_HIT or (self.tick + 3 * it["id"]) % (FIT_N if it["n"] < AVG_N else SLOW_N) == 0:
                    self.refit(it, cam, shot, now)
            elif open_ < KEEP_OPEN and hit >= HOLD_HIT:
                self.hold(it, now, covered=True)
            elif not self.nudge(it, cam, shot, now):
                it["odd"] += 1
                if hit >= HOLD_HIT:
                    it["seen"], it["gone"], it["covered"] = now, None, it["odd"] >= ODD_N
                if hit < HOLD_HIT or it["odd"] % 2:
                    lost.append(it)
        if lost or not self.items or self.fresh or self.tick % SCAN_N == 0:
            self.scan(cam, shot, lost, now)
        for it in lost:
            if it["seen"] == now:
                continue
            it["covered"], it["odd"] = True, max(it["odd"], ODD_N)
            if self.empty(cam, shot, it):
                it["gone"] = now if it["gone"] is None else it["gone"]
            else:
                it["gone"] = None
        self.items = [it for it in self.items if it["gone"] is None or now - it["gone"] < GONE_S]
        self.settle(now)
        self.items = [it for it in self.items if not ((it["covered"] or it["odd"]) and any(
            o is not it and not o["covered"] and not o["odd"] and (cross(o["p"], it["p"]) > CROSS_MIN or (
                it["covered"] and o["kind"] == it["kind"] and o["votes"] > 1)) for o in self.items))]
        if len(self.items) > len(TRAY_H):
            self.items = sorted(self.items, key=lambda it: (it["covered"], it["rms"]))[:len(TRAY_H)]
            self.settle(now)
        return [self.pack(it, cam, now) for it in sorted(self.items, key=lambda it: it["id"])]

    def hold(self, it, now, covered=False):
        if not covered and (it["covered"] or it["odd"] >= ODD_N):
            it["turn"], it["turns"], it["check"] = {}, 0.0, True
        it["seen"], it["covered"], it["gone"], it["odd"] = now, covered, None, 0

    def move(self, it, q):
        d = q[:3] - it["p"][:3]
        d[2] = (d[2] + math.pi) % (2 * math.pi) - math.pi
        for a in it["alt"].values():
            a[:3] += d
        it["p"] = q

    def nudge(self, it, cam, shot, now):
        f = fit_box(cam, shot, it["kind"], it["p"])
        if f is None or f["err"] > ERR_MAX:
            return False
        hit, open_, ends = support(cam, shot, it["kind"], f["p"])
        if hit < KEEP_HIT or open_ < KEEP_OPEN or ends < END_LOST or hit < it["hit"] + GAIN_HIT:
            return False
        self.move(it, np.r_[f["p"][:4], it["p"][4]])
        it["n"], it["since"], it["jump"], it["best"] = 1, now, 0, 0.0
        self.anchor(it, cam)
        self.hold(it, now)
        return True

    def rebase(self, it, cam):
        if it.get("px") is None:
            return
        c, tip = cam.lift(it["px"], TRAY_H[it["kind"]])
        it["p"][:3] = [c[0], c[1], math.atan2(tip[1] - c[1], tip[0] - c[0])]
        it["n"] = min(it["n"], 3)

    def anchor(self, it, cam):
        p = it["p"]
        u = np.array([math.cos(p[2]), math.sin(p[2])]) * 60.0
        it["px"] = cam.project([p[:2], p[:2] + u], TRAY_H[it["kind"]])

    def refit(self, it, cam, shot, now):
        f = fit_all(cam, shot, it["kind"], it["p"][:4])
        if f is None or f["rms"] > ERR_MAX:
            return
        q = f["p"]
        far = math.hypot(q[0] - it["p"][0], q[1] - it["p"][1]) > MOVE_MM or math.degrees(angle_gap(q[2], it["p"][2])) > MOVE_DEG
        if far:
            it["jump"] += 1
            if it["jump"] < 2:
                return
            it["n"], it["since"], it["best"] = 0, now, 0.0
        it["jump"] = 0
        it["n"] = min(AVG_N, it["n"] + 1)
        d = q - it["p"]
        d[2] = (d[2] + math.pi) % (2 * math.pi) - math.pi
        self.move(it, it["p"] + d / it["n"])
        it["rims"], it["rms"] = f["seen"], f["rms"]
        self.anchor(it, cam)
        if it["votes"] < VOTE_N:
            self.vote(it, identify(cam, shot, tray_outline(cam, it["kind"], it["p"])))
        self.face(it, cam, shot)

    def side(self, it, kind, angle):
        return kind, int(round(((angle - it["ref"]) % (2 * math.pi)) / math.pi)) % 2

    def lean(self, it, rows):
        it["turn"] = {k: v * TURN_KEEP for k, v in it["turn"].items()}
        it["turns"] = it["turns"] * TURN_KEEP + 1.0
        for kind, angle, score in rows:
            key = self.side(it, kind, angle)
            it["turn"][key] = it["turn"].get(key, 0.0) + score

    def face(self, it, cam, shot):
        kind, p = it["kind"], it["p"]
        back = p.copy()
        back[2] += math.pi
        a, rim, seat = face_score(cam, shot, kind, p)
        b, _, _ = face_score(cam, shot, kind, back)
        self.lean(it, [(kind, p[2], a), (kind, back[2], b)])
        it["check"] = False
        way = self.side(it, kind, p[2])
        if it["way"] != way:
            it["way"], it["fill"], it["rim"] = way, {}, {}
        for s, (v, _, o) in rim.items():
            if o > 0.5:
                it["rim"][s] = v if s not in it["rim"] else RIM_KEEP * it["rim"][s] + (1 - RIM_KEEP) * v
        calm = it["hit"] >= it["best"] - DROP_HIT
        for s, v in seat.items():
            old = it["fill"].get(s)
            if old is None:
                it["fill"][s] = v
            elif v > old:
                it["fill"][s] = old + FILL_UP * (v - old)
            elif calm and rim[s][0] >= FREE_RIM:
                it["fill"][s] = old + FILL_DOWN * (v - old)
            it["check"] = it["check"] or abs(v - it["fill"][s]) > FILL_GAP

    def vote(self, it, found):
        if not found:
            return
        it["votes"] += 1
        for kind in TRAY_H:
            same = [f for f in found if f["kind"] == kind]
            if not same:
                it["cost"][kind] = it["cost"].get(kind, 0.0) + 4.0
                continue
            best = max(same, key=lambda f: f["score"])
            it["cost"][kind] = it["cost"].get(kind, 0.0) + best["err"] - 2.0 * best["score"]
            it["alt"][kind] = best["p"].copy()
        self.lean(it, [(f["kind"], f["p"][2], f["score"]) for f in found])

    def settle(self, now):
        def cost(it, kind):
            return it["cost"].get(kind, 9.0 * max(1, it["votes"])) / max(1, it["votes"])

        kinds = list(TRAY_H)
        if len(self.items) == 2 and not any(it["covered"] for it in self.items):
            a, b = self.items
            same = cost(a, kinds[0]) + cost(b, kinds[1])
            swap = cost(a, kinds[1]) + cost(b, kinds[0])
            pick = [(a, kinds[0]), (b, kinds[1])] if same <= swap else [(a, kinds[1]), (b, kinds[0])]
        else:
            pick = [(it, min(kinds, key=lambda k: cost(it, k))) for it in self.items]
        for it, kind in pick:
            if kind != it["kind"] and kind in it["alt"]:
                it["kind"], it["p"], it["n"], it["since"] = kind, np.r_[it["alt"][kind][:4], RIM_BLEED], 1, now
            t0, t1 = it["turn"].get((it["kind"], 0), 0.0), it["turn"].get((it["kind"], 1), 0.0)
            it["sure"] = abs(t0 - t1) / max(1.0, it["turns"]) >= TURN_SURE
            want = it["ref"] + (math.pi if t1 > t0 else 0.0)
            if t0 != t1 and angle_gap(it["p"][2], want) > math.pi / 2:
                it["p"] = it["p"].copy()
                it["p"][2] += math.pi
                it["since"] = now

    def scan(self, cam, shot, lost, now):
        self.fresh = False
        known = [tray_outline(cam, it["kind"], it["p"]) for it in self.items if it not in lost]
        for c in blobs(cam, shot, known):
            h = cv2.convexHull(c.astype(np.float32))
            mine = [it for it in lost if self.over(it, cam, h) > OVER_MIN]
            found = [f for f in identify(cam, shot, h, contour=c, extra=[it["p"] for it in mine])
                     if f["err"] < ERR_MAX and f["hit"] > HIT_MIN and f["open"] > KEEP_OPEN
                     and (f["ends"] > END_HIT or f["score"] > RIM_SURE)]
            if not found:
                continue
            best = found[0]
            found = [f for f in found if np.linalg.norm(f["p"][:2] - best["p"][:2]) < SAME_MM]
            near = max(lost, key=lambda it: cross(it["p"], best["p"]), default=None)
            if near is None or cross(near["p"], best["p"]) < CROSS_MIN:
                near = min((it for it in lost if it["seen"] != now and self.empty(cam, shot, it)),
                           key=lambda it: np.linalg.norm(it["p"][:2] - best["p"][:2]), default=None)
            elif self.same(near, best):
                self.hold(near, now)
                continue
            elif support(cam, shot, best["kind"], best["p"])[0] < near["hit"] + GAIN_HIT and near["hit"] < KEEP_HIT:
                continue
            self.adopt(near, found, cam, now)
            self.fresh = True

    def same(self, it, f):
        mm, deg = SAME_KIND if f["kind"] == it["kind"] else SAME_ELSE
        return np.linalg.norm(f["p"][:2] - it["p"][:2]) < mm and math.degrees(angle_gap(f["p"][2], it["p"][2], math.pi)) < deg

    def over(self, it, cam, hull):
        own = tray_outline(cam, it["kind"], it["p"]).astype(np.float32)
        area, _ = cv2.intersectConvexConvex(own, np.asarray(hull, np.float32).reshape(-1, 2))
        return area / max(1.0, cv2.contourArea(own))

    def adopt(self, it, found, cam, now):
        best = found[0]
        if it is None:
            it = {"id": max([i["id"] for i in self.items], default=0) + 1}
            self.items.append(it)
        it.update(kind=best["kind"], p=np.r_[best["p"][:4], RIM_BLEED], n=1, since=now, seen=now, covered=False, gone=None, odd=0, check=True,
                  jump=0, best=0.0, votes=0, cost={}, alt={}, turn={}, turns=0.0, way=None, fill={}, rim={}, ref=float(best["p"][2]), hit=best["hit"], open=best["open"], rims={},
                  rms=best["err"], sure=False)
        self.anchor(it, cam)
        self.vote(it, found)

    def empty(self, cam, shot, it):
        poly = np.round(tray_top(cam, it["kind"], it["p"]) / 2).astype(np.int32)
        m = np.zeros(shot.white.shape, np.uint8)
        cv2.fillPoly(m, [poly], 1)
        n = max(1, int(m.sum()))
        busy = (shot.white > 0) | shot.arm
        return float((busy & (m > 0)).sum()) / n < GONE_FRAC

    def state(self, it, s):
        v = it["fill"].get(s)
        if v is not None and v >= FILL_MIN:
            return "occupied"
        return "empty" if (v is None or v < FREE_MAX) and it["rim"].get(s, 0.0) >= FREE_RIM else "unknown"

    def pack(self, it, cam, now):
        kind, p = it["kind"], it["p"]
        hull = tray_outline(cam, kind, p)
        top = tray_top(cam, kind, p)
        base = cam.base[1] if cam.base is not None else 0.0
        c = top.mean(0)
        t = {"model": True, "auto": True, "confirmed": True, "id": it["id"], "index": it["id"], "type": kind, "kind": kind,
             "name": KIND_NAMES[kind], "hull": hull.astype(np.float32).reshape(-1, 1, 2), "top": top, "c": c,
             "L": float(np.linalg.norm(top[1] - top[0])), "W": float(np.linalg.norm(top[2] - top[1])),
             "angle": math.degrees(p[2] - base) % 360.0, "covered": it["covered"], "sure": it["sure"],
             "still": now - it["since"] >= STILL_S and it["n"] >= 3 and it["odd"] < ODD_N, "p": p.copy(), "rms": it["rms"], "rims": dict(it["rims"]),
             "corners_mm": [[float(v) for v in cam.table(q)] for q in lay(p, rect(TRAY_L, TRAY_W))],
             "slots": {}, "slot_mm": {}, "slot_rot": {}, "slot_r": {}, "slot_polys": [],
             "slot_state": {s: self.state(it, s) for s in SLOT_X}}
        t["occupied"] = [s for s, v in t["slot_state"].items() if v == "occupied"]
        t["count"] = len(t["occupied"])
        for s in SLOT_X:
            xy = lay(p, np.array([[SLOT_X[s], SLOT_Y[kind][s]]]))
            px = cam.project(xy, TRAY_H[kind])[0]
            mm = cam.table(xy[0])
            t["slots"][s] = (float(px[0]), float(px[1]))
            t["slot_mm"][s] = (float(mm[0]), float(mm[1]))
            t["slot_rot"][s] = (math.degrees(p[2] - base) + SLOT_ROT.get(s, 0.0)) % PERIOD.get(s, 360.0) if s in PERIOD else 0.0
            t["slot_r"][s] = SLOT_R[kind][s] * cam.scale(TRAY_H[kind])
            t["slot_polys"].append(slot_rim(cam, kind, s, p).astype(np.float32))
        return t
