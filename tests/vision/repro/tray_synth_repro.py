import math
import pathlib
import sys

import cv2
import numpy as np

HERE = pathlib.Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parents[2] / "vision"))
from bg import Background
from shapes import add_faces, classify, face_rescue
from slots import TrayLearner, TrayWatch, in_trays, not_tray, occupancy, place

DT = 0.1
STRIP = cv2.imread(str(HERE.parent / "data" / "tray_strip.png"))
SH, SW = STRIP.shape[:2]
rng = np.random.default_rng(21)
EMPTY = np.clip(np.full((1080, 1920, 3), 42.0) + rng.normal(0, 2, (1080, 1920, 3)), 0, 255).astype(np.uint8)
results = []


def noisy(img):
    return np.clip(img.astype(np.float32) + rng.normal(0, 2, img.shape), 0, 255).astype(np.uint8)


def tray_frame(cx, cy, ang):
    big = np.zeros_like(EMPTY)
    msk = np.zeros(EMPTY.shape[:2], np.uint8)
    big[cy - SH // 2:cy - SH // 2 + SH, cx - SW // 2:cx - SW // 2 + SW] = STRIP
    msk[cy - SH // 2 + 4:cy - SH // 2 + SH - 4, cx - SW // 2 + 4:cx - SW // 2 + SW - 4] = 1
    M = cv2.getRotationMatrix2D((cx, cy), ang, 1.0)
    big = cv2.warpAffine(big, M, (1920, 1080))
    msk = cv2.warpAffine(msk, M, (1920, 1080), flags=cv2.INTER_NEAREST)
    out = EMPTY.copy()
    out[msk > 0] = big[msk > 0]
    return out


class Rig:
    def __init__(self):
        self.b = Background()
        self.b.set_image(EMPTY)
        self.b.bright = True
        self.b.ignore_arm = True
        self.watch = TrayWatch(sync=True)
        self.learn = TrayLearner()
        self.t = 0.0
        self.absorbed = 0

    def step(self, frame):
        self.t += DT
        objs = self.b.detect(frame, 10.0, 0.7, 1500 * 2.25, adapt=True)[0]
        trays = self.watch.update(frame, None, 15000 * 2.25, self.t)
        self.absorbed += self.learn.update(frame, self.b, trays, None, 15000 * 2.25, self.t, watch=self.watch)
        objs = not_tray(objs, trays)
        classify(objs, frame=frame)
        face_rescue(objs, frame)
        add_faces(objs, frame)
        in_trays(objs, trays)
        occupancy(objs, trays)
        return objs, trays

    def hold(self, frame, secs):
        out = None
        for _ in range(int(round(secs / DT))):
            out = self.step(noisy(frame))
        return out


def slot_geom(rig, shape):
    it = rig.watch.items[0]
    sl = next(s for s in it["res"]["slots"] if s["shape"] == shape)
    return sl, it["pose"][0], it["phi"]


def put(frame, rig, shape, gap=3.0, top=None, shadow=0.0, shift=0.0):
    sl, c, phi = slot_geom(rig, shape)
    centre, poly = place(sl, c, phi)
    k = max(0.3, (sl["r"] - gap) / sl["r"])
    p = (poly - centre) * k + centre + shift * sl["r"] * np.array([math.cos(phi), math.sin(phi)])
    if top is None:
        g = cv2.cvtColor(frame, cv2.COLOR_BGR2GRAY)
        ring = np.zeros(g.shape, np.uint8)
        cv2.fillPoly(ring, [np.round((poly - centre) * 1.6 + centre).astype(np.int32)], 1)
        cv2.fillPoly(ring, [np.round(poly).astype(np.int32)], 0)
        top = float(np.median(frame[ring > 0].reshape(-1, 3).mean(1)))
    if shadow:
        sh = np.zeros(frame.shape[:2], np.float32)
        cv2.fillPoly(sh, [np.round(p + [8, 8]).astype(np.int32)], 1.0)
        sh = cv2.GaussianBlur(sh, (0, 0), 6) * shadow
        frame[:] = np.clip(frame.astype(np.float32) * (1 - sh[..., None]), 0, 255).astype(np.uint8)
    cv2.fillPoly(frame, [np.round(p).astype(np.int32)], (top, top, top))
    cv2.polylines(frame, [np.round(p).astype(np.int32)], True, (top - 18, top - 18, top - 18), 1, cv2.LINE_AA)
    return p


def score_in(rig, frame, poly):
    m = np.zeros(frame.shape[:2], np.uint8)
    cv2.fillPoly(m, [np.round(poly).astype(np.int32)], 1)
    small = cv2.resize(m, (rig.b.small["bgr"].shape[1], rig.b.small["bgr"].shape[0]), interpolation=cv2.INTER_NEAREST) > 0
    s07 = rig.b.score(frame, 10.0, 0.7)[small]
    s10 = rig.b.score(frame, 10.0, 1.0)[small]
    return float(np.percentile(s07, 90)), float((s07 > 1).mean()), float(np.percentile(s10, 90)), float((s10 > 1).mean())


def bg_has(rig, frame, poly):
    m = np.zeros(frame.shape[:2], np.uint8)
    cv2.fillPoly(m, [np.round(poly).astype(np.int32)], 1)
    m = cv2.erode(m, np.ones((5, 5), np.uint8)) > 0
    return float(np.abs(rig.b.acc[m] - frame.astype(np.float32)[m]).mean())


def report(name, want, got, note=""):
    ok = want == got
    results.append((name, ok))
    print(f"[{'DAT' if ok else 'TAI HIEN LOI'}] {name}: mong doi {want}, thuc te {got} {note}")


LEARN_TIMES = []


def fresh():
    rig = Rig()
    frame = tray_frame(900, 500, 15.0)
    rig.step(noisy(frame))
    rig.watch.confirm()
    while not rig.absorbed and rig.t < 30.0:
        rig.step(noisy(frame))
    LEARN_TIMES.append(round(rig.t, 1))
    rig.hold(frame, 1.0)
    return rig, frame


def occ(trays):
    return [(t["count"], t["occupied"]) for t in trays]


rig, base = fresh()
print(f"chuan bi: khay rong hoc vao nen {rig.absorbed} lan, o tim duoc {sorted(rig.watch.items[0]['res'] and [s['shape'] for s in rig.watch.items[0]['res']['slots']])}")
_, trays = rig.hold(base, 2.0)
report("1 khay trong", [(0, [])], occ(trays))

for label, shapes, kw in (
        ("2 mot vat cung mau (tru_vuong)", ["tru_vuong"], {}),
        ("3 hai vat cung mau (tru_tron, luc_giac)", ["tru_tron", "luc_giac"], {}),
        ("4 nhieu vat cung mau (4 vat)", ["tru_tron", "tru_vuong", "luc_giac", "tam_giac"], {}),
        ("5a khe ho rat nho 1 px", ["tru_vuong"], {"gap": 1.0}),
        ("5b khe ho 6 px", ["tru_vuong"], {"gap": 6.0}),
        ("6 vat co bong do nhe", ["tru_vuong"], {"shadow": 0.25}),
        ("7 vat lech tam o 0,3 r", ["luc_giac"], {"shift": 0.3}),
        ("doi chung: vat xam 120 (khac mau khay)", ["tru_vuong"], {"top": 120.0})):
    rig, base = fresh()
    f = base.copy()
    polys = [put(f, rig, s, **kw) for s in shapes]
    diag = score_in(rig, f, polys[0])
    objs, trays = rig.hold(f, 5.0)
    print(f"    [{label}] diem tach nen trong vat dau: p90={diag[0]:.2f} ti le>1={diag[1]:.2f} | bo luat bong: p90={diag[2]:.2f} ti le>1={diag[3]:.2f}; "
          f"objs={[(o.get('shape'), o['in_tray'], o['slot']) for o in objs]}; nen lech o vat={bg_has(rig, f, polys[0]):.1f}")
    report(label, [(len(shapes), sorted(shapes))], occ(trays))

rig, base = fresh()
f = base.copy()
p = put(f, rig, "tru_vuong", top=120.0)
rig.hold(f, 5.0)
_, trays = rig.hold(base, 3.0)
report("8 lay vat ra khoi khay (vat xam de chac co duoc nhan truoc)", [(0, [])], occ(trays))

rig, base = fresh()
moved = tray_frame(960, 540, 30.0)
f = base.copy()
put(f, rig, "tru_vuong", top=120.0)
objs, trays = rig.hold(f, 5.0)
print(f"    truoc khi dich: {occ(trays)}, so lan hoc khay vao nen {rig.absorbed}")
before = rig.absorbed
f2 = moved.copy()
rig.hold(moved, 0.1)
p2 = put(f2, rig, "tru_vuong", top=120.0)
objs, trays = rig.hold(f2, 5.0)
print(f"    sau khi dich 60 px + xoay 15 do khi co vat: hoc lai {rig.absorbed - before} lan, nen tai cho vat lech {bg_has(rig, f2, p2):.1f} (nho = vat da bi nuot vao nen)")
report("9 dich + xoay khay khi dang co vat (vat xam)", [(1, ["tru_vuong"])], occ(trays))

rig, base = fresh()
names0 = {s["shape"]: place(s, rig.watch.items[0]["c"], rig.watch.items[0]["phi"])[0] for s in rig.watch.items[0]["res"]["slots"]}
flip = tray_frame(900, 500, 195.0)
_, trays = rig.hold(flip, 1.0)
got = trays[0]["slots"]
swap = math.hypot(*(np.array(got["tru_tron"]) - names0["cau"])) < 40
report("10 xoay khay 180 do trong < 2 s: o tru_tron phai sang dau kia", True, swap,
       f"(tru_tron moi o {np.round(got['tru_tron'])}, cau cu o {np.round(names0['cau'])})")

print(f"\nthoi gian de khay rong dung yen duoc hoc vao nen (s): {LEARN_TIMES}")
report("11 khay rong dung yen phai duoc hoc vao nen trong <= 3,5 s", True, max(LEARN_TIMES) <= 3.5)
bad = sum(1 for _, ok in results if not ok)
print(f"\nTONG: {len(results) - bad}/{len(results)} dat, {bad} ca tai hien loi")
print("KET QUA:", "TAT CA DAT" if not bad else f"{bad} LOI (test tai hien, chua sua code)")
sys.exit(1 if bad else 0)
