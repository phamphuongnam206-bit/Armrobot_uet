import math
import pathlib
import sys

import cv2
import numpy as np

HERE = pathlib.Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parents[1] / "vision"))
from slots import find_slots, place
from tray import tray_pose

fail = 0


def check(cond, msg):
    global fail
    if not cond:
        fail += 1
        print("  FAIL:", msg)


strip = cv2.imread(str(HERE / "data" / "tray_strip.png"))
want = {"tru_tron": (66, 90), "tru_vuong": (180, 91), "luc_giac": (300, 92), "tam_giac": (427, 80), "cau": (588, 92)}
h, w = strip.shape[:2]
for ang in (0.0, 35.0, -120.0):
    canvas = np.full((900, 1400, 3), 40, np.uint8)
    big = np.full((900, 1400, 3), 40, np.uint8)
    y0, x0 = 450 - h // 2, 700 - w // 2
    big[y0:y0 + h, x0:x0 + w] = strip
    M = cv2.getRotationMatrix2D((700, 450), ang, 1.0)
    frame = cv2.warpAffine(big, M, (1400, 900), borderValue=(40, 40, 40))
    mask = (cv2.cvtColor(frame, cv2.COLOR_BGR2GRAY) > 120).astype(np.uint8)
    cnt, _ = cv2.findContours(mask, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
    hull = cv2.convexHull(max(cnt, key=cv2.contourArea)).astype(np.float32)
    res = find_slots(frame, hull)
    c, _, _, phi = tray_pose(hull)
    got = {}
    for s in res["slots"]:
        centre, _ = place(s, c, phi)
        got[s["shape"]] = centre
    errs = {}
    for name, (sx, sy) in want.items():
        p = M @ np.array([x0 + sx, y0 + sy, 1.0])
        errs[name] = round(float(np.hypot(*(got[name] - p))), 1) if name in got else None
    print(f"khay xoay {ang:.0f} do: tim {len(res['slots'])} o, sai lech tam (px): {errs}")
    check(sorted(got) == sorted(want), f"xoay {ang}: ten o sai {sorted(got)}")
    check(all(v is not None and v < 6 for v in errs.values()), f"xoay {ang}: tam o lech")
from slots import assign


def fake(u, errs):
    return {"u": u, "r": 50.0, "alts": [{"fam": f, "err": e, "u": u, "v": 0.0, "r": 50.0, "rot": 0.0} for f, e in errs]}


found = [fake(-270, [("tron", 2.2), ("tru_vuong", 2.15)]), fake(-155, [("tru_vuong", 0.3), ("tam_giac", 2.2)]),
         fake(-38, [("luc_giac", 0.5), ("tron", 1.4)]), fake(92, [("tam_giac", 1.1), ("tru_vuong", 3.6)]),
         fake(270, [("tam_giac", 0.66), ("tru_vuong", 0.67), ("tron", 1.7)])]
got = [s["shape"] for s in sorted(assign(found), key=lambda s: s["u"])]
print("xep o moi hinh mot o:", got)
check(got == ["tru_tron", "tru_vuong", "luc_giac", "tam_giac", "cau"], "moi hinh dung mot o")
print("\nKET QUA:", f"{fail} LOI" if fail else "TAT CA DAT")
sys.exit(1 if fail else 0)
