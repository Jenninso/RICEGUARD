import csv
import io
from collections import Counter

from fastapi import APIRouter, Depends
from fastapi.responses import StreamingResponse
from reportlab.lib.pagesizes import letter
from reportlab.pdfgen import canvas
from sqlalchemy.orm import Session

from backend.authentication.security import get_current_user, require_roles
from backend.database import get_db
from backend.models import Detection, Device, MlPrediction, SensorReading, User

router = APIRouter(prefix="/api/reports", tags=["reports"])


def _rows(db: Session) -> list[Detection]:
    return db.query(Detection).order_by(Detection.created_at.desc()).all()


@router.get("/summary")
def summary(db: Session = Depends(get_db), _: User = Depends(get_current_user)):
    detections = _rows(db)
    disease = Counter()
    insect = Counter()
    healthy = 0
    confidences = []
    for item in detections:
        pred = item.prediction
        name = pred.prediction_class if pred else item.result_category
        if item.result_category == "DISEASE":
            disease[name] += 1
        elif item.result_category == "INSECT":
            insect[name] += 1
        elif item.result_category == "HEALTHY":
            healthy += 1
        if pred:
            confidences.append(pred.confidence * 100)
    return {
        "disease_frequency": disease,
        "insect_frequency": insect,
        "healthy_count": healthy,
        "average_confidence": round(sum(confidences) / len(confidences), 2) if confidences else 0,
        "device_count": db.query(Device).count(),
        "sensor_reading_count": db.query(SensorReading).count(),
        "top_diseases": disease.most_common(5),
        "top_insects": insect.most_common(5),
    }


@router.get("/export.csv")
def export_csv(db: Session = Depends(get_db), _: User = Depends(require_roles("ADMIN", "AGRICULTURAL_STAFF"))):
    output = io.StringIO()
    writer = csv.writer(output)
    writer.writerow(["ID", "Prediction", "Category", "Confidence", "Severity", "Date"])
    for item in _rows(db):
        pred = item.prediction
        writer.writerow(
            [
                item.id,
                pred.prediction_class if pred else "",
                item.result_category,
                round(pred.confidence * 100, 2) if pred else "",
                item.severity,
                item.created_at,
            ]
        )
    output.seek(0)
    return StreamingResponse(
        iter([output.getvalue()]),
        media_type="text/csv",
        headers={"Content-Disposition": "attachment; filename=riceguard_report.csv"},
    )


@router.get("/export.pdf")
def export_pdf(db: Session = Depends(get_db), _: User = Depends(require_roles("ADMIN", "AGRICULTURAL_STAFF"))):
    buffer = io.BytesIO()
    pdf = canvas.Canvas(buffer, pagesize=letter)
    pdf.setTitle("RiceGuard AI Report")
    pdf.setFont("Helvetica-Bold", 16)
    pdf.drawString(50, 760, "RiceGuard AI Detection Report")
    pdf.setFont("Helvetica", 10)
    y = 730
    for item in _rows(db)[:40]:
        pred = item.prediction
        line = f"#{item.id}  {pred.prediction_class if pred else item.result_category}  {item.result_category}  {round(pred.confidence*100,1) if pred else 0}%  {item.created_at}"
        pdf.drawString(50, y, line[:110])
        y -= 16
        if y < 50:
            pdf.showPage()
            y = 760
    pdf.save()
    buffer.seek(0)
    return StreamingResponse(
        buffer,
        media_type="application/pdf",
        headers={"Content-Disposition": "attachment; filename=riceguard_report.pdf"},
    )
