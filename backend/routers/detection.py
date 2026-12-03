from datetime import datetime, timezone
from pathlib import Path
from uuid import uuid4

from fastapi import APIRouter, Depends, File, Form, HTTPException, Query, UploadFile
from sqlalchemy.orm import Session, joinedload

from backend.authentication.security import get_current_user
from backend.config import get_settings
from backend.database import get_db
from backend.models import Detection, Device, Image, MlPrediction, Recommendation, User
from backend.services.recommendations import (
    LOW_CONFIDENCE_MESSAGE,
    attach_recommendation,
    build_recommendation_text,
    create_alert,
    find_treatment,
    write_log,
)
from ml.prediction import predict_image

router = APIRouter(prefix="/api", tags=["detection"])
settings = get_settings()
ALLOWED_EXT = {".jpg", ".jpeg", ".png"}


def _save_upload(file: UploadFile) -> str:
    suffix = Path(file.filename or "image.jpg").suffix.lower()
    if suffix not in ALLOWED_EXT:
        raise HTTPException(status_code=400, detail="Unsupported image format. Use JPG, JPEG, or PNG.")
    content = file.file.read()
    max_bytes = settings.max_image_size_mb * 1024 * 1024
    if len(content) > max_bytes:
        raise HTTPException(status_code=400, detail="Image is too large.")
    if not content:
        raise HTTPException(status_code=400, detail="Empty image file.")
    folder = Path(settings.upload_dir)
    folder.mkdir(parents=True, exist_ok=True)
    name = f"{datetime.now(timezone.utc).strftime('%Y%m%d%H%M%S')}_{uuid4().hex[:8]}{suffix}"
    path = folder / name
    path.write_bytes(content)
    return str(path).replace("\\", "/")


def _public_url(path: str) -> str:
    filename = Path(path).name
    return f"/uploads/{filename}"


def run_detection(
    db: Session,
    image_path: str,
    image_source: str,
    user_id: int | None = None,
    device_id: int | None = None,
) -> dict:
    image = Image(
        user_id=user_id,
        device_id=device_id,
        image_path=image_path,
        image_source=image_source,
        captured_at=datetime.now(timezone.utc),
    )
    db.add(image)
    db.flush()
    try:
        result = predict_image(image_path)
    except Exception as exc:
        write_log(db, "ERROR", "ml", str(exc))
        db.commit()
        raise HTTPException(status_code=400, detail="Unable to analyze image.") from exc

    prediction = MlPrediction(
        image_id=image.id,
        prediction_type=result["category"],
        prediction_class=result["prediction"],
        confidence=result["confidence"],
        model_version=result["model_version"],
        processing_time=result["processing_time"],
    )
    db.add(prediction)
    db.flush()

    detection = Detection(
        image_id=image.id,
        prediction_id=prediction.id,
        device_id=device_id,
        user_id=user_id,
        result_category=result["category"],
        severity=result["severity"],
        status="SAVED",
    )
    db.add(detection)
    db.flush()

    low_confidence = result["category"] == "UNKNOWN"
    suggested_class = result.get("suggested_class") or result["prediction"]
    suggested_category = result.get("suggested_category") or result["category"]
    treatment = find_treatment(
        db,
        suggested_category if low_confidence else result["category"],
        suggested_class if low_confidence else result["prediction"],
    )
    text = build_recommendation_text(treatment, low_confidence, suggested_class if low_confidence else None)
    attach_recommendation(db, detection.id, treatment, text)

    if low_confidence:
        create_alert(db, "LOW_CONFIDENCE", LOW_CONFIDENCE_MESSAGE, "LOW", device_id=device_id)
    elif result["category"] in {"DISEASE", "INSECT"}:
        create_alert(
            db,
            "ML_DETECTION",
            f"{result['prediction']} detected with {result['confidence'] * 100:.1f}% confidence.",
            "HIGH" if result["confidence"] >= 0.9 else "MEDIUM",
            device_id=device_id,
        )
    db.commit()
    return {
        "detection_id": detection.id,
        "prediction": result["prediction"],
        "category": result["category"],
        "confidence": round(result["confidence"] * 100, 2),
        "severity": result["severity"],
        "model_version": result["model_version"],
        "recommendation": text,
        "warning": treatment.warning if treatment else None,
        "low_confidence": low_confidence,
        "suggested_class": suggested_class if low_confidence else None,
        "suggested_treatment": treatment.title if low_confidence and treatment else None,
        "image_url": _public_url(image_path),
        "probabilities": {k: round(v * 100, 2) for k, v in result.get("probabilities", {}).items()},
    }


@router.post("/images/upload")
def upload_image(
    file: UploadFile = File(...),
    image_source: str = Form("UPLOAD"),
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
):
    path = _save_upload(file)
    image = Image(user_id=user.id, image_path=path, image_source=image_source, captured_at=datetime.now(timezone.utc))
    db.add(image)
    db.commit()
    db.refresh(image)
    return {"id": image.id, "image_url": _public_url(path)}


@router.post("/detection/analyze")
def analyze(
    file: UploadFile = File(...),
    image_source: str = Form("UPLOAD"),
    device_code: str | None = Form(None),
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
):
    path = _save_upload(file)
    device_id = None
    if device_code:
        device = db.query(Device).filter(Device.device_code == device_code).first()
        device_id = device.id if device else None
    return run_detection(db, path, image_source, user_id=user.id, device_id=device_id)


@router.get("/detection/history")
def history(
    q: str | None = None,
    category: str | None = None,
    start: str | None = None,
    end: str | None = None,
    min_confidence: float | None = Query(default=None),
    page: int = 1,
    page_size: int = 10,
    db: Session = Depends(get_db),
    _: User = Depends(get_current_user),
):
    query = (
        db.query(Detection)
        .options(joinedload(Detection.prediction), joinedload(Detection.image), joinedload(Detection.device))
        .order_by(Detection.created_at.desc())
    )
    if category:
        query = query.filter(Detection.result_category == category.upper())
    rows = query.all()
    items = []
    for item in rows:
        pred = item.prediction
        class_name = pred.prediction_class if pred else item.result_category
        confidence = (pred.confidence * 100) if pred else 0
        if q and q.lower() not in class_name.lower():
            continue
        if min_confidence is not None and confidence < min_confidence:
            continue
        created = item.created_at.isoformat() if item.created_at else ""
        if start and created[:10] < start:
            continue
        if end and created[:10] > end:
            continue
        items.append(
            {
                "id": item.id,
                "image_url": _public_url(item.image.image_path) if item.image else None,
                "prediction": class_name,
                "category": item.result_category,
                "confidence": round(confidence, 2),
                "severity": item.severity,
                "device": item.device.device_code if item.device else "Web",
                "date": created,
            }
        )
    total = len(items)
    start_i = (page - 1) * page_size
    return {"total": total, "page": page, "items": items[start_i : start_i + page_size]}


@router.get("/detection/{detection_id}")
def detection_detail(detection_id: int, db: Session = Depends(get_db), _: User = Depends(get_current_user)):
    item = (
        db.query(Detection)
        .options(
            joinedload(Detection.prediction),
            joinedload(Detection.image),
            joinedload(Detection.recommendations).joinedload(Recommendation.treatment),
            joinedload(Detection.device),
        )
        .filter(Detection.id == detection_id)
        .first()
    )
    if not item:
        raise HTTPException(status_code=404, detail="Detection not found.")
    rec = item.recommendations[0] if item.recommendations else None
    treatment = rec.treatment if rec else None
    return {
        "id": item.id,
        "prediction": item.prediction.prediction_class if item.prediction else None,
        "category": item.result_category,
        "confidence": round(item.prediction.confidence * 100, 2) if item.prediction else 0,
        "severity": item.severity,
        "model_version": item.prediction.model_version if item.prediction else None,
        "image_url": _public_url(item.image.image_path) if item.image else None,
        "device": item.device.device_code if item.device else "Web",
        "date": item.created_at.isoformat() if item.created_at else None,
        "recommendation": rec.recommendation_text if rec else "",
        "treatment": {
            "title": treatment.title,
            "description": treatment.description,
            "management": treatment.management,
            "prevention": treatment.prevention,
            "warning": treatment.warning,
        }
        if treatment
        else None,
    }


@router.get("/recommendations/{detection_id}")
def recommendation_by_detection(detection_id: int, db: Session = Depends(get_db), _: User = Depends(get_current_user)):
    rec = db.query(Recommendation).filter(Recommendation.detection_id == detection_id).first()
    if not rec:
        raise HTTPException(status_code=404, detail="Recommendation not found.")
    return {"id": rec.id, "text": rec.recommendation_text, "treatment_id": rec.treatment_id}
