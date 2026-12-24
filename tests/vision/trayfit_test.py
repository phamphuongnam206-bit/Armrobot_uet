import math
import pathlib
import sys

import numpy as np

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
from scene3d import Eyes, Scene, cv2, lay, load, mixed, solve
from dims import SLOT_X, SLOT_Y

fail = 0
PRISMS = {"tam_giac", "luc_giac", "tru_vuong", "tru_tron"}
REAL = {
    "s01_trong_4.png": {"khit": (650, 548, 74, set()), "rong": (1225, 477, 296, set())},
    "s02_mot_vat_4.png": {"khit": (651, 551, 73, {"tru_vuong"}), "rong": (1225, 477, 296, set())},
    "s03_bon_vat_4.png": {"khit": (651, 551, 73, PRISMS), "rong": (1225, 477, 296, set())},
    "s07_dich_xoay_4.png": {"khit": (630, 372, 30, PRISMS), "rong": (1222, 477, 297, set())},
    "s08_xoay180_4.png": {"khit": (611, 364, 220, PRISMS), "rong": (1222, 477, 297, set())},
    "2026-12-20_raw7.png": {"rong": (777, 362, 46, {"tru_tron"}), "khit": (1426, 393, 288, set())},
    "2026-12-20_raw9.png": {"rong": (1406, 362, 295, set()), "khit": (1079, 477, 119, {"tru_vuong", "tru_tron"})},
    "2026-12-20_raw14.png": {"rong": (1176, 500, 287, set()), "khit": (649, 527, 71, {"tam_giac", "tru_tron"})},
}


def check(cond, msg):
    global fail
    if not cond:
        fail += 1
        print("  FAIL:", msg)


def turn_gap(a, b):
    return abs((a - b + 180.0) % 360.0 - 180.0)


print("== 1. anh that: dung loai khay, dung chieu, dung o co vat")
for name, want in REAL.items():
    pic = load(name)
    mk, found, cam = solve(pic)
    eyes = Eyes(pic, cam, mk, found)
    for _ in range(6):
        _, trays = eyes.step(pic)
    got = {t["kind"]: t for t in trays}
    check(set(got) == set(want) and len(trays) == 2, f"{name}: thay {[t['kind'] for t in trays]}")
    for kind, (x, y, deg, full) in want.items():
        t = got.get(kind)
        if t is None:
            continue
        check(math.hypot(t["c"][0] - x, t["c"][1] - y) < 4, f"{name} {kind}: tam {np.round(t['c'])}, dung {(x, y)}")
        check(turn_gap(t["angle"], deg) < 3, f"{name} {kind}: goc {t['angle']:.0f}, dung {deg}")
        check(t["sure"], f"{name} {kind}: phai chac chan ve chieu khay")
        check(set(t["occupied"]) == full, f"{name} {kind}: o co vat {t['occupied']}, dung {sorted(full)}")

print("== 2. canh dung: tam 5 o, khay cam san 0-5 vat")
img = load("2026-12-20_nen_trong.png")
mk, found, cam = solve(img)
gap, seen = [], 0
for seed in (0, 1, 2, 3, 4, 5, 7, 8, 13, 19):
    sc = mixed(img, cam, found, seed)
    pic = sc.draw()
    eyes = Eyes(img, cam, mk, found)
    for _ in range(4):
        _, trays = eyes.step(pic)
    check(len(trays) == len(sc.trays), f"canh {seed}: thay {len(trays)}/{len(sc.trays)} khay")
    for t in sc.trays:
        seen += 1
        g = next((v for v in trays if v["kind"] == t["kind"]), None)
        check(g is not None, f"canh {seed}: khong thay khay {t['kind']}")
        if g is None:
            continue
        for s in SLOT_X:
            c = cam.table(lay(t["p"], np.array([[SLOT_X[s], SLOT_Y[t["kind"]][s]]]))[0])
            d = float(np.linalg.norm(np.array(g["slot_mm"][s]) - c))
            gap.append(d)
            check(d < 0.8, f"canh {seed} {t['kind']}: o {s} lech {d:.2f} mm")
print(f"  {seen} khay, {len(gap)} o, lech tb {np.mean(gap):.2f} mm, max {max(gap):.2f} mm")

print("== 3. tay che khay: giu nguyen vi tri, khong nhay")
pic = load("s04_cau_lech_1.png")
mk2, found2, cam2 = solve(pic)
eyes = Eyes(pic, cam2, mk2, found2)
for _ in range(10):
    _, trays = eyes.step(pic)
old = {t["kind"]: np.array([t["slot_mm"][s] for s in SLOT_X]) for t in trays}
check(all(t["still"] for t in trays), "khay dung yen 1 giay thi phai bao yen")
for name in ("s05_che_tay_1.png", "s05_che_tay_2.png", "s05_che_tay_3.png", "s05_che_tay_4.png", "s05_che_tay_5.png"):
    pic = load(name)
    for _ in range(3):
        _, trays = eyes.step(pic)
    check(len(trays) == 2, f"{name}: con {len(trays)} khay")
    for t in trays:
        d = np.linalg.norm(np.array([t["slot_mm"][s] for s in SLOT_X]) - old[t["kind"]], axis=1).max()
        check(d < 1.0, f"{name} {t['kind']}: nhay {d:.2f} mm")
        check(t["sure"], f"{name} {t['kind']}: mat chieu khay")

for name, n in (("s04_cau_lech_1.png", 10), ("s05_che_tay_1.png", 8), ("s05_che_tay_3.png", 8), ("s06_lay_ra_1.png", 2)):
    pic = load(name)
    for _ in range(n):
        _, trays = eyes.step(pic)
    khit = next(t for t in trays if t["kind"] == "khit")
    check(set(khit["occupied"]) == PRISMS, f"{name}: tay che lam quen o co vat, con {khit['occupied']}")

print("== 4. doi khay: theo kip; nhac khay di: xoa sau 0,5 giay")
sc = Scene(img, cam, 1)
sc.tray("khit", -150, 20, 80)
a = sc.draw()
sc = Scene(img, cam, 1)
sc.tray("khit", -120, 40, 65)
b = sc.draw()
eyes = Eyes(img, cam, mk, found)
for _ in range(8):
    _, trays = eyes.step(a)
one = trays[0]["id"]
for _ in range(4):
    _, trays = eyes.step(b)
check(len(trays) == 1 and trays[0]["kind"] == "khit", f"doi khay: thay {[(t['kind'], t['covered']) for t in trays]}")
check(np.linalg.norm(np.array(trays[0]["p"][:2]) - (-120, 40)) < 1, f"doi khay: vi tri {np.round(trays[0]['p'], 2)}")
for _ in range(8):
    _, trays = eyes.step(img)
check(not trays, "nhac khay di ma van con")

print("== 5. xe dich nhe, truot doc, dat chong len cho cu: khong duoc bao yen khi con sai")


def shot(deg, dx=0.0, dy=0.0, turn=0.0, full=(), hand=False):
    sc = Scene(img, cam, 2, noise=1.5)
    t = sc.tray("khit", -150 + dx, 25 + dy, deg + turn, full=full)
    pic = sc.draw()
    if hand:
        c = cam.project([[-150, 25]], 17.0)[0]
        cv2.ellipse(pic, (int(c[0]), int(c[1])), (130, 260), 10, 0, 360, (140, 165, 205), -1, cv2.LINE_AA)
    want = np.array([cam.table(lay(t["p"], np.array([[SLOT_X[s], SLOT_Y["khit"][s]]]))[0]) for s in SLOT_X])
    return pic, want


A0 = 85.0
u = np.array([math.cos(math.radians(A0)), math.sin(math.radians(A0))])
MOVES = [("xoay 1.3 do", (0, 0), 1.3, False), ("xoay 4 do", (0, 0), 4.0, False), ("ngang 3 mm", (3, 0), 0.0, False),
         ("doc 4 mm", u * 4, 0.0, False), ("doc 12 mm", u * 12, 0.0, False), ("doc -40 mm", u * -40, 0.0, False),
         ("ngang 40 mm", (40, 10), 5.0, False), ("quay nguoc duoi tay", (0, 0), 180.0, True)]
for k, (name, (dx, dy), turn, hand) in enumerate(MOVES):
    full = ("tru_vuong", "tam_giac", "tru_tron") if k % 2 else ()
    pic, _ = shot(A0, full=full)
    eyes = Eyes(img, cam, mk, found)
    for _ in range(10):
        _, trays = eyes.step(pic)
    check(len(trays) == 1 and trays[0]["still"] and trays[0]["sure"], f"{name}: chua yen truoc khi xe dich")
    if hand:
        pic, _ = shot(A0, full=full, hand=True)
        for _ in range(6):
            _, trays = eyes.step(pic)
        check(len(trays) == 1, f"{name}: tay che lam mat khay")
    pic, want = shot(A0, dx, dy, turn, full)
    for f in range(12):
        _, trays = eyes.step(pic)
        d = [np.linalg.norm(np.array([t["slot_mm"][s] for s in SLOT_X]) - want, axis=1).max() for t in trays]
        lie = [round(e, 1) for t, e in zip(trays, d) if t["still"] and t["sure"] and not t["covered"] and e > 1.0]
        check(not lie, f"{name}: khung {f} bao yen khi con sai {lie} mm")
        if lie:
            break
    check(len(trays) == 1 and trays[0]["kind"] == "khit" and d[0] < 0.6, f"{name}: {len(trays)} khay, sai {np.round(d, 2)} mm")

print("== 6. lay vat ra khoi o, dat vat vao o: biet trong nua giay")
pic, _ = shot(A0, full=("tru_vuong", "luc_giac"))
eyes = Eyes(img, cam, mk, found)
for _ in range(20):
    _, trays = eyes.step(pic)
check(set(trays[0]["occupied"]) == {"tru_vuong", "luc_giac"}, f"dang co {trays[0]['occupied']}")
pic, _ = shot(A0, full=("luc_giac", "tru_tron"))
for k in range(12):
    _, trays = eyes.step(pic)
    if set(trays[0]["occupied"]) == {"luc_giac", "tru_tron"}:
        break
check(k <= 10, f"doi vat trong o ma sau {k + 1} khung van bao {trays[0]['occupied']}")
print(f"  biet sau {k + 1} khung")

print("== 7. rung nhe: so do khong nhay")
eyes, rows = Eyes(img, cam, mk, found), []
sc = Scene(img, cam, 4, noise=2.0)
sc.tray("rong", -150, 30, 95, full=("tru_vuong",))
for k in range(24):
    _, trays = eyes.step(sc.draw())
    if k > 7:
        rows.append(np.ravel([trays[0]["slot_mm"][s] for s in SLOT_X]))
check(np.std(rows, 0).max() < 0.06, f"tam o nhay {np.std(rows, 0).max():.3f} mm")

print()
print("KET QUA:", f"{fail} LOI" if fail else "TAT CA DAT")
sys.exit(1 if fail else 0)
