import json
import math
import pathlib
import sys
import time

import numpy as np

HERE = pathlib.Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
from fakebase import FakeLink, Real
from aim import DEG_US, Aim, Turner, click_goal, us_deg
from basectl import BaseFollow
from camera import Camera

fail = 0


def check(cond, msg):
    global fail
    if not cond:
        fail += 1
        print("  FAIL:", msg)


WIDE = [(-65, 155), (-30, 225), (5, 145), (38, 230), (62, 160)]
rng = np.random.default_rng(4)


def learn(real, spots, noise=1.5, click=8.0):
    a = Aim({"axis": list(real.axis + rng.normal(0, click, 2))})
    for ang, r in spots:
        xy = real.spot(ang, r)
        us, far = real.pulse(xy)
        a.teach(xy, round(us + math.degrees(rng.normal(0, noise) / far) * DEG_US))
    return a


def grid(real, aim):
    return [real.miss(aim, real.spot(a, r)) for a in range(-75, 76, 15) for r in (130, 180, 230)]


print("== 1. chieu quay: nhieu us hon la quay nguoc chieu kim dong ho, 1665 us la huong thang")
a = Aim({"axis": [0, 0], "rows": [[200, 0, 1665]]})
check(abs(a.look([200, 0])["us"] - 1665) <= 1, f"thang: {a.look([200, 0])}")
check(abs(a.look([0, -200])["us"] - 400) < 25 and abs(a.look([0, -200])["deg"] - 180) < 2, f"ben phai 90 do: {a.look([0, -200])}")
v = a.look([200 * math.cos(1.0), 200 * math.sin(1.0)])
check(abs(v["us"] - (1665 + math.degrees(1.0) * DEG_US)) < 20 and abs(v["dist"] - 200) < 1, f"ben trai: {v}")
check(us_deg(1665) == 90 and us_deg(400) == 180, "doi us sang do sai")
check(Aim().look([1, 2]) is None and Aim({"axis": [0, 0]}).look([1, 2]) is None, "chua hieu chinh ma van tinh")

print("== 2. day 5 diem co sai so ngam 1,5 mm: do chinh xac tren ca vung quay, dat tay may huong nao cung duoc")
means, tops, sure = [], [], []
for phi in (0, 90, 180, -90, 137, -178):
    for _ in range(6):
        real = Real([rng.uniform(100, 220), rng.uniform(-60, 200)], phi, rng.uniform(-12, 12), rng.uniform(0.985, 1.015))
        aim = learn(real, WIDE)
        e = grid(real, aim)
        means.append(np.mean(e))
        tops.append(max(e))
        sure.append(np.mean([aim.look(real.spot(a, 180))["sd"] for a in (-70, 0, 70)]))
print(f"  5 diem: sai trung binh {np.mean(means):.2f} mm, lon nhat {max(tops):.2f} mm, tu bao +-{np.mean(sure):.2f} mm")
check(np.mean(means) < 1.6 and max(tops) < 8, "day 5 diem ma van sai nhieu")
real = Real([185, 185], 180, 9.3, 1.01)
exact = learn(real, WIDE, noise=0.0, click=8.0)
check(max(grid(real, exact)) < 2.0, f"ngam dung thi phai gan nhu dung: {max(grid(real, exact)):.2f} mm")
one = learn(real, WIDE[2:3])
check(one.look(real.spot(-60, 200))["sd"] > 3 * np.mean(sure), "day 1 diem phai tu bao sai so lon hon han")

print("== 3. diem day sai, luu de, xoa")
aim = learn(real, WIDE + [(-10, 190)], noise=0.8)
check(aim.worst() is None, f"diem tot ma bao lech: {aim.miss}")
xy = real.spot(20, 180)
aim.teach(xy, real.pulse(xy)[0] + 120)
check(aim.worst() == 7, f"khong chi ra diem sai: {aim.miss}")
aim.teach([xy[0] + 2, xy[1]], real.pulse([xy[0] + 2, xy[1]])[0])
check(len(aim.rows) == 7 and aim.worst() is None, "luu lai cung cho phai thay diem cu")
check(aim.drop("3")[0] and len(aim.rows) == 6 and not aim.drop("9")[0] and not aim.drop("x")[0], "xoa diem sai")
back = Aim(json.loads(json.dumps(aim.dump())))
check(back.look(xy) == aim.look(xy), "luu ra file roi doc lai bi khac")

print("== 4. quay de qua ESP32 gia, firmware moi va cu")
KHIT = {"kind": "khit", "sure": True, "slots": {"tru_vuong": (500, 500)}, "slot_mm": {"tru_vuong": real.spot(40, 160)}}


def plan(xy, ready=True, slot=None):
    return {"ready": ready, "pick": {"name": "trụ vuông", "mm": list(xy)},
            "place": {"tray": "khit", "tray_name": "khay khít", "slot": "tru_vuong", "mm": slot or KHIT["slot_mm"]["tru_vuong"]}}


def turner(link, rows=True):
    t = Turner(BaseFollow(opener=lambda: link))
    t.aim = learn(real, WIDE, noise=0.0) if rows else Aim({"axis": [185, 185]})
    return t


for fine, lim in ((True, 1.0), (False, 7.6)):
    link = FakeLink(fine)
    t = turner(link)
    at = real.spot(-50, 200)
    ok, msg = t.go({"what": "vật trụ vuông", "mm": at, "z": 50})
    want = t.aim.look(at)["us"]
    check(ok and len(link.sent) == 1 and link.sent[0].startswith("u0" if fine else "s0"), f"{ok} {msg} {link.sent}")
    check(abs(link.us - want) <= lim, f"de o {link.us}, can {want}")
    print(f"  firmware {'moi' if fine else 'cu'}: {link.sent[0]} | {msg}")
    n = link.us
    check(t.base.nudge(-1) and (link.us == n - 1 if fine else abs(link.us - n + DEG_US) < 0.01), f"nhich -1: {n} -> {link.us}")
    check(t.base.nudge(50) and abs(link.us - n - 50) <= (1.0 if fine else 21.1), f"nhich +50: {link.us}")
    link.us = 2780
    check(t.base.nudge(50) and link.us <= 2789 + 1, f"nhich qua gioi han: {link.us}")

print("== 5. khong gui khi khong nen gui")
link = FakeLink()
t = turner(link)
back = real.spot(170, 200)
ok, msg = t.go({"what": "vật trụ vuông", "mm": back, "z": 50})
check(not ok and "ngoài tầm quay" in msg and not link.sent, f"sau lung: {msg}")
ok, msg = t.go({"what": "vật trụ vuông", "mm": real.spot(0, 20), "z": 50})
check(not ok and "quá gần" in msg and not link.sent, f"sat truc: {msg}")
link.stuck = True
ok, msg = t.go({"what": "vật trụ vuông", "mm": real.spot(30, 200), "z": 50})
check(not ok and "không nhận lệnh" in msg, f"dung khan cap phai bao: {msg}")
link.stuck = False
link.dead = True
ok, msg = t.go({"what": "vật trụ vuông", "mm": real.spot(30, 200), "z": 50})
check(not ok and "Mat ket noi" in msg, f"rut cap: {msg}")
link.dead = False
check(t.go({"what": "vật trụ vuông", "mm": real.spot(30, 200), "z": 50})[0], "cam lai cap phai chay tiep")
raw = turner(link, rows=False)
n = len(link.sent)
ok, msg = raw.go({"what": "vật trụ vuông", "mm": real.spot(30, 200), "z": 50})
check(not ok and "chưa hiệu chỉnh" in msg and len(link.sent) == n, f"chua hieu chinh: {msg}")
link.us = real.pulse(real.spot(30, 200))[0]
ok, msg = raw.save()
check(ok and raw.aim.model is not None and abs(raw.aim.look(real.spot(30, 200))["us"] - link.us) < 2, f"luu diem dau: {msg}")

raw.goal = {"what": "điểm vừa bấm", "mm": [190.0, 200.0], "z": 0.0}
ok, msg = raw.save()
check(not ok and "quá gần" in msg and len(raw.aim.rows) == 1, f"luu diem sat truc: {msg}")

print("== 6. tu quay: moi quyet dinh chi quay 1 lan, vat doi cho moi quay lai")


def settle(t):
    end = time.monotonic() + 2
    while t.busy and time.monotonic() < end:
        time.sleep(0.01)


link = FakeLink()
t = turner(link)
t.follow(plan(real.spot(-40, 200), ready=False))
settle(t)
check(not link.sent, "chua san sang ma da quay")
for k in range(5):
    t.follow(plan(real.spot(-40, 200 + 0.2 * k)))
    settle(t)
check(len(link.sent) == 1, f"phai quay dung 1 lan: {link.sent}")
t.follow(plan(real.spot(10, 180)))
settle(t)
check(len(link.sent) == 2 and t.plan["pick"]["mm"] == real.spot(10, 180), f"vat doi cho: {link.sent}")

print("== 7. trang thai cho trang web, giu ke hoach khi vat da bi gap")
st = t.state(None, [KHIT])
check(st["pick"] is None and st["place"]["what"] == "ô trụ vuông (khay khít)" and st["place"]["why"] is None, f"{st['place']}")
moved = dict(KHIT, slot_mm={"tru_vuong": real.spot(45, 170)})
check(math.dist(t.state(None, [moved])["place"]["mm"], real.spot(45, 170)) < 0.1, "khay xe dich thi phai lay tam o moi")
check(math.dist(t.state(None, [])["place"]["mm"], real.spot(40, 160)) < 0.1, "khong thay khay thi dung tam o luc chon")
st = t.state(plan(real.spot(-100, 200)), [KHIT])
check(st["pick"]["why"] == "ngoài tầm quay của đế", f"{st['pick']}")
json.dumps(st)

print("== 8. bam vao anh: gan vat hoac o thi lay dung tam, khong thi lay diem tren ban")
cam = Camera()
cam.mark_xy = {1: np.array([-150.0, -80.0, 0.0]), 2: np.array([60.0, -60.0, 0.0])}
cam.set_base()
pts = np.array([[10.0, 20.0], [-40.0, 90.0]])
check(np.abs(cam.world(cam.table(pts)) - pts).max() < 1e-9, "doi mm ban <-> camera khong khop")
mm = [120.0, 60.0]
px = cam.project(cam.world([mm]), 50.0)[0]
o = {"mx": 120.0, "my": 60.0, "fx": px[0], "fy": px[1], "shape": "cau"}
g = click_goal(cam, [o], [KHIT], px[0] + 20, px[1] - 10)
check(g["what"] == "vật quả cầu" and g["mm"] == mm, f"{g}")
g = click_goal(cam, [o], [KHIT], 510, 505)
check(g["what"] == "ô trụ vuông (khay khít)", f"{g}")
px = cam.project(cam.world([[30.0, 100.0]]), 0.0)[0]
g = click_goal(cam, [o], [KHIT], *px)
check(g["what"] == "điểm vừa bấm" and math.dist(g["mm"], [30, 100]) < 0.2, f"{g}")

print()
print("KET QUA:", f"{fail} LOI" if fail else "TAT CA DAT")
sys.exit(1 if fail else 0)
