import cv2
import numpy as np

from aim import AXIS_Z
from basectl import MAGENTA
from shapes import SHORT

GREEN = (60, 220, 60)
RED = (60, 60, 255)
YELLOW = (0, 215, 255)
CYAN = (230, 200, 40)
ORANGE = (0, 150, 255)
GREY = (150, 150, 150)
FONT = cv2.FONT_HERSHEY_SIMPLEX


def ipts(h):
    return np.round(np.asarray(h, np.float32).reshape(-1, 2)).astype(np.int32)


def text(img, s, org, color, scale=0.6):
    org = (int(org[0]), int(max(16, org[1])))
    thick = 2 if scale >= 0.6 else 1
    cv2.putText(img, s, org, FONT, scale, (0, 0, 0), thick + 2, cv2.LINE_AA)
    cv2.putText(img, s, org, FONT, scale, color, thick, cv2.LINE_AA)


PLAN_AT = (14, 84)
KIND_PLAIN = {"khit": "khay khit", "rong": "khay rong"}
PLAIN = {"Chưa thấy đủ 4 mã trên bàn": "Chua thay du 4 ma", "Chưa thấy khay": "Chua thay khay",
         "Chưa thấy khay khít": "Chua thay khay khit", "Chưa thấy khay rộng": "Chua thay khay rong",
         "Không còn vật nào ngoài khay": "Khong con vat nao ngoai khay", "Chưa có vật nào gắp được": "Chua co vat nao gap duoc"}
CLASS_COLORS = {"tru_tron": (235, 120, 30), "tru_vuong": (30, 150, 255), "luc_giac": (60, 200, 60),
                "tam_giac": (200, 60, 200), "cau": (230, 210, 40), None: (60, 60, 230)}


def semantic(frame, objs, mask):
    out = (frame * 0.45).astype(np.uint8)
    fg = mask > 0 if mask is not None and mask.shape[:2] == frame.shape[:2] else None
    for o in objs:
        color = np.array(CLASS_COLORS.get(o.get("shape"), CLASS_COLORS[None]), np.float32)
        region = np.zeros(frame.shape[:2], np.uint8)
        cv2.fillPoly(region, [ipts(o["hull"])], 1)
        region = region > 0
        if fg is not None and (region & fg).sum() > 0.3 * region.sum():
            region &= fg
        out[region] = (0.35 * frame[region] + 0.65 * color).astype(np.uint8)
        face = np.zeros(frame.shape[:2], np.uint8)
        cv2.fillPoly(face, [ipts(o.get("face", o["hull"]))], 1)
        face = face > 0
        out[face] = (0.2 * frame[face] + 0.8 * np.minimum(color * 1.25, 255)).astype(np.uint8)
    y = 40
    for k, name in (("tru_tron", "tru tron"), ("tru_vuong", "tru vuong"), ("luc_giac", "luc giac"), ("tam_giac", "tam giac"),
                    ("cau", "cau"), (None, "chua ro")):
        cv2.rectangle(out, (out.shape[1] - 210, y - 18), (out.shape[1] - 186, y + 4), CLASS_COLORS[k], -1)
        text(out, name, (out.shape[1] - 176, y), (240, 240, 240), 0.6)
        y += 32
    return out


def render(frame, objs, tray=None, marks=(), trays=None):
    out = frame.copy()
    for t in (trays or ([tray] if tray is not None else [])):
        draw_tray(out, t)
    return draw_objects(out, objs, marks)


def draw_tray(out, tray):
    if tray is not None:
        name = {"khit": "khay khit", "rong": "khay rong"}.get(tray["type"], "khay (chua day o)")
        if tray.get("model"):
            name = KIND_PLAIN[tray["kind"]] + (" (bi che)" if tray["covered"] else "") + ("" if tray["sure"] else " (chua ro chieu)")
        elif tray.get("auto"):
            n = tray.get("count", 0)
            name = f"khay {tray.get('index', '')}: " + ("trong" if n == 0 else f"{n} vat")
            if not tray.get("confirmed"):
                name += " (chua xac nhan rong)"
            elif tray.get("covered"):
                name += " (bi che)"
            if tray.get("pinned"):
                name += " (ghim)"
        for poly in tray.get("slot_polys", []):
            cv2.polylines(out, [ipts(poly)], True, CYAN, 1, cv2.LINE_AA)
        if tray["hull"] is not None:
            cv2.polylines(out, [ipts(tray["hull"])], True, CYAN, 2, cv2.LINE_AA)
            x, y, _, _ = cv2.boundingRect(ipts(tray["hull"]))
            text(out, name, (x, y - 8), CYAN)
        elif tray["slots"]:
            pts = np.array(list(tray["slots"].values()), np.float32)
            text(out, name + " (co dinh)", (pts[:, 0].min() - 30, pts[:, 1].min() - 40), CYAN)
        full = set(tray.get("occupied", []))
        states = tray.get("slot_state", {})
        for shape, (sx, sy) in tray["slots"].items():
            c = (int(round(sx)), int(round(sy)))
            st = states.get(shape)
            if shape in full:
                cv2.circle(out, c, 11, ORANGE, -1, cv2.LINE_AA)
                if st == "occupied_unknown":
                    text(out, "?", (c[0] + 12, c[1] - 8), ORANGE, 0.6)
            elif st == "unknown":
                cv2.circle(out, c, 11, GREY, 2, cv2.LINE_AA)
            cv2.circle(out, c, 7, CYAN, 2, cv2.LINE_AA)
            cv2.drawMarker(out, c, CYAN, cv2.MARKER_CROSS, 10, 1)
            text(out, SHORT[shape], (c[0] - 30, c[1] + 26), CYAN, 0.5)


def cross(out, p, color, r=16):
    c = (int(round(p[0])), int(round(p[1])))
    cv2.drawMarker(out, c, (0, 0, 0), cv2.MARKER_CROSS, 2 * r + 4, 5, cv2.LINE_AA)
    cv2.drawMarker(out, c, color, cv2.MARKER_CROSS, 2 * r, 2, cv2.LINE_AA)
    return c


def draw_aim(out, cam, t):
    if not t.aim.axis or not cam.ready:
        return out
    c = tuple(int(v) for v in ipts(cam.project(cam.world([t.aim.axis]), AXIS_Z))[0])
    if t.goal:
        g = tuple(int(v) for v in ipts(cam.project(cam.world([t.goal["mm"]]), t.goal["z"]))[0])
        cv2.line(out, c, g, MAGENTA, 2, cv2.LINE_AA)
        v = t.aim.look(t.goal["mm"])
        if v:
            text(out, f"de {v['us']} us", (c[0] + 14, c[1] - 14), MAGENTA, 0.8)
    cv2.circle(out, c, 9, MAGENTA, 2, cv2.LINE_AA)
    cv2.drawMarker(out, c, MAGENTA, cv2.MARKER_CROSS, 18, 2)
    return out


def draw_plan(out, d, trays=()):
    if not d or not d.get("pick") or not d.get("place"):
        if d and d.get("msg"):
            text(out, PLAIN.get(d["msg"], ""), PLAN_AT, YELLOW, 1.0)
        return out
    a, b = np.array(d["pick"]["px"]), np.array(d["place"]["px"])
    color = GREEN if d["ready"] else YELLOW
    for t in trays:
        if t.get("kind") == d["place"]["tray"]:
            k = list(t["slots"]).index(d["place"]["slot"])
            cv2.polylines(out, [ipts(t["slot_polys"][k])], True, color, 3, cv2.LINE_AA)
    v = b - a
    n = float(np.linalg.norm(v))
    if n > 60:
        u = v / n
        p, q = tuple(int(x) for x in a + u * 24), tuple(int(x) for x in b - u * 22)
        cv2.arrowedLine(out, p, q, (0, 0, 0), 7, cv2.LINE_AA, 0, 0.05)
        cv2.arrowedLine(out, p, q, color, 3, cv2.LINE_AA, 0, 0.05)
    cross(out, a, RED)
    cross(out, b, RED)
    text(out, f"GAP {SHORT[d['pick']['shape']]} -> O {SHORT[d['place']['slot']]} ({KIND_PLAIN[d['place']['tray']]})"
         + ("" if d["ready"] else "  cho dung yen"), PLAN_AT, color, 1.0)
    return out


def draw_objects(out, objs, marks=()):
    for i, o in enumerate(objs):
        color = (ORANGE if o.get("in_tray") is not None else GREEN) if o.get("shape") else RED
        cv2.polylines(out, [ipts(o.get("face", o["hull"]))], True, color, 2, cv2.LINE_AA)
        cv2.circle(out, (int(o.get("fx", o["cx"])), int(o.get("fy", o["cy"]))), 4, (0, 0, 255), -1)
        x, y, _, _ = o["box"]
        label = f"{o.get('id', i + 1)} {SHORT.get(o.get('shape'), '?')}"
        if o.get("locked"):
            label += " (khoa)"
        if o.get("in_tray") is not None:
            label += " [khay]"
        text(out, label, (x, y - 6), color)
    for hull, shape in marks:
        p = ipts(hull)
        cv2.polylines(out, [p], True, YELLOW, 3, cv2.LINE_AA)
        x, y, w, h = cv2.boundingRect(p)
        text(out, "gan: " + SHORT[shape], (x, y + h + 20), YELLOW, 0.55)
    return out
