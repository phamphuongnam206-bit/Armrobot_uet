import pathlib
import sys

import cv2
import numpy as np

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[2] / "vision"))
from bg import Background
from shapes import add_faces, classify, face_rescue
from track import Tracker

fail = 0


def check(cond, msg):
    global fail
    if not cond:
        fail += 1
        print("  FAIL:", msg)


rng = np.random.default_rng(6)
empty = np.clip(np.full((720, 1280, 3), 38.0) + rng.normal(0, 2, (720, 1280, 3)), 0, 255).astype(np.uint8)
hexa = np.array([[600, 300], [640, 277], [680, 300], [680, 346], [640, 369], [600, 346]], np.int32)


def scene(hand=None, show_hex=True, shift=(0, 0)):
    f = empty.copy()
    if show_hex:
        cv2.fillPoly(f, [hexa + shift], (240, 240, 240))
    if hand is not None:
        cv2.fillPoly(f, [hand], (140, 165, 205))
        if show_hex == "on_top":
            cv2.fillPoly(f, [hexa + shift], (240, 240, 240))
    return np.clip(f.astype(np.float32) + rng.normal(0, 2, f.shape), 0, 255).astype(np.uint8)


b = Background()
b.set_image(empty)
tr = Tracker()
t = 0.0


def run(frame):
    global t
    t += 0.1
    objs = b.detect(frame, 10.0, 0.7, 400)[0]
    classify(objs, frame=frame)
    face_rescue(objs, frame)
    objs = tr.update(objs, t)
    add_faces(objs, frame)
    return objs


out = []
for _ in range(36):
    out = run(scene())
hid = out[0]["id"] if out else None
check(out and out[0]["locked"] and out[0]["shape"] == "luc_giac", "luc giac phai duoc khoa")
hand = np.array([[420, 250], [610, 300], [620, 360], [430, 470], [380, 400]], np.int32)
res = []
for k in range(6):
    out = run(scene(hand, "on_top", (8 * k, 0)))
    res.append(out)
o = next((x for x in out if x["id"] == hid), None)
cx = 640 + 8 * 5
print(f"1) tay dinh vao luc giac da khoa: so {o['id'] if o else None}, tam mat tren ({o['fx']:.0f}, {o['fy']:.0f}), that ({cx}, 323)" if o else "1) mat vat")
check(o is not None and o["shape"] == "luc_giac", "dinh tay van phai giu so va ten")
check(o is not None and abs(o["fx"] - cx) < 8 and abs(o["fy"] - 323) < 8, "tam phai theo luc giac, khong theo tay")
cover = np.array([[560, 240], [740, 240], [740, 420], [560, 420]], np.int32)
for _ in range(4):
    out = run(scene(cover, False, (40, 0)))
o = next((x for x in out if x["id"] == hid), None)
print(f"2) tay che kin: so {o['id'] if o else None}, giu o ({o['fx']:.0f}, {o['fy']:.0f}), held = {o['held']}" if o else "2) mat vat")
check(o is not None and o["held"] and abs(o["fx"] - cx) < 10, "che kin thi giu vi tri cu")
print("\nKET QUA:", f"{fail} LOI" if fail else "TAT CA DAT")
sys.exit(1 if fail else 0)
