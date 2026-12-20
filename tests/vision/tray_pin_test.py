import pathlib
import sys
import tempfile

from tray_pipe import np, scene, tray_with

from slots import TrayWatch

fail = 0


def check(cond, msg):
    global fail
    if not cond:
        fail += 1
        print("  FAIL:", msg)


MARKS = {0: [[100, 100], [160, 100], [160, 160], [100, 160]], 1: [[100, 900], [160, 900], [160, 960], [100, 960]],
         2: [[1700, 900], [1760, 900], [1760, 960], [1700, 960]], 3: [[1700, 100], [1760, 100], [1760, 160], [1700, 160]]}


def marks(dx=0, dy=0):
    return {k: (np.float32(v) + [dx, dy]) for k, v in MARKS.items()}


def frame(cx, cy, ang, seed):
    return scene([(tray_with({}), cx, cy, ang)], seed)


def run(w, cx, cy, ang, secs, t, dt=0.2, dx=0, dy=0, jitter=0):
    trays = []
    for i in range(int(round(secs / dt))):
        t += dt
        j = jitter if i % 2 else -jitter
        trays = w.update(frame(cx + j, cy, ang, i), None, 15000, t, mark_ids=marks(dx, dy))
    return trays, t


tmp = tempfile.TemporaryDirectory()
path = pathlib.Path(tmp.name) / "tray_pins.npz"
w = TrayWatch(sync=True, path=path)
t = 0.0
trays, t = run(w, 800, 500, 20.0, 1.0, t)
w.confirm()
trays, t = run(w, 800, 500, 20.0, 5.0, t)
print("1) xac nhan, 5 s:", [(x["confirmed"], x.get("pinned")) for x in trays])
check(trays and trays[0]["confirmed"] and not trays[0].get("pinned"), "chua du 10 s thi chua ghim")
trays, t = run(w, 800, 500, 20.0, 6.0, t)
print("2) dung yen them 6 s:", [(x["confirmed"], x.get("pinned")) for x in trays], "file", path.exists())
check(trays and trays[0].get("pinned"), "dung yen > 10 s thi phai ghim")
check(path.exists(), "ghim thi phai luu file")
pin_slots = dict(trays[0]["slots"])
trays, t = run(w, 800, 500, 20.0, 3.0, t, jitter=3)
moved = max(np.hypot(*(np.subtract(trays[0]["slots"][k], v))) for k, v in pin_slots.items())
print(f"3) khay rung +-3 px: o lech toi da {moved:.2f} px, con ghim {trays[0].get('pinned')}")
check(moved < 0.01 and trays[0].get("pinned"), "da ghim thi o khong duoc nhuc nhich")
check(set(trays[0]["slot_state"].values()) == {"empty"}, f"khay rong rung nhe thi moi o van trong: {trays[0]['slot_state']}")

trays, t = run(w, 804, 500, 20.0, 2.5, t)
got = np.asarray(trays[0]["pose"][0])
print(f"3b) khay bi cham lech 4 px: tam ghim {np.round(got, 1)}, trang thai {sorted(set(trays[0]['slot_state'].values()))}")
check(abs(got[0] - 804) < 1.5 and trays[0].get("pinned"), "lech that 4 px thi ghim lai o cho moi")
check(set(trays[0]["slot_state"].values()) == {"empty"}, "khay rong bi cham nhe thi cac o van trong")
trays, t = run(w, 800, 500, 20.0, 2.5, t)
pin_slots = dict(trays[0]["slots"])

w2 = TrayWatch(sync=True, path=path)
trays2, t = run(w2, 800, 500, 20.0, 0.4, t)
print("4) mo lai app:", [(x["confirmed"], x.get("pinned"), sorted(set(x.get("slot_state", {}).values()))) for x in trays2])
check(trays2 and trays2[0]["confirmed"] and trays2[0].get("pinned"), "mo lai app thi khay phai con ghim, khong can xac nhan lai")
check(trays2 and set(trays2[0]["slot_state"].values()) == {"empty"}, "mo lai app thi khay rong van bao trong")
moved = max(np.hypot(*(np.subtract(trays2[0]["slots"][k], v))) for k, v in pin_slots.items()) if trays2 else 99
check(moved < 0.5, f"mo lai app thi o phai dung cho cu (lech {moved:.2f} px)")

w3 = TrayWatch(sync=True, path=path)
trays3, t = run(w3, 830, 520, 20.0, 0.4, t, dx=30, dy=20)
got = np.asarray(trays3[0]["pose"][0]) if trays3 and trays3[0].get("pose") is not None else np.array([0, 0])
print(f"5) camera lech 30/20 px: khay xac nhan {trays3[0]['confirmed'] if trays3 else None}, tam {np.round(got)}")
check(trays3 and trays3[0]["confirmed"] and np.hypot(*(got - [830, 520])) < 4, "camera lech it thi ghim phai doi theo ma")

w4 = TrayWatch(sync=True, path=path)
trays4, t = run(w4, 800, 500, 20.0, 0.4, t, dx=400, dy=0)
print("6) ma lech 400 px:", [(x["confirmed"], x.get("pinned")) for x in trays4])
check(trays4 and not trays4[0]["confirmed"], "camera lech qua xa thi bo ghim cu")

trays, t = run(w, 880, 500, 20.0, 1.0, t)
still = trays[0].get("pinned")
trays, t = run(w, 880, 500, 20.0, 2.5, t)
got = np.asarray(trays[0]["pose"][0])
print(f"7) doi khay 80 px: sau 1 s ghim {still}, sau 3,5 s ghim {trays[0].get('pinned')}, tam {np.round(got)}")
check(still and not trays[0].get("pinned") and abs(got[0] - 880) < 4, "doi khay that thi sau 2 s phai bo ghim va theo khay")

for _ in range(25):
    t += 0.2
    trays = w.update(scene([], 5), None, 15000, t, mark_ids=marks())
w5 = TrayWatch(sync=True, path=path)
trays5, t = run(w5, 800, 500, 20.0, 0.4, t)
print("8) nhac khay di roi mo lai app:", [(x["confirmed"], x.get("pinned")) for x in trays5])
check(trays5 and not trays5[0]["confirmed"], "nhac khay di thi ghim phai bi xoa khoi file")

w6 = TrayWatch(sync=True, path=path)
trays, t = run(w6, 800, 500, 20.0, 1.0, t)
w6.confirm()
trays, t = run(w6, 800, 500, 20.0, 11.0, t)
check(trays and trays[0].get("pinned"), "ghim lai de thu anh rong hong")
import json
with np.load(str(path)) as z:
    meta, img = str(z["meta"]), z["img0"].copy()
bad = np.roll(img, 60, axis=1)
np.savez_compressed(str(path), meta=meta, n=1, img0=bad)
w7 = TrayWatch(sync=True, path=path)
trays7, t = run(w7, 800, 500, 20.0, 0.6, t)
print("9) anh rong trong file bi lech 60 px, mo lai app:", [(x["confirmed"], x.get("pinned")) for x in trays7])
check(trays7 and not trays7[0]["confirmed"], "anh rong hong thi phai bo, bat xac nhan lai")

w8 = TrayWatch(sync=True)
two = lambda a, b, seed: scene([(tray_with(a), 600, 330, 20.0), (tray_with(b), 1250, 700, -35.0)], seed)
t8 = 0.0
for i in range(5):
    t8 += 0.2
    w8.update(two({}, {}, i), None, 15000, t8, mark_ids=marks())
w8.confirm()
for i in range(3):
    t8 += 0.2
    tr8 = w8.update(two({}, {}, i), None, 15000, t8, mark_ids=marks())
first = {id(it): it["ref"]["img"].copy() for it in w8.items}
for it in w8.items:
    if it["c"][0] > 900:
        it["ref"]["ok"] = {k: False for k in it["ref"]["ok"]}
w8.confirm()
for i in range(3):
    t8 += 0.2
    tr8 = w8.update(two({"tru_vuong": "white"}, {}, i), None, 15000, t8, mark_ids=marks())
left = next(it for it in w8.items if it["c"][0] < 900)
right = next(it for it in w8.items if it["c"][0] > 900)
same_left = np.array_equal(left["ref"]["img"], first[id(left)])
print(f"10) xac nhan lan 2 khi khay trai da xac nhan (va dang co vat): anh rong khay trai giu nguyen {same_left}, "
      f"khay phai xac nhan lai {all(right['ref']['ok'].values())}")
check(same_left, "xac nhan lan 2 khong duoc chup lai khay da xac nhan")
check(all(right["ref"]["ok"].values()), "khay chua xac nhan phai duoc xac nhan")

print("\nKET QUA:", f"{fail} LOI" if fail else "TAT CA DAT")
sys.exit(1 if fail else 0)
