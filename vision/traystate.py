import math
import time

import cv2
import numpy as np

from bg import arm_mask
from shapes import FAMILIES, _unit

MARGIN = 40
EMPTY = "empty"
FULL = "occupied"
FULL_UNKNOWN = "occupied_unknown"
UNKNOWN = "unknown"
SLOT_GROW = 1.1
SURF_GAP = 1.3
CELL_K = 2.3
EDGE_BAND = 7
COMP_MIN = 60
THIN_PX = 3.0
BLUR = 1.2
DIFF_MIN = 12.0
GRAD_MIN = 18.0
NOISE_K = 4.0
ON_SCORE = 0.25
OFF_SCORE = 0.1
HOLD_N = 3
OCC_NOISE = 8.0
OCC_ARM = 0.03
ALIGN_MAX = 6.0
ALIGN_TURN = 3.0
PHASE_RESP = 0.3
Q_OK = 0.85
Q_RESTORE = 0.75
FLIP_GAIN = 0.06
POOL_S = 300.0
POOL_MIN = 0.5
REFRESH_S = 5.0
REFRESH_SCORE = 0.05
QUIET_FRAC = 0.005


def axes(phi):
    return np.array([math.cos(phi), math.sin(phi)]), np.array([-math.sin(phi), math.cos(phi)])


def strip_size(size):
    return int(round(size[0] + 2 * MARGIN)), int(round(size[1] + 2 * MARGIN))


def strip_affine(c, length, width, phi, size, shift=(0.0, 0.0)):
    u, n = axes(phi)
    c = np.asarray(c, np.float64)
    src = np.float32([c - length / 2 * u - width / 2 * n, c + length / 2 * u - width / 2 * n,
                      c + length / 2 * u + width / 2 * n])
    dst = np.float32([[MARGIN, MARGIN], [MARGIN + size[0], MARGIN], [MARGIN + size[0], MARGIN + size[1]]])
    M = cv2.getAffineTransform(src, dst)
    M[:, 2] -= shift
    return M


def warp(frame, pose, size, shift=(0.0, 0.0), flags=cv2.INTER_LINEAR):
    c, length, width, phi = pose
    return cv2.warpAffine(frame, strip_affine(c, length, width, phi, size, shift), strip_size(size), flags=flags,
                          borderMode=cv2.BORDER_REPLICATE)


def gray(img):
    g = img if img.ndim == 2 else cv2.cvtColor(img, cv2.COLOR_BGR2GRAY)
    return cv2.GaussianBlur(g.astype(np.float32), (0, 0), BLUR)


def grad(g):
    return np.hypot(cv2.Sobel(g, cv2.CV_32F, 1, 0), cv2.Sobel(g, cv2.CV_32F, 0, 1))


def slot_poly(sl, size, k=1.0):
    pts = 40 if sl["fam"] == "tron" else FAMILIES[sl["fam"]][0]
    centre = np.array([sl["u"] + MARGIN + size[0] / 2, sl["v"] + MARGIN + size[1] / 2])
    return (_unit(pts, sl["rot"]) * sl["r"] * k + centre).astype(np.float32)


def to_ref_slots(res, phi, size):
    d = math.remainder(phi - res["phi"], 2 * math.pi)
    cd, sd = math.cos(d), math.sin(d)
    ku, kv = size[0] / res["L"], size[1] / res["W"]
    out = []
    for sl in res["slots"]:
        u = (sl["u"] * cd + sl["v"] * sd) * ku
        v = (-sl["u"] * sd + sl["v"] * cd) * kv
        out.append({"shape": sl["shape"], "fam": sl["fam"], "u": u, "v": v, "r": sl["r"] * ku,
                    "rot": (sl["rot"] - math.degrees(d)) % 360.0})
    return out


def masks(ref):
    if "masks" in ref:
        return ref["masks"]
    w, h = strip_size(ref["size"])
    surf = np.zeros((h, w), np.uint8)
    cv2.rectangle(surf, (MARGIN + 4, MARGIN + 4), (w - MARGIN - 5, h - MARGIN - 5), 1, -1)
    tray = np.zeros((h, w), np.uint8)
    cv2.rectangle(tray, (MARGIN, MARGIN), (w - MARGIN - 1, h - MARGIN - 1), 1, -1)
    slots = {}
    centres = []
    for sl in ref["slots"]:
        cv2.fillPoly(surf, [np.round(slot_poly(sl, ref["size"], SURF_GAP)).astype(np.int32)], 0)
        m = np.zeros((h, w), np.uint8)
        cv2.fillPoly(m, [np.round(slot_poly(sl, ref["size"], SLOT_GROW)).astype(np.int32)], 1)
        slots[sl["shape"]] = m > 0
        centres.append((sl["shape"], sl["u"] + MARGIN + ref["size"][0] / 2, sl["v"] + MARGIN + ref["size"][1] / 2, sl["r"]))
    ys, xs = np.mgrid[0:h, 0:w]
    dist = np.stack([np.hypot(xs - cx, ys - cy) / r for _, cx, cy, r in centres]) if centres else np.zeros((0, h, w))
    near = dist.argmin(0) if centres else None
    edge = np.zeros((h, w), np.uint8)
    cv2.rectangle(edge, (MARGIN, MARGIN), (w - MARGIN - 1, h - MARGIN - 1), 1, EDGE_BAND)
    cells = {}
    for k, (s, cx, cy, r) in enumerate(centres):
        cells[s] = (near == k) & (dist[k] <= CELL_K) & (edge == 0)
    ref["masks"] = {"surf": surf > 0, "tray": tray > 0, "slots": slots, "cells": cells, "edge": edge > 0}
    return ref["masks"]


def make_ref(strip, slots, size, ok, now):
    ref = {"img": strip.copy(), "g": gray(strip), "size": size, "slots": slots, "t": now, "refresh": now,
           "ok": {sl["shape"]: bool(ok) for sl in slots}, "state": {}}
    ref["gr"] = grad(ref["g"])
    for sl in slots:
        ref["state"][sl["shape"]] = {"state": EMPTY if ok else UNKNOWN, "n": 0, "score": 0.0}
    return ref


def capture(frame, pose, res, now, ok, src=None):
    size = (pose[1], pose[2])
    strip = warp(frame if src is None else src, pose, size)
    return make_ref(strip, to_ref_slots(res, pose[3], size), size, ok, now)


def ncc(a, b):
    a = a - a.mean()
    b = b - b.mean()
    den = math.sqrt(float((a * a).sum() * (b * b).sum()))
    return float((a * b).sum()) / den if den > 0 else 0.0


def look(frame, pose, ref, k=0.5):
    small = cv2.resize(ref["gr"], None, fx=k, fy=k, interpolation=cv2.INTER_AREA)
    out = []
    for flip in (0.0, math.pi):
        p = (pose[0], pose[1], pose[2], pose[3] + flip)
        g = grad(gray(warp(frame, p, ref["size"])))
        out.append(ncc(cv2.resize(g, None, fx=k, fy=k, interpolation=cv2.INTER_AREA), small))
    return out


def pick_flip(frame, pose, ref):
    keep, turn = look(frame, pose, ref)
    if turn > keep + FLIP_GAIN:
        return True, turn
    return False, keep


def busy_mask(ref, extra=None):
    mk = masks(ref)
    m = np.zeros(mk["tray"].shape, np.uint8)
    for sname, st in ref["state"].items():
        if st["state"] != EMPTY or not ref["ok"].get(sname):
            m |= (mk["cells"][sname] | mk["slots"][sname]).astype(np.uint8)
    if extra is not None:
        m |= extra.astype(np.uint8)
    return cv2.dilate(m, np.ones((15, 15), np.uint8)) > 0


def align(g, ref):
    k = 0.5
    a = cv2.resize(ref["g"], None, fx=k, fy=k, interpolation=cv2.INTER_AREA)
    b = cv2.resize(g, None, fx=k, fy=k, interpolation=cv2.INTER_AREA)
    m = cv2.resize((~busy_mask(ref)).astype(np.uint8), (a.shape[1], a.shape[0]), interpolation=cv2.INTER_NEAREST)
    A = np.eye(2, 3, dtype=np.float32)
    try:
        _, A = cv2.findTransformECC(a, b, A, cv2.MOTION_EUCLIDEAN,
                                    (cv2.TERM_CRITERIA_EPS | cv2.TERM_CRITERIA_COUNT, 100, 1e-3), m, 5)
        A[:, 2] /= k
    except cv2.error:
        win = cv2.createHanningWindow((g.shape[1], g.shape[0]), cv2.CV_32F)
        (dx, dy), resp = cv2.phaseCorrelate(ref["g"], g, win)
        if resp < PHASE_RESP:
            return None
        A = np.float32([[1, 0, dx], [0, 1, dy]])
    if math.hypot(A[0, 2], A[1, 2]) > ALIGN_MAX or abs(math.atan2(A[1, 0], A[0, 0])) > math.radians(ALIGN_TURN):
        return None
    return A


def quality(g, ref, extra=None):
    mk = masks(ref)
    m = (cv2.dilate(mk["tray"].astype(np.uint8), np.ones((15, 15), np.uint8)) > 0) & ~busy_mask(ref, extra)
    if m.sum() < 500:
        return 0.0
    return ncc(grad(g)[m], ref["gr"][m])


def match_quality(frame, pose, ref):
    size = ref["size"]
    M = strip_affine(pose[0], pose[1], pose[2], pose[3], size)
    g = gray(cv2.warpAffine(frame, M, strip_size(size), borderMode=cv2.BORDER_REPLICATE))
    A = align(g, ref)
    if A is not None:
        g = gray(cv2.warpAffine(frame, compose(M, A), strip_size(size), borderMode=cv2.BORDER_REPLICATE))
    return quality(g, ref)


def compose(M, A):
    if A is None:
        return M
    Mi = np.vstack([M, [0, 0, 1]])
    Ai = cv2.invertAffineTransform(A)
    return (np.vstack([Ai, [0, 0, 1]]) @ Mi)[:2]


def changed(frame, pose, ref, now=None):
    size = ref["size"]
    M = strip_affine(pose[0], pose[1], pose[2], pose[3], size)
    A = align(gray(cv2.warpAffine(frame, M, strip_size(size), borderMode=cv2.BORDER_REPLICATE)), ref)
    M = compose(M, A)
    strip = cv2.warpAffine(frame, M, strip_size(size), borderMode=cv2.BORDER_REPLICATE)
    g = gray(strip)
    mk = masks(ref)
    surf = mk["surf"]
    gain = float(np.median(g[surf])) / max(1.0, float(np.median(ref["g"][surf])))
    d = np.abs(g / gain - ref["g"])
    noise = 1.4826 * float(np.median(d[surf]))
    dg = np.abs(grad(g) / gain - ref["gr"])
    gnoise = 1.4826 * float(np.median(dg[surf]))
    ch = ((d > max(DIFF_MIN, NOISE_K * noise)) | (dg > max(GRAD_MIN, NOISE_K * gnoise))).astype(np.uint8)
    ch = cv2.morphologyEx(ch, cv2.MORPH_OPEN, np.ones((3, 3), np.uint8))
    arm = float(arm_mask(strip)[mk["tray"]].mean())
    return ch, noise, arm, strip, M


def score_slots(ch, ref):
    mk = masks(ref)
    core = cv2.morphologyEx(ch, cv2.MORPH_OPEN, np.ones((5, 5), np.uint8)) > 0
    n, lab, st, _ = cv2.connectedComponentsWithStats(ch)
    names = list(mk["cells"])
    inner_tray = mk["tray"] & ~mk["edge"]
    owner = np.full(n, -1)
    depth = cv2.distanceTransform(ch, cv2.DIST_L2, 3)
    thick = np.zeros(n, np.float32)
    np.maximum.at(thick, lab.ravel(), depth.ravel())
    for i in range(1, n):
        if st[i, cv2.CC_STAT_AREA] < COMP_MIN or thick[i] < THIN_PX:
            continue
        comp = lab == i
        hits = [int((comp & core & mk["slots"][s]).sum()) for s in names]
        if max(hits) > 0:
            owner[i] = int(np.argmax(hits))
        elif (comp & inner_tray).any():
            near = [int((comp & mk["cells"][s]).sum()) for s in names]
            if max(near) > 0:
                owner[i] = int(np.argmax(near))
    out = {}
    for k, s in enumerate(names):
        area = max(1, int(mk["slots"][s].sum()))
        inner = core & mk["slots"][s]
        mine = np.isin(lab, np.nonzero(owner == k)[0]) & mk["cells"][s]
        sc = max(float(inner.sum()), float(mine.sum())) / area
        out[s] = (min(2.0, sc), inner | mine)
    return out


def assess(frame, pose, ref, now=None):
    now = time.monotonic() if now is None else now
    ch, noise, arm, strip, M = changed(frame, pose, ref, now)
    covered = noise > OCC_NOISE or arm > OCC_ARM
    scores = score_slots(ch, ref)
    for s, st in ref["state"].items():
        sc, _ = scores.get(s, (0.0, None))
        st["score"] = sc
        if covered:
            st["n"] = 0
            continue
        if not ref["ok"].get(s):
            st["state"] = UNKNOWN
            continue
        want = st["state"]
        if sc >= ON_SCORE:
            want = FULL
        elif sc <= OFF_SCORE:
            want = EMPTY
        if want == st["state"]:
            st["n"] = 0
        else:
            st["n"] += 1
            if st["n"] >= HOLD_N:
                st["state"], st["n"] = want, 0
    ref["covered"] = covered
    ref["last"] = {"ch": ch, "scores": scores, "M": M, "strip": strip}
    quiet = float(ch[masks(ref)["tray"]].mean()) < QUIET_FRAC
    if not covered and quiet and now - ref["refresh"] >= REFRESH_S and all(
            st["state"] == EMPTY and st["score"] <= REFRESH_SCORE for st in ref["state"].values()) \
            and quality(gray(strip), ref) >= Q_OK:
        refresh(ref, strip, scores)
        ref["refresh"] = now
    return ref


def refresh(ref, strip, scores, force=False):
    mk = masks(ref)
    keep = np.zeros(strip.shape[:2], bool)
    for s, st in ref["state"].items():
        sc = scores.get(s, (0.0, None))[0]
        if st["state"] != EMPTY or not ref["ok"].get(s) or (sc > REFRESH_SCORE and not force):
            keep |= cv2.dilate(mk["slots"][s].astype(np.uint8), np.ones((15, 15), np.uint8)) > 0
            own = scores.get(s, (0.0, None))[1]
            if own is not None:
                keep |= cv2.dilate(own.astype(np.uint8), np.ones((9, 9), np.uint8)) > 0
    ch = ref.get("last", {}).get("ch")
    if ch is not None and not force:
        keep |= cv2.dilate(ch, np.ones((9, 9), np.uint8)) > 0
    img = ref["img"].copy()
    img[~keep] = strip[~keep]
    ref["img"] = img
    ref["g"] = gray(img)
    ref["gr"] = grad(ref["g"])


def resettle(frame, pose, ref, before, now, check=None):
    ch, noise, arm, strip, M = changed(frame, pose, ref)
    if noise > OCC_NOISE or arm > OCC_ARM:
        return False
    scores = score_slots(ch, ref)
    mk = masks(ref)
    owned = np.zeros(strip.shape[:2], bool)
    for sname in ref["state"]:
        if before.get(sname) != EMPTY and scores.get(sname, (0.0, None))[1] is not None:
            owned |= scores[sname][1]
    saved = {k: dict(v) for k, v in ref["state"].items()}
    for sname, st in ref["state"].items():
        st["state"] = before.get(sname, st["state"])
    q = quality(gray(strip), ref, owned)
    if q < Q_OK:
        ref["state"] = saved
        return False
    keep = np.zeros(strip.shape[:2], bool)
    for s, st in ref["state"].items():
        if before.get(s) != EMPTY:
            keep |= cv2.dilate(mk["cells"][s].astype(np.uint8) | mk["slots"][s].astype(np.uint8),
                               np.ones((9, 9), np.uint8)) > 0
            own = scores.get(s, (0.0, None))[1]
            if own is not None:
                keep |= cv2.dilate(own.astype(np.uint8), np.ones((9, 9), np.uint8)) > 0
    img = ref["img"].copy()
    img[~keep] = strip[~keep]
    if check is not None and not check(ref, img):
        ref["state"] = saved
        return False
    ref["img"] = img
    ref["g"] = gray(img)
    ref["gr"] = grad(ref["g"])
    for s, st in ref["state"].items():
        st["state"] = before.get(s, st["state"])
        st["n"] = 0
    ref["refresh"] = now
    ref["last"] = {"ch": np.zeros_like(ch), "scores": {}, "M": M, "strip": strip}
    return True


def occupied_mask(ref):
    mk = masks(ref)
    out = np.zeros(mk["tray"].shape, np.uint8)
    scores = ref.get("last", {}).get("scores", {})
    for s, st in ref["state"].items():
        if st["state"] != EMPTY:
            out |= mk["slots"][s].astype(np.uint8)
            own = scores.get(s, (0.0, None))[1]
            if own is not None:
                out |= own.astype(np.uint8)
    return cv2.dilate(out, np.ones((11, 11), np.uint8))


def composite(frame, pose, ref):
    size = ref["size"]
    M = ref.get("last", {}).get("M")
    if M is None:
        M = strip_affine(pose[0], pose[1], pose[2], pose[3], size)
    Mi = cv2.invertAffineTransform(M)
    h, w = frame.shape[:2]
    occ = occupied_mask(ref)
    if not occ.any():
        return frame
    back = cv2.warpAffine(ref["img"], Mi, (w, h), flags=cv2.INTER_LINEAR, borderMode=cv2.BORDER_REPLICATE)
    m = cv2.warpAffine(occ, Mi, (w, h), flags=cv2.INTER_NEAREST) > 0
    out = frame.copy()
    out[m] = back[m]
    return out


def tray_area(frame_shape, pose, size, grow=8):
    w, h = strip_size(size)
    m = np.zeros((h, w), np.uint8)
    cv2.rectangle(m, (MARGIN, MARGIN), (w - MARGIN - 1, h - MARGIN - 1), 1, -1)
    Mi = cv2.invertAffineTransform(strip_affine(pose[0], pose[1], pose[2], pose[3], size))
    out = cv2.warpAffine(m, Mi, (frame_shape[1], frame_shape[0]), flags=cv2.INTER_NEAREST)
    if grow:
        out = cv2.dilate(out, cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (2 * grow + 1, 2 * grow + 1)))
    return out > 0


def match_pool(frame, pose, pool, now):
    best = None
    for entry in pool:
        if now - entry["gone"] > POOL_S:
            continue
        ref = entry["ref"]
        if abs(pose[1] - ref["size"][0]) > 0.12 * ref["size"][0] or abs(pose[2] - ref["size"][1]) > 0.25 * ref["size"][1]:
            continue
        keep, turn = look(frame, pose, ref)
        sc, flip = (turn, True) if turn > keep else (keep, False)
        if best is None or sc > best[0]:
            best = (sc, flip, entry)
    if best is None or best[0] < POOL_MIN:
        return None
    return best


def slot_frame_poly(sl, pose, size, k=1.0):
    c, length, width, phi = pose
    u, n = axes(phi)
    p = slot_poly(sl, size, k) - [MARGIN + size[0] / 2, MARGIN + size[1] / 2]
    p = p * [length / size[0], width / size[1]]
    return (np.asarray(c) + p[:, :1] * u + p[:, 1:] * n).astype(np.float32)


def own_hull(ref, shape, pose):
    own = ref.get("last", {}).get("scores", {}).get(shape, (0.0, None))[1]
    if own is None or own.sum() < 30:
        return None
    ys, xs = np.nonzero(own)
    Mi = cv2.invertAffineTransform(ref["last"]["M"])
    pts = np.stack([xs, ys, np.ones_like(xs)], 1).astype(np.float64) @ Mi.T
    return cv2.convexHull(pts.astype(np.float32))
