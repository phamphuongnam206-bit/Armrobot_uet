import math
import pathlib
import sys

HERE = pathlib.Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
sys.path.insert(0, str(HERE.parents[1] / "vision"))
import numpy as np
import synth
from seg import find_objects
from shapes import classify, split_from_samples

fail = 0


def check(cond, msg):
    global fail
    if not cond:
        fail += 1
        print("  FAIL:", msg)


def run(title, scale=1.0, max_err=0, thr=0.6, **kw):
    old = dict(synth.RADIUS)
    synth.RADIUS.update({k: v * scale for k, v in old.items()})
    n = err = 0
    for seed in range(20):
        img, truth, _ = synth.scene(200 + seed, n=1 + seed % 5, **kw)
        objs, _ = find_objects(img, thr, int(400 * scale * scale))
        classify(objs, sphere_min_px=70 * scale)
        check(len(objs) == len(truth), f"{title} anh {seed}: thay {len(objs)} vat, can {len(truth)}")
        for tr in truth:
            n += 1
            o = min(objs, key=lambda o: math.hypot(o["cx"] - tr["center"][0], o["cy"] - tr["center"][1]), default=None)
            if o is None or o["shape"] != tr["shape"]:
                err += 1
                print(f"   {title}: {tr['shape']} -> {o and o['shape']}")
    synth.RADIUS.update(old)
    print(f"{title}: dung {n - err}/{n}")
    check(err <= max_err, f"{title}: sai {err} vat")


run("binh thuong")
run("thay mat ben nhieu", beta=0.09)
run("nhin thang tu tren", beta=0.0)
run("toi va nhieu", light=0.55, noise=8)
run("vat nho 0.6 lan", scale=0.6, max_err=1)
run("vat mau xam, nguong 0.8", thr=0.8, tone=0.62)
run("xam, thay mat ben nhieu", thr=0.8, tone=0.62, beta=0.09)
run("xam, toi va nhieu", thr=0.8, tone=0.62, light=0.55, noise=8)
run("xam nhat (0.7 lan nen)", thr=0.8, tone=0.7)
run("xam, vat nho 0.6 lan", thr=0.8, tone=0.62, scale=0.6, max_err=1)
check(split_from_samples([{"shape": "tru_tron", "diam": 50}, {"shape": "cau", "diam": 90}]) == 70, "nguong cau tu mau sai")
check(split_from_samples([{"shape": "tru_tron", "diam": 50}]) is None, "thieu mau cau van ra nguong")
img, truth, _ = synth.scene(7, shapes=["tru_tron", "cau"])
objs, _ = find_objects(img, 0.6, 400)
classify(objs, split_px=200)
check(all(o["shape"] == "tru_tron" for o in objs), "nguong tu mau khong duoc dung")
for pts in ([[0, 0], [100, 10], [140, 60], [60, 95], [10, 50]], [[0, 0], [120, 0], [130, 25], [10, 40]]):
    blob = [{"hull": np.array(pts, np.float32)}]
    classify(blob)
    check(blob[0]["shape"] is None, f"vung meo {pts} van bi goi la {blob[0]['shape']}")
print("\nKET QUA:", f"{fail} LOI" if fail else "TAT CA DAT")
sys.exit(1 if fail else 0)
