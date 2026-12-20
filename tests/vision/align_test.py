import pathlib
import sys

import cv2
import numpy as np

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[2] / "vision"))
from bg import Background
from markers import Markers, camera_shift, inside

fail = 0


def check(cond, msg):
    global fail
    if not cond:
        fail += 1
        print("  FAIL:", msg)


rng = np.random.default_rng(8)
W, H = 1920, 1080
table = np.clip(np.full((H + 200, W + 200, 3), 45.0) + cv2.GaussianBlur(rng.normal(0, 25, (H + 200, W + 200, 3)), (0, 0), 6),
                0, 255).astype(np.uint8)
d = cv2.aruco.getPredefinedDictionary(cv2.aruco.DICT_4X4_50)
for k, (x, y) in enumerate([(400, 250), (400, 850), (1500, 850), (1500, 250)]):
    tile = np.full((160, 160), 255, np.uint8)
    tile[20:140, 20:140] = cv2.aruco.generateImageMarker(d, k, 120)
    table[y:y + 160, x:x + 160] = tile[..., None]


def view(world, dx=0.0, dy=0.0, ang=0.0):
    M = cv2.getRotationMatrix2D((W / 2 + 100, H / 2 + 100), ang, 1.0)
    M[:, 2] += [dx - 100, dy - 100]
    return cv2.warpAffine(world, M, (W, H), borderMode=cv2.BORDER_REPLICATE)


def marks(frame):
    m = Markers()
    m.detect(frame)
    return {i: v[0]["pts"] for i, v in m.last.items()}, m.region()


empty = view(table)
b = Background()
b.set_image(empty)
old, _ = marks(empty)
world = table.copy()
cv2.circle(world, (1000, 650), 50, (235, 235, 235), -1)
moved = view(world, 25, -18, 1.5)
cur, roi = marks(moved)
before = inside(b.detect(moved, 10.0, 0.7, 400, roi=roi)[0], roi)
Hm = camera_shift(old, cur)
check(Hm is not None, "camera doi ca 4 ma thi phai tinh duoc do doi")
if Hm is not None:
    b.warp(Hm)
after = inside(b.detect(moved, 10.0, 0.7, 400, roi=roi)[0], roi)
print(f"camera doi 25/-18 px, xoay 1,5 do: chua chinh {len(before)} vat, chinh nen theo 4 ma: {len(after)} vat")
check(len(before) > 1, "chua chinh thi phai thay nhieu vat ma (de bai dung)")
check(len(after) == 1, f"chinh xong chi con vat that, thay {len(after)}")
one = dict(old)
one[2] = one[2] + np.float32([60, 0])
check(camera_shift(old, one) is None, "chi 1 ma bi doi thi khong duoc coi la camera doi")
check(camera_shift(old, old) is None, "khong doi thi khong chinh")
print("chi 1 ma bi doi bang tay: khong chinh nen; dung yen: khong chinh")
print("\nKET QUA:", f"{fail} LOI" if fail else "TAT CA DAT")
sys.exit(1 if fail else 0)
