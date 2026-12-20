import math
import pathlib
import sys

import cv2
import numpy as np

ROOT = pathlib.Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "vision"))
from seg import find_objects

fail = 0


def check(cond, msg):
    global fail
    if not cond:
        fail += 1
        print("  FAIL:", msg)


def poly(cx, cy, r, n, rot):
    return np.array([[cx + r * math.cos(rot + 2 * math.pi * k / n), cy + r * math.sin(rot + 2 * math.pi * k / n)]
                     for k in range(n)], np.int32)


def scene(seed=0, light=1.0):
    rng = np.random.default_rng(seed)
    h, w = 720, 1280
    yy, xx = np.mgrid[0:h, 0:w]
    paper = (250 - 70 * xx / w - 30 * yy / h) * light
    img = np.dstack([paper * 0.97, paper, paper * 1.02])
    wood = np.dstack([np.full((h, w), 60.0), np.full((h, w), 95.0), np.full((h, w), 140.0)])
    inside = (xx > 60) & (xx < w - 50) & (yy > 40) & (yy < h - 45)
    img = np.where(inside[..., None], img, wood)
    img = np.clip(img, 0, 255).astype(np.uint8)
    truth = []
    shapes = [("tron", (300, 250), lambda c: cv2.circle(img, c, 25, (30, 30, 30), -1), math.pi * 25 ** 2),
              ("vuong", (560, 230), None, 50 * 50),
              ("luc giac", (820, 260), None, 3 * math.sqrt(3) / 2 * 28 ** 2),
              ("tam giac", (400, 500), None, 3 * math.sqrt(3) / 4 * 34 ** 2),
              ("cau", (800, 500), lambda c: cv2.circle(img, c, 45, (25, 25, 25), -1), math.pi * 45 ** 2)]
    for name, c, fn, area in shapes:
        if name == "vuong":
            p = poly(c[0], c[1], 50 / math.sqrt(2), 4, 0.35)
            cv2.fillPoly(img, [p], (32, 32, 32))
        elif name == "luc giac":
            cv2.fillPoly(img, [poly(c[0], c[1], 28, 6, 0.2)], (28, 28, 28))
        elif name == "tam giac":
            p = poly(c[0], c[1], 34, 3, 0.9)
            cv2.fillPoly(img, [p], (30, 30, 30))
            c = tuple(np.mean(p, axis=0))
        else:
            fn(c)
        truth.append((name, c, area))
    cv2.ellipse(img, (790, 485), (12, 7), 30, 0, 360, (250, 250, 250), -1)
    cv2.ellipse(img, (842, 500), (6, 12), 0, 0, 360, (245, 245, 245), -1)
    cv2.ellipse(img, (565, 225), (8, 5), 0, 0, 360, (200, 200, 200), -1)
    noise = rng.normal(0, 4, img.shape)
    return np.clip(img + noise, 0, 255).astype(np.uint8), truth


def run_case(title, img, truth, thr):
    objs, _ = find_objects(img, thr, 400)
    print(f"{title}: thay {len(objs)} vat (can {len(truth)})")
    check(len(objs) == len(truth), f"{title}: so vat {len(objs)} != {len(truth)}")
    for name, c, area in truth:
        best = min(objs, key=lambda o: math.hypot(o["cx"] - c[0], o["cy"] - c[1]), default=None)
        if best is None:
            continue
        d = math.hypot(best["cx"] - c[0], best["cy"] - c[1])
        r = best["area"] / area
        print(f"   {name:9s} lech tam {d:4.1f} px, dien tich {r * 100:5.1f}%")
        check(d < 3.0, f"{title} {name}: lech tam {d:.1f} px")
        check(0.9 < r < 1.12, f"{title} {name}: dien tich {r * 100:.0f}%")


img, truth = scene(0)
for thr in (0.5, 0.6, 0.7):
    run_case(f"nguong {thr}", img, truth, thr)
img2, truth2 = scene(1, light=0.6)
run_case("anh toi (60% sang)", img2, truth2, 0.6)
blank, _ = scene(2)
blank[:] = cv2.GaussianBlur(scene(2)[0], (0, 0), 1)
empty = scene(3)[0].copy()
empty[40:675, 60:1230] = np.clip(cv2.resize(empty[40:41, 60:1230], (1170, 635)).astype(int), 0, 255).astype(np.uint8)
objs, _ = find_objects(empty, 0.6, 400)
print(f"giay trang khong co vat: thay {len(objs)} vat")
check(len(objs) == 0, "giay trang trong ma van thay vat")
print("\nKET QUA:", f"{fail} LOI" if fail else "TAT CA DAT")
sys.exit(1 if fail else 0)
