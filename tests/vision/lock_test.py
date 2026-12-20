import pathlib
import sys

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[2] / "vision"))
from track import Tracker

fail = 0


def check(cond, msg):
    global fail
    if not cond:
        fail += 1
        print("  FAIL:", msg)


def obj(x, y, size=80.0, shape="tru_tron"):
    return {"cx": x, "cy": y, "size": size, "shape": shape, "score": 0.95, "rot": 0.0}


tr = Tracker()
t = 0.0
dt = 0.1
out = []
for _ in range(20):
    t += dt
    out = tr.update([obj(500, 400)], t)
check(out and not out[0]["locked"], "chua du 3 giay thi chua duoc khoa")
for _ in range(15):
    t += dt
    out = tr.update([obj(500, 400)], t)
check(out and out[0]["locked"] and out[0]["shape"] == "tru_tron", "tren 3 giay phai khoa vao tru tron")
tid = out[0]["id"] if out else None
print(f"1) nhan 3,5 giay: so {tid}, khoa = {out[0]['locked'] if out else None}")

x, ok = 500, True
for k in range(20):
    t += dt
    x += 60
    o = obj(x, 400 + (k % 3) * 10, size=160.0, shape=None if k % 2 else "tru_vuong")
    out = tr.update([o], t)
    ok = ok and len(out) == 1 and out[0]["id"] == tid and out[0]["shape"] == "tru_tron"
print(f"2) day bang tay 60 px/khung, dinh tay (co gap doi), khung thi '?' khung thi sai ten: giu so {tid} va ten = {ok}")
check(ok, "bi day di phai giu nguyen so va ten")

for _ in range(5):
    t += dt
    out = tr.update([], t)
check(len(out) == 1 and out[0]["id"] == tid and out[0]["held"], "bi che 0,5 giay van phai giu")
t += dt
out = tr.update([obj(x + 20, 400, shape=None)], t)
check(len(out) == 1 and out[0]["id"] == tid and not out[0]["held"], "hien lai phai noi vao so cu")
print(f"3) bi tay che 0,5 giay roi hien lai: van so {out[0]['id'] if out else None}")

for _ in range(12):
    t += dt
    out = tr.update([], t)
check(out == [], "lay vat di qua 1 giay thi phai bo")
print(f"4) lay vat di 1,2 giay: con {len(out)} vat")

tr2 = Tracker()
t2 = 0.0
for _ in range(10):
    t2 += dt
    out2 = tr2.update([obj(300, 300, shape="luc_giac")], t2)
first = out2[0]["id"]
t2 += dt
out2 = tr2.update([obj(420, 300, shape="luc_giac")], t2)
for _ in range(3):
    t2 += dt
    out2 = tr2.update([obj(420, 300, shape="luc_giac")], t2)
check(out2 and out2[0]["id"] != first, "vat chua khoa nhay xa thi la vat moi (nhu cu)")
print(f"5) vat chua khoa nhay 120 px: so cu {first} -> so moi {out2[0]['id'] if out2 else None}")
tr3 = Tracker()
t3 = 0.0
for _ in range(35):
    t3 += dt
    out3 = tr3.update([obj(600, 400)], t3)
cyl = out3[0]["id"]
for k in range(8):
    t3 += dt
    out3 = tr3.update([obj(600, 400), obj(420 + 10 * k, 420, size=200.0, shape=None)], t3)
for _ in range(5):
    t3 += dt
    out3 = tr3.update([obj(560, 410, size=260.0, shape=None)], t3)
merged = [o["id"] for o in out3]
for _ in range(5):
    t3 += dt
    out3 = tr3.update([obj(470, 430, size=200.0, shape=None), obj(612, 404)], t3)
after = {o["id"]: round(o["cx"]) for o in out3}
print(f"6) tay vao truoc roi cham tru tron da khoa: khi dinh {merged}, khi tay rut ra tru tron so {cyl} o x = {after.get(cyl)}")
check(merged == [cyl], "khi dinh tay, mang phai thuoc vat da khoa")
check(after.get(cyl) == 612, "tay rut ra thi vat khoa phai bam theo tru tron, khong theo tay")
tr4 = Tracker()
t4 = 0.0
for _ in range(35):
    t4 += dt
    out4 = tr4.update([obj(800, 500)], t4)
lid = out4[0]["id"]
for _ in range(50):
    t4 += dt
    out4 = tr4.update([], t4, covered=lambda o: True)
kept = [o["id"] for o in out4]
for _ in range(12):
    t4 += dt
    out4 = tr4.update([], t4, covered=lambda o: False)
print(f"7) tay/tay may che vat khoa 5 giay: van giu {kept}; tay roi di ma khong thay vat 1,2 giay: con {[o['id'] for o in out4]}")
check(kept == [lid], "dang bi che thi phai giu vat khoa (khong gioi han 1 giay)")
check(out4 == [], "het che ma khong thay vat thi phai xoa")
print("\nKET QUA:", f"{fail} LOI" if fail else "TAT CA DAT")
sys.exit(1 if fail else 0)
