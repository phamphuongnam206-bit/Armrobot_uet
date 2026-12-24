import json
import os
import pathlib
import re
import socket
import sys
import threading
import time

HERE = pathlib.Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parents[1] / "vision"))
import arm as A

fail = 0


def check(cond, msg):
    global fail
    if not cond:
        fail += 1
        print("  FAIL:", msg)


def raises(fn, text):
    try:
        fn()
    except A.ArmError as e:
        return text in str(e), str(e)
    return False, "khong bao loi"


class Fake:
    def __init__(self):
        self.master, self.slave = os.openpty()
        self.name = os.ttyname(self.slave)
        self.got = []
        self.mute = set()
        self.fine = True
        threading.Thread(target=self.run, daemon=True).start()

    def say(self, line):
        os.write(self.master, (line + "\r\n").encode())

    def run(self):
        buf = b""
        while True:
            try:
                data = os.read(self.master, 1024)
            except OSError:
                return
            if not data:
                return
            buf += data
            while b"\n" in buf:
                line, buf = buf.split(b"\n", 1)
                self.handle(line.decode().strip())

    def handle(self, line):
        self.got.append(line)
        m = re.match(r"#(\d+) (\S+)(.*)", line)
        if line == "?":
            names = ["base", "shoulder", "elbow", "wrist_pitch", "wrist_roll", "gripper"]
            for i, nm in enumerate(names):
                self.say(f"  s{i} {nm:<12} PCA CH{i:<2} [10..180] xung 2930-400 us, v=90 a=300, lenh={95 + i}, "
                         f"xung tho=0, home=90, park=90" + (f", us={1590 + i} [400..2789]" if self.fine else ""))
            return
        if not m:
            return
        rid, word, rest = int(m.group(1)), m.group(2), m.group(3).split()

        def res(st, msg=None):
            d = {"id": rid, "st": st}
            if msg:
                d["msg"] = msg
            self.say("@" + json.dumps(d))

        if word in self.mute:
            return
        self.say("s0 base           PCA CH0  [10..180] xung 2930-400 us  lenh=90")
        if word in ("estop", "resume"):
            res("done")
        elif word == "go":
            if float(rest[0]) > 300:
                res("err", "Diem ngoai tam voi")
                return
            res("ack", "goc kep -76")
            self.say('@{"id":%d,"st":"done"}' % (rid + 1000))
            self.say("@{rac")
            self.say("> Dang di chuyen")
            time.sleep(0.15)
            res("done")
        elif word == "grip":
            res("ack")
            time.sleep(0.05)
            res("done")
        elif word == "home":
            res("ack")
            time.sleep(0.05)
            res("err", "Bi thay boi dieu khien tay")
        elif word == "park":
            res("ack")


fake = Fake()
arm = A.Arm(fake.name, ack_s=0.5, done_s=0.6)

print("1) Lenh go: gui dung cu phap, cho xong, bo qua phan hoi cua so hieu khac")
t0 = time.monotonic()
p = arm.go(200, 0, 50)
dt = time.monotonic() - t0
check(p == -76, f"goc kep tra ve {p}")
check(dt >= 0.1, f"tra ve qua som ({dt:.2f} s) - nham phan hoi cua lenh khac")
check(re.fullmatch(r"#1 go 200\.0 0\.0 50\.0", fake.got[-1] or ""), f"cu phap: {fake.got[-1]}")
arm.go(180, -40.25, 45, roll=30)
check(fake.got[-1].endswith("go 180.0 -40.2 45.0 a 30.0") or fake.got[-1].endswith("go 180.0 -40.3 45.0 a 30.0"),
      f"xoay khong goc kep: {fake.got[-1]}")
arm.go(180, 0, 45, pitch=-60, roll=-15)
check(fake.got[-1].endswith("go 180.0 0.0 45.0 -60.0 -15.0"), f"du tham so: {fake.got[-1]}")
check("Dang di chuyen" in arm.notes, "khong luu thong bao cua ESP32")
print(f"   tra ve goc kep {p}, mat {dt:.2f} s, cu phap dung")

print("2) Loi tu ESP32 va loi truoc khi gui")
ok, msg = raises(lambda: arm.go(400, 0, 50), "ngoai tam voi")
check(ok, f"diem xa: {msg}")
n = len(fake.got)
ok, msg = raises(lambda: arm.go(float("nan"), 0, 50), "Gia tri sai")
check(ok, f"nan: {msg}")
ok, msg = raises(lambda: arm.grip(150), "0-100")
check(ok, f"grip 150: {msg}")
time.sleep(0.05)
check(len(fake.got) == n, "gia tri sai van bi gui xuong ESP32")
ok, msg = raises(arm.home, "dieu khien tay")
check(ok, f"home bi thay: {msg}")
print("   ngoai tam voi, nan, grip sai, bi thay boi dieu khien tay: deu bao loi")

print("3) Het gio")
t0 = time.monotonic()
ok, msg = raises(arm.park, "chua xong")
check(ok, f"park khong xong: {msg}")
check(0.5 < time.monotonic() - t0 < 1.5, "thoi gian cho xong sai")
fake.mute.add("resume")
ok, msg = raises(arm.resume, "khong tra loi")
check(ok, f"resume im lang: {msg}")
fake.mute.clear()
print("   co nhan ma khong xong, va khong tra loi: deu bao loi dung luc")

print("4) Kep, dung khan cap, so hieu tang dan")
arm.grip(60)
check(fake.got[-1].endswith("grip 60"), f"grip: {fake.got[-1]}")
arm.estop()
arm.resume()
ids = [int(re.match(r"#(\d+)", g).group(1)) for g in fake.got if g.startswith("#")]
check(ids == sorted(set(ids)) and ids[0] == 1, f"so hieu: {ids}")
print(f"   {len(ids)} lenh, so hieu {ids[0]}..{ids[-1]} khong trung")

print("4b) Doc goc va gui lenh tho")
a = arm.status()
check(len(a) == 6 and a[0] == {"deg": 95, "lo": 10, "hi": 180, "us": 1590, "lo_us": 400, "hi_us": 2789, "us0": 2930,
                               "per_deg": -2530 / 180, "fine": True}, f"doc goc sai: {a}")
fake.fine = False
b = arm.status()[0]
check(not b["fine"] and abs(b["us"] - (2930 - 95 * 2530 / 180)) < 0.01 and abs(b["lo_us"] - 400) < 0.01
      and abs(b["hi_us"] - 2789.4) < 0.1, f"firmware cu: {b}")
arm.send("s0 120")
time.sleep(0.1)
check(fake.got[-1] == "s0 120", f"gui lenh tho sai: {fake.got[-1]}")
print(f"   de o {a[0]['us']} us ({a[0]['deg']} do), firmware cu tinh ra {b['us']:.0f} us, gui tho 's0 120' toi ESP32")

print("5) Mat ket noi")
arm.close()
near, far = socket.socketpair()
arm.fd = os.dup(near.fileno())
near.close()
rid = arm.next_id


def unplug():
    far.recv(100)
    far.sendall(b'@{"id":%d,"st":"ack"}\n' % rid)
    far.close()


threading.Thread(target=unplug, daemon=True).start()
t0 = time.monotonic()
ok, msg = raises(lambda: arm.go(200, 0, 50), "Mat ket noi")
check(ok, f"rut cap giua chung: {msg}")
check(time.monotonic() - t0 < 0.4, "rut cap phai bao ngay, khong doi het gio")
ok, msg = raises(lambda: arm.go(200, 0, 50), "Mat ket noi")
check(ok, f"gui sau khi rut cap: {msg}")
arm.close()
ok, msg = raises(lambda: A.Arm("/dev/khong_co_cong_nay"), "Khong mo duoc")
check(ok, f"cong khong ton tai: {msg}")
print("   rut cap, cong khong ton tai: bao loi")

print("\nKET QUA:", f"{fail} LOI" if fail else "TAT CA DAT")
sys.exit(1 if fail else 0)
