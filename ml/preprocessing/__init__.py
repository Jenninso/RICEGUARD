"""Image helpers used before CNN inference."""
from pathlib import Path


ALLOWED_SUFFIXES = {".jpg", ".jpeg", ".png"}


def is_allowed_image(path: str) -> bool:
    return Path(path).suffix.lower() in ALLOWED_SUFFIXES
