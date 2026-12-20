import pathlib
import random
import sys

HERE = pathlib.Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parents[1] / "vision"))
from track import Tracker

fail = 0


def check(cond, msg):
    global fail
    if not cond:
        fail += 1
        print("  FAIL:", msg)


def obj(cx, cy, shape, size=50.0, score=0.95):
    return {"cx": cx, "cy": cy, "shape": shape, "size": size, "score": score}


truth = [(300, 200, "tam_giac"), (600, 400, "cau"), (900, 250, "luc_giac")]
rng = random.Random(int(sys.argv[1]) if len(sys.argv) > 1 else 3)
tr = Tracker()
outs = []
for k in range(60):
    objs = []
    for x, y, s in truth:
        if rng.random() < 0.1:
            continue
        shape = s if rng.random() > 0.2 else rng.choice(["tru_tron", "tru_vuong", None])
        objs.append(obj(x + rng.uniform(-1.5, 1.5), y + rng.uniform(-1.5, 1.5), shape))
    if rng.random() < 0.15:
        objs.append(obj(rng.uniform(100, 1100), rng.uniform(100, 600), "tru_vuong", size=30))
    outs.append(tr.update(objs))
late = outs[10:]
ids = {}
flips = 0
for out in late:
    for o in out:
        t = min(truth, key=lambda t: abs(t[0] - o["cx"]) + abs(t[1] - o["cy"]))
        if abs(t[0] - o["cx"]) > 5:
            flips += 1000
            continue
        ids.setdefault(t[2], set()).add(o["id"])
        if o["shape"] != t[2]:
            flips += 1
check(flips == 0, f"sau 10 khung, ten van sai hoac lan vung nhieu: {flips}")
check(all(len(v) == 1 for v in ids.values()) and len(ids) == 3, f"so thu tu vat bi doi: {ids}")
shown = sum(len(o) for o in late)
print(f"3 vat, 20% khung nhan sai ten, 10% khung mat vat, 15% khung co dom nhieu: "
      f"sau 10 khung ten dung het, so thu tu co dinh {sorted(min(v) for v in ids.values())}, hien {shown} lan / 50 khung")

tr = Tracker()
first = None
for k in range(30):
    out = tr.update([obj(200 + 12 * k, 300, "tru_vuong")])
    if k == 2:
        check(len(out) == 1, "vat moi phai hien sau 3 khung")
        first = out[0]["id"]
    if k < 2:
        check(len(out) == 0, f"vat moi hien qua som o khung {k + 1}")
check(out and out[0]["id"] == first, "vat di chuyen 12 px/khung bi doi so thu tu")
print("vat di chuyen 12 px moi khung: giu nguyen so thu tu; vat moi hien sau 3 khung")

tr = Tracker()
for k in range(5):
    tr.update([obj(400, 400, "cau")])
for k in range(5):
    check(tr.update([]) == [], "vat bi lay ra ma van hien")
out = tr.update([obj(401, 400, "cau")])
check(out and out[0]["id"] == 1, "vat mat 5 khung roi hien lai bi doi so thu tu")
for k in range(7):
    tr.update([])
out = tr.update([obj(400, 400, "cau")])
check(out == [], "vat mat lau roi hien lai phai cho du 3 khung nhu vat moi")
print("vat mat 5 khung giu so cu; mat qua 6 khung thi tinh la vat moi")

tr = Tracker()
out = []
for k in range(4):
    out = tr.update([obj(500, 300, "tru_tron"), obj(520, 300, "tru_vuong", size=20)])
check(len(out) == 2 and len({o["id"] for o in out}) == 2, "2 vat sat nhau bi gop so thu tu")
print("2 vat sat nhau (cach 20 px): 2 so thu tu rieng")
import statistics

tr = Tracker()
nr = random.Random(5)
xs, ys = [], []
for k in range(40):
    out = tr.update([obj(500 + nr.gauss(0, 0.8), 300 + nr.gauss(0, 0.8), "tru_vuong")])
    if k >= 20:
        xs.append(out[0]["cx"])
        ys.append(out[0]["cy"])
sd = max(statistics.pstdev(xs), statistics.pstdev(ys))
err = max(abs(statistics.mean(xs) - 500), abs(statistics.mean(ys) - 300))
check(sd < 0.45 and err < 0.3, f"vat dung yen, nhieu 0.8 px: rung {sd:.2f} px, lech {err:.2f} px")
print(f"vat dung yen, tam rung 0.8 px: sau lam muot rung {sd:.2f} px, lech trung binh {err:.2f} px")

tr = Tracker()
worst = 0.0
for k in range(20):
    x = 200 + 12 * k
    out = tr.update([obj(x, 300, "tru_vuong")])
    if out:
        worst = max(worst, abs(out[0]["cx"] - x))
check(worst < 1.0, f"vat di chuyen ma vi tri tre {worst:.1f} px")
print(f"vat di chuyen 12 px/khung: vi tri lam muot tre toi da {worst:.1f} px")

tr = Tracker()
for k in range(10):
    o = obj(400, 400, "tru_vuong")
    o["rot"] = 89.5 if k % 2 else 0.5
    out = tr.update([o])
r = out[0]["rot"]
check(min(r, 90 - r) < 1.0, f"goc hinh vuong 89.5/0.5 do lam muot ra {r:.1f} do")
print(f"goc hinh vuong dao giua 89.5 va 0.5 do: lam muot ra {r:.1f} do (khong ra 45)")
print("\nKET QUA:", f"{fail} LOI" if fail else "TAT CA DAT")
sys.exit(1 if fail else 0)
