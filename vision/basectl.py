import math
import threading
import time

import cv2

from arm import Arm, ArmError

DEADBAND = 1.5
SEND_S = 0.25
BOOT_S = 2.0
MAGENTA = (255, 0, 255)


def base_angle(cfg, x, y):
    ax, ref = cfg.get("base_axis"), cfg.get("base_ref")
    if not ax or not ref:
        return None
    vx, vy = x - ax[0], y - ax[1]
    fx, fy = ref["x"] - ax[0], ref["y"] - ax[1]
    if math.hypot(vx, vy) < 5 or math.hypot(fx, fy) < 5:
        return None
    left = math.degrees(math.atan2(fy * vx - fx * vy, fx * vx + fy * vy))
    return ref["angle"] + (left if cfg.get("base_flip") else -left)


class BaseFollow:
    def __init__(self, opener=Arm):
        self.opener = opener
        self.lock = threading.Lock()
        self.link = None
        self.err = None
        self.target = None
        self.now = None
        self.lim = (0, 180)
        self.sent = None
        self.t_sent = 0.0
        self.want = None
        self.tid = None

    def drop(self, e):
        self.err = str(e)
        if self.link is not None:
            try:
                self.link.close()
            except OSError:
                pass
        self.link = None

    def refresh(self):
        a = self.link.angles()
        if 0 in a:
            self.now, lo, hi = a[0]
            self.lim = (lo, hi)

    def ensure(self):
        if self.link is None:
            try:
                self.link = self.opener()
                self.err = None
                try:
                    self.refresh()
                except ArmError:
                    time.sleep(BOOT_S)
                    self.refresh()
            except ArmError as e:
                self.drop(e)
        return self.link

    def current(self):
        with self.lock:
            if not self.ensure():
                return None
            try:
                self.refresh()
            except ArmError as e:
                self.drop(e)
                return None
            return self.now

    def move(self, angle, now=None):
        now = time.monotonic() if now is None else now
        with self.lock:
            if not self.ensure():
                return False
            a = int(round(min(max(angle, self.lim[0]), self.lim[1])))
            try:
                self.link.send(f"s0 {a}")
            except ArmError as e:
                self.drop(e)
                return False
            self.sent, self.t_sent, self.now = a, now, a
            return True

    def step(self, objs, cfg, now=None):
        now = time.monotonic() if now is None else now
        self.want = self.tid = None
        if not cfg.get("base_follow"):
            return
        cands = [o for o in objs if o.get("id") == self.target] if self.target is not None else []
        cands = cands or sorted((o for o in objs if o.get("locked")), key=lambda o: o.get("id", 0))
        if not cands:
            return
        o = cands[0]
        ang = base_angle(cfg, o.get("fx", o["cx"]), o.get("fy", o["cy"]))
        if ang is None:
            return
        self.want, self.tid = ang, o.get("id")
        a = min(max(ang, self.lim[0]), self.lim[1])
        if (self.sent is None or abs(a - self.sent) >= DEADBAND) and now - self.t_sent >= SEND_S:
            self.move(a, now)

    def state(self, cfg):
        return {"axis": cfg.get("base_axis"), "ref": cfg.get("base_ref"), "follow": bool(cfg.get("base_follow")),
                "flip": bool(cfg.get("base_flip")), "target": self.target, "tid": self.tid,
                "now": self.now, "want": None if self.want is None else round(self.want, 1),
                "lim": list(self.lim), "linked": self.link is not None, "err": self.err}


def draw_base(out, cfg, base, objs):
    ax = cfg.get("base_axis")
    if not ax:
        return out
    c = (int(ax[0]), int(ax[1]))
    cv2.circle(out, c, 9, MAGENTA, 2, cv2.LINE_AA)
    cv2.drawMarker(out, c, MAGENTA, cv2.MARKER_CROSS, 18, 2)
    ref = cfg.get("base_ref")
    if ref:
        cv2.line(out, c, (int(ref["x"]), int(ref["y"])), (180, 120, 180), 1, cv2.LINE_AA)
    o = next((o for o in objs if o.get("id") == base.tid), None) if base.tid is not None else None
    if o is not None and base.want is not None:
        p = (int(o.get("fx", o["cx"])), int(o.get("fy", o["cy"])))
        cv2.line(out, c, p, MAGENTA, 2, cv2.LINE_AA)
        txt = f"de -> {base.want:.0f} do"
        if not base.lim[0] <= base.want <= base.lim[1]:
            txt += " (ngoai gioi han)"
        cv2.putText(out, txt, (c[0] + 12, c[1] - 12), cv2.FONT_HERSHEY_SIMPLEX, 0.8, (0, 0, 0), 4, cv2.LINE_AA)
        cv2.putText(out, txt, (c[0] + 12, c[1] - 12), cv2.FONT_HERSHEY_SIMPLEX, 0.8, MAGENTA, 2, cv2.LINE_AA)
    return out
