import pathlib
import sys

import numpy as np

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[2] / "vision"))
from bg import Background

fail = 0


def check(cond, msg):
    global fail
    if not cond:
        fail += 1
        print("  FAIL:", msg)


rng = np.random.default_rng(3)
empty = np.clip(np.full((720, 1280, 3), 38.0) + rng.normal(0, 2, (720, 1280, 3)), 0, 255).astype(np.uint8)
img = empty.copy()
img[300:400, 500:600] = 225
img[300:420, 600:700] = (img[300:420, 600:700] * 0.35).astype(np.uint8)
res = {}
for bright in (False, True):
    b = Background()
    b.set_image(empty)
    b.bright = bright
    objs, _ = b.detect(img, 10.0, 0.7, 400)
    res[bright] = objs
    w = [o["hull"][:, 0, 0].max() - o["hull"][:, 0, 0].min() for o in objs] if objs else []
    print(f"vat sang hon nen = {bright}: {len(objs)} vat, rong {w} px (vat that 100 px, bong 100 px ben phai)")
check(len(res[True]) == 1, "phai con dung 1 vat")
wt = res[True][0]["hull"][:, 0, 0]
check(wt.max() - wt.min() < 115, "bat tuy chon thi phai bo bong")
wf = res[False][0]["hull"][:, 0, 0] if res[False] else wt
check(wf.max() - wf.min() > wt.max() - wt.min(), "tat tuy chon thi bong van tinh vao vat (dung nhu cu)")
print("\nKET QUA:", f"{fail} LOI" if fail else "TAT CA DAT")
sys.exit(1 if fail else 0)
