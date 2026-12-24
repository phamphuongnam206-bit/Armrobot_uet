import pathlib
import sys

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
from fakebase import FakeLink
from arm import ArmError
from basectl import BaseFollow, base_angle

fail = 0


def check(cond, msg):
    global fail
    if not cond:
        fail += 1
        print("  FAIL:", msg)


cfg = {"base_axis": [960, 900], "base_ref": {"x": 960, "y": 500, "angle": 90}, "base_follow": True}
check(round(base_angle(cfg, 960, 300)) == 90, "thang truoc phai la 90")
check(round(base_angle(cfg, 560, 900)) == 0, "ben trai man hinh phai la goc nho")
check(round(base_angle(cfg, 1360, 900)) == 180, "ben phai man hinh phai la goc lon")
check(round(base_angle(dict(cfg, base_flip=True), 560, 900)) == 180, "dao chieu phai doi dau")
check(base_angle({"base_axis": [1, 1]}, 5, 5) is None, "chua hieu chinh thi khong tinh")
print("1) goc: thang 90, trai 0, phai 180, dao chieu dung")


link = FakeLink()
b = BaseFollow(opener=lambda: link)


def obj(i, x, y, locked=True):
    return {"id": i, "cx": x, "cy": y, "fx": x, "fy": y, "locked": locked}


b.step([obj(3, 760, 700), obj(5, 1160, 700, False)], cfg, now=1.0)
check(link.sent == ["s0 45"], f"phai quay toi vat khoa so 3 (45 do): {link.sent}")
b.step([obj(3, 762, 700)], cfg, now=1.5)
check(link.sent == ["s0 45"], "lech duoi 1,5 do thi khong gui lai")
b.t_sent = 1.5
b.step([obj(3, 900, 700)], cfg, now=1.6)
check(len(link.sent) == 1, "chua du 0,25 s thi khong gui lai")
b.step([obj(3, 900, 700)], cfg, now=2.0)
check(len(link.sent) == 2 and link.sent[-1] == "s0 73", f"vat doi cho thi quay theo: {link.sent}")
b.target = 5
b.step([obj(3, 900, 700), obj(5, 1160, 700, False)], cfg, now=3.0)
check(link.sent[-1] == "s0 135", f"chon vat 5 thi quay toi vat 5: {link.sent}")
b.target = None
b.step([obj(7, 1500, 950)], cfg, now=4.0)
check(link.sent[-1] == "s0 180", f"ngoai gioi han thi dung o gioi han: {link.sent}")
n = len(link.sent)
b.step([obj(3, 760, 700)], dict(cfg, base_follow=False), now=5.0)
check(len(link.sent) == n, "tat theo vat thi khong gui")
print(f"2) theo vat: {link.sent}")


def broken():
    raise ArmError("Khong thay cong USB cua ESP32")


bad = BaseFollow(opener=broken)
check(bad.move(90) is False and "USB" in (bad.err or ""), "khong co ESP32 thi bao loi, khong treo")
check(bad.turn(1665) is False and bad.nudge(10) is False and bad.where() is None, "khong co ESP32 thi quay theo xung cung phai bao loi")
print("3) khong co ESP32: bao loi", bad.err)

link = FakeLink(us=1712)
b = BaseFollow(opener=lambda: link)
check(b.where() == 1712 and b.lim_us == (400, 2789) and b.now == 87 and b.lim == (10, 180) and not link.sent, f"doc xung: {b.us} {b.lim_us} {b.now}")
b.move(45)
check(link.sent == ["s0 45"] and b.us is None and abs(b.where() - 2297.5) < 1, f"lenh do roi doc lai xung: {b.us}")
check(b.turn(3000) and link.sent[-1] == "u0 2789" and b.turn(100) and link.sent[-1] == "u0 400", f"kep trong gioi han: {link.sent}")
print("4) doc xung va quay theo xung:", link.sent)
print("\nKET QUA:", f"{fail} LOI" if fail else "TAT CA DAT")
sys.exit(1 if fail else 0)
