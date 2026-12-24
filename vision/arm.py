import fcntl
import glob
import json
import math
import os
import re
import select
import struct
import sys
import termios
import time
import tty

PATTERNS = ("/dev/cu.usbserial*", "/dev/cu.wchusbserial*", "/dev/cu.SLAB_USBtoUART*", "/dev/cu.usbmodem*")
ACK_S = 3.0
DONE_S = 30.0
PITCH = re.compile(r"goc kep (-?\d+)")
ROW = re.compile(r"s(\d)\s+\S+\s+PCA CH\d+\s+\[(-?\d+)\.\.(-?\d+)\] xung (\d+)-(\d+) us.*?lenh=(-?\d+)")
US_NOW = re.compile(r"us=(\d+) \[(\d+)\.\.(\d+)\]")


class ArmError(Exception):
    pass


def find_port():
    ports = sorted(p for pat in PATTERNS for p in glob.glob(pat))
    return ports[0] if ports else None


def open_port(port):
    fd = os.open(port, os.O_RDWR | os.O_NOCTTY | os.O_NONBLOCK)
    tty.setraw(fd)
    a = termios.tcgetattr(fd)
    a[2] = (a[2] | termios.CLOCAL | termios.CREAD) & ~termios.HUPCL
    a[4] = a[5] = termios.B115200
    termios.tcsetattr(fd, termios.TCSANOW, a)
    try:
        fcntl.ioctl(fd, termios.TIOCMBIC, struct.pack("I", termios.TIOCM_DTR | termios.TIOCM_RTS))
    except OSError:
        pass
    return fd


def num(v):
    v = float(v)
    if not math.isfinite(v):
        raise ArmError(f"Gia tri sai: {v}")
    return f"{v:.1f}"


def joint(m, exact):
    lo, hi, us0, us180, deg = (int(v) for v in m.groups()[1:])
    k = (us180 - us0) / 180.0
    if exact:
        us, lo_us, hi_us = (int(v) for v in exact.groups())
    else:
        us, (lo_us, hi_us) = us0 + k * deg, sorted((us0 + k * lo, us0 + k * hi))
    return {"deg": deg, "lo": lo, "hi": hi, "us": us, "lo_us": lo_us, "hi_us": hi_us, "us0": us0, "per_deg": k,
            "fine": bool(exact)}


class Arm:
    def __init__(self, port=None, ack_s=ACK_S, done_s=DONE_S):
        port = port or find_port()
        if not port:
            raise ArmError("Khong thay cong USB cua ESP32")
        self.port = port
        try:
            self.fd = open_port(port)
        except (OSError, termios.error) as e:
            raise ArmError(f"Khong mo duoc cong {port}: {e}")
        self.ack_s = ack_s
        self.done_s = done_s
        self.buf = b""
        self.next_id = 1
        self.notes = []

    def close(self):
        if self.fd is not None:
            os.close(self.fd)
            self.fd = None

    def __enter__(self):
        return self

    def __exit__(self, *exc):
        self.close()

    def read_line(self, deadline):
        while b"\n" not in self.buf:
            left = deadline - time.monotonic()
            if left <= 0:
                return None
            if not select.select([self.fd], [], [], left)[0]:
                return None
            try:
                data = os.read(self.fd, 1024)
            except BlockingIOError:
                continue
            except OSError:
                raise ArmError("Mat ket noi USB voi ESP32")
            if not data:
                raise ArmError("Mat ket noi USB voi ESP32")
            self.buf += data
        line, self.buf = self.buf.split(b"\n", 1)
        return line.decode(errors="replace").strip()

    def wait(self, rid, deadline):
        while True:
            line = self.read_line(deadline)
            if line is None:
                return None
            if line.startswith("> "):
                self.notes = (self.notes + [line[2:]])[-10:]
            if not line.startswith("@{"):
                continue
            try:
                r = json.loads(line[1:])
            except ValueError:
                continue
            if r.get("id") == rid:
                return r

    def send(self, cmd):
        try:
            os.write(self.fd, (cmd + "\n").encode())
        except OSError:
            raise ArmError("Mat ket noi USB voi ESP32")

    def status(self, wait_s=1.5):
        self.send("?")
        deadline = time.monotonic() + wait_s
        got = {}
        while len(got) < 6:
            line = self.read_line(deadline)
            if line is None:
                break
            m = ROW.search(line)
            if m:
                got[int(m.group(1))] = joint(m, US_NOW.search(line))
        if not got:
            raise ArmError("ESP32 khong tra loi lenh ?")
        return got

    def call(self, cmd, done_s=None):
        rid = self.next_id
        self.next_id += 1
        try:
            os.write(self.fd, f"#{rid} {cmd}\n".encode())
        except OSError:
            raise ArmError("Mat ket noi USB voi ESP32")
        ack = None
        deadline = time.monotonic() + self.ack_s
        while True:
            r = self.wait(rid, deadline)
            if r is None:
                if ack is None:
                    raise ArmError(f"ESP32 khong tra loi lenh '{cmd}' (cap USB? firmware moi da nap chua?)")
                raise ArmError(f"Lenh '{cmd}' chua xong sau {done_s or self.done_s:.0f} s")
            st = r.get("st")
            if st == "err":
                raise ArmError(r.get("msg") or f"Lenh '{cmd}' bi loi")
            if st == "done":
                r["ack_msg"] = (ack or {}).get("msg", "")
                return r
            if st == "ack":
                ack = r
                deadline = time.monotonic() + (done_s or self.done_s)

    def go(self, x, y, z, pitch=None, roll=None, done_s=None):
        parts = [num(x), num(y), num(z)]
        if pitch is not None or roll is not None:
            parts.append("a" if pitch is None else num(pitch))
        if roll is not None:
            parts.append(num(roll))
        r = self.call("go " + " ".join(parts), done_s)
        m = PITCH.search(r["ack_msg"])
        return int(m.group(1)) if m else None

    def grip(self, pct, done_s=None):
        pct = float(pct)
        if not 0 <= pct <= 100:
            raise ArmError("Do mo kep phai trong 0-100")
        self.call(f"grip {pct:g}", done_s)

    def home(self, done_s=None):
        self.call("home", done_s)

    def park(self, done_s=None):
        self.call("park", done_s)

    def estop(self):
        self.call("estop")

    def resume(self):
        self.call("resume")


def main(argv):
    if not argv:
        print("Cach dung: python vision/arm.py go X Y Z [goc kep|a] [xoay] | grip 0-100 | home | park | estop | resume")
        return 2
    try:
        with Arm() as arm:
            r = arm.call(" ".join(argv))
            print("Xong", r["ack_msg"])
    except ArmError as e:
        print("Loi:", e)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
