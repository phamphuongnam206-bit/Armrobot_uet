#!/usr/bin/env python3
import json, re, pathlib

FW = pathlib.Path(__file__).resolve().parent.parent
cfg_h = (FW / "src/config.h").read_text(encoding="utf-8")
page_h = (FW / "src/web_page.h").read_text(encoding="utf-8")

def const(name):
    m = re.search(rf"\b{name}\s*=\s*(-?[\d.]+)f?", cfg_h)
    if not m: raise SystemExit(f"Không tìm thấy {name} trong config.h")
    return float(m.group(1))

def deg(us, us0, us180): return (us - us0) * 180 / (us180 - us0)

servos = []
num = r"\s*([\d.]+)f?\s*"
for m in re.finditer(r'byPulse\("(\w+)",\s*(\d+),' + ",".join([num] * 7) + r"\)", cfg_h):
    lo, hi, home, us0, us180, vel, acc = map(float, m.groups()[2:])
    ends, rate = sorted((deg(lo, us0, us180), deg(hi, us0, us180))), abs(us180 - us0) / 180
    servos.append({"name": m.group(1), "ch": int(m.group(2)), "min": ends[0], "max": ends[1],
                   "home": deg(home, us0, us180), "pmin": int(us0), "pmax": int(us180), "v": vel / rate, "acc": acc / rate,
                   "lo": int(lo), "hi": int(hi), "hu": int(home), "vu": int(vel), "au": int(acc)})
if len(servos) != 6: raise SystemExit(f"Đọc được {len(servos)} servo, cần 6")
m = re.search(r"PARK_US\[NUM_SERVOS\]\s*=\s*\{([^}]*)\}", cfg_h)
if not m: raise SystemExit("Không tìm thấy PARK_US trong config.h")
park = [int(x) for x in m.group(1).split(",")]
if len(park) != 6: raise SystemExit("PARK_US cần 6 số")
for sv, u in zip(servos, park): sv.update(park=deg(u, sv["pmin"], sv["pmax"]), pu=u)

cfg = {
    "servos": servos,
    "L": [const(n) for n in ("L0_BASE_HEIGHT", "L1_UPPER_ARM", "L2_FOREARM", "L3_HAND")],
    "zero": [const(n) for n in ("SHOULDER_ZERO", "ELBOW_ZERO", "WPITCH_ZERO")],
    "dir": [const(n) for n in ("SHOULDER_DIR", "ELBOW_DIR", "WPITCH_DIR")],
    "jogUs": int(const("JOG_US")), "jogMm": const("JOG_MM"), "tip": const("L3_JAW_TIP"),
    "jogTick": int(const("JOG_TICK_MS")), "tick": int(const("MOTION_TICK_MS")),
    "osc": const("PCA_OSC_HZ"), "pre": round(const("PCA_OSC_HZ") / (4096 * const("SERVO_FREQ_HZ"))) - 1,
    "floor": const("FLOOR_Z_MM"), "guard": int(const("FLOOR_GUARD")), "spdMin": int(const("SPEED_MIN_PCT")),
    "build": "(bản mô phỏng)", "fw": 0, "otaMax": 1310720, "chip": 9, "otaTries": int(const("OTA_MAX_TRIES")),
    "calm": int(const("CALM_DEFAULT")), "i2c": [8, 9],
    "comp": {"on": 1, "sag": [0, 0, 0], "lin": [[0, 0] for _ in servos], "gap": [0 for _ in servos],
             "m": [const(n) for n in ("MASS_UPPER_ARM_G", "MASS_ELBOW_G", "MASS_FOREARM_G", "MASS_WRIST_G", "MASS_HAND_G")],
             "hc": const("HAND_COM_MM")},
}

html = page_h.split('R"HTML(', 1)[1].rsplit(')HTML"', 1)[0].strip()
assert "const SIM_CFG=null;" in html
html = html.replace("const SIM_CFG=null;", "const SIM_CFG=" + json.dumps(cfg) + ";")
out = FW.parent / "docs/web_preview.html"
out.write_text(html, encoding="utf-8")
print("Đã tạo", out)
