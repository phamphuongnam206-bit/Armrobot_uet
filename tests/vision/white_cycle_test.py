import pathlib
import sys
import tempfile
import time

import numpy as np

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
from scene3d import cv2, lay
from whitetable import WhiteScene, bench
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
img, found, cam = bench()
SPOT = {"tru_vuong": (-75, 100, 20), "cau": (45, 110, 0), "tam_giac": (-90, -60, 40), "luc_giac": (100, 60, 10), "tru_tron": (90, -40, 0)}
SETS = [(("khit", -150, 30, 80), "vang", {"tru_vuong": "do", "cau": "xanh_duong", "tam_giac": "xanh_la", "luc_giac": "den", "tru_tron": "tim"}),
        (("rong", -150, 30, 80), "den", {"tru_vuong": "xanh_troi", "cau": "cam", "tam_giac": "hong", "luc_giac": "xanh_dam", "tru_tron": "nau"})]
patch = img[400:800, 840:1020].copy()
skin = cv2.morphologyEx(arm_mask(patch).astype(np.uint8), cv2.MORPH_CLOSE, np.ones((25, 25), np.uint8)) > 0


def picture(k, done, arm=None):
    tray, color, paint = SETS[k]
    sc = WhiteScene(img, cam, found, 7 + k, level=(215, 170)[k])
    t = sc.paint(sc.tray(*tray, full=list(done), slot=0.65 * sc.top / 255.0), color)
    for o in sc.items:
        sc.paint(o, paint[o["shape"]])
    truth = {}
    for s, (x, y, deg) in SPOT.items():
        if s not in done:
            truth[s] = sc.paint(sc.add(s, x, y, deg), paint[s])
    pic = sc.draw()
    if arm is not None:
        h, w = skin.shape
        x0, y0 = int(arm[0] - w / 2), int(arm[1] - 60)
        for y in range(y0, 1080, h - 40):
            y1, x1 = min(1080, y + h), min(1920, x0 + w)
            cut = (slice(max(0, y), y1), slice(max(0, x0), x1))
            sub = (slice(max(0, -y), y1 - y), slice(max(0, -x0), x1 - x0))
            pic[cut][skin[sub]] = patch[sub][skin[sub]]
    return pic, t, truth


def play(eng, pic, sec):
    out = []
    for _ in range(int(round(sec / DT))):
        clock[0] += DT
        eng.step(pic, None)
        out.append(eng.decision)
    return out


k = int(sys.argv[1]) if len(sys.argv) > 1 else 0
kind = SETS[k][0][0]
eng = app.Engine(dict(app.DEFAULT_CFG, seg_mode="model"), pathlib.Path(tempfile.mkdtemp()), image=img)
eng.cam.fit({i: cam.quads[i] for i in cam.quads})
done, order = [], []
print(f"== ban trang, khay {kind} mau {SETS[k][1]}: chon vat, tay che, nhac di, dat vao o, lam vat tiep theo")
pic, t, truth = picture(k, done)
rows = play(eng, pic, 3.6)
start = next((i for i, d in enumerate(rows) if d["ready"]), None)
check(start is not None and start * DT < 2.5, f"lau san sang qua: {start} {rows[-1]['msg']} {rows[-1]['skipped']}")
seen = eng.state()["table"]
check(seen and seen["light"] and 100 < seen["level"] < 250 and seen["burn"] < 0.5, f"trang thai ban: {seen}")
for turn in range(5):
    pic, t, truth = picture(k, done)
    d = play(eng, pic, 0.3)[-1]
    if not d["ready"] or not d["pick"]:
        check(False, f"luot {turn}: khong san sang: {d['msg']} {d['skipped']}")
        break
    s = d["pick"]["shape"]
    c = cam.table(lay(t["p"], np.array([[SLOT_X[s], SLOT_Y[kind][s]]]))[0])
    a = float(np.linalg.norm(np.array(d["pick"]["mm"]) - truth[s]["mm"]))
    b = float(np.linalg.norm(np.array(d["place"]["mm"]) - c))
    check(d["place"]["slot"] == s and d["place"]["tray"] == kind, f"luot {turn}: o {d['place']}")
    check(a < 1.3 and b < 1.0, f"luot {turn} {s}: tam vat lech {a:.2f}, tam o lech {b:.2f} mm")
    print(f"  luot {turn + 1}: {d['pick']['name']} mau {SETS[k][2][s]}, tam vat lech {a:.2f} mm, tam o lech {b:.2f} mm")
    order.append(s)
    here = d["pick"]["id"]

    pic, _, _ = picture(k, done, arm=d["pick"]["px"])
    for d in play(eng, pic, 1.2)[5:]:
        check(not d["ready"], f"luot {turn}: vat dang bi tay che ma bao san sang")
        check(d["pick"] is not None and d["pick"]["id"] == here, f"luot {turn}: dang gap {s} ma doi y: {d['pick'] and d['pick']['shape']}")
        if d["ready"] or d["pick"] is None or d["pick"]["id"] != here:
            break

    done.append(s)
    slot = cam.project(lay(t["p"], np.array([[SLOT_X[s], SLOT_Y[kind][s]]])), TRAY_H[kind])[0]
    pic, _, _ = picture(k, done, arm=slot)
    play(eng, pic, 2.0)
    check([v["kind"] for v in eng.found_trays] == [kind], f"luot {turn}: tay tren khay lam mat khay {[v['kind'] for v in eng.found_trays]}")

    pic, _, _ = picture(k, done)
    rows = play(eng, pic, 2.6)
    tray = eng.found_trays[0]
    far = max(np.linalg.norm(np.array(tray["slot_mm"][v]) - cam.table(lay(t["p"], np.array([[SLOT_X[v], SLOT_Y[kind][v]]]))[0])) for v in SLOT_X)
    check(tray["sure"] and far < 1.2, f"luot {turn}: khay lech {far:.2f} mm sau khi dat vat")
    check(set(tray["occupied"]) == set(done), f"luot {turn}: o co vat {tray['occupied']}, dung {done}")
    check(rows[-1]["pick"] is None or rows[-1]["pick"]["shape"] not in done, f"luot {turn}: chon lai vat da xong {rows[-1]['pick']}")

check(len(order) == 5 and len(set(order)) == 5, f"thu tu {order}")
check(eng.decision["pick"] is None and eng.decision["msg"] == "Không còn vật nào ngoài khay", f"cuoi cung: {eng.decision['msg']} {eng.decision['skipped']}")
check(not [o for o in eng.snap["objs"] if o.get("in_tray") is None], "het vat ma van con vat ngoai khay")

print()
print("KET QUA:", f"{fail} LOI" if fail else "TAT CA DAT")
sys.exit(1 if fail else 0)
