import pathlib
import sys

import cv2
import numpy as np

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[2] / "vision"))
from bg import Background
from markers import Markers, inside

fail = 0


def check(cond, msg):
    global fail
    if not cond:
        fail += 1
        print("  FAIL:", msg)


rng = np.random.default_rng(4)
empty = np.clip(np.full((1080, 1920, 3), 40.0) + rng.normal(0, 2, (1080, 1920, 3)), 0, 255).astype(np.uint8)
d = cv2.aruco.getPredefinedDictionary(cv2.aruco.DICT_4X4_50)
for k, (x, y) in enumerate([(300, 150), (300, 800), (1300, 800), (1300, 150)]):
    tile = np.full((160, 160), 255, np.uint8)
    tile[20:140, 20:140] = cv2.aruco.generateImageMarker(d, k, 120)
    empty[y:y + 160, x:x + 160] = tile[..., None]
img = empty.copy()
cv2.rectangle(img, (800, 500), (900, 600), (230, 230, 230), -1)
cv2.rectangle(img, (1700, 500), (1800, 600), (230, 230, 230), -1)
m = Markers()
m.detect(img)
roi = m.region()
check(roi is not None, "du 4 ma thi phai co vung lam viec")
b = Background()
b.set_image(empty)
all_objs = b.detect(img, 10.0, 0.7, 400)[0]
in_objs = inside(b.detect(img, 10.0, 0.7, 400, roi=roi)[0], roi)
print(f"ca khung: {len(all_objs)} vat | trong 4 ma: {[(round(o['cx']), round(o['cy'])) for o in in_objs]}")
check(len(all_objs) == 2, "ca khung phai thay 2 vat")
check(len(in_objs) == 1 and abs(in_objs[0]["cx"] - 850) < 5, "chi duoc giu vat trong 4 ma")
m2 = Markers()
m2.detect(empty[:, :1200])
check(m2.region() is None, "thieu ma thi khong gioi han vung")
print("\nKET QUA:", f"{fail} LOI" if fail else "TAT CA DAT")
sys.exit(1 if fail else 0)
