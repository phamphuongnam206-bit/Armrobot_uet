import math
import pathlib
import sys

import numpy as np

HERE = pathlib.Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
sys.path.insert(0, str(HERE.parents[1] / "vision"))
import synth
from bg import Background
from shapes import classify
from tray import split_tray

fail = 0
THR = float(sys.argv[1]) if len(sys.argv) > 1 else 10.0


def check(cond, msg):
    global fail
    if not cond:
        fail += 1
        print("  FAIL:", msg)


def run(title, thr=THR, shadow=0.7, seeds=8, obj=None, **scene_kw):
    obj = obj or {}
    good = n = extra = 0
    for seed in range(seeds):
        empty, _, _ = synth.scene(600 + seed, shapes=[], **scene_kw)
        img, truth, _ = synth.scene(600 + seed, n=1 + seed % 5, **scene_kw, **obj)
        b = Background()
        b.set_image(empty)
        objs, _ = b.detect(img, thr, shadow, 400)
        _, objs = split_tray(objs, 15000)
        classify(objs)
        used = set()
        for tr in truth:
            n += 1
            o = min(objs, key=lambda o: math.hypot(o["cx"] - tr["center"][0], o["cy"] - tr["center"][1]), default=None)
            if o is not None and math.hypot(o["cx"] - tr["center"][0], o["cy"] - tr["center"][1]) < 25:
                used.add(id(o))
                good += o["shape"] == tr["shape"]
        extra += sum(1 for o in objs if id(o) not in used)
    print(f"{title}: dung {good}/{n}, vung thua {extra}")
    check(good == n and extra == 0, f"{title}: dung {good}/{n}, thua {extra}")


run("vat xam tren giay trang, co bong do", obj={"tone": 0.62, "shadow": 0.72})
run("vat xam, co khay den nam san trong nen", tray="khit", obj={"tone": 0.62, "shadow": 0.72})
run("vat do tren giay trang", obj={"color": (40, 40, 200), "shadow": 0.72})
run("vat xanh duong tren giay trang", obj={"color": (200, 90, 40), "shadow": 0.72})
run("vat trang tren nen van go", texture=True, obj={"color": (235, 235, 235), "shadow": 0.75})
run("camera tu tang sang 6%", obj={"tone": 0.62, "shadow": 0.72, "gain": 1.06})

empty, _, _ = synth.scene(700, shapes=[])
again, _, _ = synth.scene(701, shapes=[])
b = Background()
b.set_image(empty)
objs, _ = b.detect(again, THR, 0.7, 400)
check(len(objs) == 0, f"nen trong ma van thay {len(objs)} vat")
print(f"nen trong (nhieu khac lan hoc): {len(objs)} vat")


wood, _, _ = synth.scene(740, shapes=[], texture=True)
again_wood, _, _ = synth.scene(741, shapes=[], texture=True)
b = Background()
b.set_image(wood)
for dx, dy in ((2, 0), (0, 2), (1, 1), (-2, 1)):
    moved = np.roll(np.roll(again_wood, dy, axis=0), dx, axis=1)
    objs, _ = b.detect(moved, THR, 0.7, 400)
    check(len(objs) == 0, f"nen van go lech ({dx},{dy}) px ma thay {len(objs)} vat")
    check(b.changed < 0.05 and not b.moved, f"lech ({dx},{dy}) px: khac nen {b.changed * 100:.0f}%, khop van {b.match}")
print(f"nen van go, camera rung lech 1-2 px: 0 vat, khac nen toi da {b.changed * 100:.1f}%")
img, truth, _ = synth.scene(742, n=4, texture=True, color=(235, 235, 235), shadow=0.75)
objs, _ = b.detect(np.roll(img, 2, axis=1), THR, 0.7, 400)
classify(objs)
check(len(objs) == len(truth) and all(o["shape"] for o in objs), f"vat tren nen go khi lech 2 px: {len(objs)}/{len(truth)}")
check(not b.moved, f"co vat tren nen go ma bao camera bi doi (khop van {b.match:.2f})")
print(f"4 vat tren nen go, lech 2 px: thay {len(objs)}/{len(truth)}, khop van {b.match:.2f}, khong bao doi camera")
for dx in (15, 40):
    b.score(np.roll(again_wood, dx, axis=1), THR, 0.7)
    check(b.moved, f"nen go, camera doi {dx} px ma khong bao (khac nen {b.changed * 100:.0f}%, khop van {b.match})")
print(f"nen go, camera dich 40 px: khop van {b.match:.2f} -> bao camera bi doi")
pb = Background()
pb.set_image(synth.scene(744, shapes=[])[0])
pb.score(synth.scene(745, n=3, tone=0.62, shadow=0.72)[0], THR, 0.7)
check(not pb.moved, f"nen giay trang co vat ma bao doi camera (khac nen {pb.changed * 100:.0f}%, khop van {pb.match})")
print(f"nen giay trang co 3 vat: khop van {pb.match:.2f}, khac nen {pb.changed * 100:.1f}%")
pb.score(np.roll(np.roll(synth.scene(746, shapes=[])[0], 40, axis=1), 25, axis=0), THR, 0.7)
check(pb.moved, f"nen giay trang, camera dich 40 px ma khong bao (khac nen {pb.changed * 100:.0f}%, khop van {pb.match})")
print(f"nen giay trang: co vat thi khong bao; camera dich cheo 40/25 px thi bao (khop van {pb.match:.2f})")


def drift(adapt, frames=120):
    rng = np.random.default_rng(9)
    base, truth, _ = synth.scene(760, n=3, tone=0.62, shadow=0.72)
    empty, _, _ = synth.scene(760, shapes=[])
    b = Background()
    b.set_image(empty)
    xx = np.linspace(0, 1, base.shape[1])[None, :, None]
    objs = []
    for k in range(frames):
        t = k / (frames - 1)
        field = 1.0 - 0.4 * t + 0.5 * t * xx
        frame = np.clip(base.astype(np.float32) * field + rng.normal(0, 3, base.shape), 0, 255).astype(np.uint8)
        objs, _ = b.detect(frame, THR, 0.7, 400, adapt)
    classify(objs)
    good = sum(1 for tr in truth if any(math.hypot(o["cx"] - tr["center"][0], o["cy"] - tr["center"][1]) < 25
                                        and o["shape"] == tr["shape"] for o in objs))
    return good, len(objs) - good, len(truth)


g0, e0, n0 = drift(False)
g1, e1, n1 = drift(True)
print(f"anh sang doi dan khong deu (trai -40%, phai +10%), 3 vat nam yen 120 khung: "
      f"khong thich nghi dung {g0}/{n0} thua {e0}; co thich nghi dung {g1}/{n1} thua {e1}")
check(g1 == n1 and e1 == 0, f"co thich nghi: dung {g1}/{n1}, thua {e1}")


import time
import cv2

good = n = extra = 0
times = []
for seed in range(8):
    up = lambda im: cv2.resize(im, (1920, 1080), interpolation=cv2.INTER_CUBIC)
    empty = up(synth.scene(780 + seed, shapes=[])[0])
    img, truth, _ = synth.scene(780 + seed, n=1 + seed % 5, tone=0.62, shadow=0.72)
    img = up(img)
    b = Background()
    b.set_image(empty)
    t0 = time.time()
    objs, _ = b.detect(img, THR, 0.7, 400 * 2.25)
    times.append(time.time() - t0)
    classify(objs, sphere_min_px=70 * 1.5)
    for tr in truth:
        n += 1
        cx, cy = tr["center"][0] * 1.5, tr["center"][1] * 1.5
        o = min(objs, key=lambda o: math.hypot(o["cx"] - cx, o["cy"] - cy), default=None)
        good += o is not None and math.hypot(o["cx"] - cx, o["cy"] - cy) < 30 and o["shape"] == tr["shape"]
    extra += max(0, len(objs) - len(truth))
check(good == n and extra == 0, f"anh 1920x1080: dung {good}/{n}, thua {extra}")
print(f"anh 1920x1080 (so nen o 1/3): dung {good}/{n}, thua {extra}, tach vat khoang {1000 * sorted(times)[len(times) // 2]:.0f} ms/khung")

from app import reuse_fits

still, still_truth, _ = synth.scene(770, n=4, tone=0.62, shadow=0.72)
b = Background()
b.set_image(synth.scene(770, shapes=[])[0])
rng = np.random.default_rng(1)
prev = []
reused = 0
names = None
for k in range(6):
    f = np.clip(still.astype(np.int16) + rng.normal(0, 2, still.shape), 0, 255).astype(np.uint8)
    objs, _ = b.detect(f, THR, 0.7, 400)
    reuse_fits(objs, prev)
    reused += sum(1 for o in objs if "_fits" in o) if k else 0
    classify(objs)
    if k == 0:
        names = sorted(o["shape"] for o in objs)
    check(sorted(o["shape"] for o in objs) == names, f"dung lai ket qua khop mau lam doi ten o khung {k}")
    prev = objs
check(reused >= 4 * 5 - 2, f"vat dung yen ma chi dung lai {reused}/20 lan")
print(f"vat dung yen 6 khung: dung lai ket qua khop mau {reused}/20 lan, ten khong doi")


class Clock:
    t = 0.0

    def __call__(self):
        return self.t


clk = Clock()
b = Background(learn_s=10.0, samples=20, clock=clk)
hand, _, _ = synth.scene(711, shapes=["cau", "cau"], tone=0.5)
ready_at = None
for k in range(40):
    clk.t = k * 0.5
    frame = hand if k in (3, 4, 9) else synth.scene(710 + k, shapes=[])[0]
    if b.feed(frame) and ready_at is None:
        ready_at = clk.t
check(ready_at == 10.0, f"hoc nen xong luc {ready_at} s, can 10 s")
check(abs(b.left()) < 1e-9, "con thoi gian hoc sau khi xong")
test, truth, _ = synth.scene(720, n=3, tone=0.62, shadow=0.72)
objs, _ = b.detect(test, THR, 0.7, 400)
classify(objs)
check(len(objs) == len(truth), f"hoc nen co tay luot qua 3/20 khung: thay {len(objs)} vat, can {len(truth)}")
print(f"hoc nen 10 s (3 khung co tay luot qua): xong luc {ready_at} s, sau do thay {len(objs)}/{len(truth)} vat")

b2 = Background(learn_s=10.0, clock=clk)
clk.t = 0.0
b2.feed(synth.scene(730, shapes=[])[0])
clk.t = 4.0
check(abs(b2.left() - 6.0) < 1e-6, f"dem nguoc sai: con {b2.left()} s")
small = np.zeros((360, 640, 3), np.uint8)
b.feed(small)
check(not b.ready, "doi co anh (doi camera) phai hoc lai nen")
print("doi co anh thi tu hoc lai, dem nguoc dung")
print("\nKET QUA:", f"{fail} LOI" if fail else "TAT CA DAT")
sys.exit(1 if fail else 0)
