import json
import math
import time

import cv2
import numpy as np

TRAY_TYPES = {"khit": "Khay khít", "rong": "Khay rộng"}
MIN_ELONG = 2.5
EDGE_TOL = 25.0


def tray_pose(hull):
    (cx, cy), (w, h), ang = cv2.minAreaRect(hull.astype(np.float32))
    if w >= h:
        length, width, phi = w, h, math.radians(ang)
    else:
        length, width, phi = h, w, math.radians(ang + 90)
    return np.array([cx, cy]), float(length), float(width), phi


def _wrap(a):
    return (a + math.pi) % (2 * math.pi) - math.pi


def orient(phi, ref):
    if ref is None:
        return phi if math.cos(phi) >= 0 else phi + math.pi
    return phi if abs(_wrap(phi - ref)) <= math.pi / 2 else phi + math.pi


def split_tray(objs, min_area):
    best = None
    for o in objs:
        if o["area"] < min_area:
            continue
        _, length, width, _ = tray_pose(o["hull"])
        if width > 0 and length >= MIN_ELONG * width and (best is None or o["area"] > best["area"]):
            best = o
    return best, [o for o in objs if o is not best]


class Trays:
    def __init__(self, path):
        self.path = path
        self.data = {}
        if path.exists():
            try:
                self.data = json.loads(path.read_text(encoding="utf-8"))
            except ValueError:
                self.data = {}

    def save(self):
        self.path.parent.mkdir(parents=True, exist_ok=True)
        self.path.write_text(json.dumps(self.data, indent=2, ensure_ascii=False), encoding="utf-8")

    def taught(self):
        return {k: v for k, v in self.data.items() if v.get("slots") or v.get("fixed")}

    def shapes(self, kind):
        v = self.data.get(kind, {})
        return sorted(set(v.get("slots", {})) | set(v.get("fixed", {})))

    def pick_type(self, length, width, forced):
        if forced in TRAY_TYPES:
            return forced
        known = {k: v for k, v in self.data.items() if v.get("slots") and "L" in v}
        if not known:
            return None
        return min(known, key=lambda k: abs(length - known[k]["L"]) / known[k]["L"]
                   + abs(width - known[k]["W"]) / known[k]["W"])

    def frame(self, hull, kind):
        c, length, width, phi = tray_pose(hull)
        ref = self.data.get(kind, {}).get("angle")
        phi = orient(phi, None if ref is None else math.radians(ref))
        u = np.array([math.cos(phi), math.sin(phi)])
        n = np.array([-u[1], u[0]])
        return c, length, width, phi, u, n

    def locate(self, hull, forced="auto"):
        c, length, width, _ = tray_pose(hull)
        kind = self.pick_type(length, width, forced)
        c, length, width, phi, u, n = self.frame(hull, kind)
        corners = [c + sx * length / 2 * u + sy * width / 2 * n for sx, sy in ((-1, -1), (1, -1), (1, 1), (-1, 1))]
        slots = {}
        for shape, (a, b) in self.data.get(kind, {}).get("slots", {}).items():
            p = c + length * (a * u + b * n)
            slots[shape] = [float(p[0]), float(p[1])]
        return {"type": kind, "center": [float(c[0]), float(c[1])], "L": length, "W": width,
                "angle": math.degrees(phi), "corners": [[float(p[0]), float(p[1])] for p in corners],
                "slots": slots, "hull": hull}

    def teach(self, kind, hull, x, y, shape):
        if kind not in TRAY_TYPES:
            return "Chưa chọn kiểu khay"
        if cv2.pointPolygonTest(hull.astype(np.float32), (float(x), float(y)), True) < -EDGE_TOL:
            return "Điểm bấm nằm ngoài khay"
        c, length, width, phi, u, n = self.frame(hull, kind)
        d = np.array([x, y], float) - c
        entry = self.data.setdefault(kind, {"slots": {}})
        entry["L"], entry["W"], entry["angle"] = length, width, math.degrees(phi)
        entry["slots"][shape] = [float(d @ u / length), float(d @ n / length)]
        self.save()
        return None

    def teach_fixed(self, kind, x, y, shape):
        if kind not in TRAY_TYPES:
            return "Chưa chọn kiểu khay"
        entry = self.data.setdefault(kind, {"slots": {}})
        entry.setdefault("fixed", {})[shape] = [float(x), float(y)]
        entry["fixed_at"] = time.time()
        self.save()
        return None

    def locate_fixed(self, forced="auto"):
        known = {k: v for k, v in self.data.items() if v.get("fixed")}
        if forced in TRAY_TYPES:
            kind = forced if forced in known else None
        else:
            kind = max(known, key=lambda k: known[k].get("fixed_at", 0)) if known else None
        if kind is None:
            return None
        return {"type": kind, "center": None, "L": 0, "W": 0, "angle": 0.0, "corners": [],
                "slots": {s: list(p) for s, p in known[kind]["fixed"].items()}, "hull": None, "fixed": True}

    def clear(self, kind):
        if kind in self.data:
            del self.data[kind]
            self.save()
