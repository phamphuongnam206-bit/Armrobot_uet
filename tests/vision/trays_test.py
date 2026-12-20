import pathlib
import sys

import cv2
import numpy as np

HERE = pathlib.Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parents[1] / "vision"))
from bg import Background
from shapes import add_faces, classify, face_rescue
from slots import TrayWatch, in_trays, not_tray, occupancy

fail = 0


def check(cond, msg):
    global fail
    if not cond:
        fail += 1
        print("  FAIL:", msg)


strip = cv2.imread(str(HERE / "data" / "tray_strip.png"))
h, w = strip.shape[:2]
rng = np.random.default_rng(11)
empty = np.clip(np.full((1080, 1920, 3), 42.0) + rng.normal(0, 2, (1080, 1920, 3)), 0, 255).astype(np.uint8)
mats = []
for (cx, cy, ang) in ((600, 330, 20.0), (1250, 700, -35.0)):
    big = np.zeros_like(empty)
    msk = np.zeros(empty.shape[:2], np.uint8)
    big[cy - h // 2:cy - h // 2 + h, cx - w // 2:cx - w // 2 + w] = strip
    msk[cy - h // 2 + 6:cy - h // 2 + h - 6, cx - w // 2 + 6:cx - w // 2 + w - 6] = 1
    M = cv2.getRotationMatrix2D((cx, cy), ang, 1.0)
    big = cv2.warpAffine(big, M, (1920, 1080))
    msk = cv2.warpAffine(msk, M, (1920, 1080), flags=cv2.INTER_NEAREST)
    empty[msk > 0] = big[msk > 0]
    mats.append(M)
watch = TrayWatch(sync=True)
trays = watch.update(empty, None, 15000)
print("tim khay:", [sorted(t["slots"]) for t in trays])
check(len(trays) == 2, f"phai thay 2 khay, thay {len(trays)}")
check(all(len(t["slots"]) == 5 for t in trays), "moi khay phai du 5 o")
slot_in = None
for t in trays:
    if "tru_tron" in t["slots"] and abs(t["slots"]["tru_tron"][0] - 600) < 400 and t["slots"]["tru_tron"][1] < 540:
        slot_in = t["slots"]["tru_tron"]
frame = empty.copy()
def cylinder(img, x, y):
    for k in range(0, 21, 2):
        cv2.circle(img, (x + k // 2, y + k), 30, (150, 150, 150), -1)
    cv2.circle(img, (x, y), 30, (238, 238, 238), -1)


if slot_in:
    cylinder(frame, int(slot_in[0]), int(slot_in[1]))
cylinder(frame, 1500, 250)
b = Background()
b.set_image(empty)
b.bright = True
objs = b.detect(frame, 10.0, 0.7, 400)[0]
trays = watch.update(frame, None, 15000)
objs = not_tray(objs, trays)
classify(objs, frame=frame)
face_rescue(objs, frame)
add_faces(objs, frame)
in_trays(objs, trays)
occupancy(objs, trays)
full = [t for t in trays if t["count"]]
print("khay co vat:", [(t["index"], t["count"], t["occupied"]) for t in trays])
check(len(full) == 1 and full[0]["occupied"] == ["tru_tron"], "khay co vat phai bao o tru tron co vat")
check(sum(1 for t in trays if t["count"] == 0) == 1, "khay con lai phai trong")
res = sorted((round(o["cx"]), o["in_tray"] is not None, o["slot"]) for o in objs)
print("vat:", res)
inside = [o for o in objs if o["in_tray"] is not None]
outside = [o for o in objs if o["in_tray"] is None]
check(len(inside) == 1 and inside[0]["slot"] == "tru_tron", "vat dat vao o tru tron phai duoc gan dung khay va o")
check(len(outside) == 1 and abs(outside[0]["cx"] - 1500) < 15, "vat ngoai khay phai la vat ngoai")
print("\nKET QUA:", f"{fail} LOI" if fail else "TAT CA DAT")
sys.exit(1 if fail else 0)
