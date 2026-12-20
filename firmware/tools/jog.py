import argparse
import curses
import glob
import locale
import re
import sys
import threading
import time

import serial

NAMES = ["Đế", "Vai", "Khuỷu", "Gập cổ tay", "Xoay cổ tay", "Kẹp"]
STEPS = [1, 2, 5, 10]
PSTEPS = [1, 5, 10, 30, 50]
US_MIN, US_MAX = 400, 2800
CAL_MAX = 3000
ROW = re.compile(r"s(\d)\s+(\S+)\s+PCA CH(\d+)\s+\[(\d+)\.\.(\d+)\] xung (\d+)-(\d+) us.*lenh=(-?\d+)")
FLOOR = re.compile(r"mat ban (-?\d+) mm")
HP = re.compile(r"home=(\d+), park=(\d+)")


def find_port():
    ports = sorted(glob.glob("/dev/cu.usbserial*") + glob.glob("/dev/cu.wchusbserial*")
                   + glob.glob("/dev/cu.SLAB_USBtoUART*"))
    return ports[0] if ports else None


def pulse_range(points):
    if len(points) < 2:
        return None, "cần 2 điểm đo"
    (u1, d1), (u2, d2) = points[-2:]
    if u1 == u2:
        return None, "2 điểm cùng một xung: đổi xung (←/→) rồi mới bấm M lần 2"
    if d1 == d2:
        return None, "2 điểm cùng một góc: đo lại ở góc khác"
    k = (u2 - u1) / (d2 - d1)
    if k <= 0:
        return None, "xung lớn hơn mà góc nhỏ hơn: gõ góc tăng theo chiều servo quay khi tăng xung"
    a = round(u1 - k * d1)
    b = round(a + k * 180)
    if a < 300 or b > CAL_MAX or b - a < 200:
        return None, (f"{k:.1f} µs/độ: 0° ra {a} µs, 180° ra {b} µs, ngoài {300}–{CAL_MAX}. "
                      f"Gõ lại góc sao cho 0° ứng với xung từ 300 trở lên")
    msg = f"{k:.1f} µs/độ → dải mới {a}–{b} µs"
    if b > US_MAX:
        msg += f" (góc trên {(US_MAX - a) / k:.0f}° bị kẹp ở {US_MAX} µs)"
    return (a, b), msg


def add_point(points, us, deg):
    if points and points[-1][0] == us:
        return points[:-1] + [(us, deg)]
    return (points + [(us, deg)])[-2:]


class Link:
    def __init__(self, port):
        self.ser = serial.Serial()
        self.ser.port = port
        self.ser.baudrate = 115200
        self.ser.timeout = 0.1
        self.ser.dtr = False
        self.ser.rts = False
        self.ser.open()
        self.lock = threading.Lock()
        self.msgs = []
        self.angles = [None] * 6
        self.pca = [None] * 6
        self.lim = [None] * 6
        self.pul = [None] * 6
        self.home = [None] * 6
        self.park = [None] * 6
        self.floor = None
        self.synced_at = 0.0
        self.alive = True
        threading.Thread(target=self.reader, daemon=True).start()

    def reader(self):
        buf = b""
        while self.alive:
            try:
                data = self.ser.read(256)
            except (serial.SerialException, OSError):
                self.note("Mất kết nối USB với ESP32")
                self.alive = False
                return
            if not data:
                continue
            buf += data
            while b"\n" in buf:
                line, buf = buf.split(b"\n", 1)
                self.handle(line.decode(errors="replace").strip())

    def note(self, text):
        with self.lock:
            self.msgs = (self.msgs + [text])[-6:]

    def handle(self, text):
        m = ROW.search(text)
        if m:
            i = int(m.group(1))
            hp = HP.search(text)
            with self.lock:
                if hp:
                    self.home[i] = int(hp.group(1))
                    self.park[i] = int(hp.group(2))
                self.pca[i] = int(m.group(3))
                self.lim[i] = (int(m.group(4)), int(m.group(5)))
                self.pul[i] = (int(m.group(6)), int(m.group(7)))
                self.angles[i] = int(m.group(8))
                if i == 5:
                    self.synced_at = time.time()
            return
        f = FLOOR.search(text)
        if f:
            with self.lock:
                self.floor = int(f.group(1))
        if text.startswith("> "):
            self.note(text[2:])
        elif "KHONG THAY PCA9685" in text or "San sang" in text:
            self.note(text)

    def send(self, cmd):
        self.ser.write((cmd + "\n").encode())

    def close(self):
        self.alive = False
        self.ser.close()


def connect(link):
    end = time.time() + 8
    while time.time() < end:
        link.send("?")
        t = time.time()
        while time.time() - t < 1.0:
            if all(a is not None for a in link.angles) and link.floor is not None:
                return True
            time.sleep(0.05)
    return False


def put(scr, y, x, text, attr=curses.A_NORMAL):
    h, w = scr.getmaxyx()
    if y >= h or x >= w - 1:
        return
    try:
        scr.addstr(y, x, text[:w - x - 1], attr)
    except curses.error:
        pass


def ask(scr, row, label, width=5):
    scr.timeout(-1)
    curses.echo()
    curses.curs_set(1)
    put(scr, row, 0, label)
    scr.clrtoeol()
    try:
        raw = scr.getstr(row, min(len(label), scr.getmaxyx()[1] - width - 2), width).decode().strip()
    finally:
        curses.noecho()
        curses.curs_set(0)
        scr.timeout(100)
    return raw


def ask_int(scr, row, label, lo, hi):
    raw = ask(scr, row, label)
    try:
        return max(lo, min(hi, int(raw)))
    except ValueError:
        return None


class Jog:
    def __init__(self, link, orig_lim, orig_floor):
        self.link = link
        self.orig_lim = orig_lim
        self.orig_floor = orig_floor
        self.sel = 0
        self.step_i = 2
        self.pstep_i = 3
        self.pulse = False
        self.us = 1500
        self.points = [[] for _ in range(6)]
        self.angles = list(link.angles)

    def us_of(self, i, angle):
        a, b = self.link.pul[i]
        return int(round(max(US_MIN, min(US_MAX, a + (b - a) * angle / 180))))

    def angle_of(self, i, us):
        a, b = self.link.pul[i]
        return (us - a) * 180 / (b - a)

    def enter_pulse(self):
        self.pulse = True
        self.us = self.us_of(self.sel, self.angles[self.sel])
        self.link.send(f"pw {self.sel} {self.us}")

    def leave_pulse(self):
        if not self.pulse:
            return
        self.pulse = False
        self.angles[self.sel] = int(round(max(0, min(180, self.angle_of(self.sel, self.us)))))
        self.link.send(f"pw {self.sel} 0")

    def set_us(self, us):
        self.us = max(US_MIN, min(US_MAX, us))
        self.link.send(f"pw {self.sel} {self.us}")

    def set_angle(self, angle):
        self.angles[self.sel] = max(0, min(180, angle))
        self.link.send(f"s{self.sel} {self.angles[self.sel]}")

    def apply_range(self):
        rng, msg = pulse_range(self.points[self.sel])
        if rng is None:
            self.link.note(f"{NAMES[self.sel]}: chưa áp dụng được, {msg}")
            return
        a, b = rng
        self.link.send(f"cal {self.sel} pul {a} {b}")
        with self.link.lock:
            self.link.pul[self.sel] = (a, b)
        self.link.note(f"{NAMES[self.sel]}: đã áp dụng dải xung {a}–{b} µs (chưa lưu, bấm S để lưu)")

    def save(self):
        link = self.link
        for i, (lo, hi) in enumerate(self.orig_lim):
            link.send(f"cal {i} lim {lo} {hi}")
            time.sleep(0.03)
        link.send(f"calg floor {self.orig_floor}")
        link.send("cal_save")
        time.sleep(0.3)
        for i in range(6):
            link.send(f"cal {i} lim 0 180")
            time.sleep(0.03)
        link.send("calg floor -500")


def draw(scr, jog, port, speed):
    link = jog.link
    scr.erase()
    put(scr, 0, 0, f"ĐIỀU KHIỂN TAY MÁY BẰNG PHÍM  ({port})", curses.A_BOLD)
    put(scr, 1, 0, "Đã mở giới hạn góc 0–180° và tắt chặn mặt bàn (chỉ trong RAM).")
    put(scr, 3, 0, "   #  Khớp          PCA   Góc lệnh   Dải xung")
    for i in range(6):
        attr = curses.A_REVERSE if i == jog.sel else curses.A_NORMAL
        a, b = link.pul[i]
        put(scr, 4 + i, 0, f" {'>' if i == jog.sel else ' '} {i + 1}  {NAMES[i]:<13} CH{link.pca[i]:<4}"
                           f"{jog.angles[i]:>5}°   {a}–{b} µs", attr)
    if jog.pulse:
        ang = jog.angle_of(jog.sel, jog.us)
        put(scr, 11, 0, f"CHẾ ĐỘ XUNG – {NAMES[jog.sel]}: {jog.us} µs (≈ {ang:.1f}° theo dải hiện tại)   "
                        f"Bước: {PSTEPS[jog.pstep_i]} µs", curses.A_BOLD)
        pts = jog.points[jog.sel]
        txt = "  ".join(f"{k + 1}) {u} µs = {d}°" for k, (u, d) in enumerate(pts[-2:])) or "chưa có"
        _, msg = pulse_range(pts)
        put(scr, 12, 0, f"Điểm đo: {txt}")
        put(scr, 13, 2, f"→ {msg}")
        put(scr, 14, 0, "←/→ (mũi tên): đổi xung | ↑/↓: đổi bước | G: nhập µs | C: 1500 µs | M: ghi điểm đo (nhập góc thật)")
        put(scr, 15, 0, "A: áp dụng dải xung | X: thoát chế độ xung | S: lưu vào ESP32 | Space: DỪNG KHẨN | R: tiếp tục | Q: thoát")
    else:
        put(scr, 11, 0, f"Bước: {STEPS[jog.step_i]}°   Tốc độ: {speed}%")
        put(scr, 14, 0, "1–6 chọn khớp | ←/→ hoặc A/D: giảm/tăng góc | ↑/↓: đổi bước | G: nhập góc | C: về 90°")
        put(scr, 15, 0, "X: chế độ xung | S: lưu vào ESP32 | Space: DỪNG KHẨN CẤP | R: tiếp tục | Q: thoát")
    put(scr, 17, 0, "Tin từ ESP32:", curses.A_BOLD)
    with link.lock:
        msgs = list(link.msgs)
    for k, msg in enumerate(msgs):
        put(scr, 18 + k, 2, msg)
    scr.refresh()


def ui(scr, jog, port, speed):
    link = jog.link
    curses.curs_set(0)
    scr.timeout(100)
    last_key = 0.0
    last_sync = time.time()
    while link.alive:
        if time.time() - last_sync > 2.0:
            link.send("?")
            last_sync = time.time()
        if time.time() - last_key > 1.5:
            with link.lock:
                if link.synced_at > last_key:
                    keep = jog.angles[jog.sel]
                    jog.angles = list(link.angles)
                    if jog.pulse:
                        jog.angles[jog.sel] = keep
        draw(scr, jog, port, speed)
        key = scr.getch()
        if key == -1:
            continue
        last_key = time.time()
        left = key == curses.KEY_LEFT or (not jog.pulse and key in (ord("a"), ord("A")))
        right = key == curses.KEY_RIGHT or (not jog.pulse and key in (ord("d"), ord("D")))
        if key in (ord("q"), ord("Q")):
            jog.leave_pulse()
            break
        elif ord("1") <= key <= ord("6"):
            jog.leave_pulse()
            jog.sel = key - ord("1")
        elif key in (ord("x"), ord("X")):
            if jog.pulse:
                jog.leave_pulse()
            else:
                jog.enter_pulse()
        elif key == ord(" "):
            link.send("estop")
        elif key in (ord("r"), ord("R")):
            link.send("resume")
        elif key in (ord("s"), ord("S")):
            ans = ask(scr, 12, "Lưu vào ESP32? Giới hạn góc và chặn mặt bàn trả về như cũ trước khi lưu (y/n): ", 2)
            if ans.lower() == "y":
                jog.save()
            last_key = time.time()
        elif jog.pulse:
            if left or right:
                jog.set_us(jog.us + (PSTEPS[jog.pstep_i] if right else -PSTEPS[jog.pstep_i]))
            elif key == curses.KEY_UP:
                jog.pstep_i = min(len(PSTEPS) - 1, jog.pstep_i + 1)
            elif key == curses.KEY_DOWN:
                jog.pstep_i = max(0, jog.pstep_i - 1)
            elif key in (ord("c"), ord("C")):
                jog.set_us(1500)
            elif key in (ord("g"), ord("G")):
                us = ask_int(scr, 13, f"Nhập xung {US_MIN}–{US_MAX} µs rồi Enter: ", US_MIN, US_MAX)
                if us is not None:
                    jog.set_us(us)
                last_key = time.time()
            elif key in (ord("m"), ord("M")):
                deg = ask_int(scr, 13, f"Góc lệnh muốn đặt cho {jog.us} µs (0–180): ", 0, 180)
                if deg is not None:
                    jog.points[jog.sel] = add_point(jog.points[jog.sel], jog.us, deg)
                last_key = time.time()
            elif key in (ord("a"), ord("A")):
                jog.apply_range()
        else:
            if left:
                jog.set_angle(jog.angles[jog.sel] - STEPS[jog.step_i])
            elif right:
                jog.set_angle(jog.angles[jog.sel] + STEPS[jog.step_i])
            elif key == curses.KEY_UP:
                jog.step_i = min(len(STEPS) - 1, jog.step_i + 1)
            elif key == curses.KEY_DOWN:
                jog.step_i = max(0, jog.step_i - 1)
            elif key in (ord("c"), ord("C")):
                jog.set_angle(90)
            elif key in (ord("g"), ord("G")):
                deg = ask_int(scr, 13, "Nhập góc 0–180 rồi Enter (bỏ trống để huỷ): ", 0, 180)
                if deg is not None:
                    jog.set_angle(deg)
                last_key = time.time()


class Single:
    def __init__(self, link, ch):
        self.link = link
        self.ch = ch
        self.us = 1500
        self.pstep_i = 3
        self.rng = (500, 2400)
        self.points = []
        self.on = False
        self.owner = next((i for i in range(6) if link.pca[i] == ch), None)
        if self.owner is not None and link.pul[self.owner] and link.angles[self.owner] is not None:
            self.rng = tuple(link.pul[self.owner])
            self.us = self.us_at(link.angles[self.owner])

    def us_at(self, angle):
        a, b = self.rng
        return int(round(max(US_MIN, min(US_MAX, a + (b - a) * angle / 180))))

    def angle(self):
        a, b = self.rng
        return (self.us - a) * 180 / (b - a)

    def send_us(self):
        if self.owner is None:
            self.link.send(f"pc {self.ch} {self.us}")
        else:
            self.link.send(f"pw {self.owner} {self.us}")

    def out(self, us=None):
        if us is not None:
            self.us = max(US_MIN, min(US_MAX, us))
        self.on = True
        self.send_us()

    def off(self):
        self.on = False
        self.link.send(f"pc {self.ch} 0")

    def close(self):
        if self.owner is None:
            self.off()
            return
        lim = self.link.lim[self.owner]
        if self.on and lim:
            ends = sorted((self.us_at(lim[0]), self.us_at(lim[1])))
            goal = max(ends[0], min(ends[1], self.us))
            while self.us != goal:
                self.us += max(-10, min(10, goal - self.us))
                self.send_us()
                time.sleep(0.02)
        self.link.send(f"pw {self.owner} 0")


def draw_single(scr, t, port):
    scr.erase()
    put(scr, 0, 0, f"THỬ 1 SERVO Ở KÊNH {t.ch} CỦA PCA9685  ({port})", curses.A_BOLD)
    if t.owner is not None:
        put(scr, 1, 0, f"Kênh {t.ch} là khớp {NAMES[t.owner]}: dùng xung thô của khớp (pw). Thoát thì khớp chạy về trong giới hạn rồi giữ nguyên.")
    state = "ĐANG CẤP XUNG" if t.on else "ĐÃ TẮT XUNG (servo thả lỏng)"
    put(scr, 3, 0, f"Xung: {t.us} µs   {state}", curses.A_BOLD)
    put(scr, 4, 0, f"Góc ước tính: {t.angle():.1f}°  (theo dải {t.rng[0]}–{t.rng[1]} µs)   Bước: {PSTEPS[t.pstep_i]} µs")
    txt = "  ".join(f"{k + 1}) {u} µs = {d}°" for k, (u, d) in enumerate(t.points)) or "chưa có"
    _, msg = pulse_range(t.points)
    put(scr, 6, 0, f"Điểm đo: {txt}")
    put(scr, 7, 2, f"→ {msg}")
    put(scr, 9, 0, "←/→: đổi xung | ↑/↓: đổi bước 1/5/10/30/50 µs | G: nhập µs | T: nhập góc | C: 1500 µs")
    put(scr, 10, 0, "M: ghi điểm đo (nhập góc thật) | A: dùng dải vừa tính | S: lưu dải xung vào 1 khớp của tay")
    if t.owner is None:
        put(scr, 11, 0, "Space: tắt xung | R: cấp xung lại | Q: thoát (tắt xung)")
    else:
        put(scr, 11, 0, "Space: tắt xung (servo thả lỏng, tay có thể rơi: đỡ tay trước) | R: cấp xung lại | Q: thoát (giữ khớp)")
    put(scr, 13, 0, "Tin từ ESP32:", curses.A_BOLD)
    with t.link.lock:
        msgs = list(t.link.msgs)
    for k, msg in enumerate(msgs):
        put(scr, 14 + k, 2, msg)
    scr.refresh()


def ui_single(scr, t, port):
    curses.curs_set(0)
    scr.timeout(100)
    t.out()
    while t.link.alive:
        draw_single(scr, t, port)
        key = scr.getch()
        if key == -1:
            continue
        if key in (ord("q"), ord("Q")):
            break
        elif key == curses.KEY_LEFT:
            t.out(t.us - PSTEPS[t.pstep_i])
        elif key == curses.KEY_RIGHT:
            t.out(t.us + PSTEPS[t.pstep_i])
        elif key == curses.KEY_UP:
            t.pstep_i = min(len(PSTEPS) - 1, t.pstep_i + 1)
        elif key == curses.KEY_DOWN:
            t.pstep_i = max(0, t.pstep_i - 1)
        elif key in (ord("c"), ord("C")):
            t.out(1500)
        elif key in (ord("g"), ord("G")):
            us = ask_int(scr, 5, f"Nhập xung {US_MIN}–{US_MAX} µs rồi Enter: ", US_MIN, US_MAX)
            if us is not None:
                t.out(us)
        elif key in (ord("t"), ord("T")):
            deg = ask_int(scr, 5, "Nhập góc 0–180 (theo dải hiện tại) rồi Enter: ", 0, 180)
            if deg is not None:
                a, b = t.rng
                t.out(int(round(a + (b - a) * deg / 180)))
        elif key in (ord("m"), ord("M")):
            deg = ask_int(scr, 5, f"Góc lệnh muốn đặt cho {t.us} µs (0–180): ", 0, 180)
            if deg is not None:
                t.points = add_point(t.points, t.us, deg)
        elif key in (ord("a"), ord("A")):
            rng, msg = pulse_range(t.points)
            if rng:
                t.rng = rng
                t.link.note(f"Đang dùng dải {rng[0]}–{rng[1]} µs để đổi góc (chưa lưu)")
            else:
                t.link.note(f"Chưa tính được dải: {msg}")
        elif key in (ord("s"), ord("S")):
            rng, msg = pulse_range(t.points)
            if not rng:
                t.link.note(f"Chưa lưu: {msg}")
                continue
            i = ask_int(scr, 5, "Servo này là khớp nào? 1 Đế, 2 Vai, 3 Khuỷu, 4 Gập, 5 Xoay, 6 Kẹp (Enter để huỷ): ", 1, 6)
            if i is not None:
                t.link.send(f"cal {i - 1} pul {rng[0]} {rng[1]}")
                t.link.send("cal_save")
                t.link.note(f"Đã gửi lưu dải {rng[0]}–{rng[1]} µs cho khớp {NAMES[i - 1]}")
        elif key == ord(" "):
            t.off()
        elif key in (ord("r"), ord("R")):
            t.out()
    t.close()
    time.sleep(0.1)


class Pose:
    def __init__(self, link):
        self.link = link
        self.sel = 0
        self.step_i = 2
        self.angles = list(link.angles)

    def lim(self, i):
        return self.link.lim[i] or (0, 180)

    def set_angle(self, angle):
        lo, hi = self.lim(self.sel)
        self.angles[self.sel] = max(lo, min(hi, angle))
        self.link.send(f"s{self.sel} {self.angles[self.sel]}")

    def fresh(self):
        t = time.time()
        self.link.send("?")
        while time.time() - t < 1.5:
            with self.link.lock:
                if self.link.synced_at > t:
                    self.angles = list(self.link.angles)
                    return True
            time.sleep(0.05)
        return False

    def save(self, kind):
        label = POSE_LABEL[kind]
        if not self.fresh():
            self.link.note(f"ESP32 không trả lời, chưa lưu {label}")
            return
        for i, a in enumerate(self.angles):
            self.link.send(f"cal {i} {kind} {a}")
            time.sleep(0.03)
        self.link.send("cal_save")
        self.link.send("?")
        self.link.note(f"Đã lưu {label}: " + " / ".join(f"{NAMES[i]} {a}°" for i, a in enumerate(self.angles)))


POSE_LABEL = {"park": "tư thế KHỞI ĐỘNG (park)", "home": "HOME"}


def draw_pose(scr, pose, port):
    link = pose.link
    scr.erase()
    put(scr, 0, 0, f"TÌM TƯ THẾ KHỞI ĐỘNG / HOME  ({port})", curses.A_BOLD)
    put(scr, 1, 0, "Giữ nguyên giới hạn góc và chặn mặt bàn của tay. Bật điện servo là tay về tư thế khởi động.")
    put(scr, 3, 0, "   #  Khớp          Góc lệnh   Giới hạn    Home   Khởi động")
    for i in range(6):
        lo, hi = pose.lim(i)
        home = "?" if link.home[i] is None else f"{link.home[i]}°"
        park = "?" if link.park[i] is None else f"{link.park[i]}°"
        attr = curses.A_REVERSE if i == pose.sel else curses.A_NORMAL
        put(scr, 4 + i, 0, f" {'>' if i == pose.sel else ' '} {i + 1}  {NAMES[i]:<13}{pose.angles[i]:>6}°   "
                           f"{lo:>3}–{hi:<3}°  {home:>5}   {park:>6}", attr)
    put(scr, 11, 0, f"Bước: {STEPS[pose.step_i]}°")
    put(scr, 13, 0, "1–6 chọn khớp | ←/→ hoặc A/D: giảm/tăng góc | ↑/↓: đổi bước | G: nhập góc")
    put(scr, 14, 0, "P: lưu tư thế hiện tại làm KHỞI ĐỘNG (bật điện, trước khi tắt) | H: lưu làm HOME (nút Home)")
    put(scr, 15, 0, "K: chạy về tư thế khởi động đã lưu | O: chạy về Home đã lưu")
    put(scr, 16, 0, "Space: DỪNG KHẨN CẤP | R: tiếp tục | Q: thoát")
    put(scr, 18, 0, "Tin từ ESP32:", curses.A_BOLD)
    with link.lock:
        msgs = list(link.msgs)
    for k, msg in enumerate(msgs):
        put(scr, 19 + k, 2, msg)
    scr.refresh()


def ui_pose(scr, pose, port):
    link = pose.link
    curses.curs_set(0)
    scr.timeout(100)
    last_key = 0.0
    last_sync = time.time()
    while link.alive:
        if time.time() - last_sync > 2.0:
            link.send("?")
            last_sync = time.time()
        if time.time() - last_key > 1.5:
            with link.lock:
                if link.synced_at > last_key:
                    pose.angles = list(link.angles)
        draw_pose(scr, pose, port)
        key = scr.getch()
        if key == -1:
            continue
        last_key = time.time()
        if key in (ord("q"), ord("Q")):
            break
        elif ord("1") <= key <= ord("6"):
            pose.sel = key - ord("1")
        elif key in (curses.KEY_LEFT, ord("a"), ord("A")):
            pose.set_angle(pose.angles[pose.sel] - STEPS[pose.step_i])
        elif key in (curses.KEY_RIGHT, ord("d"), ord("D")):
            pose.set_angle(pose.angles[pose.sel] + STEPS[pose.step_i])
        elif key == curses.KEY_UP:
            pose.step_i = min(len(STEPS) - 1, pose.step_i + 1)
        elif key == curses.KEY_DOWN:
            pose.step_i = max(0, pose.step_i - 1)
        elif key in (ord("g"), ord("G")):
            lo, hi = pose.lim(pose.sel)
            deg = ask_int(scr, 12, f"Nhập góc {lo}–{hi} rồi Enter (bỏ trống để huỷ): ", 0, 180)
            if deg is not None:
                pose.set_angle(deg)
        elif key in (ord("p"), ord("P"), ord("h"), ord("H")):
            kind = "park" if key in (ord("p"), ord("P")) else "home"
            ans = ask(scr, 12, f"Lưu tư thế hiện tại làm {POSE_LABEL[kind]}? (y/n): ", 2)
            if ans.lower() == "y":
                pose.save(kind)
        elif key in (ord("k"), ord("K")):
            link.send("park")
        elif key in (ord("o"), ord("O")):
            link.send("home")
        elif key == ord(" "):
            link.send("estop")
        elif key in (ord("r"), ord("R")):
            link.send("resume")
        last_key = time.time()


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--port")
    ap.add_argument("--speed", type=int, default=30)
    ap.add_argument("--kenh", type=int, help="thử 1 servo cắm ở kênh này của PCA9685 (0–15)")
    ap.add_argument("--tu-the", action="store_true", help="tìm và lưu tư thế khởi động (park) và Home")
    args = ap.parse_args()
    if args.kenh is not None and not 0 <= args.kenh <= 15:
        sys.exit("Kênh phải từ 0 đến 15.")
    port = args.port or find_port()
    if not port:
        sys.exit("Không thấy ESP32: cắm cáp USB thẳng vào Mac rồi chạy lại.")
    try:
        link = Link(port)
    except serial.SerialException as e:
        sys.exit(f"Không mở được {port}: {e}\nĐóng chương trình khác đang dùng cổng này (Serial Monitor, script nạp) rồi chạy lại.")
    print(f"Đang kết nối ESP32 ở {port}...")
    if not connect(link):
        link.close()
        sys.exit("ESP32 không trả lời. Kiểm tra cáp, hoặc nạp lại firmware mới nhất.")
    locale.setlocale(locale.LC_ALL, "")
    if args.kenh is not None:
        single = Single(link, args.kenh)
        try:
            curses.wrapper(ui_single, single, port)
        finally:
            link.close()
        if single.owner is None:
            print(f"Đã thoát và tắt xung kênh {args.kenh}.")
        else:
            print(f"Đã thoát, khớp {NAMES[single.owner]} giữ ở {single.us} µs (dải xung {single.rng[0]}–{single.rng[1]}).")
        return
    if args.tu_the:
        try:
            curses.wrapper(ui_pose, Pose(link), port)
        finally:
            link.close()
        print("Đã thoát.")
        return
    jog = Jog(link, list(link.lim), link.floor)
    for i in range(6):
        link.send(f"cal {i} lim 0 180")
        time.sleep(0.03)
    link.send("calg floor -500")
    link.send(f"spd {max(10, min(100, args.speed))}")
    time.sleep(0.2)
    locale.setlocale(locale.LC_ALL, "")
    try:
        curses.wrapper(ui, jog, port, args.speed)
    finally:
        link.close()
    print("Đã thoát. Giới hạn 0–180° vẫn còn trong ESP32 cho tới khi khởi động lại ESP32.")
    print("Dải xung đã áp dụng mà chưa bấm S thì sẽ mất khi khởi động lại ESP32.")


if __name__ == "__main__":
    main()
