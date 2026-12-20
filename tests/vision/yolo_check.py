import math
import pathlib
import sys
import tempfile
import time

import numpy as np

HERE = pathlib.Path(__file__).resolve().parent
ROOT = HERE.parents[1]
sys.path.insert(0, str(HERE))
sys.path.insert(0, str(ROOT / "vision"))
import synth
import train_yolo
from bg import Background
from dataset import Dataset
from shapes import classify
from yolo_seg import YoloSeg

KINDS = [
    {"tone": 0.62, "shadow": 0.72},
    {"color": (235, 235, 235), "shadow": 0.75, "texture": True},
    {"color": (40, 40, 200), "shadow": 0.72},
    {"color": (200, 90, 40), "shadow": 0.72},
    {},
]


def make(seed):
    kw = dict(KINDS[seed % len(KINDS)])
    scene_kw = {"texture": kw.pop("texture", False)}
    n = 0 if seed % 13 == 0 else 1 + seed % 5
    img, truth, _ = synth.scene(seed, n=n, **scene_kw, **kw)
    empty, _, _ = synth.scene(seed, shapes=[], **scene_kw)
    return img, truth, empty


def match(objs, truth):
    good = 0
    used = set()
    for tr in truth:
        o = min(objs, key=lambda o: math.hypot(o["cx"] - tr["center"][0], o["cy"] - tr["center"][1]), default=None)
        if o is not None and math.hypot(o["cx"] - tr["center"][0], o["cy"] - tr["center"][1]) < 25:
            used.add(id(o))
            good += o["shape"] == tr["shape"]
    return good, sum(1 for o in objs if id(o) not in used)


def main():
    n_train = int(sys.argv[1]) if len(sys.argv) > 1 else 160
    epochs = int(sys.argv[2]) if len(sys.argv) > 2 else 40
    tmp = pathlib.Path(tempfile.mkdtemp())
    data = Dataset(tmp / "data")
    auto_good = auto_n = 0
    for seed in range(1000, 1000 + n_train):
        img, truth, empty = make(seed)
        b = Background()
        b.set_image(empty)
        objs, _ = b.detect(img, 10.0, 0.7, 400)
        classify(objs)
        g, _ = match(objs, truth)
        auto_good += g
        auto_n += len(truth)
        data.add_frame(img, f"s{seed}", objs)
    print(f"Tu gan nhan {n_train} anh: dung {auto_good}/{auto_n} vat", flush=True)
    yaml, nt, nv = train_yolo.build(tmp / "data", tmp / "work" / "dataset")
    t0 = time.time()
    model_path = train_yolo.train(yaml, epochs, 640, 8, tmp / "work", "synthetic-check.pt")
    print(f"Huan luyen {epochs} vong tren {nt} anh: {(time.time() - t0) / 60:.1f} phut", flush=True)
    yolo = YoloSeg(model_path)
    good = n = extra = 0
    times = []
    for seed in range(5000, 5040):
        img, truth, _ = make(seed)
        t = time.time()
        objs, _ = yolo.detect(img)
        times.append(time.time() - t)
        g, e = match(objs, truth)
        good += g
        extra += e
        n += len(truth)
    print(f"YOLO-seg tren 40 anh moi: dung {good}/{n} vat, thua {extra}, "
          f"trung binh {1000 * float(np.median(times[3:])):.0f} ms/khung", flush=True)
    print(f"Model thu: {model_path}")


if __name__ == "__main__":
    main()
