import math
import pathlib
import sys

import numpy as np

ROOT = pathlib.Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "vision"))

from camera import turn
from decide import Decider, tray_gap, turn_gap
from dims import PERIOD, SLOT_ROT, SLOT_X, SLOT_Y, TRAY_L, TRAY_W, rect

fail = 0


def check(cond, msg):
    global fail
    if not cond:
        fail += 1
        print("  FAIL:", msg)


def tray(kind, x, y, deg=0.0, full=(), sure=True, still=True):
    a = math.radians(deg)
    at = lambda q: (np.asarray(q, float) @ turn(a).T + [x, y])
    mm = {s: tuple(at([[SLOT_X[s], SLOT_Y[kind][s]]])[0]) for s in SLOT_X}
    return {"kind": kind, "sure": sure, "still": still, "angle": deg % 360, "corners_mm": at(rect(TRAY_L, TRAY_W)).tolist(),
            "slot_mm": mm, "slots": {s: (v[0] * 3, v[1] * 3) for s, v in mm.items()},
            "slot_rot": {s: (deg + SLOT_ROT.get(s, 0.0)) % PERIOD.get(s, 360.0) if s in PERIOD else 0.0 for s in SLOT_X},
            "slot_state": {s: "occupied" if s in full else "empty" for s in SLOT_X}}


def thing(id_, shape, x, y, rot=0.0, **more):
    return dict({"id": id_, "shape": shape, "mx": x, "my": y, "fx": 3.0 * x, "fy": 3.0 * y, "rot": rot}, **more)


def run(d, objs, trays, t0=0.0, n=15, want="auto", blind=None):
    out = None
    for k in range(n):
        out = d.update(objs, trays, want, t0 + 0.1 * k, blind)
    return out


KHIT, RONG = tray("khit", 100, 200), tray("rong", 100, 100)
A, B, C = thing(1, "tru_vuong", 300, 200, 10), thing(2, "cau", 320, 60), thing(3, "tam_giac", 260, 20, 5)

print("== 1. chon vat gan o nhat, khay khit truoc")
r = run(Decider(), [A, B, C], [RONG, KHIT])
check(r["ready"] and r["msg"] == "Sẵn sàng", f"{r['msg']}")
check(r["pick"]["id"] == 1 and r["place"]["tray"] == "khit" and r["place"]["slot"] == "tru_vuong", f"{r['pick']} {r['place']}")
check(r["pick"]["mm"] == [300, 200], f"tam vat {r['pick']['mm']}")
check(r["place"]["mm"] == [150.6, 199.2], f"tam o {r['place']['mm']}")
check(r["turn"] == 35.0, f"xoay {r['turn']}")
check([n["id"] for n in r["next"]] == [3, 2] or [n["id"] for n in r["next"]] == [2, 3], f"tiep theo {r['next']}")
check(run(Decider(), [A], [RONG])["place"]["tray"] == "rong", "chi co khay rong thi dung khay rong")
check(run(Decider(), [A], [RONG, KHIT], want="rong")["place"]["tray"] == "rong", "chon tay khay rong")
r = run(Decider(), [A], [RONG], want="khit")
check(r["pick"] is None and r["msg"] == "Chưa thấy khay khít", r["msg"])

print("== 2. vat trong khay khong duoc chon")
inside = thing(5, "luc_giac", *KHIT["slot_mm"]["luc_giac"])
r = run(Decider(), [inside], [KHIT, RONG])
check(r["pick"] is None and r["msg"] == "Không còn vật nào ngoài khay" and not r["skipped"], f"{r['msg']} {r['skipped']}")
r = run(Decider(), [inside, B], [KHIT, RONG])
check(r["pick"]["id"] == 2, f"{r['pick']}")

print("== 3. vat dung roi duoc lam truoc vat sat nhau")
near = [thing(1, "tru_vuong", 210, 200), thing(2, "tru_tron", 243, 200), thing(3, "tam_giac", 330, 330)]
r = run(Decider(), near, [KHIT])
check(r["pick"]["id"] == 3 and r["note"] is None, f"{r['pick']} {r['note']}")
r = run(Decider(), near[:2], [KHIT])
check(r["pick"]["id"] in (1, 2) and r["note"], f"phai canh bao vuong: {r['note']}")

print("== 4. phai dung yen 1 giay moi san sang")
d = Decider()
check(not run(d, [A], [KHIT], n=9)["ready"], "0,8 giay da bao san sang")
check(run(d, [A], [KHIT], t0=0.9, n=3)["ready"], "1,1 giay van chua san sang")
moved = thing(1, "tru_vuong", 304, 200, 10)
check(not d.update([moved], [KHIT], "auto", 1.3)["ready"], "vat vua xe 4 mm ma van san sang")
check(run(d, [moved], [KHIT], t0=1.4, n=11)["ready"], "vat dung yen lai 1 giay phai san sang")
check(not run(Decider(), [A], [dict(KHIT, still=False)])["ready"], "khay con dich ma da san sang")

print("== 5. da chon thi giu, khong doi qua doi lai")
d = Decider()
run(d, [A, B, C], [KHIT])
closer = thing(3, "tam_giac", 90, 260, 5)
check(run(d, [A, B, closer], [KHIT], t0=2)["pick"]["id"] == 1, "dang chon vat 1 thi khong nhay sang vat khac")
check(run(d, [B, closer], [KHIT], t0=6)["pick"]["id"] == 3, "vat 1 mat thi chuyen sang vat gan nhat")

d = Decider()
run(d, [A, B], [RONG, KHIT], want="rong")
r = d.update([A, B], [RONG, KHIT], "auto", 1.5)
check(r["place"]["tray"] == "khit" and "bị che" not in r["msg"] and not r["ready"], f"doi loai khay phai doi ngay: {r['msg']} {r['place']}")
check(run(d, [A, B], [RONG, KHIT], t0=1.6, n=11)["ready"], "doi loai khay xong 1 giay phai san sang lai")
d = Decider()
tight = thing(1, "tru_vuong", 210, 200)
run(d, [tight, thing(2, "tru_tron", 243, 200)], [KHIT])
r = run(d, [tight, thing(2, "tru_tron", 243, 200), thing(3, "tam_giac", 330, 330)], [KHIT], t0=2)
check(r["pick"]["id"] == 3 and r["ready"], f"dang chon vat ket ma co vat dung roi thi doi sang vat roi: {r['pick']}")

print("== 6. vat dang chon bi che: giu quyet dinh, chua san sang")
d = Decider()
run(d, [A, B], [KHIT])
hid = dict(A, held=True)
r = run(d, [hid, B], [KHIT], t0=2, n=10)
check(r["pick"]["id"] == 1 and not r["ready"] and "bị che" in r["msg"], f"{r['msg']} {r['pick']}")
r = run(d, [hid, B], [KHIT], t0=3, n=45)
check(r["pick"]["id"] == 2 and r["ready"], f"bi che lau thi lam vat khac: {r['msg']} {r['pick']}")
d = Decider()
run(d, [A], [KHIT])
r = run(d, [hid], [KHIT], t0=2, n=60)
check(r["pick"]["id"] == 1 and not r["ready"], f"khong con vat khac thi van cho: {r['msg']}")
r = d.update([], [KHIT], "auto", 8.4)
check(r["pick"] is not None and not r["ready"], "vua mat dau chua toi 1 giay thi cho")
check(run(d, [], [KHIT], t0=9.5, n=3)["msg"] == "Không còn vật nào ngoài khay", "vat da duoc lay di")

print("== 7. ly do khong gap")
r = run(Decider(), [thing(7, None, 300, 200, touch=True), thing(8, None, 250, 20)], [KHIT])
check([s["why"] for s in r["skipped"]] == ["dính vật khác, chưa tách được", "chưa rõ hình"], f"{r['skipped']}")
check(r["pick"] is None and r["msg"] == "Chưa có vật nào gắp được", r["msg"])
r = run(Decider(), [thing(1, "cau", 300, 200, twin=True), thing(2, "cau", 330, 60, twin=False)], [KHIT])
check(r["pick"]["id"] == 2 and r["skipped"][0]["why"] == "có 2 vật cùng hình", f"{r['pick']} {r['skipped']}")
r = run(Decider(), [A], [dict(KHIT, sure=False)])
check(r["pick"] is None and r["skipped"][0]["why"] == "chưa rõ chiều khay", f"{r['skipped']}")
check(run(Decider(), [A], [])["msg"] == "Chưa thấy khay", "khong co khay")

print("== 8. o da co vat thi dung khay kia, het o thi bo qua")
full = tray("khit", 100, 200, full=("tru_vuong",))
check(run(Decider(), [A], [full, RONG])["place"]["tray"] == "rong", "o khay khit da co vat phai doi sang khay rong")
r = run(Decider(), [A, B], [full])
check(r["pick"]["id"] == 2 and r["skipped"][0]["why"] == "ô của hình này đã có vật", f"{r['pick']} {r['skipped']}")

print("== 9. thieu ma tren ban thi khong quyet dinh")
d = Decider()
run(d, [A], [KHIT])
r = run(d, [], [], t0=2, blind="Chưa thấy đủ 4 mã trên bàn")
check(r["pick"] is None and not r["ready"] and r["msg"].startswith("Chưa thấy đủ 4 mã"), r["msg"])

print("== 9b. vat hoac o nam ngoai tam quay cua de thi bo qua")


def pick(objs, trays, reach):
    d = Decider()
    for k in range(15):
        r = d.update(objs, trays, "auto", 0.1 * k, None, reach)
    return r


r = pick([A, B], [KHIT], lambda xy: "ngoài tầm quay của đế" if xy == (A["mx"], A["my"]) else None)
check(r["pick"]["id"] == 2 and r["skipped"] == [{"id": 1, "shape": "tru_vuong", "why": "ngoài tầm quay của đế"}], f"{r['pick']} {r['skipped']}")
r = pick([A], [KHIT], lambda xy: "ngoài tầm quay của đế" if tuple(xy) == KHIT["slot_mm"]["tru_vuong"] else None)
check(r["pick"] is None and r["skipped"][0]["why"] == "ô ngoài tầm quay của đế", f"{r['skipped']}")

print("== 10. goc xoay va khoang cach toi khay")
check(turn_gap(45, 10, "tru_vuong") == 35 and turn_gap(5, 85, "tru_vuong") == 10, "hinh vuong lap lai moi 90 do")
check(turn_gap(110, 5, "tam_giac") == -15 and turn_gap(0, 45, "tru_vuong") == 45, "goc xoay ngan nhat")
check(turn_gap(30, 80, "tru_tron") == 0, "tru tron khong can xoay")
t = tray("khit", 0, 0, 90)
check(abs(tray_gap(t, 0, TRAY_L / 2 + 10) - 10) < 1e-6 and abs(tray_gap(t, TRAY_W / 2 + 7, 0) - 7) < 1e-6, "khoang cach khay xoay 90 do")
check(tray_gap(t, 0, 0) < -20, "giua khay phai am")
r = run(Decider(), [thing(1, "tru_vuong", 300, 200, 80)], [tray("rong", 100, 200, 30)])
check(r["turn"] == -5.0, f"khay xoay 30 do: o 75 do, vat 80 do, phai xoay -5: {r['turn']}")

print()
print("KET QUA:", f"{fail} LOI" if fail else "TAT CA DAT")
sys.exit(1 if fail else 0)
