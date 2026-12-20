import math
import pathlib
import sys
import tempfile

HERE = pathlib.Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
sys.path.insert(0, str(HERE.parents[1] / "vision"))
import synth
from seg import find_objects
from shapes import classify
from tray import Trays, split_tray

fail = 0


def check(cond, msg):
    global fail
    if not cond:
        fail += 1
        print("  FAIL:", msg)


def detect(img, thr=0.6):
    objs, _ = find_objects(img, thr, 400)
    return split_tray(objs, 15000)


store = Trays(pathlib.Path(tempfile.mkdtemp()) / "trays.json")
for kind in ("khit", "rong"):
    img, truth, info = synth.scene(11, tray=kind)
    t, objs = detect(img)
    check(t is not None, f"{kind}: khong thay khay")
    if t is None:
        continue
    check(len(objs) == len(truth), f"{kind}: so vat ngoai khay {len(objs)} != {len(truth)}")
    for shape, (x, y) in info["slots"].items():
        err = store.teach(kind, t["hull"], x, y, shape)
        check(err is None, f"{kind}: day o {shape} loi {err}")
    print(f"{kind}: da day {len(info['slots'])} o, khay dai {store.data[kind]['L']:.0f} px")

check(store.teach("khit", t["hull"], 5, 5, "cau") == "Điểm bấm nằm ngoài khay", "bam ngoai khay van nhan")

for kind in ("khit", "rong"):
    for k, (dx, dy, da) in enumerate([(0, 0, 0.0), (14, -9, 0.04), (-12, 8, -0.05), (6, 4, 0.06)]):
        img, truth, info = synth.scene(30 + k, tray=kind, tray_center=(375 + dx, 565 + dy), tray_angle=0.03 + da)
        t, objs = detect(img)
        check(t is not None, f"{kind} lan {k}: khong thay khay")
        if t is None:
            continue
        loc = store.locate(t["hull"], "auto")
        check(loc["type"] == kind, f"{kind} lan {k}: nhan kieu khay {loc['type']}")
        worst = max(math.hypot(loc["slots"][s][0] - p[0], loc["slots"][s][1] - p[1]) for s, p in info["slots"].items())
        print(f"{kind} lan {k}: doi ({dx},{dy}) xoay {math.degrees(da):+.1f} do -> kieu {loc['type']}, o lech toi da {worst:.1f} px")
        check(worst < 4.0, f"{kind} lan {k}: o lech {worst:.1f} px")
        classify(objs)
        for tr in truth:
            o = min(objs, key=lambda o: math.hypot(o["cx"] - tr["center"][0], o["cy"] - tr["center"][1]))
            check(o["shape"] == tr["shape"], f"{kind} lan {k}: {tr['shape']} nhan thanh {o['shape']}")

for kind in ("khit", "rong"):
    img, truth, info = synth.scene(60, tray=kind, tone=0.62)
    t, objs = detect(img, 0.8)
    check(t is not None, f"vat xam, {kind}: khong thay khay")
    if t is None:
        continue
    check(len(objs) == len(truth), f"vat xam, {kind}: thay {len(objs)} vat, can {len(truth)}")
    loc = store.locate(t["hull"], "auto")
    worst = max(math.hypot(loc["slots"][s][0] - p[0], loc["slots"][s][1] - p[1]) for s, p in info["slots"].items())
    classify(objs)
    right = sum(1 for tr in truth if min(objs, key=lambda o: math.hypot(o["cx"] - tr["center"][0], o["cy"] - tr["center"][1]))["shape"] == tr["shape"])
    print(f"vat xam, khay {kind} (nguong 0.8): kieu {loc['type']}, o lech toi da {worst:.1f} px, nhan dung {right}/{len(truth)}")
    check(loc["type"] == kind and worst < 4.0 and right == len(truth), f"vat xam, khay {kind} sai")

loc = store.locate(t["hull"], "khit")
check(loc["type"] == "khit", "chon tay kieu khay khong theo")
img, truth, _ = synth.scene(50)
t, objs = detect(img)
check(t is None, "khong co khay ma van thay khay")
check(len(objs) == len(truth), "khong co khay: thieu vat")
store2 = Trays(store.path)
check(store2.taught().keys() == {"khit", "rong"}, "doc lai file so do khay sai")
store2.clear("rong")
check(Trays(store.path).taught().keys() == {"khit"}, "xoa so do khay khong luu")
fx = Trays(pathlib.Path(tempfile.mkdtemp()) / "trays.json")
check(fx.locate_fixed("auto") is None, "chua day ma da co o co dinh")
pts = {"cau": (300, 560), "tam_giac": (400, 562), "luc_giac": (500, 564), "tru_vuong": (600, 566), "tru_tron": (700, 568)}
for sh, (x, y) in pts.items():
    check(fx.teach_fixed("khit", x, y, sh) is None, f"day o co dinh {sh}")
check(fx.teach_fixed("la", 1, 1, "cau") == "Chưa chọn kiểu khay", "kieu khay la van nhan")
loc = fx.locate_fixed("auto")
check(loc is not None and loc["type"] == "khit" and loc["fixed"] and loc["hull"] is None, "khong ra khay co dinh")
check(loc is not None and all(abs(loc["slots"][k][0] - x) < 1e-6 and abs(loc["slots"][k][1] - y) < 1e-6 for k, (x, y) in pts.items()), "vi tri o co dinh sai")
check(fx.locate_fixed("rong") is None, "chon khay rong ma van ra o cua khay khit")
check(fx.shapes("khit") == sorted(pts), "danh sach o da day sai")
fx2 = Trays(fx.path)
check(fx2.locate_fixed("khit") is not None and len(fx2.locate_fixed("khit")["slots"]) == 5, "doc lai o co dinh tu file sai")
print("o khay co dinh: day 5 o, tim lai dung vi tri, doc lai tu file dung")
print("\nKET QUA:", f"{fail} LOI" if fail else "TAT CA DAT")
sys.exit(1 if fail else 0)
