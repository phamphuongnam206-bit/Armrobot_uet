import json
import math
import pathlib
import threading
import time

import cv2
import numpy as np

from bg import arm_mask
from shapes import FAMILIES, _unit
from tray import orient, tray_pose
import traystate as ts
from pins import marker_map, move_pts

MARGIN = 10
INNER = 0.12
MAX_PTS = 400
GROUP = 0.3
SURE = 1.35
ROUND_PREF = 1.6
TRAY_GRAY = 165
TRAY_ELONG = 2.5
TRAY_KEEP_S = 4.0
SHAPE_SURE = 0.93
PRESENT_FRAC = 0.25
GONE_FRAC = 0.1
FIT_PX = 6.0
FIT_AREA = 0.12
FIT_KEEP = 3
FG_TRAY = 0.5
RECHECK_S = 20.0
R_MAX = 0.45
R_MIN = 0.25
MIN_BLOB = 300
ROT_STEP = 7.5
EDGE_Q = 30
MOVE_PX = 4.0
CONFIRM_S = 5.0
PIN_S = 10.0
DRIFT_S = 2.0
PIN_TOL_PX = 2.5
PIN_TOL_DEG = 1.0
REPIN_S = 1.0
SETTLE_S = 1.0
SETTLE_MAX_S = 8.0
REF_MIN_SLOTS = 3
REF_TOL = 0.3
FAR_PX = 15.0
FAR_DEG = 8.0
MOVE_DEG = 1.5
MARK_GROW = 1.9


def seg_dist(pts, poly):
    a = poly
    ab = np.roll(poly, -1, 0) - a
    ap = pts[:, None, :] - a[None]
    t = np.clip((ap * ab[None]).sum(2) / (ab * ab).sum(1)[None], 0, 1)
    proj = a[None] + t[..., None] * ab[None]
    return np.linalg.norm(pts[:, None] - proj, axis=2).min(1)


def cost(pts, fam, rot, cx, cy, r):
    if fam == "tron":
        d = np.abs(np.hypot(pts[:, 0] - cx, pts[:, 1] - cy) - r)
    else:
        d = seg_dist(pts, _unit(FAMILIES[fam][0], rot) * r + [cx, cy])
    d = np.sort(d)[: max(5, int(0.8 * len(d)))]
    return float(d.mean())


def fit(pts, rmax=None, rmin=5.0):
    x0, y0 = pts.min(0)
    x1, y1 = pts.max(0)
    best = {}
    for fam, (_, period) in FAMILIES.items():
        for rot in ([0.0] if fam == "tron" else np.arange(0.0, period, ROT_STEP)):
            p = [(x0 + x1) / 2, (y0 + y1) / 2, max(x1 - x0, y1 - y0) / 2, float(rot)]
            if rmax:
                p[2] = min(max(p[2], rmin), rmax)
            c = cost(pts, fam, p[3], *p[:3])
            for step in (8, 4, 2, 1, 0.5):
                moved = True
                while moved:
                    moved = False
                    for k, dv in ((0, step), (0, -step), (1, step), (1, -step), (2, step), (2, -step),
                                  (3, step / 2), (3, -step / 2)):
                        if k == 3 and fam == "tron":
                            continue
                        q = list(p)
                        q[k] += dv
                        if q[2] < rmin or (rmax and q[2] > rmax):
                            continue
                        cq = cost(pts, fam, q[3], *q[:3])
                        if cq < c - 1e-6:
                            p, c, moved = q, cq, True
            if fam not in best or c < best[fam][0]:
                best[fam] = (c, fam, p)
    return sorted(best.values(), key=lambda b: b[0])


def rectify(frame, hull):
    c, length, width, phi = tray_pose(hull)
    u = np.array([math.cos(phi), math.sin(phi)])
    n = np.array([-math.sin(phi), math.cos(phi)])
    src = np.float32([c - length / 2 * u - width / 2 * n, c + length / 2 * u - width / 2 * n,
                      c + length / 2 * u + width / 2 * n])
    dst = np.float32([[MARGIN, MARGIN], [MARGIN + length, MARGIN], [MARGIN + length, MARGIN + width]])
    M = cv2.getAffineTransform(src, dst)
    size = (int(round(length + 2 * MARGIN)), int(round(width + 2 * MARGIN)))
    return cv2.warpAffine(frame, M, size), length, width, phi


def tight_hull(frame, hull, exclude=None):
    pts = np.round(np.asarray(hull, np.float32).reshape(-1, 2)).astype(np.int32)
    x, y, w, h = cv2.boundingRect(pts)
    fh, fw = frame.shape[:2]
    p = 12
    x0, y0, x1, y1 = max(0, x - p), max(0, y - p), min(fw, x + w + p), min(fh, y + h + p)
    g = cv2.GaussianBlur(cv2.cvtColor(frame[y0:y1, x0:x1], cv2.COLOR_BGR2GRAY), (0, 0), 2)
    area = np.zeros(g.shape, np.uint8)
    cv2.fillPoly(area, [pts - [x0, y0]], 1)
    area = cv2.dilate(area, np.ones((2 * p + 1, 2 * p + 1), np.uint8))
    t, _ = cv2.threshold(g[area > 0].reshape(-1, 1), 0, 255, cv2.THRESH_BINARY + cv2.THRESH_OTSU)
    m = ((g > t) & (area > 0)).astype(np.uint8)
    if exclude is not None:
        m[exclude[y0:y1, x0:x1]] = 0
    n, lab, st, _ = cv2.connectedComponentsWithStats(m)
    if n < 2:
        return np.asarray(hull, np.float32)
    i = 1 + int(np.argmax(st[1:, cv2.CC_STAT_AREA]))
    cnt, _ = cv2.findContours((lab == i).astype(np.uint8), cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_NONE)
    pts = (cnt[0].reshape(-1, 2) + [x0, y0]).astype(np.float32)
    return rect_fit(pts, cv2.convexHull(pts))


def rect_corners(c, length, width, phi):
    u = np.array([math.cos(phi), math.sin(phi)])
    n = np.array([-math.sin(phi), math.cos(phi)])
    corners = [c + sx * length / 2 * u + sy * width / 2 * n for sx, sy in ((-1, -1), (1, -1), (1, 1), (-1, 1))]
    return np.float32(corners).reshape(-1, 1, 2)


def rect_fit(pts, hull):
    first = tray_pose(hull)
    c, length, width, phi = first
    for _ in range(3):
        u = np.array([math.cos(phi), math.sin(phi)])
        n = np.array([-math.sin(phi), math.cos(phi)])
        a = (pts - c) @ u
        b = (pts - c) @ n
        side = np.abs(a) < 0.35 * length
        top, bot = side & (b > 0), side & (b < 0)
        if top.sum() < 10 or bot.sum() < 10:
            break
        slope = [np.polyfit(a[s], b[s], 1)[0] for s in (top, bot)]
        turned = phi + math.atan(float(np.median(slope)))
        u = np.array([math.cos(turned), math.sin(turned)])
        n = np.array([-math.sin(turned), math.cos(turned)])
        a = (pts - c) @ u
        b = (pts - c) @ n
        side = np.abs(a) < 0.35 * length
        up, down = b[side & (b > 0)], b[side & (b < 0)]
        if len(up) < 10 or len(down) < 10:
            break
        hi = float(np.percentile(up, EDGE_Q))
        lo = -float(np.percentile(-down, EDGE_Q))
        end = np.abs(b - (hi + lo) / 2) < 0.3 * (hi - lo)
        right, left = end & (a > 0), end & (a < 0)
        if right.sum() < 5 or left.sum() < 5:
            break
        ar = float(np.percentile(a[right], EDGE_Q))
        al = -float(np.percentile(-a[left], EDGE_Q))
        phi = turned
        c = c + (ar + al) / 2 * u + (hi + lo) / 2 * n
        length, width = ar - al, hi - lo
    if not (width > 0 and length >= 2.0 * width and length > 0.6 * first[1] and width > 0.4 * first[2]):
        return rect_corners(*first)
    return rect_corners(c, length, width, phi)


SLOT_SHAPES = {"tru_tron": "tron", "tru_vuong": "tru_vuong", "luc_giac": "luc_giac", "tam_giac": "tam_giac",
               "cau": "tron"}
SKIP_COST = math.log(3.0)


def room(slot, found):
    others = [o for o in found if o is not slot]
    if not others:
        return slot["r"]
    o = min(others, key=lambda o: abs(o["u"] - slot["u"]))
    return abs(o["u"] - slot["u"]) - o["r"]


def slot_cost(slot, shape):
    errs = {a["fam"]: a["err"] for a in slot["alts"]}
    best = max(min(errs.values()), 1e-3)
    return math.log(max(errs.get(SLOT_SHAPES[shape], 1e9), best) / best)


def assign(found):
    shapes = list(SLOT_SHAPES)
    rooms = [room(s, found) for s in found]
    best = [math.inf, None]

    def walk(i, used, pick, total):
        if total >= best[0]:
            return
        if i == len(found):
            if "tru_tron" in used and "cau" in used and rooms[used["cau"]] <= rooms[used["tru_tron"]]:
                return
            best[0], best[1] = total, list(pick)
            return
        for sh in shapes:
            if sh not in used:
                used[sh] = i
                pick.append(sh)
                walk(i + 1, used, pick, total + slot_cost(found[i], sh))
                pick.pop()
                del used[sh]
        pick.append(None)
        walk(i + 1, used, pick, total + SKIP_COST)
        pick.pop()

    walk(0, {}, [], 0.0)
    out = []
    for s, sh in zip(found, best[1] or []):
        if sh is None:
            continue
        a = next(a for a in s["alts"] if a["fam"] == SLOT_SHAPES[sh])
        out.append(dict(a, alts=s["alts"], shape=sh))
    return out


LAYOUT = [("tru_tron", -0.411, 0.065, 0.0), ("tru_vuong", -0.237, 0.094, 45.0), ("luc_giac", -0.056, 0.078, 0.0),
          ("tam_giac", 0.137, 0.098, 90.0), ("cau", 0.38, 0.089, 0.0)]
LAYOUT_TOL = 0.07


def layout_match(found, sign, a, b):
    match = {}
    for i, sl in enumerate(found):
        k = min(range(len(LAYOUT)), key=lambda k: abs(sl["u"] - (sign * a * LAYOUT[k][1] + b)))
        d = abs(sl["u"] - (sign * a * LAYOUT[k][1] + b)) / a
        if d < LAYOUT_TOL and (k not in match or d < match[k][1]):
            match[k] = (i, d)
    return match


def by_layout(found, length, width):
    best = None
    for sign in (1, -1):
        a, b = length, 0.0
        for _ in range(3):
            match = layout_match(found, sign, a, b)
            ts = np.array([LAYOUT[k][1] for k in match])
            if len(match) >= 2 and ts.max() - ts.min() > 0.2:
                us = np.array([found[i]["u"] for i, _ in match.values()])
                a2, b2 = np.linalg.lstsq(np.stack([sign * ts, np.ones_like(ts)], 1), us, rcond=None)[0]
                if 0.7 * length < a2 < 1.3 * length:
                    a, b = float(a2), float(b2)
        match = layout_match(found, sign, a, b)
        agree = sum(1 for k, (i, _) in match.items()
                    if found[i]["alts"][0]["fam"] == SLOT_SHAPES[LAYOUT[k][0]])
        key = (len(match), agree, -sum(d for _, d in match.values()))
        if best is None or key > best[0]:
            best = (key, sign, match, a, b)
    (n, _, _), sign, match, a, b = best
    if n < 2:
        return None
    vs = [found[i]["v"] for i, _ in match.values()]
    v0 = float(np.median(vs)) if vs else 0.0
    out = []
    for k, (shape, t, rr, rot) in enumerate(LAYOUT):
        fam = SLOT_SHAPES[shape]
        r = rr * a
        if k in match:
            sl = found[match[k][0]]
            top = sl["alts"][0]
            alt = next((x for x in sl["alts"] if x["fam"] == fam), None)
            if alt is not None and alt["err"] <= 2.0 * top["err"] and \
                    math.hypot(alt["u"] - top["u"], alt["v"] - top["v"]) <= 0.35 * top["r"] and 0.6 * r < alt["r"] < 1.6 * r:
                out.append(dict(alt, alts=sl["alts"], shape=shape))
                continue
            u, v = top["u"], top["v"]
        else:
            u, v = sign * a * t + b, v0
        out.append({"fam": fam, "u": u, "v": v, "r": r, "rot": (rot + (180.0 if sign < 0 else 0.0)) % 360.0,
                    "err": 0.0, "alts": [], "shape": shape, "guess": True})
    return out


def name_slots(found, length=None, width=None):
    if length and width:
        res = by_layout(found, length, width)
        if res is not None:
            return res
    return assign(found)


def find_slots(frame, hull):
    strip, length, width, phi = rectify(frame, hull)
    g = cv2.GaussianBlur(cv2.cvtColor(strip, cv2.COLOR_BGR2GRAY), (0, 0), 1.2)
    h, w = g.shape
    inner = np.zeros_like(g)
    m = MARGIN + int(INNER * width)
    inner[m:h - m, m:w - m] = 1
    e = ((cv2.Canny(g, 10, 30) > 0) & (inner > 0)).astype(np.uint8)
    n, lab, st, cen = cv2.connectedComponentsWithStats(cv2.dilate(e, np.ones((9, 9), np.uint8)))
    groups = []
    for i in sorted((i for i in range(1, n) if st[i, cv2.CC_STAT_AREA] >= MIN_BLOB), key=lambda i: cen[i][0]):
        if groups and cen[i][0] - groups[-1][-1][1] < GROUP * width:
            groups[-1].append((i, cen[i][0]))
        else:
            groups.append([(i, cen[i][0])])
    rng = np.random.default_rng(0)
    found = []
    for grp in groups:
        sel = np.isin(lab, [i for i, _ in grp])
        ys, xs = np.nonzero(e.astype(bool) & sel)
        pts = np.stack([xs, ys], 1).astype(np.float32)
        if len(pts) < 20:
            continue
        if len(pts) > MAX_PTS:
            pts = pts[rng.choice(len(pts), MAX_PTS, replace=False)]
        alts = [{"fam": fam, "u": cx - MARGIN - length / 2, "v": cy - MARGIN - width / 2, "r": r, "rot": rot,
                 "err": err} for err, fam, (cx, cy, r, rot) in fit(pts, R_MAX * width, R_MIN * width)]
        if alts[0]["err"] > 0.15 * alts[0]["r"]:
            continue
        found.append(dict(alts[0], alts=alts))
    return {"L": length, "W": width, "phi": phi, "slots": name_slots(found, length, width)}


def place(slot, c, phi):
    u = np.array([math.cos(phi), math.sin(phi)])
    n = np.array([-math.sin(phi), math.cos(phi)])
    centre = np.asarray(c, np.float64) + slot["u"] * u + slot["v"] * n
    k = 40 if slot["fam"] == "tron" else FAMILIES[slot["fam"]][0]
    local = _unit(k, slot["rot"]) * slot["r"]
    poly = centre + local[:, :1] * u + local[:, 1:] * n
    return centre, poly.astype(np.float32)


def mark_mask(shape, marks, grow=MARK_GROW):
    if not marks:
        return None
    m = np.zeros(shape[:2], np.uint8)
    for q in marks:
        q = np.asarray(q, np.float32).reshape(-1, 2)
        c = q.mean(0)
        cv2.fillPoly(m, [np.round((q - c) * grow + c).astype(np.int32)], 1)
    return m > 0


def detect_trays(frame, roi=None, min_area=15000.0, marks=None):
    h, w = frame.shape[:2]
    small = cv2.resize(cv2.cvtColor(frame, cv2.COLOR_BGR2GRAY), (w // 2, h // 2), interpolation=cv2.INTER_AREA)
    m = (cv2.GaussianBlur(small, (0, 0), 1.5) > TRAY_GRAY).astype(np.uint8)
    if roi is not None:
        keep = np.zeros_like(m)
        cv2.fillPoly(keep, [np.round(np.asarray(roi, np.float32).reshape(-1, 2) / 2).astype(np.int32)], 1)
        m &= keep
    excl = mark_mask(frame.shape, marks)
    if excl is not None:
        m[cv2.resize(excl.astype(np.uint8), (w // 2, h // 2), interpolation=cv2.INTER_NEAREST) > 0] = 0
    m = cv2.morphologyEx(m, cv2.MORPH_CLOSE, np.ones((5, 5), np.uint8))
    n, lab, st, _ = cv2.connectedComponentsWithStats(m)
    out = []
    for i in range(1, n):
        if st[i, cv2.CC_STAT_AREA] * 4 < min_area:
            continue
        cnt, _ = cv2.findContours((lab == i).astype(np.uint8), cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
        hull = cv2.convexHull(cnt[0]).astype(np.float32) * 2
        _, length, width, _ = tray_pose(hull)
        if width > 0 and length >= TRAY_ELONG * width:
            out.append(tight_hull(frame, hull, excl))
    return out


class TrayWatch:
    def __init__(self, sync=False, path=None):
        self.items = []
        self.sync = sync
        self.pool = []
        self.confirm_req = False
        self.confirm_until = None
        self.path = path
        self.marks = None
        self.pending = None
        self.dirty = False
        if path is not None:
            try:
                with np.load(str(path)) as z:
                    self.pending = (json.loads(str(z["meta"])), [z[f"img{k}"] for k in range(int(z["n"]))])
            except (OSError, ValueError, KeyError):
                self.pending = None

    def save(self):
        self.dirty = False
        if self.path is None:
            return
        keep = [i for i in self.items if i.get("pin") is not None and i.get("ref") is not None]
        meta = {"marks": {str(k): np.asarray(v, np.float32).tolist() for k, v in (self.marks or {}).items()},
                "trays": [{"pin": [float(i["pin"][0][0]), float(i["pin"][0][1]), float(i["pin"][1]), float(i["pin"][2]),
                                   float(i["pin"][3])],
                           "size": [float(v) for v in i["ref"]["size"]], "slots": i["ref"]["slots"], "ok": i["ref"]["ok"],
                           "state": {s: st["state"] for s, st in i["ref"]["state"].items()}} for i in keep]}
        try:
            path = pathlib.Path(self.path)
            if path.exists():
                path.replace(path.with_name(path.stem + ".bak.npz"))
            np.savez_compressed(str(path), meta=json.dumps(meta), n=len(keep),
                                **{f"img{k}": i["ref"]["img"] for k, i in enumerate(keep)})
        except OSError:
            pass

    def restore(self, mark_ids, now):
        (meta, imgs), self.pending = self.pending, None
        old = {int(k): np.float32(v) for k, v in meta.get("marks", {}).items()}
        ok, H = marker_map(old, mark_ids)
        if not ok:
            return
        for d, img in zip(meta.get("trays", []), imgs):
            cx, cy, length, width, phi = d["pin"]
            c = np.array([cx, cy])
            if H is not None:
                tip = c + 50 * np.array([math.cos(phi), math.sin(phi)])
                c2, t2 = move_pts([c, tip], H)
                c, phi = c2.astype(np.float64), math.atan2(t2[1] - c2[1], t2[0] - c2[0])
            pose = (c, length, width, phi)
            ref = ts.make_ref(img, d["slots"], tuple(d["size"]), True, now)
            ref["ok"] = {k: bool(v) for k, v in d["ok"].items()}
            for s, v in d.get("state", {}).items():
                if s in ref["state"]:
                    ref["state"][s]["state"] = v
            self.items.append({"c": c, "res": None, "phi": phi, "busy": False, "ref": ref, "fresh": False, "pin": pose,
                               "pose": pose, "last_pose": pose, "seen": now, "present": now, "tray": None,
                               "restored": True})

    def compute(self, it, frame, hull, fresh, now):
        def work():
            try:
                res = find_slots(frame, hull)
                old = it["res"]
                if fresh or old is None or len(res["slots"]) >= len(old["slots"]):
                    it["res"] = res
                    it["phi"] = res["phi"]
            finally:
                it["busy"] = False

        it["busy"] = True
        it["checked"] = now
        if self.sync:
            work()
        else:
            threading.Thread(target=work, daemon=True).start()

    def confirm(self):
        self.confirm_req = True

    def orient_item(self, it, frame, c, length, width, phi):
        base = orient(phi, it["phi"])
        ref = it.get("ref")
        if ref is None:
            return base
        flip, _ = ts.pick_flip(frame, (c, length, width, base), ref)
        return base + math.pi if flip else base

    def update(self, frame, roi=None, min_area=15000.0, now=None, marks=None, mark_ids=None):
        now = time.monotonic() if now is None else now
        if mark_ids and len(mark_ids) >= 3:
            self.marks = mark_ids
            if self.pending is not None:
                self.restore(mark_ids, now)
        if self.confirm_req:
            self.confirm_req = False
            self.confirm_until = now + CONFIRM_S
            open_items = [i for i in self.items if not (i.get("ref") is not None and all(i["ref"]["ok"].values()))]
            for i in self.items:
                i["fresh"] = not open_items or any(i is o for o in open_items)
                i["tried"] = not i["fresh"]
        pending = self.confirm_until is not None and now <= self.confirm_until
        trays = []
        for hull in detect_trays(frame, roi, min_area, marks):
            c, length, width, phi = tray_pose(hull)
            it = min((i for i in self.items if np.hypot(*(i["c"] - c)) < 0.5 * length), default=None,
                     key=lambda i: np.hypot(*(i["c"] - c)))
            if it is None:
                it = {"c": c, "res": None, "phi": None, "busy": False, "ref": None, "fresh": True, "tried": False}
                self.items.append(it)
            moved = it.get("pose") is not None and (np.hypot(*(it["pose"][0] - c)) > MOVE_PX or abs(
                math.remainder(phi - it["pose"][3], math.pi)) > math.radians(MOVE_DEG))
            pin = it.get("pin")
            if pin is not None:
                dist = float(np.hypot(*(np.asarray(pin[0]) - c)))
                turn = math.remainder(phi - pin[3], math.pi)
                if dist < FAR_PX and abs(turn) < math.radians(FAR_DEG):
                    it["drift"] = None
                    moved = False
                    if dist > PIN_TOL_PX or abs(turn) > math.radians(PIN_TOL_DEG):
                        moved = True
                        offs = it.setdefault("offs", [])
                        offs.append((c, length, width, turn))
                        it.setdefault("off_t", now)
                        if now - it["off_t"] >= REPIN_S:
                            cs = np.mean([o[0] for o in offs], 0)
                            tm = float(np.mean([o[3] for o in offs]))
                            if np.hypot(*(cs - np.asarray(pin[0]))) > PIN_TOL_PX or abs(tm) > math.radians(PIN_TOL_DEG):
                                it["pin"] = pin = (cs, float(np.mean([o[1] for o in offs])),
                                                   float(np.mean([o[2] for o in offs])), pin[3] + tm)
                                self.dirty = True
                            it.pop("offs")
                            it.pop("off_t")
                    else:
                        it.pop("offs", None)
                        it.pop("off_t", None)
                    c, length, width = np.asarray(pin[0]), pin[1], pin[2]
                    hull = rect_corners(*pin)
                else:
                    it["drift"] = it.get("drift") or now
                    moved = True
                    if now - it["drift"] > DRIFT_S:
                        it.pop("pin")
                        it["still"] = now
                        self.dirty = True
                    else:
                        c, length, width = np.asarray(pin[0]), pin[1], pin[2]
                        hull = rect_corners(*pin)
                    pin = it.get("pin")
            it["c"], it["seen"] = c, now
            res = it["res"]
            ref = it.get("ref")
            if ref is None:
                turn = 0.0 if res is None else abs(math.remainder(phi - res["phi"], math.pi))
                stale = res is None or abs(length - res["L"]) > 0.15 * length or abs(width - res["W"]) > 0.25 * width \
                    or turn > math.radians(20)
                full = res is not None and len(res["slots"]) == len(LAYOUT) and not any(x.get("guess") for x in res["slots"])
                recheck = not full and now - it.get("checked", now) > RECHECK_S
                if (stale or recheck) and not it["busy"]:
                    self.compute(it, frame.copy(), hull.copy(), stale, now)
                    res = it["res"]
            tray = {"type": None, "L": length, "W": width, "angle": math.degrees(phi), "hull": hull, "slots": {},
                    "slot_r": {}, "slot_polys": [], "auto": True, "fixed": False, "item": it, "moving": moved,
                    "confirmed": bool(ref is not None and all(ref["ok"].values()))}
            if res is not None or ref is not None:
                it["phi"] = pin[3] if pin is not None else self.orient_item(it, frame, c, length, width, phi)
                pose = (c, length, width, it["phi"])
                it["pose"] = pose
                tray["pose"] = pose
                if not moved and "before" not in it:
                    it["last_pose"] = pose
                if pending and not it.get("tried") and (it.get("fresh", True) or ref is None or not tray["confirmed"]):
                    it["tried"] = True
                    fresh_res = find_slots(frame, hull)
                    if fresh_res["slots"]:
                        it["res"] = res = fresh_res
                        it["phi"] = res["phi"]
                        pose = (c, length, width, it["phi"])
                        it["pose"] = tray["pose"] = pose
                        it["ref"] = ref = ts.capture(frame, pose, res, now, True)
                        it["fresh"] = False
                        it.pop("pin", None)
                        it["still"] = now
                        tray["confirmed"] = True
                        self.dirty = True
                if ref is not None:
                    if moved:
                        it["motion"] = now
                        if "before" not in it:
                            it["before"] = {s: st["state"] for s, st in ref["state"].items()}
                            it["from"] = it.get("last_pose", pose)
                    elif "before" in it:
                        if now - it.get("motion", now) >= SETTLE_S:
                            fc, fp = it["from"][0], it["from"][3]
                            far = np.hypot(*(np.asarray(fc) - c)) > FAR_PX or abs(
                                math.remainder(fp - pose[3], 2 * math.pi)) > math.radians(FAR_DEG)
                            if not far or ts.resettle(frame, pose, ref, it["before"], now, self.ref_ok):
                                del it["before"]
                            elif now - it["motion"] > SETTLE_MAX_S:
                                del it["before"]
                                self.drop_ref(it)
                    elif it.get("restored"):
                        it.pop("restored")
                        if ts.match_quality(frame, pose, ref) < ts.Q_RESTORE or not self.ref_ok(ref):
                            self.drop_ref(it)
                        else:
                            ts.assess(frame, pose, ref, now)
                    else:
                        ts.assess(frame, pose, ref, now)
                    tray["moving"] = moved or "before" in it
                    if pin is None and all(ref["ok"].values()):
                        if tray["moving"]:
                            it["still"] = now
                        elif now - it.setdefault("still", now) >= PIN_S:
                            it["pin"] = pose
                            self.dirty = True
                    tray["pinned"] = it.get("pin") is not None
                    for sl in ref["slots"]:
                        poly = ts.slot_frame_poly(sl, pose, ref["size"])
                        centre = poly.mean(0)
                        tray["slots"][sl["shape"]] = (float(centre[0]), float(centre[1]))
                        tray["slot_r"][sl["shape"]] = float(sl["r"] * length / ref["size"][0])
                        tray["slot_polys"].append(poly)
                    tray["slot_state"] = {s: st["state"] for s, st in ref["state"].items()}
                    tray["covered"] = bool(ref.get("covered"))
                else:
                    for sl in res["slots"]:
                        centre, poly = place(sl, c, it["phi"])
                        if sl["shape"] not in tray["slots"]:
                            tray["slots"][sl["shape"]] = (float(centre[0]), float(centre[1]))
                            tray["slot_r"][sl["shape"]] = float(sl["r"])
                        tray["slot_polys"].append(poly)
                    tray["slot_state"] = {s: ts.UNKNOWN for s in tray["slots"]}
            else:
                it["pose"] = (c, length, width, phi)
            it["tray"] = tray
            trays.append(tray)
        g = None
        for i in self.items:
            if i.get("seen") == now or i.get("ref") is None or i.get("pose") is None or i.get("tray") is None:
                continue
            if g is None:
                g = cv2.cvtColor(frame, cv2.COLOR_BGR2GRAY)
            area = ts.tray_area(frame.shape, i["pose"], i["ref"]["size"], 0)
            bright = float((g[area] > TRAY_GRAY).mean()) if area.any() else 0.0
            if bright >= PRESENT_FRAC:
                i["present"] = now
            elif bright < GONE_FRAC:
                i["gone"] = True
                continue
            if now - max(i.get("seen", now), i.get("present", -1e9)) <= TRAY_KEEP_S:
                held = dict(i["tray"], covered=True, held=True, moving=False)
                held["slot_state"] = {s: st["state"] for s, st in i["ref"]["state"].items()}
                trays.append(held)
        keep = []
        for i in self.items:
            if i.pop("gone", False) and i.get("seen") != now:
                i["seen"], i["present"] = -1e9, -1e9
            if now - max(i.get("seen", now), i.get("present", -1e9)) <= TRAY_KEEP_S:
                keep.append(i)
            elif i.get("ref") is not None and all(i["ref"]["ok"].values()):
                self.pool.append({"ref": i["ref"], "gone": now})
        if len(keep) != len(self.items):
            self.dirty = True
        self.items = keep
        self.pool = [p for p in self.pool if now - p["gone"] <= ts.POOL_S]
        if self.dirty:
            self.save()
        return trays

    def ref_ok(self, ref, img=None):
        img = ref["img"] if img is None else img
        w, h = ts.strip_size(ref["size"])
        m = ts.MARGIN
        hull = np.float32([[m, m], [w - m, m], [w - m, h - m], [m, h - m]]).reshape(-1, 1, 2)
        res = find_slots(img, hull)
        seen = [sl for sl in res["slots"] if not sl.get("guess")]
        if len(seen) < REF_MIN_SLOTS:
            return False
        sign = 1.0 if abs(math.remainder(res["phi"], 2 * math.pi)) < math.pi / 2 else -1.0
        hits = 0
        for sl in ref["slots"]:
            d = min(math.hypot(sign * x["u"] - sl["u"], sign * x["v"] - sl["v"]) for x in seen)
            if d < REF_TOL * sl["r"]:
                hits += 1
        return hits >= REF_MIN_SLOTS

    def drop_ref(self, it):
        ref = it.get("ref")
        if ref is not None:
            ref["ok"] = {k: False for k in ref["ok"]}
            for st in ref["state"].values():
                st["state"] = ts.UNKNOWN
        it.pop("pin", None)
        self.dirty = True

    def adopt(self, it, frame, pose, now):
        hit = ts.match_pool(frame, pose, self.pool, now)
        if hit is None:
            return False
        _, flip, entry = hit
        self.pool.remove(entry)
        ref = entry["ref"]
        it["ref"] = ref
        it["motion"] = now
        it["before"] = {s: st["state"] for s, st in ref["state"].items()}
        it["from"] = (np.array([1e9, 1e9]), 0.0, 0.0, 0.0)
        if flip:
            it["phi"] = pose[3] + math.pi
        it["pose"] = (pose[0], pose[1], pose[2], it["phi"])
        return True


def in_trays(objs, trays):
    for o in objs:
        if o.get("slot_obj"):
            continue
        o["in_tray"], o["slot"] = None, None
        pts = [(float(o.get("fx", o["cx"])), float(o.get("fy", o["cy"]))), (float(o["cx"]), float(o["cy"]))]
        for k, t in enumerate(trays):
            hull = np.asarray(t["hull"], np.float32).reshape(-1, 1, 2)
            if all(cv2.pointPolygonTest(hull, p, False) < 0 for p in pts):
                continue
            o["in_tray"] = k
            near = [(math.hypot(p[0] - x, p[1] - y), name) for p in pts for name, (x, y) in t["slots"].items()
                    if math.hypot(p[0] - x, p[1] - y) < 0.9 * t["slot_r"].get(name, 40.0)]
            if near:
                o["slot"] = min(near)[1]
            break
    return objs


def slot_objects(objs, trays):
    out = [o for o in objs if not o.get("slot_obj")]
    for k, t in enumerate(trays):
        ref = (t.get("item") or {}).get("ref")
        if ref is None or t.get("pose") is None or t.get("moving"):
            continue
        for shape, state in t.get("slot_state", {}).items():
            if state != ts.FULL:
                continue
            x, y = t["slots"][shape]
            r = t["slot_r"].get(shape, 40.0)
            if any(math.hypot(o["cx"] - x, o["cy"] - y) < 1.3 * r or
                   math.hypot(o.get("fx", o["cx"]) - x, o.get("fy", o["cy"]) - y) < 1.3 * r for o in out):
                continue
            hull = ts.own_hull(ref, shape, t["pose"])
            if hull is None or cv2.contourArea(hull) < 0.3 * math.pi * r * r:
                hull = ts.slot_frame_poly(next(sl for sl in ref["slots"] if sl["shape"] == shape), t["pose"],
                                          ref["size"]).reshape(-1, 1, 2)
            m = cv2.moments(hull)
            if m["m00"] <= 0:
                continue
            bx, by, bw, bh = cv2.boundingRect(np.round(hull).astype(np.int32))
            (_, _), (rw, rh), ang = cv2.minAreaRect(hull)
            o = {"hull": hull, "cx": m["m10"] / m["m00"], "cy": m["m01"] / m["m00"], "area": m["m00"],
                 "angle": ang, "size": max(rw, rh), "box": (bx, by, bw, bh), "cuts": [], "slot_obj": True,
                 "in_tray": k, "slot": shape, "tray_key": id(t["item"])}
            for memo in ref["state"][shape].get("fits", []):
                if math.hypot(o["cx"] - memo[0], o["cy"] - memo[1]) < FIT_PX and abs(o["area"] - memo[2]) < FIT_AREA * memo[2]:
                    o["_fits"] = memo[3]
                    break
            out.append(o)
    return out


def remember_fits(objs, trays):
    for o in objs:
        if not o.get("slot_obj") or "_fits" not in o:
            continue
        for t in trays:
            if id(t.get("item")) == o["tray_key"] and (t["item"].get("ref") or {}).get("state", {}).get(o["slot"]):
                st = t["item"]["ref"]["state"][o["slot"]]
                memo = st.setdefault("fits", [])
                if not any(m[3] is o["_fits"] for m in memo):
                    memo.insert(0, (o["cx"], o["cy"], o["area"], o["_fits"]))
                    del memo[FIT_KEEP:]
    return objs


def foreground_trays(trays, mask, frac=FG_TRAY):
    if mask is None:
        return trays
    small = mask[::4, ::4] > 0
    for t in trays:
        m = hull_mask(small.shape, np.asarray(t["hull"], np.float32) / 4)
        t["foreground"] = bool(m.any() and float(small[m].mean()) >= frac)
    return trays


def not_tray(objs, trays, frac=0.35):
    out = []
    for o in objs:
        p = (float(o["cx"]), float(o["cy"]))
        big = False
        for t in trays:
            hull = np.asarray(t["hull"], np.float32).reshape(-1, 1, 2)
            inside = cv2.pointPolygonTest(hull, p, False) >= 0
            if inside and (t.get("foreground") or o.get("area", 0.0) >= frac * cv2.contourArea(hull)):
                big = True
                break
        if not big:
            out.append(o)
    return out


def trust_slot_shapes(objs):
    for o in objs:
        if o.get("slot_obj") and o.get("shape") and o["shape"] != o.get("slot") and o.get("score", 0.0) < SHAPE_SURE:
            o["shape"] = None
    return objs


def occupancy(objs, trays):
    named = {}
    for k, t in enumerate(trays):
        states = t.get("slot_state") or {}
        here = [o for o in objs if o.get("in_tray") == k]
        by_slot = {}
        for o in here:
            if o.get("slot"):
                by_slot.setdefault(o["slot"], []).append(o)
        final, shapes = {}, {}
        for slot in t["slots"]:
            got = by_slot.get(slot, [])
            st = states.get(slot, ts.UNKNOWN)
            if got:
                best = max(got, key=lambda o: (o.get("shape") is not None, o.get("score", 0.0)))
                final[slot] = ts.FULL if best.get("shape") else ts.FULL_UNKNOWN
                shapes[slot] = best.get("shape")
                if best.get("shape"):
                    named.setdefault(best["shape"], []).append((best.get("score", 0.0), k, slot))
            elif st == ts.FULL:
                final[slot] = ts.FULL_UNKNOWN
                shapes[slot] = None
            else:
                final[slot] = st
        loose = [o for o in here if not o.get("slot") and (o.get("shape") or o.get("size", 0.0) <= 2.6 * max(
            t.get("slot_r", {}).values() or [0.0]))]
        t["slot_state"] = final
        t["slot_shape"] = shapes
        t["occupied"] = sorted(s for s, v in final.items() if v in (ts.FULL, ts.FULL_UNKNOWN))
        t["count"] = len(t["occupied"]) + len(loose)
        t["unknown"] = sorted(s for s, v in final.items() if v == ts.UNKNOWN)
        t["index"] = k + 1
    for shape, hits in named.items():
        for _, k, slot in sorted(hits, reverse=True)[1:]:
            trays[k]["slot_state"][slot] = ts.FULL_UNKNOWN
            trays[k]["slot_shape"][slot] = None
    return trays


ABSORB_S = 3.0
CHANGE_GRAY = 40
CHANGE_FRAC = 0.12
BG_BRIGHT = 150
NOW_DARK = 100
GHOST_MIN = 0.0015
STILL_DIFF = 4.0
GHOST_EVERY_S = 2.0
WAIT_PX = 20.0


def hull_mask(shape, hull, grow=0):
    m = np.zeros(shape[:2], np.uint8)
    cv2.fillPoly(m, [np.round(np.asarray(hull, np.float32).reshape(-1, 2)).astype(np.int32)], 1)
    if grow:
        m = cv2.dilate(m, cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (2 * grow + 1, 2 * grow + 1)))
    return m > 0


class TrayLearner:
    def __init__(self):
        self.wait = []
        self.prev = None
        self.ghost_t = 0.0
        self.ghosts = []
        self.learned = []
        self.acc = None

    def known(self, hull):
        c, length, _, phi = tray_pose(hull)
        return any(np.hypot(*(c - k[0])) < 12 and abs(math.remainder(phi - k[1], math.pi)) < math.radians(2.5)
                   and abs(length - k[2]) < 0.06 * length for k in self.learned)

    def candidates(self, trays, held=()):
        out = [t["hull"] for t in trays]
        poses = [tray_pose(h) for h in out + [t["hull"] for t in held]]
        for g in self.ghosts:
            c, _, _, phi = tray_pose(g)
            same = any(np.hypot(*(c - k[0])) < 10 and abs(math.remainder(phi - k[3], math.pi)) < math.radians(3)
                       for k in poses)
            if not same:
                out.append(g)
        return out

    def update(self, frame, bg, trays, roi=None, min_area=15000.0, now=None, watch=None, marks=None):
        now = time.monotonic() if now is None else now
        if not bg.ready or bg.last_small is None:
            self.wait, self.prev = [], None
            return 0
        if self.acc is not bg.acc:
            self.acc, self.learned = bg.acc, []
        k = bg.scale
        g = cv2.cvtColor(bg.last_small, cv2.COLOR_BGR2GRAY)
        bgg = cv2.cvtColor(bg.small["bgr"], cv2.COLOR_BGR2GRAY)
        prev, self.prev = self.prev, g
        if now - self.ghost_t >= GHOST_EVERY_S:
            self.ghost_t = now
            self.ghosts = detect_trays(np.clip(bg.acc, 0, 255).astype(np.uint8), roi, min_area, marks)
        held = [t for t in trays if t.get("held")]
        trays = [t for t in trays if not t.get("held")]
        cands = self.candidates(trays, held)
        small = [hull_mask(g.shape, np.asarray(h, np.float32) / k, max(1, 8 // k)) for h in cands]
        sure = [bool(t.get("confirmed")) for t in trays]
        skip = [sure[i] and self.known(h) if i < len(trays) else False for i, h in enumerate(cands)]
        inside = np.zeros(g.shape, bool)
        blocked = np.zeros(g.shape, bool)
        for i, t in enumerate(trays):
            tm = hull_mask(g.shape, np.asarray(t["hull"], np.float32) / k)
            inside |= tm
            if not sure[i]:
                blocked |= small[i]
        for t in held:
            hm = hull_mask(g.shape, np.asarray(t["hull"], np.float32) / k, max(1, 8 // k))
            inside |= hm
            blocked |= hm
        ghost = ((bgg > BG_BRIGHT) & (g < NOW_DARK)).astype(np.uint8)
        ghost[cv2.dilate(arm_mask(bg.last_small).astype(np.uint8), np.ones((9, 9), np.uint8)) > 0] = 0
        ghost = cv2.morphologyEx(ghost, cv2.MORPH_OPEN, np.ones((3, 3), np.uint8))
        n, lab, st, cen = cv2.connectedComponentsWithStats(ghost)
        for i in range(1, n):
            if st[i, cv2.CC_STAT_AREA] >= GHOST_MIN * g.size and not inside[int(cen[i][1]), int(cen[i][0])]:
                blob = cv2.dilate((lab == i).astype(np.uint8), np.ones((5, 5), np.uint8)) > 0
                ys, xs = np.nonzero(blob)
                cands.append(np.stack([xs, ys], 1).astype(np.float32).reshape(-1, 1, 2)[::7] * k)
                small.append(blob)
                skip.append(False)
        done = 0
        keep = []
        for idx, hull in enumerate(cands):
            m = small[idx]
            if m.sum() < 20 or skip[idx]:
                continue
            tray = trays[idx] if idx < len(trays) else None
            frac = float((cv2.absdiff(g, bgg)[m] > CHANGE_GRAY).mean())
            if tray is None and frac < CHANGE_FRAC:
                continue
            if tray is not None and sure[idx] and frac < CHANGE_FRAC and self.known(hull):
                continue
            c = tray_pose(np.asarray(hull, np.float32))[0]
            w = min((x for x in self.wait if np.hypot(*(x["c"] - c)) < WAIT_PX), default=None,
                    key=lambda x: np.hypot(*(x["c"] - c)))
            still = prev is not None and prev.shape == g.shape and float(cv2.absdiff(g, prev)[m].mean()) < STILL_DIFF
            if tray is not None and tray.get("moving"):
                still = False
            if w is None or not still:
                w = {"c": c, "t0": now}
            elif now - w["t0"] >= ABSORB_S:
                if tray is not None and not sure[idx]:
                    self.settle(tray, frame, bg, frac, now, watch)
                    w["t0"] = now
                    w["c"] = c
                    keep.append(w)
                    continue
                grow = m.copy()
                for j, other in enumerate(small):
                    if j != idx and (other & m).any() and not (j < len(trays) and not sure[j]):
                        grow |= other
                grow &= ~blocked
                full = cv2.resize(grow.astype(np.uint8), (frame.shape[1], frame.shape[0]),
                                  interpolation=cv2.INTER_NEAREST) > 0
                img = frame
                hit = []
                for j, t in enumerate(trays):
                    if sure[j] and (small[j] & grow).any():
                        ref = t["item"]["ref"]
                        img = ts.composite(img, t["pose"], ref)
                        hit.append(t)
                bg.absorb(img, full)
                bgg = cv2.cvtColor(bg.small["bgr"], cv2.COLOR_BGR2GRAY)
                for t in hit:
                    ref = t["item"]["ref"]
                    last = ref.get("last")
                    if last is not None:
                        ts.refresh(ref, last["strip"], last["scores"])
                    c2, l2, _, p2 = tray_pose(t["hull"])
                    self.learned.append((c2, p2, l2))
                done += 1
                continue
            w["c"] = c
            keep.append(w)
        self.wait = keep
        return done

    def settle(self, tray, frame, bg, frac, now, watch):
        it = tray["item"]
        pose = tray.get("pose")
        if pose is None or it.get("res") is None and it.get("ref") is None:
            return
        if watch is not None and watch.adopt(it, frame, pose, now):
            return
        if it.get("ref") is not None:
            return
        if it.get("res") is not None and it["res"]["slots"]:
            it["ref"] = ts.capture(frame, pose, it["res"], now, False)
