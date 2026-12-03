from __future__ import annotations

import json
import time
from pathlib import Path

import cv2
import numpy as np

from backend.config import get_settings

CLASSES = [
    "Healthy Rice",
    "Rice Blast",
    "Bacterial Leaf Blight",
    "Brown Spot",
    "Sheath Blight",
    "Rice Bug Damage",
    "Leaf Folder Damage",
    "Stem Borer Damage",
    "Planthopper Damage",
    "Armyworm Damage",
]

CLASS_CATEGORY = {
    "Healthy Rice": "HEALTHY",
    "Rice Blast": "DISEASE",
    "Bacterial Leaf Blight": "DISEASE",
    "Brown Spot": "DISEASE",
    "Sheath Blight": "DISEASE",
    "Leaf Scald": "DISEASE",
    "Rice Stripes": "DISEASE",
    "Rice Tungro": "DISEASE",
    "Bacterial Leaf Blight": "DISEASE",
    "Brown Spot": "DISEASE",
    "Leaf Smut": "DISEASE",
    "Dead Heart": "INSECT",
    "White Head": "INSECT",
    "Asiatic Rice Borer": "INSECT",
    "Yellow Rice Borer": "INSECT",
    "Small Brown Planthopper": "INSECT",
    "Paddy Stem Maggot": "INSECT",
    "Rice Gall Midge": "INSECT",
    "Rice Leaf Caterpillar": "INSECT",
    "Rice Water Weevil": "INSECT",
    "Rice Bug Damage": "INSECT",
    "Leaf Folder Damage": "INSECT",
    "Stem Borer Damage": "INSECT",
    "Planthopper Damage": "INSECT",
    "Armyworm Damage": "INSECT",
    "Insect Damage": "INSECT",
    "Rice Leaffolder": "INSECT",
    "Brown Planthopper": "INSECT",
    "Green Leafhoppers": "INSECT",
    "Leaf Folders": "INSECT",
    "Rice Bug": "INSECT",
    "Stem Borer": "INSECT",
    "Whorl Maggot": "INSECT",
    "Unknown / Low Confidence": "UNKNOWN",
}

CLASS_SLUG = {
    "Healthy Rice": "healthy",
    "Rice Blast": "rice_blast",
    "Bacterial Leaf Blight": "bacterial_leaf_blight",
    "Brown Spot": "brown_spot",
    "Sheath Blight": "sheath_blight",
    "Rice Bug Damage": "rice_bug_damage",
    "Leaf Folder Damage": "leaf_folder_damage",
    "Stem Borer Damage": "stem_borer_damage",
    "Planthopper Damage": "planthopper_damage",
    "Armyworm Damage": "armyworm_damage",
}


def preprocess_image(path: str, size: int = 224) -> np.ndarray:
    image = cv2.imread(path)
    if image is None:
        raise ValueError("Unable to read image.")
    image = cv2.cvtColor(image, cv2.COLOR_BGR2RGB)
    image = cv2.resize(image, (size, size))
    return image.astype("float32") / 255.0


def resolve_model_path(configured: str) -> Path:
    path = Path(configured)
    if path.is_file():
        return path
    rooted = Path(__file__).resolve().parents[1] / path
    if rooted.is_file():
        return rooted
    return path


def model_labels(model_path: Path) -> list[str]:
    labels_path = model_path.with_name("labels.json")
    if labels_path.exists():
        labels = json.loads(labels_path.read_text(encoding="utf-8"))
        if isinstance(labels, list) and labels:
            return [str(label) for label in labels]
    return CLASSES


def category_for(label: str) -> str:
    if label in CLASS_CATEGORY:
        return CLASS_CATEGORY[label]
    lowered = label.lower()
    if "healthy" in lowered:
        return "HEALTHY"
    if any(word in lowered for word in ("insect", "folder", "hopper", "borer", "worm", "bug", "weevil", "maggot")):
        return "INSECT"
    return "DISEASE"


def _load_keras_model(model_path: Path):
    try:
        from tensorflow import keras  # type: ignore
    except Exception:
        return None
    if not model_path.exists():
        return None
    return keras.models.load_model(model_path)


def _heuristic_scores(image: np.ndarray) -> np.ndarray:
    """Prototype visual cues used only when a trained model is not available."""
    hsv = cv2.cvtColor((image * 255).astype("uint8"), cv2.COLOR_RGB2HSV)
    h, s, v = cv2.split(hsv)
    gray = cv2.cvtColor((image * 255).astype("uint8"), cv2.COLOR_RGB2GRAY)
    edges = cv2.Canny(gray, 80, 160)
    brown = np.mean((h >= 8) & (h <= 25) & (s > 60) & (v > 40))
    yellow = np.mean((h >= 20) & (h <= 40) & (s > 50))
    green = np.mean((h >= 35) & (h <= 85) & (s > 40) & (v > 40))
    dark = np.mean(v < 70)
    edge_density = float(np.mean(edges > 0))
    scores = np.zeros(len(CLASSES), dtype="float32")
    scores[0] = green * 1.6 - brown * 0.8
    scores[1] = brown * 1.1 + dark * 0.6 + edge_density * 0.5
    scores[2] = yellow * 0.9 + edge_density * 0.8
    scores[3] = brown * 1.4 + (1 - green) * 0.4
    scores[4] = yellow * 0.7 + dark * 0.8
    scores[5] = brown * 0.5 + edge_density * 1.1
    scores[6] = edge_density * 1.3 + yellow * 0.4
    scores[7] = dark * 1.1 + (1 - green) * 0.5
    scores[8] = yellow * 0.6 + brown * 0.5 + edge_density * 0.4
    scores[9] = edge_density * 0.9 + brown * 0.7
    scores = np.clip(scores, 0.01, None)
    exp = np.exp(scores - np.max(scores))
    return exp / np.sum(exp)


def infer_severity(category: str, confidence: float) -> str | None:
    if category == "HEALTHY":
        return "None"
    if category == "UNKNOWN":
        return "Uncertain"
    if confidence >= 0.9:
        return "High"
    if confidence >= 0.8:
        return "Moderate"
    return "Low"


def predict_image(image_path: str) -> dict:
    settings = get_settings()
    started = time.perf_counter()
    array = preprocess_image(image_path, settings.ml_input_size)
    model_path = resolve_model_path(settings.ml_model_path)
    model = _load_keras_model(model_path)
    labels = model_labels(model_path)
    model_version = settings.ml_model_version
    if model is not None:
        from tensorflow.keras.applications.mobilenet_v2 import preprocess_input

        batch = preprocess_input(np.expand_dims(array * 255.0, axis=0))
        probs = model.predict(batch, verbose=0)[0]
        if len(probs) != len(labels):
            labels = [f"Class {i + 1}" for i in range(len(probs))]
        model_version = settings.ml_model_version
    else:
        probs = _heuristic_scores(array)
        labels = CLASSES
        model_version = "prototype_heuristic_v0"
    idx = int(np.argmax(probs))
    confidence = float(probs[idx])
    suggested_class = labels[idx]
    suggested_category = category_for(suggested_class)
    if confidence < settings.ml_confidence_threshold:
        label = "Unknown / Low Confidence"
        category = "UNKNOWN"
    else:
        label = suggested_class
        category = suggested_category
    elapsed = time.perf_counter() - started
    return {
        "prediction": label,
        "category": category,
        "confidence": round(confidence, 4),
        "severity": infer_severity(category, confidence),
        "model_version": model_version,
        "processing_time": round(elapsed, 4),
        "class_index": idx,
        "suggested_class": suggested_class,
        "suggested_category": suggested_category,
        "probabilities": {labels[i]: float(probs[i]) for i in range(len(labels))},
    }
