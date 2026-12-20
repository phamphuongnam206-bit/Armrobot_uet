import math

import cv2
import numpy as np

W, H = 1280, 720
NADIR = (520.0, 1150.0)
PARALLAX = 0.06
SIDES = {"tru_tron": 48, "tru_vuong": 4, "luc_giac": 6, "tam_giac": 3}
RADIUS = {"tru_tron": 25, "tru_vuong": 25, "luc_giac": 25, "tam_giac": 27, "cau": 46}
TRAYS = {"khit": (520, 120), "rong": (560, 140)}
TRAY_SLOTS = [("cau", -0.38), ("tam_giac", -0.19), ("luc_giac", 0.0), ("tru_vuong", 0.19), ("tru_tron", 0.38)]


def regular(cx, cy, r, n, rot):
    k = np.arange(n)
    return np.stack([cx + r * np.cos(rot + 2 * np.pi * k / n), cy + r * np.sin(rot + 2 * np.pi * k / n)], 1)


def parallax(p, beta=PARALLAX):
    return beta * (np.asarray(p, float) - np.asarray(NADIR))


def paper(rng, light, texture=False):
    yy, xx = np.mgrid[0:H, 0:W]
    g = (250 - 70 * xx / W - 30 * yy / H + rng.uniform(-10, 10)) * light
    img = np.dstack([g * 0.97, g, g * 1.02])
    if texture:
        grain = 14 * np.sin(xx / 9.0 + 3 * np.sin(yy / 80.0)) + 6 * np.sin(xx / 3.1 + yy / 50.0)
        shade = (1 - 0.2 * xx / W) * light
        img = np.dstack([(150 + grain) * shade, (172 + grain) * shade, (192 + grain) * shade])
    wood = np.dstack([np.full((H, W), 60.0), np.full((H, W), 95.0), np.full((H, W), 140.0)])
    inside = (xx > 60) & (xx < W - 50) & (yy > 40) & (yy < H - 45)
    return np.where(inside[..., None], img, wood)


def draw_prism(img, base, top, side_col, top_col):
    hull = cv2.convexHull(np.vstack([base, top]).astype(np.float32)).reshape(-1, 2)
    cv2.fillPoly(img, [np.round(hull).astype(np.int32)], side_col, cv2.LINE_AA)
    cv2.fillPoly(img, [np.round(top).astype(np.int32)], top_col, cv2.LINE_AA)
    return hull


def cast_shadow(img, pts, offset, strength):
    m = np.zeros(img.shape[:2], np.float32)
    cv2.fillPoly(m, [np.round(np.asarray(pts) + np.asarray(offset)).astype(np.int32)], 1.0, cv2.LINE_AA)
    m = cv2.GaussianBlur(m, (0, 0), 6)
    img[:] = np.clip(img.astype(np.float32) * (1 - (1 - strength) * m[..., None]), 0, 255).astype(np.uint8)


def put_object(img, rng, shape, p, rot, beta, tone=None, color=None, shadow=None):
    r = RADIUS[shape] * rng.uniform(0.95, 1.05)
    v = parallax(p, beta)
    if color is not None:
        top = tuple(float(c) for c in color)
        side = tuple(float(c) * 0.8 for c in color)
        ball = top
    elif tone is None:
        side, top, ball = (40, 40, 40), (24, 24, 24), (26, 26, 26)
    else:
        base = img[int(np.clip(p[1], 0, H - 1)), int(np.clip(p[0], 0, W - 1))].astype(float)
        top = tuple(float(c) for c in base * tone)
        side = tuple(float(c) for c in base * tone * 0.8)
        ball = top
    if shape == "cau":
        c = np.asarray(p) + v * 0.5
        if shadow is not None:
            cast_shadow(img, regular(c[0], c[1], r, 40, 0), (14, 12), shadow)
        if tone is None and color is None:
            cv2.circle(img, (int(round(c[0])), int(round(c[1]))), int(round(r)), ball, -1, cv2.LINE_AA)
        else:
            for k in range(12):
                f = k / 11
                cc = c + np.array([-0.25, -0.25]) * r * f
                col = tuple(float(x) for x in np.asarray(ball) * (0.72 + 0.33 * f))
                cv2.circle(img, (int(round(cc[0])), int(round(cc[1]))), int(round(r * (1 - 0.85 * f))), col, -1,
                           cv2.LINE_AA)
        hc = c + np.array([-0.3 * r, -0.3 * r])
        cv2.ellipse(img, (int(hc[0]), int(hc[1])), (int(r * 0.25), int(r * 0.15)), 30, 0, 360, (245, 245, 245), -1)
        return {"shape": shape, "base": tuple(p), "center": tuple(c), "rot": 0.0, "r": r, "v": (0.0, 0.0)}
    base_poly = regular(p[0], p[1], r, SIDES[shape], rot)
    top_poly = regular(p[0] + v[0], p[1] + v[1], r * 1.06, SIDES[shape], rot)
    if shadow is not None:
        cast_shadow(img, np.vstack([base_poly, top_poly]), (14, 12), shadow)
    draw_prism(img, base_poly, top_poly, side, top)
    if rng.uniform() < 0.8:
        hc = np.asarray(p) + v + rng.uniform(-0.3, 0.3, 2) * r
        cv2.ellipse(img, (int(hc[0]), int(hc[1])), (int(r * 0.3), int(r * 0.12)), rng.uniform(0, 180), 0, 360,
                    (235, 235, 235), -1)
    return {"shape": shape, "base": tuple(p), "center": tuple(np.asarray(p) + v * 0.5), "rot": rot, "r": r,
            "v": tuple(v)}


def tray_frame(kind, center, angle):
    L, Wd = TRAYS[kind]
    u = np.array([math.cos(angle), math.sin(angle)])
    n = np.array([-u[1], u[0]])
    c = np.asarray(center, float)
    corners = np.array([c + sx * L / 2 * u + sy * Wd / 2 * n for sx, sy in ((-1, -1), (1, -1), (1, 1), (-1, 1))])
    slots = {name: tuple(c + a * L * u) for name, a in TRAY_SLOTS}
    return corners, slots, u, n


def put_tray(img, kind, center, angle, beta):
    corners, slots, u, n = tray_frame(kind, center, angle)
    v = parallax(center, beta) * 0.3
    draw_prism(img, corners, corners + v, (45, 45, 45), (32, 32, 32))
    L, Wd = TRAYS[kind]
    k = 1.0 if kind == "khit" else 1.25
    for name, _ in TRAY_SLOTS:
        s = np.asarray(slots[name]) + v
        if name in ("cau", "tru_tron"):
            rr = (RADIUS[name] if name == "cau" else 25) * k * (0.75 if name == "cau" else 1.0)
            cv2.circle(img, (int(s[0]), int(s[1])), int(rr), (18, 18, 18), -1, cv2.LINE_AA)
        else:
            rot = math.atan2(u[1], u[0])
            cv2.fillPoly(img, [np.round(regular(s[0], s[1], 25 * k, SIDES[name], rot)).astype(np.int32)],
                         (18, 18, 18), cv2.LINE_AA)
    shown = {name: tuple(np.asarray(p) + v) for name, p in slots.items()}
    return {"kind": kind, "center": tuple(np.asarray(center) + v * 0.5), "angle": angle, "slots": shown}


def scene(seed=0, shapes=None, n=5, tray=None, tray_center=(375, 565), tray_angle=0.03, beta=PARALLAX, light=1.0,
          area=(700, 1180, 110, 640), noise=4.0, tone=None, color=None, shadow=None, texture=False, gain=1.0,
          touch=None):
    rng = np.random.default_rng(seed)
    img = paper(rng, light, texture)
    img = np.clip(img, 0, 255).astype(np.uint8)
    info = None
    if tray:
        info = put_tray(img, tray, tray_center, tray_angle, beta)
    if shapes is None:
        names = ["tru_tron", "tru_vuong", "luc_giac", "tam_giac", "cau"]
        shapes = [names[i] for i in rng.permutation(5)[:n]]
    truth = []
    placed = []
    x0, x1, y0, y1 = area
    for shape in shapes:
        for _ in range(500):
            p = np.array([rng.uniform(x0, x1), rng.uniform(y0, y1)])
            if touch is not None and placed:
                q, sq = placed[-1]
                ang = rng.uniform(0, 2 * np.pi)
                c = q + (sq + RADIUS[shape] * 1.6 + touch) * np.array([math.cos(ang), math.sin(ang)])
                p = (c + beta * np.asarray(NADIR) / 2) / (1 + beta / 2)
            c = p + parallax(p, beta) * 0.5
            span = RADIUS[shape] + np.linalg.norm(parallax(p, beta)) * 0.5
            if c[0] - span < 75 or c[0] + span > W - 65 or c[1] - span < 55 or c[1] + span > H - 60:
                continue
            if touch is not None and placed:
                if all(np.linalg.norm(c - q) > (RADIUS[shape] + s2) * 0.9 for q, s2 in placed[:-1]):
                    break
            elif all(np.linalg.norm(c - q) > span + s + 25 for q, s in placed):
                break
        placed.append((c, span))
        truth.append(put_object(img, rng, shape, p, rng.uniform(0, 2 * np.pi), beta, tone, color, shadow))
    out = img.astype(np.float64) * gain + rng.normal(0, noise, img.shape)
    out = cv2.GaussianBlur(np.clip(out, 0, 255).astype(np.uint8), (0, 0), 0.8)
    return out, truth, info
