"""Link every Dataset image into train/validation/test class folders."""
from __future__ import annotations

import os
import random
import shutil
from pathlib import Path

random.seed(42)
PROJECT = Path(__file__).resolve().parents[2]
DATASET = PROJECT / "Dataset"
DEST = PROJECT / "ml" / "dataset"
EXTS = {".jpg", ".jpeg", ".png", ".bmp", ".webp"}

NAME_MAP = {
    "healthy": "Healthy Rice",
    "rice": "Healthy Rice",
    "insect damage": "Insect Damage",
    "leaf scald": "Leaf Scald",
    "rice blast": "Rice Blast",
    "rice leaffolder": "Leaf Folders",
    "leaf_folders": "Leaf Folders",
    "leaf folders": "Leaf Folders",
    "rice leaf roller": "Leaf Folders",
    "rice stripes": "Rice Stripes",
    "rice tungro": "Rice Tungro",
    "brown planthopper": "Brown Planthopper",
    "brown_planthopper": "Brown Planthopper",
    "brown plant hopper": "Brown Planthopper",
    "small brown plant hopper": "Small Brown Planthopper",
    "green leafhoppers": "Green Leafhoppers",
    "green_leafhoppers": "Green Leafhoppers",
    "rice leafhopper": "Green Leafhoppers",
    "rice bug": "Rice Bug",
    "rice_bug": "Rice Bug",
    "stem borer": "Stem Borer",
    "stemz_borer": "Stem Borer",
    "asiatic rice borer": "Asiatic Rice Borer",
    "yellow rice borer": "Yellow Rice Borer",
    "whorl-maggot": "Whorl Maggot",
    "whorl_maggot": "Whorl Maggot",
    "paddy stem maggot": "Paddy Stem Maggot",
    "rice gall midge": "Rice Gall Midge",
    "rice leaf caterpillar": "Rice Leaf Caterpillar",
    "rice water weevil": "Rice Water Weevil",
    "bacterial leaf blight": "Bacterial Leaf Blight",
    "brown spot": "Brown Spot",
    "leaf smut": "Leaf Smut",
    "dead heart": "Dead Heart",
    "white head": "White Head",
}


def class_folders():
    for folder in DATASET.rglob("*"):
        if not folder.is_dir():
            continue
        images = [p for p in folder.iterdir() if p.is_file() and p.suffix.lower() in EXTS]
        if images:
            yield folder, images


def main() -> None:
    for split in ("train", "validation", "test"):
        path = DEST / split
        if path.exists():
            shutil.rmtree(path)
    counts: dict[str, int] = {}
    for index, (folder, images) in enumerate(class_folders()):
        label = NAME_MAP.get(folder.name.lower())
        if not label:
            raise SystemExit(f"Unmapped class folder: {folder}")
        random.shuffle(images)
        copied = "augment" in str(folder).lower() or "preprocessed" in str(folder).lower()
        if copied:
            groups = {"train": images, "validation": [], "test": []}
        else:
            n_train = int(len(images) * 0.70)
            n_val = int(len(images) * 0.15)
            groups = {
                "train": images[:n_train],
                "validation": images[n_train:n_train + n_val],
                "test": images[n_train + n_val:],
            }
        for split, items in groups.items():
            out = DEST / split / label
            out.mkdir(parents=True, exist_ok=True)
            for item in items:
                target = out / f"{index}_{item.name}"
                if target.exists():
                    continue
                try:
                    os.link(item, target)
                except OSError:
                    shutil.copy2(item, target)
        counts[label] = counts.get(label, 0) + len(images)
    total = 0
    for label, count in sorted(counts.items()):
        print(f"{label:28} {count}")
        total += count
    print(f"TOTAL {total}")


if __name__ == "__main__":
    main()
