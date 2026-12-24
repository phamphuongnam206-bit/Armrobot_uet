import math
import pathlib
import sys

import numpy as np

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
from scene3d import ARM, OBJ_R, SIDES, Eyes, Scene, load, scatter, solve
from dims import PERIOD

fail = 0
WORDS = {None: "chua ro"}


def check(cond, msg):
    global fail
    if not cond:
        fail += 1
        print("  FAIL:", msg)


def spin(a, b, shape):
    p = PERIOD.get(shape)
    return 0.0 if p is None else abs((a - b + p / 2) % p - p / 2)


def match(objs, items, far=20.0):
    left = list(objs)
    out = []
    for it in items:
        best = min(left, key=lambda o: math.hypot(o["fx"] - it["px"][0], o["fy"] - it["px"][1]), default=None)
        if best is not None and math.hypot(best["fx"] - it["px"][0], best["fy"] - it["px"][1]) < far:
            left = [o for o in left if o is not best]
            out.append((it, best))
        else:
            out.append((it, None))
    return out, left


img = load("2026-12-20_nen_trong.png")
mk, found, cam = solve(img)
arm = [cam.lift(ARM, 0.0)]
base = math.degrees(cam.base[1])

print("== 1. vat dung roi: dung hinh, dung tam, khong thua")
gap = []
for seed in range(9):
    rng = np.random.default_rng(seed)
    sc = Scene(img, cam, seed, blur=rng.uniform(0.7, 1.3), top=rng.uniform(245, 400), noise=rng.uniform(0.5, 3),
               light=rng.uniform(-0.8, 0.8, 2), wall=(rng.uniform(135, 165), rng.uniform(40, 80)))
    for s, x, y, deg in scatter(rng, cam, found, list(OBJ_R), avoid=arm):
        sc.add(s, x, y, deg)
    objs, _ = Eyes(img, cam, mk, found).step(sc.draw())
    pairs, extra = match(objs, sc.items)
    check(not extra, f"canh {seed}: thua {[o['shape'] for o in extra]}")
    for it, o in pairs:
        check(o is not None and o["shape"] == it["shape"], f"canh {seed}: {it['shape']} ra {o and o['shape']}")
        if o is None or o["shape"] != it["shape"]:
            continue
        d = float(np.linalg.norm(np.array([o["mx"], o["my"]]) - it["mm"]))
        gap.append(d)
        check(d < 1.0, f"canh {seed}: {it['shape']} lech {d:.2f} mm")
        turn = spin(o["rot"], math.degrees(it["a"]) - base, it["shape"])
        check(turn < 2.5, f"canh {seed}: {it['shape']} lech goc {turn:.1f} do")
print(f"  {len(gap)} vat, lech tam tb {np.mean(gap):.2f} mm, max {max(gap):.2f} mm")
check(np.mean(gap) < 0.4, "lech tam trung binh phai duoi 0.4 mm")

print("== 2. vat cham nhau: khong duoc goi sai hinh")
right = wrong = 0
for seed in range(6):
    rng = np.random.default_rng(100 + seed)
    sc = Scene(img, cam, seed, light=rng.uniform(-0.6, 0.6, 2))
    a, b = (str(v) for v in rng.choice(list(OBJ_R), 2, replace=False))
    x, y, t = -150.0 + 30 * rng.random(), 40.0 * rng.uniform(-1, 1), rng.uniform(0, 2 * math.pi)
    wide = [OBJ_R[s] * (math.cos(math.pi / SIDES[s]) if SIDES[s] else 1.0) for s in (a, b)]
    sc.add(a, x, y, math.degrees(t) + (180.0 / SIDES[a] if SIDES[a] else 0.0))
    d = sum(wide) + 0.5
    sc.add(b, x + d * math.cos(t), y + d * math.sin(t), math.degrees(t) + (180.0 + 180.0 / SIDES[b] if SIDES[b] else 0.0))
    objs, _ = Eyes(img, cam, mk, found).step(sc.draw())
    for it, o in match(objs, sc.items)[0]:
        if o is not None and o["shape"]:
            right += o["shape"] == it["shape"]
            wrong += o["shape"] != it["shape"]
print(f"  dung {right}/12, sai {wrong}")
check(wrong == 0, "goi sai hinh khi hai vat cham nhau")
check(right >= 7, f"chi tach duoc {right}/12")

print("== 3. anh that chi co khay: khong duoc bao co vat ngoai khay")
for name in ("s01_trong_2.png", "s03_bon_vat_2.png", "s04_cau_lech_2.png", "s07_dich_xoay_2.png", "2026-12-20_raw9.png",
             "2026-12-20_raw12.png", "2026-12-20_nen_trong.png"):
    pic = load(name)
    m, f, c = solve(pic)
    eyes = Eyes(pic, c, m, f)
    for _ in range(3):
        objs, trays = eyes.step(pic)
    check(not objs, f"{name}: thua {[(o['shape'], round(o['fx']), round(o['fy'])) for o in objs]}")

print("== 4. nho ket qua: hinh giong nhau thi khong doi so do")
sc = Scene(img, cam, 5, noise=1.5)
for s, x, y, deg in scatter(np.random.default_rng(5), cam, found, list(OBJ_R), avoid=arm):
    sc.add(s, x, y, deg)
clean = sc.img.copy()
eyes, track = Eyes(img, cam, mk, found), {}
for k in range(16):
    for o in eyes.step(sc.draw())[0]:
        track.setdefault(o["shape"], []).append((o["mx"], o["my"]))
check(set(track) == set(OBJ_R), f"thay {sorted(str(k) for k in track)}")
for s, v in track.items():
    v = np.array(v)
    check(len(v) == 16, f"{s}: mat {16 - len(v)} khung")
    check(v.std(0).max() < 0.12, f"{s}: tam nhay {v.std(0).max():.2f} mm")

print()
print("KET QUA:", f"{fail} LOI" if fail else "TAT CA DAT")
sys.exit(1 if fail else 0)
