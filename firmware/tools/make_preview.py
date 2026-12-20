#!/usr/bin/env python3
import json, re, pathlib

FW = pathlib.Path(__file__).resolve().parent.parent
cfg_h = (FW / "src/config.h").read_text(encoding="utf-8")
page_h = (FW / "src/web_page.h").read_text(encoding="utf-8")

def const(name):
    m = re.search(rf"\b{name}\s*=\s*(-?[\d.]+)f?", cfg_h)
    if not m: raise SystemExit(f"Không tìm thấy {name} trong config.h")
    return float(m.group(1))

servos = []
for m in re.finditer(r'\{"(\w+)",\s*(\d+),\s*(\d+),\s*(\d+),\s*(\d+),\s*(\d+),\s*(\d+),\s*([\d.]+)f?,\s*([\d.]+)f?\}', cfg_h):
    name, ch, lo, hi, home, pmin, pmax, vel, acc = m.groups()
    servos.append({"name": name, "ch": int(ch), "min": int(lo), "max": int(hi), "home": int(home),
                   "pmin": int(pmin), "pmax": int(pmax), "v": float(vel), "acc": float(acc)})
if len(servos) != 6: raise SystemExit(f"Đọc được {len(servos)} servo, cần 6")
m = re.search(r"PARK_DEFAULTS\[NUM_SERVOS\]\s*=\s*\{([^}]*)\}", cfg_h)
if not m: raise SystemExit("Không tìm thấy PARK_DEFAULTS trong config.h")
park = [int(x) for x in m.group(1).split(",")]
if len(park) != 6: raise SystemExit("PARK_DEFAULTS cần 6 số")
for sv, a in zip(servos, park): sv["park"] = a

cfg = {
    "servos": servos,
    "L": [const(n) for n in ("L0_BASE_HEIGHT", "L1_UPPER_ARM", "L2_FOREARM", "L3_HAND")],
    "zero": [const(n) for n in ("SHOULDER_ZERO", "ELBOW_ZERO", "WPITCH_ZERO")],
    "dir": [const(n) for n in ("SHOULDER_DIR", "ELBOW_DIR", "WPITCH_DIR")],
    "jogDeg": int(const("JOG_DEG")), "jogMm": const("JOG_MM"), "tip": const("L3_JAW_TIP"),
    "jogTick": int(const("JOG_TICK_MS")), "tick": int(const("MOTION_TICK_MS")),
    "osc": const("PCA_OSC_HZ"), "pre": round(const("PCA_OSC_HZ") / (4096 * const("SERVO_FREQ_HZ"))) - 1,
    "floor": const("FLOOR_Z_MM"), "spdMin": int(const("SPEED_MIN_PCT")),
    "build": "(bản mô phỏng)", "fw": 0, "otaMax": 1310720, "otaTries": int(const("OTA_MAX_TRIES")),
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
