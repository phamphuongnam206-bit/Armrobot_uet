import cv2
import numpy as np

DICT = "DICT_4X4_50"
WORK_W = 1280
IDS = {0, 1, 2, 3}
HOLD = 30
GROW = 1.6
ALIGN_PX = 2.0
ALIGN_MAX = 200.0
ALIGN_RANSAC = 3.0
GAMMA = np.array([((i / 255.0) ** 2.0) * 255 for i in range(256)], np.uint8)


class Markers:
    def __init__(self, dict_name=DICT, ids=IDS):
        params = cv2.aruco.DetectorParameters()
        params.perspectiveRemovePixelPerCell = 8
        params.perspectiveRemoveIgnoredMarginPerCell = 0.3
        params.errorCorrectionRate = 0.8
        self.name = dict_name.replace("DICT_", "")
        self.ids = set(ids)
        self.detector = cv2.aruco.ArucoDetector(cv2.aruco.getPredefinedDictionary(getattr(cv2.aruco, dict_name)), params)
        self.tick = 0
        self.last = {}
        self.found = []

    def scan(self, gray, k, have):
        corners, ids, _ = self.detector.detectMarkers(gray)
        out = []
        if ids is None:
            return out
        for c, i in zip(corners, ids.flatten()):
            i = int(i)
            if i not in self.ids or i in have:
                continue
            pts = c.reshape(4, 2) / k
            have.add(i)
            out.append({"dict": self.name, "id": i, "pts": pts, "held": False,
                        "cx": float(pts[:, 0].mean()), "cy": float(pts[:, 1].mean())})
        return out

    def detect(self, frame):
        self.tick += 1
        h, w = frame.shape[:2]
        full = cv2.cvtColor(frame, cv2.COLOR_BGR2GRAY)
        k = min(1.0, WORK_W / w)
        small = full if k == 1.0 else cv2.resize(full, (int(w * k), int(h * k)), interpolation=cv2.INTER_AREA)
        have = set()
        found = self.scan(small, k, have)
        for img, kk in ((full, 1.0), (cv2.LUT(small, GAMMA), k)):
            if have >= self.ids:
                break
            found += self.scan(img, kk, have)
        for m in found:
            self.last[m["id"]] = (m, self.tick)
        for i, (m, t) in self.last.items():
            if i not in have and self.tick - t <= HOLD:
                found.append(dict(m, held=True))
        found.sort(key=lambda m: m["id"])
        self.found = found
        return found

    def region(self):
        if not self.ids <= set(self.last):
            return None
        pts = np.concatenate([self.last[i][0]["pts"] for i in sorted(self.ids)]).astype(np.float32)
        return cv2.convexHull(pts)



def camera_shift(old, cur):
    ids = [i for i in old if i in cur]
    if len(ids) < 3:
        return None
    src = np.concatenate([old[i] for i in ids]).astype(np.float32)
    dst = np.concatenate([cur[i] for i in ids]).astype(np.float32)
    move = float(np.median(np.linalg.norm(dst - src, axis=1)))
    if not ALIGN_PX <= move <= ALIGN_MAX:
        return None
    H, inl = cv2.findHomography(src, dst, cv2.RANSAC, ALIGN_RANSAC)
    if H is None or int(inl.sum()) < 12:
        return None
    return H


def move_marks(marks, H):
    return {i: cv2.perspectiveTransform(np.asarray(p, np.float32).reshape(-1, 1, 2), H).reshape(-1, 2)
            for i, p in marks.items()}

def inside(objs, roi):
    if roi is None:
        return objs
    return [o for o in objs if cv2.pointPolygonTest(roi, (float(o["cx"]), float(o["cy"])), False) >= 0]


def drop(objs, quads, grow=GROW):
    polys = []
    for q in quads:
        c = q.mean(axis=0)
        polys.append(((q - c) * grow + c).astype(np.float32))
    return [o for o in objs
            if not any(cv2.pointPolygonTest(p, (float(o["cx"]), float(o["cy"])), False) >= 0 for p in polys)]


def draw(img, found):
    for m in found:
        pts = m["pts"].astype(np.int32)
        color = (200, 150, 200) if m["held"] else (255, 0, 255)
        cv2.polylines(img, [pts], True, color, 3)
        cv2.circle(img, tuple(pts[0]), 6, (0, 255, 255), -1)
        cv2.putText(img, f"MA {m['id']}", (int(m["cx"]) - 30, int(m["cy"]) + 8), cv2.FONT_HERSHEY_SIMPLEX, 0.9,
                    color, 3)
    text = f"Ma: {len(found)} ({found[0]['dict']})" if found else "Ma: 0"
    cv2.putText(img, text, (12, img.shape[0] - 16), cv2.FONT_HERSHEY_SIMPLEX, 1.0, (255, 0, 255), 3)
    return img
