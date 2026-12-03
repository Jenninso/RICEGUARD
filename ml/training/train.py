"""Train a lightweight CNN for rice disease / insect-damage classification."""
from __future__ import annotations

import argparse
import json
from pathlib import Path

import numpy as np

CLASSES = [
    "healthy",
    "rice_blast",
    "bacterial_leaf_blight",
    "brown_spot",
    "sheath_blight",
    "rice_bug_damage",
    "leaf_folder_damage",
    "stem_borer_damage",
    "planthopper_damage",
    "armyworm_damage",
]


def build_model(input_size: int = 224, num_classes: int = 10):
    from tensorflow import keras
    from tensorflow.keras import layers

    base = keras.applications.MobileNetV2(
        include_top=False,
        weights="imagenet",
        input_shape=(input_size, input_size, 3),
        pooling="avg",
    )
    base.trainable = False
    model = keras.Sequential(
        [
            base,
            layers.Dropout(0.2),
            layers.Dense(128, activation="relu"),
            layers.Dense(num_classes, activation="softmax"),
        ]
    )
    model.compile(
        optimizer=keras.optimizers.Adam(1e-4),
        loss="categorical_crossentropy",
        metrics=["accuracy"],
    )
    return model


def load_split(root: Path, split: str, input_size: int, batch_size: int):
    from tensorflow import keras

    directory = root / split
    if not directory.exists():
        raise FileNotFoundError(f"Missing dataset split: {directory}")
    return keras.utils.image_dataset_from_directory(
        directory,
        image_size=(input_size, input_size),
        batch_size=batch_size,
        label_mode="categorical",
        shuffle=split == "train",
    )


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--dataset", default="ml/dataset")
    parser.add_argument("--epochs", type=int, default=10)
    parser.add_argument("--batch-size", type=int, default=16)
    parser.add_argument("--input-size", type=int, default=224)
    parser.add_argument("--output", default="ml/models/rice_model_v1.keras")
    args = parser.parse_args()

    root = Path(args.dataset)
    train_ds = load_split(root, "train", args.input_size, args.batch_size)
    val_ds = load_split(root, "validation", args.input_size, args.batch_size)
    class_names = list(train_ds.class_names)
    if class_names != list(val_ds.class_names):
        raise RuntimeError("Training and validation classes do not match.")
    autotune = None
    try:
        import tensorflow as tf

        autotune = tf.data.AUTOTUNE
        train_ds = train_ds.prefetch(autotune)
        val_ds = val_ds.prefetch(autotune)
    except Exception:
        pass

    from tensorflow.keras.applications.mobilenet_v2 import preprocess_input

    def prepare(image, label):
        return preprocess_input(image), label

    train_ds = train_ds.map(prepare, num_parallel_calls=autotune)
    val_ds = val_ds.map(prepare, num_parallel_calls=autotune)
    model = build_model(args.input_size, num_classes=len(class_names))
    history = model.fit(train_ds, validation_data=val_ds, epochs=args.epochs)
    output = Path(args.output)
    output.parent.mkdir(parents=True, exist_ok=True)
    model.save(output)
    labels_path = output.with_name("labels.json")
    labels_path.write_text(json.dumps(class_names, indent=2), encoding="utf-8")
    metrics_path = Path("ml/models/training_history.json")
    metrics_path.write_text(json.dumps({k: [float(x) for x in v] for k, v in history.history.items()}, indent=2))
    print(f"Saved model to {output}")
    print("Classes:", ", ".join(class_names))


if __name__ == "__main__":
    main()
