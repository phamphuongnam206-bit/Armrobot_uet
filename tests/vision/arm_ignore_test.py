import pathlib
import sys

import cv2
import numpy as np

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[2] / "vision"))
from bg import Background

fail = 0


def check(cond, msg):
    global fail
    if not cond:
        fail += 1
        print("  FAIL:", msg)


rng = np.random.default_rng(10)
mat = np.clip(np.full((720, 1280, 3), 45.0) + rng.normal(0, 2, (720, 1280, 3)), 0, 255).astype(np.uint8)
empty = mat.copy()
cv2.fillPoly(empty, [np.array([[600, 650], [680, 650], [700, 250], [620, 250]], np.int32)], (215, 150, 163))
img = mat.copy()
cv2.fillPoly(img, [np.array([[600, 650], [680, 650], [900, 300], [840, 260]], np.int32)], (204, 137, 148))
cv2.circle(img, (300, 300), 45, (235, 235, 235), -1)
res = {}
for ig in (False, True):
    b = Background()
    b.set_image(empty)
    b.ignore_arm = ig
    res[ig] = b.detect(img, 10.0, 0.7, 400)[0]
    print(f"bo qua tay may = {ig}: {len(res[ig])} vat {[(round(o['cx']), round(o['cy'])) for o in res[ig]]}")
check(len(res[False]) >= 2, "khong bo qua thi tay may xoay phai sinh vat ma (de bai dung)")
check(len(res[True]) == 1 and abs(res[True][0]["cx"] - 300) < 5, "bo qua thi chi con vat trang that")
print("\nKET QUA:", f"{fail} LOI" if fail else "TAT CA DAT")
sys.exit(1 if fail else 0)
