import json
import time

import cv2
import numpy as np

from shapes import SHAPES, classify

NEAR_PX = 6
REF_W = 1280


class Dataset:
    def __init__(self, root):
        self.root = root
        self.images = root / "images"
        self.labels = root / "labels"
        self.path = root / "samples.json"
        self.samples = []
        self.empty = []
        if self.path.exists():
            try:
                data = json.loads(self.path.read_text(encoding="utf-8"))
            except ValueError:
                data = []
            if isinstance(data, dict):
                self.samples = data.get("samples", [])
                self.empty = data.get("empty", [])
            else:
                self.samples = data

    def save(self):
        self.root.mkdir(parents=True, exist_ok=True)
        data = {"samples": self.samples, "empty": self.empty}
        self.path.write_text(json.dumps(data, ensure_ascii=False), encoding="utf-8")
        (self.root / "classes.txt").write_text("\n".join(SHAPES) + "\n", encoding="utf-8")

    def frames(self):
        return sorted({s["frame"] for s in self.samples} | set(self.empty))

    def write_label(self, frame_id):
        rows = [s for s in self.samples if s["frame"] == frame_id]
        path = self.labels / f"{frame_id}.txt"
        if not rows and frame_id not in self.empty:
            path.unlink(missing_ok=True)
            (self.images / f"{frame_id}.jpg").unlink(missing_ok=True)
            return
        self.labels.mkdir(parents=True, exist_ok=True)
        lines = []
        for s in rows:
            w, h = s["size"]
            pts = np.array(s["hull"], np.float32).reshape(-1, 2)
            xy = " ".join(f"{min(max(x / w, 0.0), 1.0):.6f} {min(max(y / h, 0.0), 1.0):.6f}" for x, y in pts)
            lines.append(f"{SHAPES.index(s['shape'])} {xy}")
        path.write_text("".join(line + "\n" for line in lines), encoding="utf-8")

    def store_image(self, frame, frame_id):
        self.images.mkdir(parents=True, exist_ok=True)
        img_path = self.images / f"{frame_id}.jpg"
        if not img_path.exists():
            cv2.imwrite(str(img_path), frame, [cv2.IMWRITE_JPEG_QUALITY, 95])

    def drop_near(self, frame_id, cx, cy):
        before = len(self.samples)
        self.samples = [s for s in self.samples
                        if not (s["frame"] == frame_id and abs(s["cx"] - cx) < NEAR_PX and abs(s["cy"] - cy) < NEAR_PX)]
        return before - len(self.samples)

    def record(self, frame, frame_id, obj, shape):
        h, w = frame.shape[:2]
        self.drop_near(frame_id, obj["cx"], obj["cy"])
        self.samples.append({
            "frame": frame_id,
            "shape": shape,
            "hull": np.round(obj["hull"].reshape(-1, 2), 1).tolist(),
            "cx": round(float(obj["cx"]), 1),
            "cy": round(float(obj["cy"]), 1),
            "diam": round(float(obj.get("diam", 0.0)), 1),
            "size": [w, h],
            "time": time.strftime("%Y-%m-%d %H:%M:%S"),
        })
        if frame_id in self.empty:
            self.empty.remove(frame_id)

    def add(self, frame, frame_id, obj, shape):
        self.store_image(frame, frame_id)
        self.record(frame, frame_id, obj, shape)
        self.write_label(frame_id)
        self.save()

    def add_frame(self, frame, frame_id, objs):
        self.store_image(frame, frame_id)
        kept = [o for o in objs if o.get("shape")]
        for o in kept:
            self.record(frame, frame_id, o, o["shape"])
        if not kept and not any(s["frame"] == frame_id for s in self.samples) and frame_id not in self.empty:
            self.empty.append(frame_id)
        self.write_label(frame_id)
        self.save()
        return len(kept), len(objs) - len(kept)

    def remove_at(self, frame_id, x, y):
        before = len(self.samples)
        self.samples = [s for s in self.samples
                        if not (s["frame"] == frame_id and cv2.pointPolygonTest(
                            np.array(s["hull"], np.float32).reshape(-1, 1, 2), (float(x), float(y)), True) >= -NEAR_PX)]
        n = before - len(self.samples)
        if n:
            if not any(s["frame"] == frame_id for s in self.samples) and frame_id not in self.empty:
                self.empty.append(frame_id)
            self.write_label(frame_id)
            self.save()
        return n

    def undo(self):
        if not self.samples:
            return None
        s = self.samples.pop()
        self.write_label(s["frame"])
        self.save()
        return s

    def counts(self):
        out = {k: sum(1 for s in self.samples if s["shape"] == k) for k in SHAPES}
        out["images"] = len(self.frames())
        return out

    def marks(self, frame_id):
        return [(np.array(s["hull"], np.float32), s["shape"]) for s in self.samples if s["frame"] == frame_id]

    def evaluate(self, sphere_min_px, split_px):
        wrong = []
        frames = sorted({s["frame"] for s in self.samples})
        for f in frames:
            rows = [s for s in self.samples if s["frame"] == f]
            objs = [{"hull": np.array(s["hull"], np.float32)} for s in rows]
            k = rows[0].get("size", [REF_W])[0] / REF_W
            classify(objs, sphere_min_px * k, split_px and split_px * k)
            for s, o in zip(rows, objs):
                if o["shape"] != s["shape"]:
                    wrong.append({"frame": f, "shape": s["shape"], "got": o["shape"]})
        return {"total": len(self.samples), "correct": len(self.samples) - len(wrong), "wrong": wrong}
