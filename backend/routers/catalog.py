from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from backend.authentication.security import get_current_user, require_roles
from backend.database import get_db
from backend.models import Disease, Insect, Treatment, User
from backend.schemas import DiseaseIn, InsectIn, TreatmentIn
from backend.services.seed import slugify

router = APIRouter(prefix="/api", tags=["catalog"])


def serialize_disease(item: Disease) -> dict:
    return {
        "id": item.id,
        "name": item.name,
        "slug": item.slug,
        "description": item.description,
        "symptoms": item.symptoms,
        "severity_info": item.severity_info,
        "prevention": item.prevention,
    }


def serialize_insect(item: Insect) -> dict:
    return {
        "id": item.id,
        "name": item.name,
        "slug": item.slug,
        "description": item.description,
        "damage_symptoms": item.damage_symptoms,
        "prevention": item.prevention,
    }


def serialize_treatment(item: Treatment) -> dict:
    return {
        "id": item.id,
        "target_type": item.target_type,
        "target_id": item.target_id,
        "title": item.title,
        "description": item.description,
        "management": item.management,
        "prevention": item.prevention,
        "warning": item.warning,
    }


@router.get("/diseases")
def list_diseases(db: Session = Depends(get_db), _: User = Depends(get_current_user)):
    return [serialize_disease(item) for item in db.query(Disease).order_by(Disease.name).all()]


@router.post("/diseases")
def create_disease(payload: DiseaseIn, db: Session = Depends(get_db), _: User = Depends(require_roles("ADMIN", "AGRICULTURAL_STAFF"))):
    item = Disease(**payload.model_dump())
    item.slug = payload.slug or slugify(payload.name)
    db.add(item)
    db.commit()
    db.refresh(item)
    return serialize_disease(item)


@router.put("/diseases/{item_id}")
def update_disease(item_id: int, payload: DiseaseIn, db: Session = Depends(get_db), _: User = Depends(require_roles("ADMIN", "AGRICULTURAL_STAFF"))):
    item = db.query(Disease).filter(Disease.id == item_id).first()
    if not item:
        raise HTTPException(status_code=404, detail="Disease not found.")
    for key, value in payload.model_dump().items():
        setattr(item, key, value)
    item.slug = payload.slug or slugify(payload.name)
    db.commit()
    return serialize_disease(item)


@router.delete("/diseases/{item_id}")
def delete_disease(item_id: int, db: Session = Depends(get_db), _: User = Depends(require_roles("ADMIN"))):
    item = db.query(Disease).filter(Disease.id == item_id).first()
    if not item:
        raise HTTPException(status_code=404, detail="Disease not found.")
    db.delete(item)
    db.commit()
    return {"ok": True}


@router.get("/insects")
def list_insects(db: Session = Depends(get_db), _: User = Depends(get_current_user)):
    return [serialize_insect(item) for item in db.query(Insect).order_by(Insect.name).all()]


@router.post("/insects")
def create_insect(payload: InsectIn, db: Session = Depends(get_db), _: User = Depends(require_roles("ADMIN", "AGRICULTURAL_STAFF"))):
    item = Insect(**payload.model_dump())
    item.slug = payload.slug or slugify(payload.name)
    db.add(item)
    db.commit()
    db.refresh(item)
    return serialize_insect(item)


@router.put("/insects/{item_id}")
def update_insect(item_id: int, payload: InsectIn, db: Session = Depends(get_db), _: User = Depends(require_roles("ADMIN", "AGRICULTURAL_STAFF"))):
    item = db.query(Insect).filter(Insect.id == item_id).first()
    if not item:
        raise HTTPException(status_code=404, detail="Insect not found.")
    for key, value in payload.model_dump().items():
        setattr(item, key, value)
    item.slug = payload.slug or slugify(payload.name)
    db.commit()
    return serialize_insect(item)


@router.delete("/insects/{item_id}")
def delete_insect(item_id: int, db: Session = Depends(get_db), _: User = Depends(require_roles("ADMIN"))):
    item = db.query(Insect).filter(Insect.id == item_id).first()
    if not item:
        raise HTTPException(status_code=404, detail="Insect not found.")
    db.delete(item)
    db.commit()
    return {"ok": True}


@router.get("/treatments")
def list_treatments(db: Session = Depends(get_db), _: User = Depends(get_current_user)):
    return [serialize_treatment(item) for item in db.query(Treatment).order_by(Treatment.title).all()]


@router.post("/treatments")
def create_treatment(payload: TreatmentIn, db: Session = Depends(get_db), _: User = Depends(require_roles("ADMIN", "AGRICULTURAL_STAFF"))):
    item = Treatment(**payload.model_dump())
    db.add(item)
    db.commit()
    db.refresh(item)
    return serialize_treatment(item)


@router.put("/treatments/{item_id}")
def update_treatment(item_id: int, payload: TreatmentIn, db: Session = Depends(get_db), _: User = Depends(require_roles("ADMIN", "AGRICULTURAL_STAFF"))):
    item = db.query(Treatment).filter(Treatment.id == item_id).first()
    if not item:
        raise HTTPException(status_code=404, detail="Treatment not found.")
    for key, value in payload.model_dump().items():
        setattr(item, key, value)
    db.commit()
    return serialize_treatment(item)
