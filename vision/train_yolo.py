import argparse
import pathlib
import random
import shutil
import sys
import time

from shapes import SHAPES

HERE = pathlib.Path(__file__).resolve().parent
MODELS = HERE / "models"
BASE = "yolo11n-seg.pt"


def build(data_dir, out_dir, val_frac=0.15, seed=0):
    pairs = []
    for im in sorted((data_dir / "images").glob("*.jpg")):
        lb = data_dir / "labels" / f"{im.stem}.txt"
        if lb.exists():
            pairs.append((im, lb))
    if len(pairs) < 4:
        raise SystemExit(f"Moi co {len(pairs)} anh co nhan trong {data_dir}, can it nhat 4 (nen tu 100 anh tro len)")
    random.Random(seed).shuffle(pairs)
    n_val = max(1, round(len(pairs) * val_frac))
    splits = {"val": pairs[:n_val], "train": pairs[n_val:]}
    if out_dir.exists():
        shutil.rmtree(out_dir)
    for name, items in splits.items():
        (out_dir / "images" / name).mkdir(parents=True)
        (out_dir / "labels" / name).mkdir(parents=True)
        for im, lb in items:
            shutil.copy2(im, out_dir / "images" / name / im.name)
            shutil.copy2(lb, out_dir / "labels" / name / lb.name)
    names = "\n".join(f"  {i}: {n}" for i, n in enumerate(SHAPES))
    yaml = out_dir / "data.yaml"
    yaml.write_text(f"path: {out_dir}\ntrain: images/train\nval: images/val\nnames:\n{names}\n", encoding="utf-8")
    return yaml, len(splits["train"]), len(splits["val"])


def device():
    import torch
    return "mps" if torch.backends.mps.is_available() else "cpu"


def train(yaml, epochs, imgsz, batch, work, out_name):
    from ultralytics import YOLO
    MODELS.mkdir(parents=True, exist_ok=True)
    model = YOLO(str(MODELS / BASE))
    model.train(data=str(yaml), epochs=epochs, imgsz=imgsz, batch=batch, device=device(), project=str(work),
                name="shapes", exist_ok=True, plots=False, verbose=False, workers=0)
    best = work / "shapes" / "weights" / "best.pt"
    if not best.exists():
        raise SystemExit("Huan luyen xong nhung khong thay best.pt")
    dst = MODELS / out_name
    shutil.copy2(best, dst)
    return dst


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--data", default=str(HERE / "data"))
    ap.add_argument("--work", default=str(HERE / "train_runs"))
    ap.add_argument("--epochs", type=int, default=80)
    ap.add_argument("--imgsz", type=int, default=640)
    ap.add_argument("--batch", type=int, default=8)
    ap.add_argument("--out", default="shapes-seg.pt")
    args = ap.parse_args()
    work = pathlib.Path(args.work)
    yaml, n_train, n_val = build(pathlib.Path(args.data), work / "dataset")
    print(f"Du lieu: {n_train} anh huan luyen, {n_val} anh kiem tra. Thiet bi: {device()}", flush=True)
    t0 = time.time()
    dst = train(yaml, args.epochs, args.imgsz, args.batch, work, args.out)
    print(f"Xong sau {(time.time() - t0) / 60:.1f} phut. Model: {dst}", flush=True)


if __name__ == "__main__":
    sys.exit(main())
