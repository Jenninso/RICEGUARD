"""Evaluate a trained rice classification model. Do not invent accuracy numbers."""
from __future__ import annotations

import argparse
import json
from pathlib import Path

import numpy as np
from sklearn.metrics import classification_report, confusion_matrix


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--dataset", default="ml/dataset")
    parser.add_argument("--model", default="ml/models/rice_model_v1.keras")
    parser.add_argument("--input-size", type=int, default=224)
    args = parser.parse_args()

    from tensorflow import keras

    model = keras.models.load_model(args.model)
    test_dir = Path(args.dataset) / "test"
    ds = keras.utils.image_dataset_from_directory(
        test_dir,
        image_size=(args.input_size, args.input_size),
        batch_size=16,
        label_mode="categorical",
        shuffle=False,
    )
    y_true = []
    y_pred = []
    class_names = ds.class_names
    for batch_x, batch_y in ds:
        preds = model.predict(batch_x, verbose=0)
        y_true.extend(np.argmax(batch_y.numpy(), axis=1))
        y_pred.extend(np.argmax(preds, axis=1))
    report = classification_report(y_true, y_pred, target_names=class_names, output_dict=True)
    matrix = confusion_matrix(y_true, y_pred).tolist()
    out = {"classification_report": report, "confusion_matrix": matrix, "classes": class_names}
    Path("ml/models/evaluation.json").write_text(json.dumps(out, indent=2))
    print(json.dumps(out, indent=2))


if __name__ == "__main__":
    main()
