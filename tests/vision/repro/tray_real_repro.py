import math
import pathlib
import sys

import cv2
import numpy as np

HERE = pathlib.Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parents[2] / "vision"))
from bg import Background
from markers import Markers
from shapes import add_faces, classify, face_rescue
from slots import MARGIN, TrayLearner, TrayWatch, in_trays, not_tray, occupancy, rectify
from tray import tray_pose

DATA = HERE.parent / "data" / "real"
K = 1920 / 1280
TRAY_MIN = 15000 * K * K
NORMAL_L, NORMAL_W = 645.0, 160.0
FULL = {("raw9", 1): {"tru_tron", "tru_vuong"}, ("raw13", 0): {"tru_tron"}, ("raw14", 1): {"tru_tron"},
        ("raw15", 1): {"tru_vuong"}}
EMPTY_TRAYS = {("raw7", 0), ("raw7", 1), ("raw8", 0), ("raw8", 1), ("raw9", 0), ("raw13", 1), ("raw14", 0)}
EMPTY_SLOTS = {("raw9", 1): {"luc_giac", "tam_giac"}}
results = []
rng = np.random.default_rng(5)


def report(name, ok, detail):
    results.append(ok)
    print(f"[{'DAT' if ok else 'TAI HIEN LOI'}] {name}: {detail}")


def load(n):
    return cv2.imread(str(DATA / f"2026-12-20_{n}.png"))


def trays_of(frame):
    mk = Markers()
    mk.detect(frame)
    roi = mk.region()
    w = TrayWatch(sync=True)
    return w, w.update(frame, roi, TRAY_MIN, 0.0), roi


print("== R1: vien khay co bi vat / ma ArUco lam sai khong")
frames = {n: load(n) for n in ("raw7", "raw8", "raw9", "raw12", "raw13", "raw14", "raw15")}
watches = {}
for n, f in frames.items():
    w, trays, roi = trays_of(f)
    watches[n] = (w, trays, roi)
    for k, t in enumerate(trays):
        ok = abs(t["L"] - NORMAL_L) < 0.06 * NORMAL_L and abs(t["W"] - NORMAL_W) < 0.15 * NORMAL_W
        report(f"{n} khay {k} kich thuoc", ok, f"L={t['L']:.0f} W={t['W']:.0f} (khay that ~{NORMAL_L:.0f}x{NORMAL_W:.0f})")


def patch(frame, w, k, shape):
    it = w.items[k]
    res = it["res"]
    strip, L, W, phi = rectify(frame, it_hull(w, k, frame))
    sl = next(s for s in res["slots"] if s["shape"] == shape)
    tt = next(s for s in res["slots"] if s["shape"] == "tru_tron")
    cau = next(s for s in res["slots"] if s["shape"] == "cau")
    r = sl["r"]
    cx, cy = sl["u"] + MARGIN + L / 2, sl["v"] + MARGIN + W / 2
    M = cv2.getRotationMatrix2D((cx, cy), 0 if tt["u"] < cau["u"] else 180, 64 / (2.4 * r))
    M[:, 2] += [32 - cx, 32 - cy]
    g = cv2.cvtColor(cv2.warpAffine(strip, M, (64, 64), borderMode=cv2.BORDER_REPLICATE), cv2.COLOR_BGR2GRAY)
    return g.astype(np.float32)


HULLS = {}


def it_hull(w, k, frame):
    return HULLS[(id(w), k)]


for n, (w, trays, roi) in watches.items():
    for k, t in enumerate(trays):
        HULLS[(id(w), k)] = t["hull"]


def feat(p):
    gx = cv2.Sobel(p, cv2.CV_32F, 1, 0)
    gy = cv2.Sobel(p, cv2.CV_32F, 0, 1)
    m = np.hypot(gx, gy)
    return (m - m.mean()) / (m.std() + 1e-6)


print("\n== R3 (thu nghiem cho slot_state): so tung o voi mau o rong lay tu khay rong anh raw7/raw8")
shapes = ["tru_tron", "tru_vuong", "luc_giac", "tam_giac", "cau"]
ref = {s: [] for s in shapes}
for n in ("raw7", "raw8"):
    w, trays, _ = watches[n]
    for k in range(len(trays)):
        for s in shapes:
            ref[s].append(feat(patch(frames[n], w, k, s)))
ref = {s: np.mean(v, 0) for s, v in ref.items()}
rows = []
for (n, k) in sorted(EMPTY_TRAYS | set(FULL) | set(EMPTY_SLOTS)):
    if n in ("raw7", "raw8"):
        continue
    w, trays, _ = watches[n]
    if k >= len(trays):
        continue
    for s in shapes:
        if (n, k) in FULL:
            truth = s in FULL[(n, k)] or None
            if (n, k) in EMPTY_SLOTS and s in EMPTY_SLOTS[(n, k)]:
                truth = False
            if truth is None:
                continue
        else:
            truth = False
        d = 1.0 - float((feat(patch(frames[n], w, k, s)) * ref[s]).mean())
        rows.append((d, truth, f"{n} khay{k} {s}"))
for d, truth, name in sorted(rows):
    print(f"   {d:.2f}  {'CO VAT' if truth else 'rong  '}  {name}")
full_d = [d for d, t, _ in rows if t]
empty_d = [d for d, t, _ in rows if not t]
print(f"   o co vat: {len(full_d)}, o rong: {len(empty_d)}; khoang cach nho nhat o co vat {min(full_d):.2f}, lon nhat o rong {max(empty_d):.2f}")
print("   (thu nghiem, khong tinh vao ket qua)")

print("\n== R2: anh that, nen thao trong (05:03) + anh raw14 dung yen 5 s qua duong xu ly cua app")
bgimg = load("nen_trong")
f = frames["raw14"]
b = Background()
b.set_image(bgimg)
b.bright = True
b.ignore_arm = True
w = TrayWatch(sync=True)
learn = TrayLearner()
mk = Markers()
t = 0.0
absorbed = 0
seen = []
for i in range(50):
    t += 0.1
    fr = np.clip(f.astype(np.float32) + rng.normal(0, 1.5, f.shape), 0, 255).astype(np.uint8)
    mk.detect(fr)
    roi = mk.region()
    objs = b.detect(fr, 10.0, 0.7, 1500 * K * K, adapt=True, roi=roi)[0]
    trays = w.update(fr, roi, TRAY_MIN, t)
    absorbed += learn.update(fr, b, trays, roi, TRAY_MIN, t)
    raw = len(objs)
    objs = not_tray(objs, trays)
    classify(objs, frame=fr)
    face_rescue(objs, fr)
    add_faces(objs, fr)
    in_trays(objs, trays)
    occupancy(objs, trays)
    if i in (0, 10, 29, 31, 49):
        seen.append((round(t, 1), raw, len(objs), absorbed, [(tr["count"], tr["occupied"]) for tr in trays]))
for s in seen:
    print(f"   t={s[0]}s mang tach nen={s[1]} vat sau not_tray={s[2]} hoc khay={s[3]} khay={s[4]}")
last = seen[-1][4]
report("raw14: khay hoc vao nen khi dung yen 3 s", absorbed >= 1, f"so lan hoc {absorbed}")
report("raw14: khay trai co vat (tru_tron)", any(c >= 1 for c, _ in last), f"khay={last}")
print("   ghi chu: o day vat da co san trong khay luc khay duoc hoc vao nen, dung kich ban loi 'khay dat/dich khi dang co vat'")

bad = sum(1 for ok in results if not ok)
print(f"\nTONG: {len(results) - bad}/{len(results)} dat, {bad} ca tai hien loi")
print("KET QUA:", "TAT CA DAT" if not bad else f"{bad} LOI (test tai hien, chua sua code)")
sys.exit(1 if bad else 0)
