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
PSTEP_MAX = 500
RAMP_V = 600
RAMP_A = 2000
RAMP_V_MAX = 3000
RAMP_DT = 0.02
IDLE_OFF_S = 0.4
US_MIN, US_MAX = 400, 2800
CAL_MAX = 3000
ROW = re.compile(r"s(\d)\s+(\S+)\s+PCA CH(\d+)\s+\[(-?\d+)\.\.(-?\d+)\] xung (\d+)-(\d+) us.*lenh=(-?\d+)")
FLOOR = re.compile(r"mat ban (-?\d+) mm")
HP = re.compile(r"home=(-?\d+), park=(-?\d+)")
US_ROW = re.compile(r"us=(\d+) \[(\d+)\.\.(\d+)\]")


def next_pstep(step, up):
    if up:
        return next((p for p in PSTEPS if p > step), max(step, PSTEPS[-1]))
    return next((p for p in reversed(PSTEPS) if p < step), min(step, PSTEPS[0]))


class Ramp:
    def __init__(self, us):
        self.vmax = RAMP_V
        self.jump(us)

    def jump(self, us):
        self.goal = int(us)
        self.pos = float(us)
        self.vel = 0.0

    def moving(self):
        return self.pos != self.goal or self.vel != 0

    def tick(self, dt):
        d = self.goal - self.pos
        if d == 0 and self.vel == 0:
            return int(round(self.pos))
        want = (1 if d > 0 else -1) * min(self.vmax, (2 * RAMP_A * abs(d)) ** 0.5)
        dv = RAMP_A * dt
        self.vel += max(-dv, min(dv, want - self.vel))
        step = self.vel * dt
        if step * d >= 0 and abs(step) >= abs(d):
            self.pos, self.vel = float(self.goal), 0.0
        else:
            self.pos += step
        return int(round(self.pos))


class Pacer:
    def __init__(self, fn):
        self.fn = fn
        self.alive = True
        self.thread = threading.Thread(target=self.run, daemon=True)
        self.thread.start()

    def run(self):
        last = time.time()
        while self.alive:
            time.sleep(RAMP_DT)
            now = time.time()
            self.fn(min(now - last, 0.05))
            last = now

    def stop(self):
        self.alive = False
        self.thread.join(timeout=1)


def find_port():
    ports = sorted(glob.glob("/dev/cu.usbserial*") + glob.glob("/dev/cu.wchusbserial*")
                   + glob.glob("/dev/cu.SLAB_USBtoUART*") + glob.glob("/dev/cu.usbmodem*"))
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
        self.wlock = threading.Lock()
        self.msgs = []
        self.angles = [None] * 6
        self.pca = [None] * 6
        self.lim = [None] * 6
        self.pul = [None] * 6
        self.home = [None] * 6
        self.park = [None] * 6
        self.us = [None] * 6
        self.lim_us = [None] * 6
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
            u = US_ROW.search(text)
            with self.lock:
                if u:
                    self.us[i] = int(u.group(1))
                    self.lim_us[i] = (int(u.group(2)), int(u.group(3)))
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
        with self.wlock:
            self.ser.write((cmd + "\n").encode())

    def send_range(self, i, a, b):
        self.send(f"{'calu' if self.lim_us[i] else 'cal'} {i} pul {a} {b}")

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


ARROWS = {ord("A"): curses.KEY_UP, ord("B"): curses.KEY_DOWN, ord("C"): curses.KEY_RIGHT, ord("D"): curses.KEY_LEFT}


def get_key(scr):
    key = scr.getch()
    if key != 27:
        return key
    scr.timeout(60)
    try:
        a = scr.getch()
        b = scr.getch() if a in (ord("["), ord("O")) else -1
    finally:
        scr.timeout(100)
    return ARROWS.get(b, -1) if a in (ord("["), ord("O")) else -1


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
        self.orig_us = list(link.lim_us)
        self.orig_floor = orig_floor
        self.sel = 0
        self.step_i = 2
        self.pstep = 30
        self.pulse = False
        self.us = 1500
        self.ramp = Ramp(1500)
        self.mx = threading.Lock()
        self.points = [[] for _ in range(6)]
        self.angles = list(link.angles)

    def us_of(self, i, angle):
        a, b = self.link.pul[i]
        return int(round(max(US_MIN, min(US_MAX, a + (b - a) * angle / 180))))

    def angle_of(self, i, us):
        a, b = self.link.pul[i]
        return (us - a) * 180 / (b - a)

    def enter_pulse(self):
        with self.mx:
            self.pulse = True
            self.us = self.us_of(self.sel, self.angles[self.sel])
            self.ramp.jump(self.us)
            self.link.send(f"pw {self.sel} {self.us}")

    def leave_pulse(self):
        with self.mx:
            if not self.pulse:
                return
            self.pulse = False
            self.ramp.jump(self.us)
            self.angles[self.sel] = int(round(max(0, min(180, self.angle_of(self.sel, self.us)))))
            self.link.send(f"pw {self.sel} 0")

    def set_us(self, us):
        with self.mx:
            self.ramp.goal = max(US_MIN, min(US_MAX, int(us)))

    def nudge(self, sign):
        with self.mx:
            goal = self.ramp.goal + sign * self.pstep
            goal = max(self.us - self.pstep, min(self.us + self.pstep, goal))
            self.ramp.goal = max(US_MIN, min(US_MAX, goal))

    def hold(self):
        with self.mx:
            self.ramp.jump(self.us)

    def tick(self, dt):
        with self.mx:
            if not self.pulse:
                return
            us = self.ramp.tick(dt)
            if us != self.us:
                self.us = us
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
        self.link.send_range(self.sel, a, b)
        with self.link.lock:
            self.link.pul[self.sel] = (a, b)
        self.link.note(f"{NAMES[self.sel]}: đã áp dụng dải xung {a}–{b} µs (chưa lưu, bấm S để lưu)")

    def save(self):
        link = self.link
        for i, (lo, hi) in enumerate(self.orig_lim):
            us = self.orig_us[i]
            link.send(f"calu {i} lim {us[0]} {us[1]}" if us else f"cal {i} lim {lo} {hi}")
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
        run = f"đang chạy mượt tới {jog.ramp.goal} µs" if jog.ramp.moving() else "đã tới"
        put(scr, 11, 0, f"CHẾ ĐỘ XUNG – {NAMES[jog.sel]}: {jog.us} µs ({run}, ≈ {ang:.1f}°)   "
                        f"Bước: {jog.pstep} µs   Tốc độ: {jog.ramp.vmax} µs/s", curses.A_BOLD)
        pts = jog.points[jog.sel]
        txt = "  ".join(f"{k + 1}) {u} µs = {d}°" for k, (u, d) in enumerate(pts[-2:])) or "chưa có"
        _, msg = pulse_range(pts)
        put(scr, 12, 0, f"Điểm đo: {txt}")
        put(scr, 13, 2, f"→ {msg}")
        put(scr, 14, 0, "←/→: đổi xung | ↑/↓: đổi bước | B: nhập bước | V: tốc độ µs/s | G: nhập µs | C: 1500 µs | M: ghi điểm đo (nhập góc thật)")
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
    pacer = Pacer(jog.tick)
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
        key = get_key(scr)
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
            jog.hold()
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
                jog.nudge(1 if right else -1)
            elif key == curses.KEY_UP:
                jog.pstep = next_pstep(jog.pstep, True)
            elif key == curses.KEY_DOWN:
                jog.pstep = next_pstep(jog.pstep, False)
            elif key in (ord("b"), ord("B")):
                step = ask_int(scr, 13, f"Bước xung mỗi lần nhấn 1–{PSTEP_MAX} µs rồi Enter: ", 1, PSTEP_MAX)
                if step is not None:
                    jog.pstep = step
            elif key in (ord("c"), ord("C")):
                jog.set_us(1500)
            elif key in (ord("g"), ord("G")):
                us = ask_int(scr, 13, f"Nhập xung {US_MIN}–{US_MAX} µs rồi Enter: ", US_MIN, US_MAX)
                if us is not None:
                    jog.set_us(us)
                last_key = time.time()
            elif key in (ord("m"), ord("M")):
                deg = ask_int(scr, 13, f"Góc lệnh muốn đặt cho {jog.ramp.goal} µs (0–180): ", 0, 180)
                if deg is not None:
                    jog.points[jog.sel] = add_point(jog.points[jog.sel], jog.ramp.goal, deg)
                last_key = time.time()
            elif key in (ord("v"), ord("V")):
                v = ask_int(scr, 13, f"Tốc độ chạy mượt 50–{RAMP_V_MAX} µs/s rồi Enter: ", 50, RAMP_V_MAX)
                if v is not None:
                    jog.ramp.vmax = v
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
    pacer.stop()


class Single:
    def __init__(self, link, ch):
        self.link = link
        self.ch = ch
        self.us = 1500
        self.pstep = 30
        self.rng = (500, 2400)
        self.points = []
        self.on = False
        self.owner = next((i for i in range(6) if link.pca[i] == ch), None)
        if self.owner is not None and link.pul[self.owner] and link.angles[self.owner] is not None:
            self.rng = tuple(link.pul[self.owner])
            self.us = self.us_at(link.angles[self.owner])
        self.ramp = Ramp(self.us)
        self.mx = threading.Lock()
        self.idle_off = self.owner == 0
        self.rest = False
        self.still_t = None

    @property
    def goal(self):
        return self.ramp.goal

    @property
    def vmax(self):
        return self.ramp.vmax

    def wake(self):
        self.still_t = None
        if self.rest:
            self.rest = False
            if self.on:
                self.send_us()

    def tick(self, dt):
        with self.mx:
            us = self.ramp.tick(dt)
            if us != self.us:
                self.us = us
                if self.on:
                    self.rest = False
                    self.still_t = None
                    self.send_us()
                return
            if not self.on or not self.idle_off or self.rest or self.ramp.moving():
                return
            now = time.time()
            if self.still_t is None:
                self.still_t = now
            elif now - self.still_t >= IDLE_OFF_S:
                self.link.send("pn 0" if self.owner == 0 else f"pc {self.ch} 0")
                self.rest = True

    def set_idle_off(self, on):
        with self.mx:
            self.idle_off = on
            if not on:
                self.wake()

    def moving(self):
        return self.ramp.moving()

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

    def nudge(self, sign):
        with self.mx:
            goal = self.ramp.goal + sign * self.pstep
            goal = max(self.us - self.pstep, min(self.us + self.pstep, goal))
        self.out(goal)

    def out(self, us=None):
        with self.mx:
            if us is not None:
                us = max(US_MIN, min(US_MAX, int(us)))
                if self.on:
                    self.wake()
                    self.ramp.goal = us
                    return
                self.ramp.jump(us)
                self.us = us
            self.on = True
            self.rest = False
            self.still_t = None
            self.send_us()

    def off(self):
        with self.mx:
            self.on = False
            self.rest = False
            self.ramp.jump(self.us)
            self.link.send(f"pc {self.ch} 0")

    def close(self):
        if self.owner is None:
            self.off()
            return
        lim = self.link.lim[self.owner]
        with self.mx:
            self.idle_off = False
            self.wake()
        if self.on and lim:
            ends = self.link.lim_us[self.owner] or sorted((self.us_at(lim[0]), self.us_at(lim[1])))
            self.ramp.goal = max(ends[0], min(ends[1], self.goal))
            end = time.time() + 10
            while self.moving() and time.time() < end:
                self.tick(RAMP_DT)
                time.sleep(RAMP_DT)
        self.link.send(f"pw {self.owner} 0")


def draw_single(scr, t, port):
    scr.erase()
    put(scr, 0, 0, f"THỬ 1 SERVO Ở KÊNH {t.ch} CỦA PCA9685  ({port})", curses.A_BOLD)
    if t.owner is not None:
        put(scr, 1, 0, f"Kênh {t.ch} là khớp {NAMES[t.owner]}: dùng xung thô của khớp (pw). Thoát thì khớp chạy về trong giới hạn rồi giữ nguyên.")
    state = ("ĐANG NHẢ XUNG VÌ ĐỨNG YÊN" if t.rest else "ĐANG CẤP XUNG") if t.on else "ĐÃ TẮT XUNG (servo thả lỏng)"
    run = f"đang chạy mượt tới {t.goal} µs" if t.moving() else "đã tới"
    put(scr, 3, 0, f"Xung: {t.us} µs ({run})   {state}   Tốc độ: {t.vmax} µs/s", curses.A_BOLD)
    put(scr, 4, 0, f"Góc ước tính: {t.angle():.1f}°  (theo dải {t.rng[0]}–{t.rng[1]} µs)   Bước: {t.pstep} µs")
    txt = "  ".join(f"{k + 1}) {u} µs = {d}°" for k, (u, d) in enumerate(t.points)) or "chưa có"
    _, msg = pulse_range(t.points)
    put(scr, 6, 0, f"Điểm đo: {txt}")
    put(scr, 7, 2, f"→ {msg}")
    put(scr, 9, 0, "←/→: đổi xung | ↑/↓: đổi bước 1/5/10/30/50 µs | B: nhập bước | V: tốc độ µs/s | G: nhập µs | T: nhập góc | C: 1500 µs")
    put(scr, 10, 0, "M: ghi điểm đo (nhập góc thật) | A: dùng dải vừa tính | S: lưu dải xung vào 1 khớp của tay")
    put(scr, 12, 0, f"N: nhả xung khi đứng yên (chống rung, hợp với đế): {'BẬT' if t.idle_off else 'TẮT'}")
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
    pacer = Pacer(t.tick)
    while t.link.alive:
        draw_single(scr, t, port)
        key = get_key(scr)
        if key == -1:
            continue
        if key in (ord("q"), ord("Q")):
            break
        elif key == curses.KEY_LEFT:
            t.nudge(-1)
        elif key == curses.KEY_RIGHT:
            t.nudge(1)
        elif key in (ord("v"), ord("V")):
            v = ask_int(scr, 5, f"Tốc độ chạy mượt 50–{RAMP_V_MAX} µs/s rồi Enter: ", 50, RAMP_V_MAX)
            if v is not None:
                t.ramp.vmax = v
        elif key == curses.KEY_UP:
            t.pstep = next_pstep(t.pstep, True)
        elif key == curses.KEY_DOWN:
            t.pstep = next_pstep(t.pstep, False)
        elif key in (ord("b"), ord("B")):
            step = ask_int(scr, 5, f"Bước xung mỗi lần nhấn 1–{PSTEP_MAX} µs rồi Enter: ", 1, PSTEP_MAX)
            if step is not None:
                t.pstep = step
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
            deg = ask_int(scr, 5, f"Góc lệnh muốn đặt cho {t.goal} µs (0–180): ", 0, 180)
            if deg is not None:
                t.points = add_point(t.points, t.goal, deg)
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
                t.link.send_range(i - 1, rng[0], rng[1])
                t.link.send("cal_save")
                t.link.note(f"Đã gửi lưu dải {rng[0]}–{rng[1]} µs cho khớp {NAMES[i - 1]}")
        elif key == ord(" "):
            t.off()
        elif key in (ord("r"), ord("R")):
            t.out()
        elif key in (ord("n"), ord("N")):
            t.set_idle_off(not t.idle_off)
    pacer.stop()
    t.close()
    time.sleep(0.1)


class Pose:
    def __init__(self, link):
        self.link = link
        self.sel = 0
        self.step_i = 2
        self.angles = list(link.angles)
        self.us = list(link.us)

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
                    self.us = list(self.link.us)
                    return True
            time.sleep(0.05)
        return False

    def save(self, kind):
        label = POSE_LABEL[kind]
        if not self.fresh():
            self.link.note(f"ESP32 không trả lời, chưa lưu {label}")
            return
        for i, a in enumerate(self.angles):
            u = self.us[i]
            self.link.send(f"cal {i} {kind} {a}" if u is None else f"calu {i} {kind} {u}")
            time.sleep(0.03)
        self.link.send("cal_save")
        self.link.send("?")
        self.link.note(f"Đã lưu {label}: " + " / ".join(f"{NAMES[i]} {a}°" if self.us[i] is None else f"{NAMES[i]} {self.us[i]} µs"
                                                       for i, a in enumerate(self.angles)))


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
        key = get_key(scr)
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
