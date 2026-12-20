import pathlib
import sys

import cv2
import numpy as np

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[2] / "vision"))
from bg import Background
from shapes import add_faces, classify, face_rescue

fail = 0


def check(cond, msg):
    global fail
    if not cond:
        fail += 1
        print("  FAIL:", msg)


rng = np.random.default_rng(5)
empty = np.clip(np.full((720, 1280, 3), 38.0) + rng.normal(0, 2, (720, 1280, 3)), 0, 255).astype(np.uint8)
img = empty.copy()
top = np.array([[600, 300], [660, 265], [720, 300], [720, 370], [660, 405], [600, 370]], np.int32)
side = np.array([[720, 300], [745, 320], [745, 390], [685, 425], [660, 405], [720, 370]], np.int32)
cv2.fillPoly(img, [side], (150, 150, 150))
cv2.fillPoly(img, [top], (235, 235, 235))
flat = empty.copy()
cv2.fillPoly(flat, [top + [-300, 0]], (235, 235, 235))
for name, frame, want in (("nhin xien, thay mat ben", img, top), ("nhin thang, chi co mat tren", flat, top + [-300, 0])):
    b = Background()
    b.set_image(empty)
    objs, _ = b.detect(frame, 10.0, 0.7, 400)
    classify(objs, frame=frame)
    add_faces(objs, frame)
    check(len(objs) == 1, f"{name}: phai co 1 vat, thay {len(objs)}")
    if not objs:
        continue
    o = objs[0]
    tc = want.mean(axis=0)
    a_face = cv2.contourArea(np.asarray(o["face"], np.float32).reshape(-1, 2))
    a_top = cv2.contourArea(want.astype(np.float32))
    a_all = cv2.contourArea(np.asarray(o["hull"], np.float32).reshape(-1, 2))
    err = float(np.hypot(o["fx"] - tc[0], o["fy"] - tc[1]))
    print(f"{name}: hinh {o['shape']}, dien tich vien {a_face:.0f} (mat tren {a_top:.0f}, ca khoi {a_all:.0f}), tam lech {err:.1f} px")
    check(o["shape"] == "luc_giac", f"{name}: goi sai ten {o['shape']}")
    check(abs(a_face - a_top) < 0.15 * a_top, f"{name}: vien khong khop mat tren")
    check(err < 4, f"{name}: tam mat tren lech {err:.1f} px")
cyl = empty.copy()
for k in range(0, 41, 2):
    cx, cy = 900 + k // 2, 330 + k
    cv2.circle(cyl, (cx, cy), 50, (150, 150, 150), -1)
    cv2.circle(cyl, (cx - 18, cy + 8), 30, (228, 228, 228), -1)
cv2.circle(cyl, (900, 330), 50, (240, 240, 240), -1)
b = Background()
b.set_image(empty)
objs, _ = b.detect(cyl, 10.0, 0.7, 400)
classify(objs, frame=cyl)
add_faces(objs, cyl)
check(len(objs) == 1, f"tru tron: phai co 1 vat, thay {len(objs)}")
if objs:
    o = objs[0]
    err = float(np.hypot(o["fx"] - 900, o["fy"] - 330))
    r = float(np.sqrt(cv2.contourArea(np.asarray(o["face"], np.float32).reshape(-1, 2)) / np.pi))
    print(f"tru tron co mat ben hung den: hinh {o['shape']}, tam lech {err:.1f} px, ban kinh {r:.1f} (that 50)")
    check(o["shape"] == "tru_tron", f"tru tron goi sai ten {o['shape']}")
    check(err < 4 and abs(r - 50) < 5, "vien mat tren tru tron sai")
tri = empty.copy()
ttop = np.array([[300, 520], [400, 520], [350, 433]], np.int32)
d = np.array([45, 40], np.int32)
cv2.fillPoly(tri, [cv2.convexHull(np.concatenate([ttop, ttop + d]))], (150, 150, 150))
cv2.fillPoly(tri, [ttop], (235, 235, 235))
b = Background()
b.set_image(empty)
objs, _ = b.detect(tri, 10.0, 0.7, 400)
classify(objs, frame=tri)
before = objs[0]["shape"] if objs else "khong thay"
face_rescue(objs, tri)
add_faces(objs, tri)
check(len(objs) == 1, f"tam giac: phai co 1 vat, thay {len(objs)}")
if objs:
    o = objs[0]
    tc = ttop.mean(axis=0)
    err = float(np.hypot(o["fx"] - tc[0], o["fy"] - tc[1]))
    print(f"tam giac nhin xien: theo ca khoi '{before}', sau khi xet mat tren '{o['shape']}', tam lech {err:.1f} px")
    check(o["shape"] == "tam_giac", f"tam giac goi sai ten {o['shape']}")
    check(err < 5, "tam mat tren tam giac lech")
print("\nKET QUA:", f"{fail} LOI" if fail else "TAT CA DAT")
sys.exit(1 if fail else 0)
