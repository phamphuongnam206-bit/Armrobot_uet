import cv2
import numpy as np

from shapes import FAMILIES, SHAPES, fit


def pick_device():
    import torch
    return "mps" if torch.backends.mps.is_available() else "cpu"


class YoloSeg:
    def __init__(self, path, device=None):
        from ultralytics import YOLO
        self.model = YOLO(str(path))
        self.device = device or pick_device()
        self.names = self.model.names

    def detect(self, frame, conf=0.5, imgsz=640, min_area=400):
        res = self.model.predict(frame, imgsz=imgsz, conf=conf, device=self.device, verbose=False)[0]
        h, w = frame.shape[:2]
        filled = np.zeros((h, w), np.uint8)
        objs = []
        if res.masks is None:
            return objs, filled
        for poly, cls, cf in zip(res.masks.xy, res.boxes.cls.tolist(), res.boxes.conf.tolist()):
            if len(poly) < 3:
                continue
            hull = cv2.convexHull(np.asarray(poly, np.float32))
            m = cv2.moments(hull)
            if m["m00"] < min_area:
                continue
            ipts = np.round(hull).astype(np.int32)
            cv2.drawContours(filled, [ipts], -1, 255, -1)
            (_, _), (rw, rh), ang = cv2.minAreaRect(hull)
            shape = self.names[int(cls)]
            f = fit(hull)
            fam = "tron" if shape in ("tru_tron", "cau") else shape
            objs.append({
                "hull": hull,
                "cx": m["m10"] / m["m00"],
                "cy": m["m01"] / m["m00"],
                "area": m["m00"],
                "angle": ang,
                "size": max(rw, rh),
                "box": cv2.boundingRect(ipts),
                "shape": shape if shape in SHAPES else None,
                "score": float(cf),
                "rot": f[fam]["rot"] % FAMILIES[fam][1] if fam in f else 0.0,
                "diam": float(min(rw, rh)),
            })
        objs.sort(key=lambda o: (o["cy"], o["cx"]))
        return objs, filled
