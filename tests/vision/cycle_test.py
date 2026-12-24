import pathlib
import sys
import tempfile
import time

import numpy as np

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
from scene3d import Scene, cv2, lay, load, solve
from bg import arm_mask
from dims import SLOT_X, SLOT_Y, TRAY_H
import app

fail = 0
DT = 0.1


def check(cond, msg):
    global fail
    if not cond:
        fail += 1
        print("  FAIL:", msg)


clock = [100.0]
time.monotonic = lambda: clock[0]
img = load("2026-12-20_nen_trong.png")
mk, found, cam = solve(img)
SPOT = {"tru_vuong": (-75, 100, 20), "cau": (45, 110, 0), "tam_giac": (-90, -60, 40), "luc_giac": (100, 60, 10), "tru_tron": (90, -40, 0)}
TRAY = ("khit", -150, 30, 80)
patch = img[400:800, 840:1020].copy()
skin = cv2.morphologyEx(arm_mask(patch).astype(np.uint8), cv2.MORPH_CLOSE, np.ones((25, 25), np.uint8)) > 0


def picture(done, arm=None):
    sc = Scene(img, cam, 7, light=(0.4, 0.5), noise=1.5)
    t = sc.tray(*TRAY, full=[s for s in done])
    truth = {}
    for s, (x, y, deg) in SPOT.items():
        if s not in done:
            truth[s] = sc.add(s, x, y, deg)
    pic = sc.draw()
    if arm is not None:
        h, w = skin.shape
        x0, y0 = int(arm[0] - w / 2), int(arm[1] - 60)
        y1, x1 = min(1080, y0 + h), min(1920, x0 + w)
        cut = (slice(max(0, y0), y1), slice(max(0, x0), x1))
        sub = (slice(max(0, -y0), y1 - y0), slice(max(0, -x0), x1 - x0))
        pic[cut][skin[sub]] = patch[sub][skin[sub]]
    return pic, t, truth


eng = app.Engine(dict(app.DEFAULT_CFG, seg_mode="model"), pathlib.Path(tempfile.mkdtemp()), image=img)


def play(pic, sec):
    out = []
    for _ in range(int(round(sec / DT))):
        clock[0] += DT
        eng.step(pic, None)
        out.append(eng.decision)
    return out


done, order = [], []
print("== chu trinh: chon vat, tay che vat, nhac di, dat vao o, lam vat tiep theo")
pic, t, truth = picture(done)
rows = play(pic, 3.6)
start = next((k for k, d in enumerate(rows) if d["ready"]), None)
check(start is not None and start * DT < 2.5, f"lau san sang qua: {start}")
for turn in range(5):
    pic, t, truth = picture(done)
    d = play(pic, 0.3)[-1]
    if not d["ready"] or not d["pick"]:
        check(False, f"luot {turn}: khong san sang: {d['msg']} {d['skipped']}")
        break
    s = d["pick"]["shape"]
    c = cam.table(lay(t["p"], np.array([[SLOT_X[s], SLOT_Y["khit"][s]]]))[0])
    a = float(np.linalg.norm(np.array(d["pick"]["mm"]) - truth[s]["mm"]))
    b = float(np.linalg.norm(np.array(d["place"]["mm"]) - c))
    check(d["place"]["slot"] == s and d["place"]["tray"] == "khit", f"luot {turn}: o {d['place']}")
    check(a < 0.8 and b < 0.6, f"luot {turn} {s}: tam vat lech {a:.2f}, tam o lech {b:.2f} mm")
    print(f"  luot {turn + 1}: {d['pick']['name']}, tam vat lech {a:.2f} mm, tam o lech {b:.2f} mm")
    order.append(s)
    here = d["pick"]["id"]

    pic, _, _ = picture(done, arm=d["pick"]["px"])
    for d in play(pic, 1.2)[5:]:
        check(not d["ready"], f"luot {turn}: vat dang bi tay che ma bao san sang")
        check(d["pick"] is not None and d["pick"]["id"] == here, f"luot {turn}: dang gap {s} ma doi y: {d['pick'] and d['pick']['shape']}")
        if d["ready"] or d["pick"] is None or d["pick"]["id"] != here:
            break

    done.append(s)
    slot = cam.project(lay(t["p"], np.array([[SLOT_X[s], SLOT_Y["khit"][s]]])), TRAY_H["khit"])[0]
    pic, _, _ = picture(done, arm=slot)
    play(pic, 2.0)
    check([v["kind"] for v in eng.found_trays] == ["khit"], f"luot {turn}: tay tren khay lam mat khay")

    pic, _, _ = picture(done)
    rows = play(pic, 2.6)
    tray = eng.found_trays[0]
    check(tray["sure"] and all(np.linalg.norm(np.array(tray["slot_mm"][k]) - cam.table(lay(t["p"], np.array([[SLOT_X[k], SLOT_Y["khit"][k]]]))[0])) < 0.8
                               for k in SLOT_X), f"luot {turn}: khay lech sau khi dat vat")
    check(set(tray["occupied"]) == {v for v in done if v != "cau"}, f"luot {turn}: o co vat {tray['occupied']}, dung {done}")
    check(rows[-1]["pick"] is None or rows[-1]["pick"]["shape"] not in done, f"luot {turn}: chon lai vat da xong {rows[-1]['pick']}")

check(len(order) == 5 and len(set(order)) == 5, f"thu tu {order}")
check(eng.decision["pick"] is None and eng.decision["msg"] == "Không còn vật nào ngoài khay", f"cuoi cung: {eng.decision['msg']} {eng.decision['skipped']}")
check(not [o for o in eng.snap["objs"] if o.get("in_tray") is None], "het vat ma van con vat ngoai khay")

print()
print("KET QUA:", f"{fail} LOI" if fail else "TAT CA DAT")
sys.exit(1 if fail else 0)
