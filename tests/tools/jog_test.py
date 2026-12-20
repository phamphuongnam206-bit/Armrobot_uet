import os
import pathlib
import pty
import re
import select
import struct
import sys
import termios
import fcntl
import threading
import time
import tty

ROOT = pathlib.Path(__file__).resolve().parents[2]
JOG = ROOT / "firmware" / "tools" / "jog.py"
fail = 0


def check(cond, msg):
    global fail
    if not cond:
        fail += 1
        print("  FAIL:", msg)


class FakeEsp:
    def __init__(self):
        self.master, slave = pty.openpty()
        tty.setraw(slave)
        self.path = os.ttyname(slave)
        self.slave = slave
        self.angles = [90, 90, 90, 90, 90, 75]
        self.lim = [[0, 180], [15, 165], [15, 165], [10, 170], [0, 180], [30, 120]]
        self.pul = [[500, 2400] for _ in range(6)]
        self.raw = [0] * 6
        self.home = [90, 90, 90, 90, 90, 75]
        self.park = [90, 90, 90, 90, 90, 75]
        self.saved_pose = None
        self.floor = 10
        self.saved = None
        self.got = []
        self.alive = True
        threading.Thread(target=self.run, daemon=True).start()

    def reply(self, text):
        os.write(self.master, text.encode())

    def status(self):
        names = ["base", "shoulder", "elbow", "wrist_pitch", "wrist_roll", "gripper"]
        pca = [0, 1, 2, 3, 5, 4]
        out = "".join(f"  s{i} {names[i]:<12} PCA CH{pca[i]:<2} [{self.lim[i][0]}..{self.lim[i][1]}] "
                      f"xung {self.pul[i][0]}-{self.pul[i][1]} us, v=90 a=300, lenh={self.angles[i]}, "
                      f"xung tho={self.raw[i]}, home={self.home[i]}, park={self.park[i]}\n" for i in range(6))
        return out + f"  Lo trinh: 0 diem (chua luu flash) | toc do 30% | mat ban {self.floor} mm | osc 25000000 Hz | estop=0\n"

    def run(self):
        buf = b""
        while self.alive:
            r, _, _ = select.select([self.master], [], [], 0.1)
            if not r:
                continue
            try:
                buf += os.read(self.master, 1024)
            except OSError:
                return
            while b"\n" in buf:
                line, buf = buf.split(b"\n", 1)
                cmd = line.decode().strip()
                if not cmd:
                    continue
                self.got.append(cmd)
                m = re.fullmatch(r"s(\d) (-?\d+)", cmd)
                lim = re.fullmatch(r"cal (\d) lim (\d+) (\d+)", cmd)
                pul = re.fullmatch(r"cal (\d) pul (\d+) (\d+)", cmd)
                pw = re.fullmatch(r"pw (\d) (\d+)", cmd)
                hp = re.fullmatch(r"cal (\d) (home|park) (\d+)", cmd)
                if hp:
                    getattr(self, hp.group(2))[int(hp.group(1))] = int(hp.group(3))
                elif m:
                    self.angles[int(m.group(1))] = int(m.group(2))
                elif lim:
                    self.lim[int(lim.group(1))] = [int(lim.group(2)), int(lim.group(3))]
                elif pul:
                    self.pul[int(pul.group(1))] = [int(pul.group(2)), int(pul.group(3))]
                elif pw:
                    self.raw[int(pw.group(1))] = int(pw.group(2))
                elif cmd.startswith("calg floor "):
                    self.floor = int(cmd.split()[2])
                elif cmd == "cal_save":
                    self.saved = ([list(x) for x in self.lim], self.floor, [list(x) for x in self.pul])
                    self.saved_pose = (list(self.home), list(self.park))
                elif cmd == "?":
                    self.reply(self.status())
                elif cmd == "estop":
                    self.reply("> DUNG KHAN CAP - servo da tha long\n")


sys.path.insert(0, str(JOG.parent))
import jog as J

check(J.pulse_range([(1925, 45), (1925, 135)])[0] is None and "cùng một xung" in J.pulse_range([(1925, 45), (1925, 135)])[1],
      "2 diem cung xung khong bao dung loi")
check(J.pulse_range([(1000, 45), (2000, 135)])[0] == (500, 2500), "tinh dai xung sai")
check("góc nhỏ hơn" in J.pulse_range([(1000, 135), (2000, 45)])[1], "chieu nguoc khong bao loi")
check(J.pulse_range([(550, 0), (1750, 90)])[0] == (550, 2950), f"vai cua Nam: {J.pulse_range([(550, 0), (1750, 90)])}")
check("kẹp ở 2800" in J.pulse_range([(550, 0), (1750, 90)])[1], "phai bao goc tren bi kep")
check(J.pulse_range([(1750, 90), (550, 0)])[0] == (550, 2950), "thu tu 2 diem khong duoc anh huong")
check(J.pulse_range([(1795, 180), (600, 90)])[0] is None, "0 do ra xung am phai bao loi")
check(J.pulse_range([(600, 0), (1900, 90)])[0] is None, "dai vuot 3000 phai bao loi")
check(J.add_point([(1925, 45)], 1925, 135) == [(1925, 135)], "bam M lai cung xung phai ghi de")
check(J.add_point([(1000, 45)], 2000, 135) == [(1000, 45), (2000, 135)], "them diem thu 2 sai")
check(J.add_point([(1000, 45), (2000, 135)], 1500, 90) == [(2000, 135), (1500, 90)], "giu 2 diem moi nhat sai")

esp = FakeEsp()
pid, fd = pty.fork()
if pid == 0:
    os.environ["TERM"] = "xterm-256color"
    os.environ["LANG"] = "en_US.UTF-8"
    os.execv(sys.executable, [sys.executable, str(JOG), "--port", esp.path, "--speed", "30"])
fcntl.ioctl(fd, termios.TIOCSWINSZ, struct.pack("HHHH", 30, 100, 0, 0))
screen = b""


def pump(sec):
    global screen
    end = time.time() + sec
    while time.time() < end:
        r, _, _ = select.select([fd], [], [], 0.05)
        if r:
            try:
                screen += os.read(fd, 65536)
            except OSError:
                return False
    return True


def key(data, wait=0.4):
    os.write(fd, data)
    pump(wait)


alive = pump(3)
check(alive, "chuong trinh thoat ngay khi mo")
if alive:
    key(b"2")
    key(b"\x1bOC")
    key(b"\x1bOC")
    key(b"\x1bOA")
    key(b"d")
    key(b"1")
    key(b"\x1bOD")
    key(b"5")
    key(b"g", 0.6)
    key(b"120\n", 0.8)
    key(b"6")
    key(b"c")
    key(b"3")
    key(b"g", 0.6)
    key(b"999\n", 0.8)
    key(b" ")
    key(b"r")
    key(b"2")
    key(b"x")
    key(b"g", 0.6)
    key(b"1000\n", 0.8)
    key(b"m", 0.6)
    key(b"45\n", 0.8)
    key(b"\x1bOC")
    key(b"g", 0.6)
    key(b"2000\n", 0.8)
    key(b"m", 0.6)
    key(b"135\n", 0.8)
    key(b"a")
    key(b"x")
    key(b"s", 0.6)
    key(b"y\n", 1.5)
    key(b"q", 1.5)
_, status = os.waitpid(pid, 0)
esp.alive = False
got = [c for c in esp.got if c != "?"]
print("Lenh ESP32 gia nhan duoc:", got)
want_setup = [f"cal {i} lim 0 180" for i in range(6)] + ["calg floor -500", "spd 30"]
check(got[:8] == want_setup, f"lenh mo gioi han sai: {got[:8]}")
want_moves = ["s1 95", "s1 100", "s1 110", "s0 80", "s4 120", "s5 90", "s2 180", "estop", "resume"]
check(got[8:17] == want_moves, f"lenh dieu khien sai: {got[8:17]}")
want_pulse = ["pw 1 1661", "pw 1 1000", "pw 1 1030", "pw 1 2000", "cal 1 pul 500 2500", "pw 1 0"]
check(got[17:23] == want_pulse, f"lenh che do xung sai: {got[17:23]}")
orig = [[0, 180], [15, 165], [15, 165], [10, 170], [0, 180], [30, 120]]
want_save = ([f"cal {i} lim {lo} {hi}" for i, (lo, hi) in enumerate(orig)] + ["calg floor 10", "cal_save"]
             + [f"cal {i} lim 0 180" for i in range(6)] + ["calg floor -500"])
check(got[23:] == want_save, f"lenh luu sai: {got[23:]}")
check(esp.saved is not None and esp.saved[0] == orig and esp.saved[1] == 10, f"luc luu gioi han chua tra ve nhu cu: {esp.saved}")
check(esp.saved is not None and esp.saved[2][1] == [500, 2500], "dai xung moi chua duoc luu")
check(os.WEXITSTATUS(status) == 0, f"chuong trinh thoat voi ma {os.WEXITSTATUS(status)}")
text = screen.decode(errors="replace")
check("DUNG KHAN CAP" in text, "khong hien tin tu ESP32")
check("Traceback" not in text, "chuong trinh bao loi:\n" + text[-1500:])
esp2 = FakeEsp()
pid, fd = pty.fork()
if pid == 0:
    os.environ["TERM"] = "xterm-256color"
    os.environ["LANG"] = "en_US.UTF-8"
    os.execv(sys.executable, [sys.executable, str(JOG), "--port", esp2.path, "--kenh", "15"])
fcntl.ioctl(fd, termios.TIOCSWINSZ, struct.pack("HHHH", 30, 110, 0, 0))
screen = b""
alive = pump(3)
check(alive, "che do 1 servo: chuong trinh thoat ngay khi mo")
if alive:
    key(b"\x1bOC")
    key(b"\x1bOA")
    key(b"\x1bOD")
    key(b"g", 0.6)
    key(b"1000\n", 0.8)
    key(b"m", 0.6)
    key(b"45\n", 0.8)
    key(b"g", 0.6)
    key(b"2000\n", 0.8)
    key(b"m", 0.6)
    key(b"135\n", 0.8)
    key(b"a")
    key(b"t", 0.6)
    key(b"90\n", 0.8)
    key(b" ")
    key(b"r")
    key(b"s", 0.6)
    key(b"2\n", 0.8)
    key(b"q", 1.5)
_, status = os.waitpid(pid, 0)
esp2.alive = False
got = [c for c in esp2.got if c != "?"]
print("Che do 1 servo, lenh nhan duoc:", got)
want = ["pc 15 1500", "pc 15 1530", "pc 15 1480", "pc 15 1000", "pc 15 2000", "pc 15 1500", "pc 15 0",
        "pc 15 1500", "cal 1 pul 500 2500", "cal_save", "pc 15 0"]
check(got == want, f"che do 1 servo gui sai lenh: {got}")
check(os.WEXITSTATUS(status) == 0, f"che do 1 servo thoat voi ma {os.WEXITSTATUS(status)}")
check("Traceback" not in screen.decode(errors="replace"), "che do 1 servo bao loi")
esp3 = FakeEsp()
esp3.lim = [[10, 180], [0, 90], [0, 90], [10, 170], [0, 180], [30, 120]]
pid, fd = pty.fork()
if pid == 0:
    os.environ["TERM"] = "xterm-256color"
    os.environ["LANG"] = "en_US.UTF-8"
    os.execv(sys.executable, [sys.executable, str(JOG), "--port", esp3.path, "--tu-the"])
fcntl.ioctl(fd, termios.TIOCSWINSZ, struct.pack("HHHH", 30, 110, 0, 0))
screen = b""
alive = pump(3)
check(alive, "che do tu the: chuong trinh thoat ngay khi mo")
if alive:
    key(b"2")
    key(b"\x1bOD")
    key(b"\x1bOD")
    key(b"3")
    key(b"g", 0.6)
    key(b"120\n", 0.8)
    key(b"g", 0.6)
    key(b"40\n", 0.8)
    key(b"1")
    key(b"\x1bOC")
    key(b"\x1bOA")
    key(b"\x1bOC")
    key(b"p", 0.6)
    key(b"y\n", 1.5)
    key(b"h", 0.6)
    key(b"n\n", 0.8)
    key(b"h", 0.6)
    key(b"y\n", 1.5)
    key(b"k")
    key(b"o")
    key(b" ")
    key(b"r")
    key(b"q", 1.5)
_, status = os.waitpid(pid, 0)
esp3.alive = False
got = [c for c in esp3.got if c != "?"]
print("Che do tu the, lenh nhan duoc:", got)
pose = [105, 80, 40, 90, 90, 75]
want = (["s1 85", "s1 80", "s2 90", "s2 40", "s0 95", "s0 105"]
        + [f"cal {i} park {a}" for i, a in enumerate(pose)] + ["cal_save"]
        + [f"cal {i} home {a}" for i, a in enumerate(pose)] + ["cal_save"]
        + ["park", "home", "estop", "resume"])
check(got == want, f"che do tu the gui sai lenh: {got}")
check(esp3.saved_pose == (pose, pose), f"tu the luu sai: {esp3.saved_pose}")
check(not any(c.startswith("cal") and "lim" in c for c in got) and "calg floor -500" not in got,
      "che do tu the khong duoc mo gioi han / tat chan mat ban")
check(os.WEXITSTATUS(status) == 0, f"che do tu the thoat voi ma {os.WEXITSTATUS(status)}")
text = screen.decode(errors="replace")
check("Traceback" not in text, "che do tu the bao loi:\n" + text[-1500:])
check("TƯ THẾ KHỞI ĐỘNG" in text, "khong hien man hinh che do tu the")
esp4 = FakeEsp()
esp4.lim = [[10, 180], [0, 90], [0, 90], [10, 170], [0, 180], [30, 120]]
esp4.pul[2] = [400, 2600]
pid, fd = pty.fork()
if pid == 0:
    os.environ["TERM"] = "xterm-256color"
    os.environ["LANG"] = "en_US.UTF-8"
    os.execv(sys.executable, [sys.executable, str(JOG), "--port", esp4.path, "--kenh", "2"])
fcntl.ioctl(fd, termios.TIOCSWINSZ, struct.pack("HHHH", 30, 120, 0, 0))
screen = b""
alive = pump(3)
check(alive, "kenh cua khop: chuong trinh thoat ngay khi mo")
if alive:
    key(b"\x1bOC")
    key(b"\x1bOC")
    key(b" ")
    key(b"r")
    key(b"q", 1.5)
_, status = os.waitpid(pid, 0)
esp4.alive = False
got = [c for c in esp4.got if c != "?"]
print("Kenh 2 (khuyu), lenh nhan duoc:", got)
want = ["pw 2 1500", "pw 2 1530", "pw 2 1560", "pc 2 0", "pw 2 1560",
        "pw 2 1550", "pw 2 1540", "pw 2 1530", "pw 2 1520", "pw 2 1510", "pw 2 1500", "pw 2 0"]
check(got == want, f"kenh cua khop gui sai lenh: {got}")
check(esp4.raw[2] == 0, "thoat phai tra khop ve dieu khien goc")
check(os.WEXITSTATUS(status) == 0, f"kenh cua khop thoat voi ma {os.WEXITSTATUS(status)}")
text = screen.decode(errors="replace")
check("Traceback" not in text, "kenh cua khop bao loi:\n" + text[-1500:])
print("\nKET QUA:", f"{fail} LOI" if fail else "TAT CA DAT")
sys.exit(1 if fail else 0)
