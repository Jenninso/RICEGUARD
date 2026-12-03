from datetime import datetime, timezone

from sqlalchemy.orm import Session

from backend.models import Alert, Disease, Insect, Recommendation, SystemLog, Treatment


LOW_CONFIDENCE_MESSAGE = (
    "Unable to confidently identify the condition. Please capture a clearer image "
    "or consult an agricultural professional."
)


def write_log(db: Session, level: str, source: str, message: str) -> None:
    db.add(SystemLog(level=level, source=source, message=message))


def find_treatment(db: Session, category: str, class_name: str) -> Treatment | None:
    if category == "DISEASE":
        record = db.query(Disease).filter(Disease.name == class_name).first()
        if record:
            return (
                db.query(Treatment)
                .filter(Treatment.target_type == "DISEASE", Treatment.target_id == record.id)
                .first()
            )
    if category == "INSECT":
        record = db.query(Insect).filter(Insect.name == class_name).first()
        if record:
            return (
                db.query(Treatment)
                .filter(Treatment.target_type == "INSECT", Treatment.target_id == record.id)
                .first()
            )
    return db.query(Treatment).filter(Treatment.target_type == category).first()


def build_recommendation_text(treatment: Treatment | None, low_confidence: bool, suggested_name: str | None = None) -> str:
    if low_confidence:
        parts = [LOW_CONFIDENCE_MESSAGE]
        if treatment and suggested_name:
            parts.append(f"Suggested treatment for {suggested_name}:")
            parts.extend([treatment.description or "", treatment.management or "", treatment.prevention or ""])
        return "\n".join(part for part in parts if part)
    if not treatment:
        return "No matching management record was found. Consult a local agricultural professional."
    parts = [treatment.description or "", treatment.management or "", treatment.prevention or ""]
    return "\n".join(part for part in parts if part)


def attach_recommendation(db: Session, detection_id: int, treatment: Treatment | None, text: str) -> Recommendation:
    rec = Recommendation(detection_id=detection_id, treatment_id=treatment.id if treatment else None, recommendation_text=text)
    db.add(rec)
    return rec


def create_alert(
    db: Session,
    alert_type: str,
    message: str,
    severity: str = "MEDIUM",
    device_id: int | None = None,
    sensor_id: int | None = None,
) -> Alert:
    alert = Alert(
        device_id=device_id,
        sensor_id=sensor_id,
        alert_type=alert_type,
        message=message,
        severity=severity,
        is_read=False,
        created_at=datetime.now(timezone.utc),
    )
    db.add(alert)
    return alert
