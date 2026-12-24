import math
import pathlib
import sys

import cv2
import numpy as np

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
from scene3d import Camera, load, solve, turn
from camera import SQUARE

fail = 0


def check(cond, msg):
    global fail
    if not cond:
        fail += 1
        print("  FAIL:", msg)


rng = np.random.default_rng(3)
MARKS = {1: (-250.0, -140.0, 0.05), 2: (180.0, -150.0, -0.1), 3: (-240.0, 150.0, 0.2), 4: (190.0, 145.0, 3.0)}

print("== 1. chieu len anh roi chieu nguoc lai")
worst = 0.0
for _ in range(20):
    cam = Camera()
    cam.set(*rng.uniform(-0.06, 0.06, 2), rng.uniform(580, 700))
    z = rng.uniform(0, 60)
    p = rng.uniform((-260, -150), (260, 150), (50, 2))
    worst = max(worst, np.abs(cam.lift(cam.project(p, z), z) - p).max())
check(worst < 1e-3, f"lech {worst:.2e} mm")

print("== 2. giai vi tri camera tu 4 ma, nhieu 0.3 px")
for k in range(6):
    real = Camera()
    real.set(*rng.uniform(-0.05, 0.05, 2), rng.uniform(610, 670))
    quads = {i: real.project(SQUARE @ turn(a).T + [x, y], 0.0) + rng.normal(0, 0.3, (4, 2)) for i, (x, y, a) in MARKS.items()}
    cam = Camera()
    cam.fit(quads)
    p = rng.uniform((-220, -120), (170, 120), (40, 2))
    for z in (0.0, 50.0):
        q = real.project(p, z)
        a, b = real.table(p) if real.base is not None else p, cam.lift(q, z)
        o, t = np.array(MARKS[1][:2]), math.atan2(MARKS[2][1] - MARKS[1][1], MARKS[2][0] - MARKS[1][0])
        d = np.linalg.norm(cam.table(b) - (p - o) @ turn(t), axis=1)
        check(d.max() < 4.5, f"lan {k} z {z}: lech {d.max():.2f} mm")
    check(cam.err < 1.0, f"lan {k}: sai so ma {cam.err:.2f} px")
    check(abs(cam.height - real.height) < 25, f"lan {k}: cao {cam.height:.0f}, dung {real.height:.0f}")

print("== 3. he toa do ban: goc o ma 1, truc x ve phia ma 2")
cam = Camera()
quads = {i: cam.project(SQUARE @ turn(a).T + [x, y], 0.0) for i, (x, y, a) in MARKS.items()}
cam.fit(quads)
a, b = cam.table(cam.mark_xy[1][:2]), cam.table(cam.mark_xy[2][:2])
check(np.abs(a).max() < 1e-6, f"ma 1 {a}")
check(abs(b[1]) < 1e-6 and b[0] > 400, f"ma 2 {b}")
check(cam.table(cam.mark_xy[3][:2])[1] > 250, "ma 3 phai o phia tren")

print("== 4. anh that")
img = load("2026-12-20_nen_trong.png")
mk, found, cam = solve(img)
check(len(found) == 4 and cam.ready, "phai thay du 4 ma")
check(cam.err < 1.2, f"sai so {cam.err:.2f} px")
check(600 < cam.height < 680, f"cao {cam.height:.0f} mm")
gray = cv2.cvtColor(img, cv2.COLOR_BGR2GRAY)
v = cam.version
for _ in range(2):
    cam.update(found, gray)
check(cam.version == v + 1, "3 khung dau phai giai lai dung 1 lan nua")
for _ in range(40):
    cam.update(found, gray)
n = cam.version
for _ in range(20):
    cam.update(found, gray)
check(cam.version == n, "du 30 khung ma van giai lai")
moved = [dict(m, pts=np.asarray(m["pts"]) + (6.0 if m["id"] == found[0]["id"] else 0.0)) for m in found]
cam.update(moved, gray)
check(cam.version > n, "ma bi xe dich thi phai giai lai")
held = [dict(m, held=True) for m in found]
n = cam.version
cam.update(held, gray)
check(cam.version == n, "ma dang bi che (giu vi tri cu) khong duoc lam doi ket qua")

print()
print("KET QUA:", f"{fail} LOI" if fail else "TAT CA DAT")
sys.exit(1 if fail else 0)
