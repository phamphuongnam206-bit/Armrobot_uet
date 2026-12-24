import math
import pathlib
import sys

import numpy as np

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
from scene3d import OBJ_R, SLOT_X, SLOT_Y, Eyes, Markers, cv2, lay, load, solve
from whitetable import COLORS, WhiteScene, bench, white_mixed
import camera
from blocks import outline
from table import SWITCH_N, Table

fail = 0


def check(cond, msg):
    global fail
    if not cond:
        fail += 1
        print("  FAIL:", msg)


def near(objs, it):
    return min(objs, key=lambda o: math.hypot(o["fx"] - it["px"][0], o["fy"] - it["px"][1]), default=None)


def look(pic, frames=2):
    mk, f, cam = solve(pic)
    eyes = Eyes(pic, cam, mk, f)
    for _ in range(frames):
        objs, trays = eyes.step(pic)
    return objs, trays, cam, eyes


def judge(name, sc, pic, frames=2, far=1.3):
    objs, trays, cam, eyes = look(pic, frames)
    left, miss, slot = list(objs), [], []
    for it in (o for o in sc.items if not o["inside"]):
        o = near(left, it)
        good = o is not None and o["shape"] == it["shape"]
        d = float(np.linalg.norm(np.array([o["mx"], o["my"]]) - it["mm"])) if good else 99.0
        check(good and d < far, f"{name}: {it['shape']} mau {it['color']} ra {o and o['shape']}, lech {d:.2f} mm")
        if good:
            left = [v for v in left if v is not o]
            miss.append(d)
    check(not left, f"{name}: thua {[(o['shape'], int(o['fx']), int(o['fy'])) for o in left]}")
    check(len(trays) == len(sc.trays), f"{name}: {len(trays)} khay, dung ra {len(sc.trays)}")
    for t in sc.trays:
        g = next((v for v in trays if v["kind"] == t["kind"]), None)
        if g is None:
            check(False, f"{name}: mat khay {t['kind']} mau {t['color']}")
            continue
        for s in SLOT_X:
            c = lay(t["p"], np.array([[SLOT_X[s], SLOT_Y[t["kind"]][s]]]))[0]
            d = float(np.linalg.norm(np.array(g["slot_mm"][s]) - base.table(c)))
            check(d < far, f"{name}: khay {t['kind']} mau {t['color']} o {s} lech {d:.2f} mm")
            slot.append(d)
            it = next((o for o in sc.items if o["inside"] and o["shape"] == s and math.hypot(o["x"] - c[0], o["y"] - c[1]) < 1.0), None)
            want = "occupied" if it else "empty"
            hard = it is not None and it["color"] == t["color"]
            check(g["slot_state"][s] == want or hard and s == "cau" and g["slot_state"][s] == "unknown",
                  f"{name}: khay {t['kind']} mau {t['color']} o {s} bao {g['slot_state'][s]}, dung ra {want} {it and it['color']}")
    return miss, slot


img, found, base = bench()
quads = [m["pts"] for m in found]
dark = []
for name in ("2026-12-20_nen_trong.png", "2026-12-20_raw7.png", "s03_bon_vat_2.png"):
    pic = load(name)
    dark.append((cv2.cvtColor(pic, cv2.COLOR_BGR2GRAY), [m["pts"] for m in Markers().detect(pic)]))

print("== 1. tu biet ban trang hay nen toi")
light = [cv2.cvtColor(WhiteScene(img, base, found, k, level=v).draw(), cv2.COLOR_BGR2GRAY) for k, v in enumerate((235, 130))]
for g, q in dark:
    check(not Table().is_light(g, q), f"nen toi that ma tuong ban trang, ti le {Table().ratio(g, q):.2f}")
for g in light:
    check(Table().is_light(g, quads), f"ban trang ma tuong nen toi, ti le {Table().ratio(g, quads):.2f}")
t = Table()
t.is_light(*dark[0])
row = [t.is_light(light[0], quads) for _ in range(SWITCH_N)]
check(row == [False] * (SWITCH_N - 1) + [True], f"doi ban: {row}")
check(all(t.is_light(light[0], []) for _ in range(20)), "ma bi che het thi phai giu loai ban dang co")
for k in range(3):
    t.is_light(*dark[0])
    t.is_light(light[0], quads)
check(t.light, "vai khung la lam doi loai ban")

print("== 2. co ma: anh mat net khong lam sai ti le")
drop = camera.PAPER_DROP
high = []
for name in ("2026-12-20_nen_trong.png", "2026-12-20_raw7.png"):
    pic = load(name)
    paper = solve(pic)[2].height
    camera.PAPER_DROP = 99.0
    v = [solve(cv2.GaussianBlur(pic, (0, 0), b) if b else pic)[2].height for b in (0, 1.2, 2.0)]
    camera.PAPER_DROP = drop
    high.append([round(x, 1) for x in (paper, *v)])
    check(max(abs(x - paper) for x in v) < 5.0 and max(v) - min(v) < 2.5, f"{name}: cao {high[-1]}")
print(f"  cao camera (theo giay, theo o net, mo 1.2, mo 2.0): {high}")

print("== 3. vat va khay nhieu mau, den va bong khac nhau")
miss, slot, seen, trays = [], [], set(), set()
for seed in (400, 401, 403, 405, 408, 411):
    sc = white_mixed(img, base, found, seed, most=4)
    a, b = judge(f"canh {seed}", sc, sc.draw())
    miss, slot = miss + a, slot + b
    seen |= {o["color"] for o in sc.items}
    trays |= {t["color"] for t in sc.trays}
check(len(seen) >= 11, f"chi thu {len(seen)}/{len(COLORS)} mau vat")
print(f"  {len(miss)} vat {len(seen)} mau, lech tam tb {np.mean(miss):.2f} max {max(miss):.2f} mm | {len(slot) // 5} khay {len(trays)} mau, lech o tb {np.mean(slot):.2f} max {max(slot):.2f} mm")

print("== 4. den choi, den vang, anh soc, anh mo")
rows = np.arange(img.shape[0])[:, None, None] / img.shape[0]
CASES = {"choi": (dict(glare=9), (1, 1, 1), 0.0, 0.0), "den vang, choi": (dict(glare=6, level=225), (0.72, 0.95, 1.06), 0.0, 0.0),
         "soc sang": (dict(level=180), (1, 1, 1), 0.22, 0.0), "mo": (dict(level=200), (1, 1, 1), 0.0, 1.5)}
for k, (name, (more, lamp, band, blur)) in enumerate(CASES.items()):
    sc = white_mixed(img, base, found, 420 + k, most=2, **more)
    sc.lamp = np.float32(lamp)
    pic = sc.draw().astype(np.float32) * (1 + band * np.sin(2 * math.pi * (3.3 * rows + 0.13 * k)))
    pic = cv2.GaussianBlur(pic, (0, 0), blur) if blur else pic
    judge(name, sc, np.clip(pic, 0, 255).astype(np.uint8))

print("== 5. ban trong: choi va bong khong duoc thanh vat")
for k in range(2):
    pic = WhiteScene(img, base, found, 40 + k, glare=10, level=(200, 240)[k]).draw()
    objs, tr, _, _ = look(pic)
    check(not objs and not tr, f"ban trong {k}: {[(o['shape'], int(o['fx']), int(o['fy'])) for o in objs]} {len(tr)} khay")

print("== 6. hai vat khac mau gan cham nhau: khong duoc goi sai hinh")
right = wrong = total = 0
for seed in range(3):
    rng = np.random.default_rng(seed + 70)
    sc = WhiteScene(img, base, found, seed + 70)
    names = [str(s) for s in rng.permutation(list(OBJ_R))]
    for i, (cx, cy, side) in enumerate(((-140, 70, 2 * math.pi), (105, 45, math.pi))):
        p, q = names[2 * i], names[2 * i + 1]
        colors = [str(v) for v in rng.choice(list(COLORS), 2, replace=False)]
        a = math.pi / 2 + rng.uniform(0, side)
        d = OBJ_R[p] + OBJ_R[q] + rng.uniform(1.0, 3.0)
        sc.paint(sc.add(p, cx, cy, rng.uniform(0, 360)), colors[0])
        sc.paint(sc.add(q, cx + d * math.cos(a), cy + d * math.sin(a), rng.uniform(0, 360)), colors[1])
    objs, _, _, _ = look(sc.draw(), 1)
    for it in sc.items:
        o = near(objs, it)
        total += 1
        if o is not None and math.hypot(o["fx"] - it["px"][0], o["fy"] - it["px"][1]) < 25:
            right += o["shape"] == it["shape"]
            wrong += o["shape"] not in (None, it["shape"])
check(wrong == 0, f"goi sai hinh {wrong} vat cham nhau")
check(right >= total - 2, f"chi tach duoc {right}/{total}")
print(f"  dung {right}/{total}, sai {wrong}")

print("== 7. vat hai mau: van la mot vat")
rng = np.random.default_rng(9)
sc = white_mixed(img, base, found, 600, most=0, trays=("khit",))
pic = sc.draw().astype(np.float32)
for it in sc.items:
    area = np.zeros(pic.shape[:2], np.uint8)
    cv2.fillPoly(area, [np.round(outline(base, it["shape"], it["x"], it["y"], it["a"], it["r"])).astype(np.int32)], 1)
    yy, xx = np.nonzero(area)
    a = rng.uniform(0, 2 * math.pi)
    half = (xx - it["px"][0]) * math.cos(a) + (yy - it["px"][1]) * math.sin(a) > 0
    color = str(rng.choice([c for c in COLORS if c != it["color"]]))
    pic[yy[half], xx[half]] *= np.float32(COLORS[color][::-1]) / np.maximum(it["tint"], 0.04)
    it["color"] += "+" + color
judge("hai mau", sc, np.clip(cv2.GaussianBlur(pic, (0, 0), 0.6), 0, 255).astype(np.uint8))

print()
print("KET QUA:", f"{fail} LOI" if fail else "TAT CA DAT")
sys.exit(1 if fail else 0)
