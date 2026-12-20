import pathlib
import sys
import time

import numpy as np

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[2] / "vision"))
from denoise import Denoise

fail = 0


def check(cond, msg):
    global fail
    if not cond:
        fail += 1
        print("  FAIL:", msg)


rng = np.random.default_rng(1)
base = np.full((720, 1280, 3), 60, np.float32)
frames = []
for k in range(30):
    if k == 20:
        base[300:420, 500:640] = 230
    frames.append(np.clip(base + rng.normal(0, 6, base.shape), 0, 255).astype(np.uint8))
raw = float(np.std(frames[19][50:250, 50:250].astype(float)))
print(f"nhieu goc {raw:.2f}")
prev = raw
for lv in (1, 2, 3):
    d = Denoise()
    t = time.time()
    outs = [d.apply(f, lv) for f in frames]
    ms = (time.time() - t) / len(frames) * 1000
    noise = float(np.std(outs[19][50:250, 50:250].astype(float)))
    new = float(outs[20][360, 570].mean())
    print(f"muc {lv}: nhieu {noise:.2f}, vat moi o khung dau tien {new:.0f} (that 230), {ms:.1f} ms/khung")
    check(noise < prev, f"muc {lv} phai min hon muc truoc")
    check(abs(new - 230) < 25, f"muc {lv}: vat moi bi tre ({new:.0f})")
    prev = noise
d = Denoise()
check(d.apply(frames[0], 0) is frames[0], "tat thi phai tra nguyen khung")
print("\nKET QUA:", f"{fail} LOI" if fail else "TAT CA DAT")
sys.exit(1 if fail else 0)
