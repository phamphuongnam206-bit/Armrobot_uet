import math

import cv2
import numpy as np

SHAPES = ["tru_tron", "tru_vuong", "luc_giac", "tam_giac", "cau"]
NAMES = {"tru_tron": "Trụ tròn", "tru_vuong": "Trụ vuông", "luc_giac": "Lục giác", "tam_giac": "Tam giác",
         "cau": "Quả cầu"}
SHORT = {"tru_tron": "tru tron", "tru_vuong": "tru vuong", "luc_giac": "luc giac", "tam_giac": "tam giac",
         "cau": "cau"}
FAMILIES = {"tron": (40, 9.0), "tru_vuong": (4, 90.0), "luc_giac": (6, 60.0), "tam_giac": (3, 120.0)}
ROT_STEP = 4.0
AXIS_STEPS = (-10.0, -5.0, 0.0, 5.0, 10.0)
MIN_IOU = 0.9
SPHERE_RATIO = 1.4
POLY_RATIO = 1.4
STRETCH_CYL = 0.35
OCC_SCALES = (1.0, 1.2, 1.4)
SHADE_SPHERE = 0.07
OCC_MARGIN = 0.02
TIE_MARGIN = 0.03
TOP_MIN_IOU = 0.8
TOP_MIN_PART = 0.2
TOP_MIN_R = 20.0
OCC_SHIFTS = (0.0, 0.2, 0.4)
REF_W = 1280


def _unit(n, deg):
    a = math.radians(deg) + 2 * np.pi * np.arange(n) / n
    return np.stack([np.cos(a), np.sin(a)], 1)


TEMPLATES = {fam: [(rot, _unit(n, rot)) for rot in np.arange(0.0, period, ROT_STEP)]
             for fam, (n, period) in FAMILIES.items()}


def _centroid(poly):
    m = cv2.moments(poly.astype(np.float32))
    if m["m00"] == 0:
        return poly.mean(0), m
    return np.array([m["m10"] / m["m00"], m["m01"] / m["m00"]]), m


def _iou(a, b, area_a):
    inter, _ = cv2.intersectConvexConvex(a, b)
    union = area_a + cv2.contourArea(b) - inter
    return inter / union if union > 0 else 0.0


def clip(poly, a, n):
    out = []
    k = len(poly)
    for i in range(k):
        p, q = poly[i], poly[(i + 1) % k]
        dp, dq = float(n @ (p - a)), float(n @ (q - a))
        if dp >= 0:
            out.append(p)
        if (dp >= 0) != (dq >= 0):
            out.append(p + dp / (dp - dq) * (q - p))
    return np.array(out, np.float32) if len(out) >= 3 else None


def planes(cuts, c):
    out = []
    for a, b in cuts:
        a, b = np.asarray(a, float), np.asarray(b, float)
        d = b - a
        n = np.array([-d[1], d[0]])
        if np.linalg.norm(n) == 0:
            continue
        n /= np.linalg.norm(n)
        if n @ (c - a) < 0:
            n = -n
        out.append((a, n))
    return out


def occluded_iou(pts, area, model, c, s, hp):
    toward = -sum(n for _, n in hp)
    if np.linalg.norm(toward) > 0:
        toward = toward / np.linalg.norm(toward)
    best, best_k = 0.0, 1.0
    for k in OCC_SCALES:
        base = (c + (model - c) * k).astype(np.float32)
        for d in OCC_SHIFTS:
            m = base + (toward * d * s).astype(np.float32)
            for a, n in hp:
                m = clip(m, a, n)
                if m is None:
                    break
            if m is not None:
                v = _iou(pts, m, area)
                if v > best:
                    best, best_k = v, k
    return best, best_k


def fit(hull, cuts=None):
    pts = hull.reshape(-1, 2).astype(np.float32)
    c, m = _centroid(pts)
    area = cv2.contourArea(pts)
    hp = planes(cuts, c) if cuts else []
    phi0 = 0.5 * math.atan2(2 * m["mu11"], m["mu20"] - m["mu02"])
    best = {}
    for dphi in AXIS_STEPS:
        phi = phi0 + math.radians(dphi)
        u = np.array([math.cos(phi), math.sin(phi)])
        nv = np.array([-u[1], u[0]])
        pu, pn = pts @ u, pts @ nv
        length, width = pu.max() - pu.min(), pn.max() - pn.min()
        for fam, temps in TEMPLATES.items():
            for rot, t in temps:
                tu, tn = t @ u, t @ nv
                s = width / (tn.max() - tn.min())
                vl = max(0.0, length - s * (tu.max() - tu.min()))
                body = s * t
                model = cv2.convexHull(np.vstack([body, body + vl * u]).astype(np.float32)).reshape(-1, 2)
                mc, _ = _centroid(model)
                model = (model - mc + c).astype(np.float32)
                if hp:
                    score, kk = occluded_iou(pts, area, model, c, s, hp)
                else:
                    score, kk = _iou(pts, model, area), 1.0
                if fam not in best or score > best[fam]["iou"]:
                    best[fam] = {"iou": score, "rot": float(rot), "r": float(s * kk), "stretch": float(vl / (2 * s)),
                                 "axis": math.degrees(phi), "model": model}
    return best


UNIT_AREA = {fam: [(rot, t, cv2.contourArea(t.astype(np.float32))) for rot, t in temps]
             for fam, temps in TEMPLATES.items()}


def fit_flat(pts):
    pts = pts.reshape(-1, 2).astype(np.float32)
    area = cv2.contourArea(pts)
    if area <= 0:
        return {}
    c, _ = _centroid(pts)
    out = {}
    for fam, temps in UNIT_AREA.items():
        for rot, t, ua in temps:
            model = (t * math.sqrt(area / ua) + c).astype(np.float32)
            v = _iou(pts, model, area)
            if v > out.get(fam, 0.0):
                out[fam] = v
    return out


def face_crop(frame, hull):
    pts = np.round(np.asarray(hull, np.float32).reshape(-1, 2)).astype(np.int32)
    x, y, w, h = cv2.boundingRect(pts)
    fh, fw = frame.shape[:2]
    x0, y0, x1, y1 = max(0, x - 2), max(0, y - 2), min(fw, x + w + 2), min(fh, y + h + 2)
    g = cv2.cvtColor(frame[y0:y1, x0:x1], cv2.COLOR_BGR2GRAY)
    m = np.zeros(g.shape, np.uint8)
    cv2.drawContours(m, [pts - [x0, y0]], -1, 255, -1)
    return g, cv2.erode(m, np.ones((3, 3), np.uint8)) > 0


def best_region(parts, total):
    best = None
    for part in parts:
        n, lab, stats, _ = cv2.connectedComponentsWithStats(part.astype(np.uint8), connectivity=4)
        for i in range(1, n):
            if stats[i, cv2.CC_STAT_AREA] < TOP_MIN_PART * total:
                continue
            ys, xs = np.nonzero(lab == i)
            f = fit_flat(cv2.convexHull(np.stack([xs, ys], 1).astype(np.float32)))
            if f and (best is None or max(f.values()) > max(best.values())):
                best = f
    return best


def top_face(frame, hull):
    g, inner = face_crop(frame, hull)
    total = int(inner.sum())
    if total < 30:
        return None
    gb = cv2.GaussianBlur(g.astype(np.float32), (0, 0), 1.0)
    mag = np.hypot(cv2.Sobel(gb, cv2.CV_32F, 1, 0), cv2.Sobel(gb, cv2.CV_32F, 0, 1))
    thr = max(6.0, 0.35 * float(np.percentile(mag[inner], 95)))
    edges = cv2.dilate((mag > thr).astype(np.uint8), np.ones((3, 3), np.uint8)) > 0
    v = np.clip(g[inner], 0, np.percentile(g[inner], 92)).astype(np.uint8)
    t, _ = cv2.threshold(v.reshape(-1, 1), 0, 255, cv2.THRESH_BINARY + cv2.THRESH_OTSU)
    gs = cv2.GaussianBlur(g, (0, 0), 0.8)
    k = np.ones((3, 3), np.uint8)
    halves = [cv2.morphologyEx((inner & (gs > t)).astype(np.uint8), cv2.MORPH_OPEN, k) > 0,
              cv2.morphologyEx((inner & (gs <= t)).astype(np.uint8), cv2.MORPH_OPEN, k) > 0]
    return best_region([inner & ~edges] + halves, total)


FACE_SPLIT = 25.0
FACE_MIN = 0.25
FACE_ALL = 0.85
FACE_DROP = 35.0
FACE_CUT = 0.06


def top_region(frame, hull):
    pts = np.round(np.asarray(hull, np.float32).reshape(-1, 2)).astype(np.int32)
    x, y, _, _ = cv2.boundingRect(pts)
    x0, y0 = max(0, x - 2), max(0, y - 2)
    g, inner = face_crop(frame, hull)
    total = int(inner.sum())
    if total < 50:
        return None
    gs = cv2.GaussianBlur(g, (0, 0), 1.0)
    v = gs[inner].reshape(-1, 1)
    t, _ = cv2.threshold(v, 0, 255, cv2.THRESH_BINARY + cv2.THRESH_OTSU)
    hi, lo = v[v > t], v[v <= t]
    if hi.size == 0 or lo.size == 0 or float(hi.mean()) - float(lo.mean()) < FACE_SPLIT:
        return None
    t = max(float(t), float(np.percentile(v, 95)) - FACE_DROP)
    k = max(3, int(FACE_CUT * np.sqrt(total)) | 1)
    m = cv2.morphologyEx((inner & (gs > t)).astype(np.uint8), cv2.MORPH_OPEN,
                         cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (k, k)))
    n, lab, stats, _ = cv2.connectedComponentsWithStats(m, connectivity=4)
    if n < 2:
        return None
    i = 1 + int(np.argmax(stats[1:, cv2.CC_STAT_AREA]))
    if not FACE_MIN * total <= stats[i, cv2.CC_STAT_AREA] <= FACE_ALL * total:
        return None
    return (lab == i).astype(np.uint8), x0, y0


def top_hull(frame, hull, round_top=False):
    r = top_region(frame, hull)
    if r is None:
        return None
    m, x0, y0 = r
    if round_top:
        d = cv2.distanceTransform(np.pad(m, 1), cv2.DIST_L2, 5)[1:-1, 1:-1]
        cy, cx = np.unravel_index(int(np.argmax(d)), d.shape)
        pts = cv2.ellipse2Poly((int(cx + x0), int(cy + y0)), (int(round(d[cy, cx])),) * 2, 0, 0, 360, 10)
        return pts.astype(np.float32).reshape(-1, 1, 2)
    ys, xs = np.nonzero(m)
    return cv2.convexHull(np.stack([xs + x0, ys + y0], 1).astype(np.float32))


FACE_IOU = 0.85


def fit_face(face):
    pts = np.asarray(face, np.float32).reshape(-1, 2)
    area = cv2.contourArea(pts)
    if area <= 0:
        return None
    c, _ = _centroid(pts)
    best = None
    for fam, temps in UNIT_AREA.items():
        for rot, t, ua in temps:
            v = _iou(pts, (t * math.sqrt(area / ua) + c).astype(np.float32), area)
            if best is None or v > best[1]:
                best = (fam, v, rot)
    return best


def face_rescue(objs, frame):
    for o in objs:
        if o.get("shape") is not None or o.get("occluded"):
            continue
        face = top_hull(frame, o["hull"])
        best = fit_face(face) if face is not None else None
        if best is None or best[1] < FACE_IOU:
            continue
        fam, iou, rot = best
        o["shape"] = "tru_tron" if fam == "tron" else fam
        o["family"] = fam
        o["rot"] = rot % FAMILIES[fam][1]
        o["score"] = round(float(iou), 3)
        o["by_face"] = True
    return objs


PIN_DROP = 40.0
PIN_AREA = (0.5, 1.8)


def bright_parts(frame, hull):
    pts = np.round(np.asarray(hull, np.float32).reshape(-1, 2)).astype(np.int32)
    x, y, _, _ = cv2.boundingRect(pts)
    x0, y0 = max(0, x - 2), max(0, y - 2)
    g, inner = face_crop(frame, hull)
    if inner.sum() < 50:
        return []
    gs = cv2.GaussianBlur(g, (0, 0), 1.0)
    v = gs[inner].reshape(-1, 1)
    t, _ = cv2.threshold(v, 0, 255, cv2.THRESH_BINARY + cv2.THRESH_OTSU)
    t = max(float(t), float(np.percentile(v, 99)) - PIN_DROP)
    m = cv2.morphologyEx((inner & (gs > t)).astype(np.uint8), cv2.MORPH_OPEN, np.ones((5, 5), np.uint8))
    n, lab, stats, cen = cv2.connectedComponentsWithStats(m, connectivity=4)
    out = []
    for i in range(1, n):
        ys, xs = np.nonzero(lab == i)
        h = cv2.convexHull(np.stack([xs + x0, ys + y0], 1).astype(np.float32))
        out.append((h, float(stats[i, cv2.CC_STAT_AREA]), float(cen[i][0] + x0), float(cen[i][1] + y0)))
    return out


def pin_merged(frame, o):
    ref = o.get("ref")
    if not ref:
        return o
    rface = np.asarray(ref.get("face", ref["hull"]), np.float32)
    want = cv2.contourArea(rface.reshape(-1, 2))
    rx, ry = ref.get("fx", ref["cx"]), ref.get("fy", ref["cy"])
    best = None
    for h, a, x, y in bright_parts(frame, o["hull"]):
        if PIN_AREA[0] * want <= a <= PIN_AREA[1] * want:
            d = math.hypot(x - rx, y - ry)
            if best is None or d < best[0]:
                best = (d, h, x, y)
    if best is None:
        dx = dy = 0.0
        o["face"] = rface
        o["held"] = True
    else:
        _, face, fx, fy = best
        dx, dy = fx - rx, fy - ry
        o["face"] = face
    o["fx"], o["fy"] = rx + dx, ry + dy
    o["hull"] = np.asarray(ref["hull"], np.float32) + np.float32([dx, dy])
    o["cx"], o["cy"] = ref["cx"] + dx, ref["cy"] + dy
    bx, by, bw, bh = ref["box"]
    o["box"] = (int(bx + dx), int(by + dy), bw, bh)
    o["size"] = ref.get("size", o.get("size"))
    return o


def add_faces(objs, frame):
    for o in objs:
        if o.get("merged"):
            pin_merged(frame, o)
            continue
        shape = o.get("shape")
        face = top_hull(frame, o["hull"], shape == "tru_tron") if shape not in (None, "cau") else None
        o["face"] = face if face is not None else o["hull"]
        mm = cv2.moments(np.asarray(o["face"], np.float32).reshape(-1, 1, 2))
        o["fx"], o["fy"] = (mm["m10"] / mm["m00"], mm["m01"] / mm["m00"]) if mm["m00"] else (o["cx"], o["cy"])
    return objs


def shading(frame, hull):
    pts = np.round(np.asarray(hull, np.float32).reshape(-1, 2)).astype(np.int32)
    x, y, w, h = cv2.boundingRect(pts)
    p = 16
    fh, fw = frame.shape[:2]
    x0, y0, x1, y1 = max(0, x - p), max(0, y - p), min(fw, x + w + p), min(fh, y + h + p)
    g = cv2.cvtColor(frame[y0:y1, x0:x1], cv2.COLOR_BGR2GRAY).astype(np.float32)
    m = np.zeros(g.shape, np.uint8)
    cv2.drawContours(m, [pts - [x0, y0]], -1, 255, -1)
    r = max(2, int(0.15 * min(w, h)))
    inner = cv2.erode(m, np.ones((2 * r + 1, 2 * r + 1), np.uint8)) > 0
    ring = (cv2.dilate(m, np.ones((13, 13), np.uint8)) > 0) & ~(cv2.dilate(m, np.ones((5, 5), np.uint8)) > 0)
    v = g[inner]
    if v.size < 20 or ring.sum() < 20:
        return None
    v = v[v <= np.percentile(v, 92)]
    contrast = abs(float(np.median(g[ring])) - float(np.median(v)))
    return (float(np.percentile(v, 85)) - float(np.percentile(v, 15))) / max(contrast, 8.0)


def classify(objs, sphere_min_px=70.0, split_px=None, frame=None):
    for o in objs:
        f = o.get("_fits")
        if f is None:
            f = fit(o["hull"], o.get("cuts"))
            o["_fits"] = f
        fam = max(f, key=lambda k: f[k]["iou"])
        if frame is not None:
            order = sorted(f, key=lambda k: -f[k]["iou"])
            if f[order[0]]["iou"] - f[order[1]]["iou"] < TIE_MARGIN and f[order[0]]["r"] >= TOP_MIN_R:
                if "top" not in o:
                    o["top"] = top_face(frame, o["hull"])
                tf = o["top"]
                if tf and max(tf.values()) >= TOP_MIN_IOU:
                    a, b2 = order[0], order[1]
                    if tf.get(b2, 0.0) > tf.get(a, 0.0):
                        fam = b2
        b = f[fam]
        o["fit"] = b
        o["scores"] = {k: round(v["iou"], 3) for k, v in f.items()}
        o["family"] = fam if b["iou"] >= MIN_IOU else None
        if o.get("cuts"):
            o["diam"] = 2.0 * b["r"]
        else:
            o["diam"] = float(min(cv2.minAreaRect(o["hull"].astype(np.float32))[1]))
        o["rot"] = b["rot"] % FAMILIES[fam][1]
    ref = [o["fit"]["r"] for o in objs if o["family"] not in (None, "tron")]
    rounds = [o["diam"] for o in objs if o["family"] == "tron"]
    for o in objs:
        fam = o["family"]
        if fam is None:
            o["shape"] = None
        elif fam != "tron":
            o["shape"] = fam
        elif o["fit"]["stretch"] > STRETCH_CYL:
            o["shape"] = "tru_tron"
        else:
            if frame is not None and "shading" not in o:
                o["shading"] = shading(frame, o["hull"])
            shade = o.get("shading")
            if split_px:
                big = o["diam"] > split_px
            elif len(rounds) > 1 and max(rounds) > SPHERE_RATIO * min(rounds):
                big = o["diam"] > math.sqrt(max(rounds) * min(rounds))
            elif len(rounds) > 1:
                big = False
            elif ref:
                big = o["diam"] / 2 > POLY_RATIO * float(np.median(ref))
            elif shade is not None and shade >= SHADE_SPHERE:
                big = True
            else:
                big = o["diam"] > sphere_min_px
            o["shape"] = "cau" if big else "tru_tron"
        o["score"] = o["fit"]["iou"]
        o["occluded"] = bool(o.get("cuts"))
        if o["occluded"] and o["shape"]:
            sc = sorted(o["scores"].values(), reverse=True)
            if len(sc) > 1 and sc[0] - sc[1] < OCC_MARGIN:
                o["shape"] = None
    return objs


def ref_diam(s):
    return s["diam"] * REF_W / s.get("size", [REF_W])[0]


def split_from_samples(samples):
    cyl = [ref_diam(s) for s in samples if s["shape"] == "tru_tron" and s.get("diam")]
    sph = [ref_diam(s) for s in samples if s["shape"] == "cau" and s.get("diam")]
    if cyl and sph:
        return (float(np.mean(cyl)) + float(np.mean(sph))) / 2
    return None
