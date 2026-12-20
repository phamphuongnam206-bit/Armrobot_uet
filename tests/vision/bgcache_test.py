import pathlib
import sys
import tempfile

import numpy as np

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[2] / "vision"))
from bg import Background

fail = 0


def check(cond, msg):
    global fail
    if not cond:
        fail += 1
        print("  FAIL:", msg)


rng = np.random.default_rng(9)
img = rng.integers(20, 80, (360, 640, 3), dtype=np.uint8)
meta = {"camera": 0, "w": 640, "h": 360, "exposure": 10000, "denoise": 2}
b = Background()
b.set_image(img, np.full(img.shape[:2], 1.5, np.float32))
with tempfile.TemporaryDirectory() as d:
    path = pathlib.Path(d) / "bg.npz"
    b.save(path, meta, {"marks": {"0": [[1, 2], [3, 4]]}})
    c = Background()
    extra = c.load(path, meta)
    check(extra is not None and c.ready, "nap lai nen phai san sang ngay")
    check(extra is not None and extra["marks"]["0"] == [[1, 2], [3, 4]], "phai giu duoc vi tri ma")
    check(c.ready and np.array_equal(np.clip(c.acc, 0, 255).astype(np.uint8), img), "anh nen nap lai phai giong")
    e = Background()
    check(e.load(path, dict(meta, exposure=0)) is None and not e.ready, "doi phoi sang thi khong duoc nap nen cu")
    check(Background().load(pathlib.Path(d) / "khong_co.npz", meta) is None, "khong co file thi bo qua")
print("luu / nap nen: giong anh goc, giu vi tri ma, doi phoi sang thi khong nap")
print("\nKET QUA:", f"{fail} LOI" if fail else "TAT CA DAT")
sys.exit(1 if fail else 0)
