import sys

from tray_pipe import Pipe, cv2, empty_mat, frames, full, np, tray_with

fail = 0


def check(cond, msg):
    global fail
    if not cond:
        fail += 1
        print("  FAIL:", msg)


A = (700, 350, 20.0)
B = (1250, 700, -35.0)


def setup(trays):
    p = Pipe(empty_mat(), frames(trays, 1)[0], dt=0.2)
    p.hold(frames(trays), 0.6)
    p.confirm()
    _, t = p.hold(frames(trays), 4.0)
    return p, t


def by_pos(trays, pos):
    return min(trays, key=lambda t: np.hypot(*(np.asarray(t["pose"][0]) - pos[:2])) if t.get("pose") is not None else 1e9)


def show(name, trays):
    print(f"{name}:", [(full(t), t.get("count"), bool(t.get("confirmed")), sorted(set(t.get("slot_state", {}).values()))) for t in trays])


p, t = setup([(tray_with({}), *A), (tray_with({}), *B)])
show("1) hai khay rong, da xac nhan", t)
check(len(t) == 2 and all(x["confirmed"] and full(x) == [] and x["count"] == 0 for x in t), "khay rong phai trong 0 vat")
check(all(set(x["slot_state"].values()) == {"empty"} for x in t), "moi o phai empty")
learned = len(p.eng.tray_learn.learned)
check(learned == 2, f"ca 2 khay phai duoc hoc vao nen, dang {learned}")

o, t = p.hold(frames([(tray_with({"tru_vuong": "120"}), *A), (tray_with({}), *B)]), 3.0)
show("2) mot vat xam trong khay A", t)
check(full(by_pos(t, A)) == ["tru_vuong"] and full(by_pos(t, B)) == [], "vat xam phai o o tru_vuong khay A, khay B trong")

o, t = p.hold(frames([(tray_with({"tru_vuong": "white", "luc_giac": "white"}), *A), (tray_with({}), *B)]), 3.0)
show("3) hai vat trang cung mau khay", t)
check(full(by_pos(t, A)) == ["luc_giac", "tru_vuong"], "vat trang cung mau khay phai duoc nhan")
check(by_pos(t, A)["count"] == 2, "khay A phai dem 2 vat")
names = [x.get("shape") for x in o if x.get("shape")]
check(len(names) == len(set(names)), f"moi hinh chi mot vat: {names}")

o, t = p.hold(frames([(tray_with({"tru_vuong": "white", "luc_giac": "white", "tam_giac": "white"}, lift=(1, 1), gap=1.0),
                       *A), (tray_with({}), *B)]), 3.0)
show("4) vat nam sau trong o, khe ho 1 px", t)
check("tam_giac" in full(by_pos(t, A)), "vat nam sau trong o van phai duoc nhan")

fill = {"tru_vuong": "white", "luc_giac": "white", "tam_giac": "white"}
o, t = p.hold(frames([(tray_with(fill), *A), (tray_with({}), *B)]), 3.0)
before = {x["id"]: x.get("slot") for x in o if x.get("in_tray") is not None}
bgA = p.eng.bg.acc.copy()
A2 = (760, 420, 32.0)
o, t = p.hold(frames([(tray_with(fill), *A2), (tray_with({}), *B)]), 6.0)
show("5-6) dich 90 px + xoay 12 do khi dang co 3 vat", t)
check(full(by_pos(t, A2)) == ["luc_giac", "tam_giac", "tru_vuong"], "dich/xoay khay khi co vat thi van giu 3 o co vat")
from tray_pipe import scene
with_obj = scene([(tray_with(fill), *A2), (tray_with({}), *B)], 1).astype(np.float32)
no_obj = scene([(tray_with({}), *A2), (tray_with({}), *B)], 1).astype(np.float32)
obj_px = np.abs(with_obj - no_obj).max(2) > 25
to_empty = float(np.abs(p.eng.bg.acc[obj_px] - no_obj[obj_px]).mean())
to_obj = float(np.abs(p.eng.bg.acc[obj_px] - with_obj[obj_px]).mean())
print(f"    nen tai cho vat: lech so voi khay rong {to_empty:.1f}, lech so voi anh co vat {to_obj:.1f}")
check(to_empty < to_obj, "vat khong duoc bi hoc vao nen sau khi dich khay")

A3 = (760, 420, 212.0)
o, t = p.hold(frames([(tray_with(fill), *A3), (tray_with({}), *B)]), 6.0)
tA = by_pos(t, A3)
show("7) xoay khay 180 do", t)
check(full(tA) == ["luc_giac", "tam_giac", "tru_vuong"], "xoay 180 do van dung o")
c = np.asarray(tA["pose"][0])
u = np.array([np.cos(np.radians(-212.0)), np.sin(np.radians(-212.0))])
side_tt = float((np.asarray(tA["slots"]["tru_tron"]) - c) @ u)
side_cau = float((np.asarray(tA["slots"]["cau"]) - c) @ u)
check(side_tt < 0 < side_cau, "ten o phai di theo khay, khong bi lat")

o, t = p.hold(frames([(tray_with({"luc_giac": "white", "tam_giac": "white"}), *A3), (tray_with({}), *B)]), 3.0)
show("11) lay tru_vuong ra khoi khay A", t)
check(full(by_pos(t, A3)) == ["luc_giac", "tam_giac"], "lay vat ra thi o phai tro ve trong")

o, t = p.hold(frames([(tray_with({"luc_giac": "white"}), *A3), (tray_with({"tam_giac": "white"}), *B)]), 3.0)
show("9) chuyen tam_giac tu khay A sang khay B", t)
check(full(by_pos(t, A3)) == ["luc_giac"] and full(by_pos(t, B)) == ["tam_giac"], "vat chuyen khay phai doi sang khay B")

o, t = p.hold(frames([(tray_with({"luc_giac": "white", "cau": "blob"}), *A3), (tray_with({"tam_giac": "white"}), *B)]), 3.0)
tA = by_pos(t, A3)
show("12) vat khong ro hinh trong o cau", t)
check("cau" in full(tA) and tA["slot_state"]["cau"] in ("occupied_unknown", "occupied"), "vat chua ro hinh van phai tinh la co vat")
check(tA["count"] == 2, "khay A phai dem 2 vat ke ca vat chua ro hinh")

q = Pipe(empty_mat(), frames([(tray_with({"tru_tron": "white"}), *A)], 1)[0], dt=0.2)
_, t = q.hold(frames([(tray_with({"tru_tron": "white"}), *A)]), 5.0)
show("F) khay chua xac nhan (co vat san)", t)
check(t and set(t[0]["slot_state"].values()) == {"unknown"} and not t[0]["confirmed"], "chua xac nhan thi o phai unknown")
check(len(q.eng.tray_learn.learned) == 0, "chua xac nhan thi khong duoc hoc vao nen")

from slots import rect_fit
from tray import tray_pose
xs = np.linspace(-300, 300, 200)
cases = {"mot canh dai bi che": np.stack([xs, np.full_like(xs, 80.0)], 1),
         "chi con mot dau khay": np.stack([np.full(50, 300.0), np.linspace(-80, 80, 50)], 1),
         "bon canh day du": np.concatenate([np.stack([xs, np.full_like(xs, 80.0)], 1), np.stack([xs, np.full_like(xs, -80.0)], 1),
                                            np.stack([np.full(60, 300.0), np.linspace(-80, 80, 60)], 1),
                                            np.stack([np.full(60, -300.0), np.linspace(-80, 80, 60)], 1)])}
for name, pts in cases.items():
    pts = (pts + [900, 500]).astype(np.float32)
    hull = cv2.convexHull(pts)
    try:
        _, L, W, _ = tray_pose(rect_fit(pts, hull))
        ok = True
    except Exception as e:
        ok, L, W = False, 0, 0
        print("   loi:", type(e).__name__, e)
    print(f"rect_fit {name}: chay {'duoc' if ok else 'LOI'}, L={L:.0f} W={W:.0f}")
    check(ok, f"rect_fit khong duoc loi khi {name}")
_, L, W, _ = tray_pose(rect_fit((cases["bon canh day du"] + [900, 500]).astype(np.float32),
                                cv2.convexHull((cases["bon canh day du"] + [900, 500]).astype(np.float32))))
check(abs(L - 600) < 8 and abs(W - 160) < 8, f"rect_fit khay day du phai ra 600x160, ra {L:.0f}x{W:.0f}")

print("\nKET QUA:", f"{fail} LOI" if fail else "TAT CA DAT")
sys.exit(1 if fail else 0)
