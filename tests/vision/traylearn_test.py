import pathlib
import sys

import cv2
import numpy as np

HERE = pathlib.Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parents[1] / "vision"))
from bg import Background
from shapes import add_faces, classify, face_rescue
from slots import TrayLearner, TrayWatch, in_trays, not_tray, occupancy

fail = 0


def check(cond, msg):
    global fail
    if not cond:
        fail += 1
        print("  FAIL:", msg)


rng = np.random.default_rng(12)
empty = np.clip(np.full((1080, 1920, 3), 42.0) + rng.normal(0, 2, (1080, 1920, 3)), 0, 255).astype(np.uint8)
strip = cv2.imread(str(HERE / "data" / "tray_strip.png"))
h, w = strip.shape[:2]
with_tray = empty.copy()
with_tray[400:400 + h, 600:600 + w] = strip


def noisy(img):
    return np.clip(img.astype(np.float32) + rng.normal(0, 2, img.shape), 0, 255).astype(np.uint8)


b = Background()
b.set_image(empty)
b.bright = True
watch, learn = TrayWatch(sync=True), TrayLearner()
t = 0.0


def run(frame):
    global t
    t += 0.1
    objs = b.detect(frame, 10.0, 0.7, 400)[0]
    trays = watch.update(frame, None, 15000, t)
    learned = learn.update(frame, b, trays, None, 15000, t, watch=watch)
    objs = not_tray(objs, trays)
    classify(objs, frame=frame)
    face_rescue(objs, frame)
    add_faces(objs, frame)
    in_trays(objs, trays)
    occupancy(objs, trays)
    return objs, trays, learned


n_learn = 0
for _ in range(40):
    _, trays, k = run(noisy(with_tray))
    n_learn += k
print(f"0) chua xac nhan khay rong, dung yen 4 s: hoc khay vao nen {n_learn} lan, trang thai o {sorted(set(trays[0]['slot_state'].values()))}")
check(n_learn == 0, "chua xac nhan thi khong duoc hoc khay vao nen")
check(set(trays[0]["slot_state"].values()) == {"unknown"}, "chua xac nhan thi o phai la unknown, khong phai empty")
watch.confirm()
for _ in range(40):
    _, trays, k = run(noisy(with_tray))
    n_learn += k
m = np.zeros(empty.shape[:2], bool)
m[400:400 + h, 600:600 + w] = True
d = float(np.abs(b.acc[m] - with_tray.astype(np.float32)[m]).mean())
print(f"1) xac nhan khay rong, dung yen 4 s: hoc khay vao nen {n_learn} lan, lech nen trong vung khay {d:.1f}")
check(n_learn == 1 and d < 5, "khay dung yen phai duoc hoc vao nen")
slot = trays[0]["slots"].get("tru_tron") if trays else None
check(slot is not None, "phai thay o tru tron")
frame = with_tray.copy()
if slot:
    x, y = int(slot[0]), int(slot[1])
    for k in range(0, 21, 2):
        cv2.circle(frame, (x + k // 2, y + k), 30, (130, 130, 130), -1)
    cv2.circle(frame, (x, y), 30, (195, 195, 195), -1)
for _ in range(45):
    objs, trays, _ = run(noisy(frame))
print("2) tha vat vao o tru tron, de yen 4,5 s:", [(o.get("shape"), o["in_tray"], o["slot"]) for o in objs], "| khay:",
      [(tr["count"], tr["occupied"]) for tr in trays])
check(any(o["in_tray"] == 0 and o["slot"] == "tru_tron" for o in objs), "vat trong o phai duoc tach va gan dung o")
check(trays and trays[0]["count"] == 1, "khay phai bao co 1 vat")
n_ghost = 0
for _ in range(45):
    _, trays, k = run(noisy(empty))
    n_ghost += k
d2 = float(np.abs(b.acc[m] - empty.astype(np.float32)[m]).mean())
print(f"3) nhac khay di 4,5 s: xoa khay ma {n_ghost} lan, lech nen cho cu {d2:.1f}")
check(n_ghost >= 1 and d2 < 5, "nhac khay di thi phai xoa khay ma khoi nen")
b.set_image(empty)
learn = TrayLearner()
watch = TrayWatch(sync=True)
run(noisy(with_tray))
watch.confirm()
for _ in range(40):
    run(noisy(with_tray))
M = cv2.getRotationMatrix2D((600 + w / 2, 400 + h / 2), 25, 1.0)
turned = empty.copy()
big = np.zeros_like(empty)
big[400:400 + h, 600:600 + w] = strip
msk = np.zeros(empty.shape[:2], np.uint8)
msk[404:400 + h - 4, 604:600 + w - 4] = 1
big = cv2.warpAffine(big, M, (1920, 1080))
msk = cv2.warpAffine(msk, M, (1920, 1080), flags=cv2.INTER_NEAREST)
turned[msk > 0] = big[msk > 0]
for _ in range(45):
    objs, trays, _ = run(noisy(turned))
old_only = m & (msk == 0)
d3 = float(np.abs(b.acc[old_only] - empty.astype(np.float32)[old_only]).mean())
print(f"4) xoay khay 25 do tai cho: vat ma {len(objs)}, nen o cho cu ngoai khay moi lech {d3:.1f}")
check(len(objs) == 0 and d3 < 6, "xoay khay thi cho cu phai duoc xoa, khong con vat ma")
print("\nKET QUA:", f"{fail} LOI" if fail else "TAT CA DAT")
sys.exit(1 if fail else 0)
