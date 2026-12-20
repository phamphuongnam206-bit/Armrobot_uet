import math

import cv2
import numpy as np

BG_SCALE = 8
BG_KERNEL = 25
UP = 4
BRIDGE = 9
GUARD = 6
CORE_MARGIN = 0.12
CORE_LEVEL = 1.3
PAD = 3
REFINE_MAX = 30000
SPLIT_DEPTH = 0.12
SPLIT_MIN_PART = 0.15
SPLIT_LEVELS = 2


def background(gray):
    h, w = gray.shape
    small = cv2.resize(gray, (max(1, w // BG_SCALE), max(1, h // BG_SCALE)), interpolation=cv2.INTER_AREA)
    k = cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (BG_KERNEL, BG_KERNEL))
    bg = cv2.morphologyEx(small, cv2.MORPH_CLOSE, k)
    bg = cv2.GaussianBlur(bg, (0, 0), 2)
    return cv2.resize(bg, (w, h), interpolation=cv2.INTER_LINEAR)


def ratio_image(frame):
    gray = cv2.cvtColor(frame, cv2.COLOR_BGR2GRAY)
    bg = background(gray).astype(np.float32)
    return gray.astype(np.float32) / np.maximum(bg, 1.0)


def fg_mask(score, level, bridge=BRIDGE):
    mask = (score > level).astype(np.uint8) * 255
    mask = cv2.morphologyEx(mask, cv2.MORPH_OPEN, np.ones((3, 3), np.uint8))
    k = cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (bridge, bridge))
    return cv2.morphologyEx(mask, cv2.MORPH_CLOSE, k)


def dark_mask(frame, thr, ratio=None):
    if ratio is None:
        ratio = ratio_image(frame)
    return fg_mask(-ratio, -thr)


def refine_hull(score, blob, box, level, excl=None):
    x, y, bw, bh = box
    h, w = score.shape
    x0, y0 = max(0, x - PAD), max(0, y - PAD)
    x1, y1 = min(w, x + bw + PAD), min(h, y + bh + PAD)
    roi = cv2.resize(score[y0:y1, x0:x1], None, fx=UP, fy=UP, interpolation=cv2.INTER_CUBIC)
    keep = cv2.resize(blob[y0:y1, x0:x1], None, fx=UP, fy=UP, interpolation=cv2.INTER_NEAREST)
    keep = cv2.dilate(keep, np.ones((2 * UP + 1, 2 * UP + 1), np.uint8))
    if excl is not None:
        ex = cv2.resize(excl[y0:y1, x0:x1], None, fx=UP, fy=UP, interpolation=cv2.INTER_NEAREST)
        keep[ex > 0] = 0
    m = ((roi > level) & (keep > 0)).astype(np.uint8) * 255
    contours, _ = cv2.findContours(m, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_NONE)
    if not contours:
        return None
    pts = np.vstack(contours).reshape(-1, 2).astype(np.float32)
    pts = (pts + 0.5) / UP - 0.5 + np.array([x0, y0], np.float32)
    return cv2.convexHull(pts)


def clear_border(mask):
    n, labels, stats, _ = cv2.connectedComponentsWithStats(mask, connectivity=8)
    h, w = mask.shape
    x, y, bw, bh = stats[:, 0], stats[:, 1], stats[:, 2], stats[:, 3]
    touch = (x <= 1) | (y <= 1) | (x + bw >= w - 1) | (y + bh >= h - 1)
    touch[0] = False
    near = cv2.dilate(touch[labels].astype(np.uint8), np.ones((2 * GUARD + 1, 2 * GUARD + 1), np.uint8))
    drop = np.zeros(n, bool)
    drop[np.unique(labels[near > 0])] = True
    drop |= touch
    drop[0] = True
    keep = (~drop).astype(np.uint8) * 255
    return keep[labels]


def cut(c, a, b):
    x, y, w, h = cv2.boundingRect(c)
    off = np.array([x - 2, y - 2])
    m = np.zeros((h + 4, w + 4), np.uint8)
    cv2.drawContours(m, [c - off], -1, 255, -1)
    cv2.line(m, tuple(int(v) for v in a - off), tuple(int(v) for v in b - off), 0, 2)
    cs, _ = cv2.findContours(m, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
    return [q + off for q in cs]


def split_parts(c, level=0, cuts=()):
    area = cv2.contourArea(c)
    if level >= SPLIT_LEVELS or len(c) < 6 or area < 60:
        return [(c, list(cuts))]
    idx = cv2.convexHull(c, returnPoints=False)
    if idx is None or len(idx) < 4:
        return [(c, list(cuts))]
    try:
        d = cv2.convexityDefects(c, np.sort(idx, axis=0))
    except cv2.error:
        return [(c, list(cuts))]
    if d is None:
        return [(c, list(cuts))]
    lim = SPLIT_DEPTH * math.sqrt(area)
    deep = sorted(((dep / 256.0, f) for _, _, f, dep in d[:, 0] if dep / 256.0 > lim), reverse=True)[:4]
    best = None
    for i in range(len(deep)):
        for j in range(i + 1, len(deep)):
            a, b = c[deep[i][1]][0].astype(float), c[deep[j][1]][0].astype(float)
            parts = [q for q in cut(c, a, b) if cv2.contourArea(q) >= SPLIT_MIN_PART * area]
            if len(parts) < 2:
                continue
            rank = (deep[i][0] + deep[j][0]) / (1.0 + np.linalg.norm(a - b) / math.sqrt(area))
            if best is None or rank > best[0]:
                best = (rank, parts, (a, b))
    if best is None:
        return [(c, list(cuts))]
    out = []
    for q in best[1]:
        out.extend(split_parts(q, level + 1, tuple(cuts) + (best[2],)))
    return out


def refine_scaled(score, c, box, scale, crop, full, level, others=()):
    x, y, bw, bh = box
    fh, fw = full
    m = 4 * scale
    x0, y0 = max(0, x * scale - m), max(0, y * scale - m)
    x1, y1 = min(fw, (x + bw) * scale + m), min(fh, (y + bh) * scale + m)
    sc = crop(x0, y0, x1, y1)
    xs0, ys0 = x0 // scale, y0 // scale
    xs1, ys1 = -(-x1 // scale), -(-y1 // scale)
    blob = np.zeros(score.shape, np.uint8)
    cv2.drawContours(blob, [c], -1, 255, -1)
    part = blob[ys0:ys1, xs0:xs1]
    up = cv2.resize(part, (part.shape[1] * scale, part.shape[0] * scale), interpolation=cv2.INTER_NEAREST)
    up = up[y0 - ys0 * scale:y0 - ys0 * scale + sc.shape[0], x0 - xs0 * scale:x0 - xs0 * scale + sc.shape[1]]
    up = cv2.dilate(up, np.ones((4 * scale + 1, 4 * scale + 1), np.uint8))
    ex = None
    if others:
        oth = np.zeros(score.shape, np.uint8)
        cv2.drawContours(oth, list(others), -1, 255, -1)
        part = oth[ys0:ys1, xs0:xs1]
        ex = cv2.resize(part, (part.shape[1] * scale, part.shape[0] * scale), interpolation=cv2.INTER_NEAREST)
        ex = ex[y0 - ys0 * scale:y0 - ys0 * scale + sc.shape[0], x0 - xs0 * scale:x0 - xs0 * scale + sc.shape[1]]
        up[ex > 0] = 0
    fine = refine_hull(sc, up, (x * scale - x0, y * scale - y0, bw * scale, bh * scale), level, ex)
    if fine is None or len(fine) < 3:
        return None
    return fine + np.array([x0, y0], np.float32)


def extract(score, level, core, min_area=400, refine=True, scale=1, crop=None, full_shape=None, split=True):
    bridge = BRIDGE if scale == 1 else max(3, (BRIDGE // scale) | 1)
    mask = clear_border(fg_mask(score, level, bridge))
    contours, _ = cv2.findContours(mask, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
    full = full_shape if full_shape is not None else mask.shape
    filled = np.zeros(full, np.uint8)
    objs = []
    pieces = []
    for c0 in contours:
        parts = split_parts(c0) if split else [(c0, [])]
        shapes_only = [p for p, _ in parts]
        pieces.extend((p, shapes_only[:k] + shapes_only[k + 1:], cuts) for k, (p, cuts) in enumerate(parts))
    for c, others, cuts in pieces:
        x, y, bw, bh = cv2.boundingRect(c)
        hull = cv2.convexHull(c)
        area = cv2.contourArea(hull) * scale * scale
        if area < min_area:
            continue
        roi = score[y:y + bh, x:x + bw][mask[y:y + bh, x:x + bw] > 0]
        if roi.size == 0 or np.percentile(roi, 90) < core:
            continue
        if scale > 1:
            hull = (hull.astype(np.float32) + 0.5) * scale - 0.5
            if refine and crop is not None and area < REFINE_MAX:
                fine = refine_scaled(score, c, (x, y, bw, bh), scale, crop, full, level, others)
                if fine is not None:
                    hull = fine
            area = cv2.contourArea(hull.astype(np.float32))
            x, y, bw, bh = x * scale, y * scale, bw * scale, bh * scale
        elif refine and area < REFINE_MAX:
            blob = np.zeros_like(mask)
            cv2.drawContours(blob, [c], -1, 255, -1)
            excl = None
            if others:
                excl = np.zeros_like(mask)
                cv2.drawContours(excl, list(others), -1, 255, -1)
                blob[excl > 0] = 0
            fine = refine_hull(score, blob, (x, y, bw, bh), level, excl)
            if fine is not None and len(fine) >= 3:
                hull = fine
                area = cv2.contourArea(hull)
        cv2.drawContours(filled, [np.round(hull).astype(np.int32)], -1, 255, -1)
        m = cv2.moments(hull.astype(np.float32))
        (_, _), (rw, rh), ang = cv2.minAreaRect(hull.astype(np.float32))
        objs.append({
            "cuts": [((np.asarray(a) + 0.5) * scale - 0.5, (np.asarray(b) + 0.5) * scale - 0.5) for a, b in cuts],
            "hull": hull,
            "cx": m["m10"] / m["m00"],
            "cy": m["m01"] / m["m00"],
            "area": area,
            "angle": ang,
            "size": max(rw, rh),
            "box": (x, y, bw, bh),
        })
    objs.sort(key=lambda o: (o["cy"], o["cx"]))
    return objs, filled


def find_objects(frame, thr=0.6, min_area=400, refine=True):
    return extract(-ratio_image(frame), -thr, -(thr - CORE_MARGIN), min_area, refine)


def find_foreground(score, min_area=400, refine=True):
    return extract(score, 1.0, CORE_LEVEL, min_area, refine)
