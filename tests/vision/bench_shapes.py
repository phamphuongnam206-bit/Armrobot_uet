import math
import pathlib
import sys
from collections import Counter

HERE = pathlib.Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
sys.path.insert(0, str(HERE.parents[1] / "vision"))
import synth
from bg import Background
from shapes import classify

CASES = [
    ("xam, thuong", 1.0, {"tone": 0.62, "shadow": 0.72}),
    ("xam, nho 0.6", 0.6, {"tone": 0.62, "shadow": 0.72}),
    ("xam, rat nho 0.45", 0.45, {"tone": 0.62, "shadow": 0.72}),
    ("xam, nhin rat xien", 1.0, {"tone": 0.62, "shadow": 0.72, "beta": 0.12}),
    ("den, xien", 1.0, {"beta": 0.09}),
    ("trang, nen go", 1.0, {"color": (235, 235, 235), "shadow": 0.75, "texture": True}),
    ("xam, toi + nhieu", 1.0, {"tone": 0.62, "shadow": 0.72, "light": 0.6, "noise": 8}),
    ("do, nho 0.6", 0.6, {"color": (40, 40, 200), "shadow": 0.72}),
    ("2-3 vat sat nhau", 1.0, {"tone": 0.62, "shadow": 0.72, "touch": -6}),
    ("2-3 vat cham nhau", 1.0, {"tone": 0.62, "shadow": 0.72, "touch": -16}),
    ("luc giac vs tru tron, rat xien", 1.0, {"tone": 0.62, "shadow": 0.72, "beta": 0.1, "pair": ["luc_giac", "tru_tron"]}),
    ("luc giac vs tru tron, nho", 0.6, {"tone": 0.62, "shadow": 0.72, "pair": ["luc_giac", "tru_tron"]}),
    ("1 vat tron, xien, co lech", "rand", {"tone": 0.62, "shadow": 0.72, "round": True}),
    ("1 vat tron, nhin thang", "rand", {"tone": 0.62, "shadow": 0.72, "round": True, "beta": 0.0}),
]


def run_case(scale, kw, seeds, base=900, classifier=None):
    import random
    kw = dict(kw)
    round_only = kw.pop("round", False)
    pair = kw.pop("pair", None)
    pick = random.Random(base)
    old = dict(synth.RADIUS)
    if scale == "rand":
        scale = 1.0
    synth.RADIUS.update({k: v * scale for k, v in old.items()})
    scene_kw = {k: kw[k] for k in ("beta", "light", "noise", "texture") if k in kw}
    good = n = 0
    conf = Counter()
    try:
        for seed in range(seeds):
            empty, _, _ = synth.scene(base + seed, shapes=[], **scene_kw)
            n_obj = 2 + seed % 2 if "touch" in kw else 1 + seed % 5
            if round_only:
                k = pick.uniform(0.7, 1.4)
                synth.RADIUS.update({key: v * k for key, v in old.items()})
                img, truth, _ = synth.scene(base + seed, shapes=[pick.choice(["tru_tron", "cau"])], **kw)
                synth.RADIUS.update({key: v * scale for key, v in old.items()})
            elif pair:
                img, truth, _ = synth.scene(base + seed, shapes=[pick.choice(pair) for _ in range(3)], **kw)
            else:
                img, truth, _ = synth.scene(base + seed, n=n_obj, **kw)
            b = Background()
            b.set_image(empty)
            objs, _ = b.detect(img, 10.0, 0.7, int(400 * scale * scale))
            if classifier:
                classifier(objs, img, scale)
            else:
                classify(objs, sphere_min_px=70 * scale, frame=img)
            for tr in truth:
                n += 1
                o = min(objs, key=lambda o: math.hypot(o["cx"] - tr["center"][0], o["cy"] - tr["center"][1]), default=None)
                got = o["shape"] if o is not None and math.hypot(o["cx"] - tr["center"][0], o["cy"] - tr["center"][1]) < 30 else "sot"
                if got == tr["shape"]:
                    good += 1
                else:
                    conf[(tr["shape"], got)] += 1
    finally:
        synth.RADIUS.update(old)
    return good, n, conf


def bench(classifier=None, seeds=20, quiet=False):
    total_g = total_n = 0
    for title, scale, kw in CASES:
        g, n, conf = run_case(scale, kw, seeds, classifier=classifier)
        total_g += g
        total_n += n
        if not quiet:
            top = ", ".join(f"{a}->{b} x{c}" for (a, b), c in conf.most_common(3))
            print(f"{title:22s} dung {g:3d}/{n:3d}  {top}", flush=True)
    print(f"TONG: dung {total_g}/{total_n} ({100 * total_g / total_n:.1f}%)", flush=True)
    return total_g, total_n


if __name__ == "__main__":
    bench(seeds=int(sys.argv[1]) if len(sys.argv) > 1 else 20)
