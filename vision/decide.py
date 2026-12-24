import math

from dims import KIND_NAMES, OBJ_R, PERIOD, TRAY_L, TRAY_W

NAMES = {"tru_tron": "trụ tròn", "tru_vuong": "trụ vuông", "luc_giac": "lục giác", "tam_giac": "tam giác", "cau": "quả cầu"}
FREE_MM = 15.0
STILL_MM = 1.5
STILL_DEG = 3.0
READY_S = 1.0
HOLD_S = 1.0
SWAP_S = 3.0
IN_MM = 2.0


def turn_gap(want, have, shape):
    if shape not in PERIOD:
        return 0.0
    p = PERIOD[shape]
    d = (want - have + p / 2) % p - p / 2
    return d if abs(d + p / 2) > 1e-6 else p / 2


def tray_local(t, x, y):
    c = [sum(v[k] for v in t["corners_mm"]) / 4 for k in (0, 1)]
    a = math.radians(t["angle"])
    dx, dy = x - c[0], y - c[1]
    return dx * math.cos(a) + dy * math.sin(a), -dx * math.sin(a) + dy * math.cos(a)


def tray_gap(t, x, y):
    u, v = tray_local(t, x, y)
    du, dv = abs(u) - TRAY_L / 2, abs(v) - TRAY_W / 2
    return max(du, dv) if du < 0 or dv < 0 else math.hypot(du, dv)


def in_order(trays, want):
    order = [want] if want in KIND_NAMES else list(KIND_NAMES)
    return [t for kind in order for t in trays if t["kind"] == kind]


def pick_tray(trays, want, shape=None):
    rows = in_order(trays, want)
    free = [t for t in rows if t.get("slot_state", {}).get(shape) != "occupied"]
    return free[0] if free else None


class Decider:
    def __init__(self):
        self.reset()

    def reset(self):
        self.key = None
        self.mark = None
        self.since = None
        self.seen = None
        self.hid = None
        self.last = None

    def why_not(self, o, tray, seen, reach):
        if not o.get("shape"):
            return "dính vật khác, chưa tách được" if o.get("touch") else "chưa rõ hình"
        if o.get("mx") is None:
            return "chưa đo được tâm"
        if o.get("held") or o.get("occluded"):
            return "đang bị che"
        if o.get("twin"):
            return "có 2 vật cùng hình"
        if tray is None:
            return "ô của hình này đã có vật" if seen else "chưa thấy khay"
        if not tray["sure"]:
            return "chưa rõ chiều khay"
        if reach is None:
            return None
        far = reach(tray["slot_mm"][o["shape"]])
        return reach((o["mx"], o["my"])) or (far and "ô " + far)

    def gap(self, o, objs, trays):
        r = OBJ_R.get(o.get("shape"), 15.0)
        near = [math.hypot(o["mx"] - v["mx"], o["my"] - v["my"]) - r - OBJ_R.get(v.get("shape"), 15.0)
                for v in objs if v is not o and v.get("mx") is not None]
        near += [tray_gap(t, o["mx"], o["my"]) - r for t in trays]
        return max(0.0, min(near)) if near else 999.0

    def update(self, objs, trays, want="auto", now=0.0, blind=None, reach=None):
        if blind:
            self.reset()
            return self.empty(blind, [], [])
        seen = in_order(trays, want)
        loose, skipped, good = [], [], []
        for o in objs:
            if o.get("mx") is not None and any(tray_gap(t, o["mx"], o["my"]) < -IN_MM for t in trays):
                continue
            loose.append(o)
        for o in loose:
            tray = pick_tray(trays, want, o.get("shape"))
            why = self.why_not(o, tray, seen, reach)
            if why:
                skipped.append({"id": o.get("id"), "shape": o.get("shape"), "why": why})
                continue
            sx, sy = tray["slot_mm"][o["shape"]]
            gap = self.gap(o, loose, trays)
            good.append({"obj": o, "tray": tray, "gap": gap, "dist": math.hypot(o["mx"] - sx, o["my"] - sy), "free": gap >= FREE_MM and not o.get("touch")})
        good.sort(key=lambda g: (not g["free"], g["dist"]))
        same = next((g for g in good if self.key is not None and g["obj"].get("id") == self.key[0]), None)
        top = same if same is not None and (same["free"] or not good[0]["free"]) else None
        if same is None and self.last is not None and self.held(loose, now):
            self.hid = now if self.hid is None else self.hid
            if not good or now - self.hid < SWAP_S:
                return dict(self.last, ready=False, msg="Vật đang chọn bị che, giữ nguyên quyết định", skipped=skipped)
        self.hid = None
        if top is None and not good:
            self.reset()
            return self.empty(self.idle(loose, seen, want), skipped, [])
        top = top or good[0]
        o, tray = top["obj"], top["tray"]
        spot = (o["mx"], o["my"], o.get("rot", 0.0), *tray["slot_mm"][o["shape"]], tray["slot_rot"][o["shape"]])
        key = (o.get("id"), tray["kind"])
        if key != self.key or self.moved(spot, o["shape"]):
            self.key, self.mark, self.since = key, spot, now
        self.seen = now
        still = tray["still"] and now - self.since >= READY_S
        shape = o["shape"]
        name = NAMES[shape]
        note = None if top["free"] else f"cách vật khác hoặc khay {top['gap']:.0f} mm, kẹp có thể vướng"
        self.last = {
            "ready": still, "msg": "Sẵn sàng" if still else "Chờ vật và khay đứng yên",
            "pick": {"id": o.get("id"), "shape": shape, "name": name, "px": [round(o["fx"], 1), round(o["fy"], 1)],
                     "mm": [round(o["mx"], 1), round(o["my"], 1)], "rot": round(o.get("rot", 0.0), 1)},
            "place": {"tray": tray["kind"], "tray_name": KIND_NAMES[tray["kind"]], "slot": shape,
                      "px": [round(v, 1) for v in tray["slots"][shape]], "mm": [round(v, 1) for v in tray["slot_mm"][shape]],
                      "rot": round(tray["slot_rot"][shape], 1)},
            "turn": round(turn_gap(tray["slot_rot"][shape], o.get("rot", 0.0), shape), 1), "dist": round(top["dist"], 1),
            "gap": round(min(top["gap"], 999.0), 1), "note": note,
            "next": [{"id": g["obj"].get("id"), "shape": g["obj"]["shape"]} for g in good if g is not top], "skipped": skipped}
        return self.last

    def held(self, loose, now):
        if self.key is None or self.seen is None:
            return False
        o = next((v for v in loose if v.get("id") == self.key[0]), None)
        if o is not None and (o.get("held") or o.get("occluded")):
            self.seen = now
            return True
        return now - self.seen < HOLD_S

    def moved(self, spot, shape):
        m = self.mark
        if m is None:
            return True
        far = max(math.hypot(spot[0] - m[0], spot[1] - m[1]), math.hypot(spot[3] - m[3], spot[4] - m[4])) > STILL_MM
        return far or max(abs(turn_gap(spot[2], m[2], shape)), abs(turn_gap(spot[5], m[5], shape))) > STILL_DEG

    def idle(self, loose, seen, want):
        if not seen:
            return "Chưa thấy " + (KIND_NAMES[want] if want in KIND_NAMES else "khay")
        if not loose:
            return "Không còn vật nào ngoài khay"
        return "Chưa có vật nào gắp được"

    def empty(self, msg, skipped, nxt):
        self.last = None
        return {"ready": False, "msg": msg, "pick": None, "place": None, "turn": None, "dist": None, "gap": None, "note": None,
                "next": nxt, "skipped": skipped}
