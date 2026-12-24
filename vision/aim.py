import math
import threading

import numpy as np

from camera import solve_lsq
from decide import NAMES
from dims import KIND_NAMES, OBJ_H, TRAY_H

MID_US = 1665.0
END_US = 2930.0
DEG_US = 2530.0 / 180.0
LIM_US = (400, 2789)
AXIS_Z = 65.0
TEACH_SD = 1.5
AXIS_SD = 12.0
SIDE_SD = 10.0
GAIN_SD = 0.02
STEP = np.array([10.0, 10.0, 5.0, 5.0, 0.01])
NEAR_MM = 40.0
SAME_MM = 5.0
MOVED_MM = 1.5
BAD_MM = 6.0
CLICK_PX = 40.0


def wrap(a):
    return (a + 180.0) % 360.0 - 180.0


def us_deg(us):
    return (END_US - us) / DEG_US


class Aim:
    def __init__(self, data=None):
        data = data or {}
        self.axis = data.get("axis")
        self.rows = [list(r) for r in data.get("rows", [])]
        self.fit()

    def dump(self):
        return {"axis": self.axis, "rows": self.rows}

    def pulses(self, p, xy):
        d = np.asarray(xy, np.float64).reshape(-1, 2) - p[:2]
        far = np.maximum(np.hypot(d[:, 0], d[:, 1]), 1.0)
        a = np.degrees(np.arctan2(d[:, 1], d[:, 0]) - np.arcsin(np.clip(p[3] / far, -0.9, 0.9)))
        return MID_US + wrap(a - p[2]) * DEG_US * p[4], far

    def fit(self):
        self.model, self.miss = None, []
        if not self.axis or not self.rows:
            return
        r = np.array(self.rows, np.float64)
        axis = np.array(self.axis, np.float64)

        def off(p):
            us, far = self.pulses(p, r[:, :2])
            return np.radians(wrap((us - r[:, 2]) / DEG_US)) * far

        def fun(p):
            return np.concatenate([off(p) / TEACH_SD, (p[:2] - axis) / AXIS_SD, [p[3] / SIDE_SD, (p[4] - 1.0) / GAIN_SD]])

        p0 = np.array([*axis, 0.0, 0.0, 1.0])
        p0[2] = wrap((self.pulses(p0, r[:1, :2])[0][0] - r[0, 2]) / DEG_US)
        p, f, _ = solve_lsq(fun, p0, STEP, iters=60, huber=2.0)
        jac = np.stack([(fun(p + d) - f) / 1e-3 for d in np.diag(STEP * 1e-3)], 1)
        cov = np.linalg.inv(jac.T @ jac)
        self.miss = [abs(float(v)) for v in off(p)]
        self.model = p, cov

    def look(self, xy):
        if self.model is None:
            return None
        p, cov = self.model
        us, far = self.pulses(p, [xy])
        us, far = float(us[0]), float(far[0])
        g = np.array([wrap((self.pulses(p + d, [xy])[0][0] - us) / DEG_US) / 1e-3 for d in np.diag(STEP * 1e-3)])
        sd = math.radians(math.sqrt(max(0.0, float(g @ cov @ g)))) * far
        return {"us": int(round(us)), "deg": round(us_deg(us), 1), "dist": round(far, 1), "sd": round(sd, 1)}

    def teach(self, xy, us):
        self.rows = [r for r in self.rows if math.hypot(r[0] - xy[0], r[1] - xy[1]) > SAME_MM]
        self.rows.append([round(float(xy[0]), 1), round(float(xy[1]), 1), round(float(us), 1)])
        self.fit()

    def drop(self, n):
        k = int(n) if str(n).isdigit() else 0
        if not 1 <= k <= len(self.rows):
            return False, "Chưa có điểm nào để xoá"
        self.rows.pop(k - 1)
        self.fit()
        return True, f"Đã xoá điểm {k}, còn {len(self.rows)} điểm"

    def worst(self):
        k = max(range(len(self.miss)), key=lambda i: self.miss[i], default=None)
        return k + 1 if k is not None and self.miss[k] > BAD_MM else None


def pick_goal(d):
    p = d["pick"]
    return {"what": f"vật {p['name']}", "mm": p["mm"], "z": OBJ_H}


def slot_goal(tray, name, shape, mm):
    return {"what": f"ô {NAMES[shape]} ({name})", "mm": [round(float(v), 1) for v in mm], "z": TRAY_H[tray]}


def place_goal(d, trays):
    q = d["place"]
    t = next((t for t in trays if t["kind"] == q["tray"] and t["sure"]), None)
    return slot_goal(q["tray"], q["tray_name"], q["slot"], t["slot_mm"][q["slot"]] if t else q["mm"])


def click_goal(cam, objs, trays, x, y):
    near = [(math.hypot(o["fx"] - x, o["fy"] - y), {"what": f"vật {NAMES.get(o.get('shape'), 'chưa rõ hình')}",
                                                  "mm": [round(o["mx"], 1), round(o["my"], 1)], "z": OBJ_H})
            for o in objs if o.get("mx") is not None]
    near += [(math.hypot(p[0] - x, p[1] - y), slot_goal(t["kind"], KIND_NAMES[t["kind"]], s, t["slot_mm"][s]))
             for t in trays for s, p in t["slots"].items()]
    best = min(near, key=lambda v: v[0], default=None)
    if best is not None and best[0] < CLICK_PX * cam.w / 1920.0:
        return best[1]
    return {"what": "điểm vừa bấm", "mm": [round(float(v), 1) for v in cam.table(cam.lift([[x, y]]))[0]], "z": 0.0}


class Turner:
    def __init__(self, base, data=None):
        self.base = base
        self.aim = Aim(data)
        self.goal = None
        self.plan = None
        self.busy = False

    def limits(self):
        return self.base.lim_us or LIM_US

    def why_not(self, xy):
        v = self.aim.look(xy)
        if v is None:
            return None
        if v["dist"] < NEAR_MM:
            return "quá gần trục đế"
        lo, hi = self.limits()
        return None if lo <= v["us"] <= hi else "ngoài tầm quay của đế"

    def go(self, goal):
        self.goal = goal
        v = self.aim.look(goal["mm"])
        if v is None:
            return False, f"Đã chọn {goal['what']}. Đế chưa hiệu chỉnh nên chưa tự quay được."
        why = self.why_not(goal["mm"])
        if why:
            return False, f"{goal['what'][0].upper() + goal['what'][1:]} {why} (cần {v['us']} µs, cách trục {v['dist']:.0f} mm)"
        if not self.base.turn(v["us"]):
            return False, f"Không quay được đế: {self.base.err}"
        return True, f"Đế quay tới {goal['what']}: {self.base.us:.0f} µs ({us_deg(self.base.us):.1f}°), cách trục {v['dist']:.0f} mm"

    def save(self):
        if math.dist(self.goal["mm"], self.aim.axis) < NEAR_MM:
            return False, "Điểm này quá gần trục đế, chọn chỗ xa hơn"
        us = self.base.where()
        if us is None:
            return False, f"Không đọc được xung đế từ ESP32: {self.base.err}"
        self.aim.teach(self.goal["mm"], us)
        bad = self.aim.worst()
        msg = f"Đã lưu điểm {len(self.aim.rows)}: {self.goal['what']} ở {us:.0f} µs."
        if bad:
            msg += f" Điểm {bad} lệch {self.aim.miss[bad - 1]:.0f} mm so với các điểm khác, nên xoá và lưu lại."
        return True, msg

    def follow(self, d):
        if self.busy or not d["ready"]:
            return
        goal = pick_goal(d)
        if self.goal is not None and math.dist(self.goal["mm"], goal["mm"]) < MOVED_MM:
            return
        self.plan, self.goal, self.busy = d, goal, True
        threading.Thread(target=self.run, args=(goal,), daemon=True).start()

    def run(self, goal):
        try:
            self.go(goal)
        finally:
            self.busy = False

    def reset(self):
        self.goal = self.plan = None

    def state(self, d, trays):
        out = {"axis": self.aim.axis, "n": len(self.aim.rows), "ok": self.aim.model is not None, "bad": self.aim.worst(),
               "miss": round(sum(self.aim.miss) / len(self.aim.miss), 1) if self.aim.miss else None,
               "us": None if self.base.us is None else round(self.base.us),
               "deg": None if self.base.us is None else round(us_deg(self.base.us), 1),
               "lim": [round(v) for v in self.limits()], "fine": self.base.fine, "goal": self.goal, "pick": None, "place": None}
        plan = self.plan or d
        for key, goal in (("pick", pick_goal(d) if d and d["pick"] else None),
                          ("place", place_goal(plan, trays) if plan and plan["place"] else None)):
            if goal:
                out[key] = dict(goal, why=self.why_not(goal["mm"]), **(self.aim.look(goal["mm"]) or {}))
        return out
