import pathlib
import sys

HERE = pathlib.Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import bench_shapes as B

fail = 0


def check(cond, msg):
    global fail
    if not cond:
        fail += 1
        print("  FAIL:", msg)


NEED = {
    "2-3 vat sat nhau": 0.7,
    "2-3 vat cham nhau": 0.5,
    "1 vat tron, xien, co lech": 1.0,
    "1 vat tron, nhin thang": 0.8,
    "xam, thuong": 1.0,
    "trang, nen go": 1.0,
    "luc giac vs tru tron, rat xien": 1.0,
}
for title, scale, kw in B.CASES:
    if title not in NEED:
        continue
    g, n, conf = B.run_case(scale, kw, 12, base=4000)
    wrong = sum(c for (a, b), c in conf.items() if b is not None and b != "sot")
    print(f"{title:26s} dung {g}/{n}, sai ten {wrong}")
    check(g >= NEED[title] * n, f"{title}: dung {g}/{n}, can {NEED[title] * 100:.0f}%")
    check(wrong <= max(1, n // 20), f"{title}: {wrong} vat bi goi sai ten")
print("\nKET QUA:", f"{fail} LOI" if fail else "TAT CA DAT")
sys.exit(1 if fail else 0)
