import sys

from tray_pipe import REAL, Pipe, cv2, full, live

fail = 0


def check(cond, msg):
    global fail
    if not cond:
        fail += 1
        print("  FAIL:", msg)


def burst(name):
    return [live(name, i) for i in range(1, 6)]


FOUR = ["luc_giac", "tam_giac", "tru_tron", "tru_vuong"]
STEPS = [("s02_mot_vat", ["tru_vuong"], []), ("s03_bon_vat", FOUR, []), ("s04_cau_lech", FOUR, ["cau"]),
         ("s05_che_tay", FOUR, ["cau"]), ("s06_lay_ra", FOUR, []), ("s07_dich_xoay", FOUR, []),
         ("s08_xoay180", FOUR, [])]


def split(trays):
    left = [t for t in trays if t.get("pose") is not None and t["pose"][0][0] < 960]
    right = [t for t in trays if t.get("pose") is not None and t["pose"][0][0] >= 960]
    return (left[0] if left else None), (right[0] if right else None)


s01 = burst("s01_trong")
p = Pipe(cv2.imread(str(REAL / "2026-12-20_nen_trong.png")), s01[0])
_, t = p.hold(s01, 1.0)
print("0) chua xac nhan:", [(x.get("confirmed"), sorted(set(x.get("slot_state", {}).values()))) for x in t])
check(all(not x.get("confirmed") and set(x.get("slot_state", {}).values()) <= {"unknown"} for x in t),
      "chua xac nhan thi khong duoc bao trong")
p.confirm()
_, t = p.hold(s01, 5.0)
left, right = split(t)
print("1) khay rong (da xac nhan):", full(left) if left else None, full(right) if right else None)
check(left is not None and right is not None, "phai thay 2 khay")
check(left and right and full(left) == [] and full(right) == [] and left["confirmed"] and right["confirmed"],
      "2 khay rong phai bao trong")
ids_before = None
for name, want_l, want_r in STEPS:
    o, t = p.hold(burst(name), 5.0)
    left, right = split(t)
    got_l = full(left) if left else None
    got_r = full(right) if right else None
    objs = [(x.get("id"), x.get("shape"), x.get("slot")) for x in o if x.get("in_tray") is not None]
    print(f"{name}: khay khit (trai) {got_l} | khay rong (phai) {got_r} | che={bool(left and left.get('covered'))} | vat {objs}")
    check(got_l == want_l, f"{name}: khay trai mong doi {want_l}")
    check(got_r == want_r, f"{name}: khay phai mong doi {want_r}")
    names = [x.get("shape") for x in o if x.get("shape") and x.get("in_tray") is not None]
    check(len(names) == len(set(names)), f"{name}: moi hinh chi mot vat")
    if name == "s04_cau_lech":
        ids_before = sorted(x["id"] for x in o if x.get("in_tray") is not None and x.get("slot") in FOUR)
    if name == "s05_che_tay":
        check(left is not None and left.get("covered"), "tay che thi khay trai phai bao dang bi che")
    if name == "s06_lay_ra":
        ids_after = sorted(x["id"] for x in o if x.get("in_tray") is not None and x.get("slot") in FOUR)
        print(f"   so vat truoc khi che {ids_before}, sau khi bo tay {ids_after}")
        check(ids_before == ids_after, "bo tay ra thi vat trong khay phai giu so cu")
print("\nKET QUA:", f"{fail} LOI" if fail else "TAT CA DAT")
sys.exit(1 if fail else 0)
