from datetime import datetime, timedelta, timezone
from collections import defaultdict
from pathlib import Path
from uuid import uuid4

from fastapi import APIRouter, Depends, File, HTTPException, UploadFile
from sqlalchemy import func, text
from sqlalchemy.orm import Session

from backend.authentication.security import (
    VALID_ROLES,
    create_access_token,
    get_current_user,
    hash_password,
    require_roles,
    verify_password,
)
from backend.config import get_settings
from backend.database import get_db
from backend.models import Alert, Detection, Device, User
from backend.schemas import LoginRequest, ProfileUpdate, RegisterRequest, Token, UserOut, UserUpdate

router = APIRouter(prefix="/api", tags=["authentication"])
settings = get_settings()
ALLOWED_AVATAR_EXT = {".jpg", ".jpeg", ".png", ".webp"}


def ensure_user_avatar_column(engine) -> None:
    """Add avatar_path to existing databases created before this field existed."""
    with engine.begin() as conn:
        dialect = engine.dialect.name
        if dialect == "sqlite":
            cols = [row[1] for row in conn.execute(text("PRAGMA table_info(users)"))]
            if "avatar_path" not in cols:
                conn.execute(text("ALTER TABLE users ADD COLUMN avatar_path VARCHAR(255)"))
        else:
            conn.execute(text("ALTER TABLE users ADD COLUMN IF NOT EXISTS avatar_path VARCHAR(255)"))


def _avatar_url(path: str | None) -> str | None:
    if not path:
        return None
    return f"/uploads/{Path(path).name}"


def _serialize_user(user: User) -> UserOut:
    return UserOut(
        id=user.id,
        full_name=user.full_name,
        username=user.username,
        email=user.email,
        role=user.role,
        status=user.status,
        avatar_url=_avatar_url(user.avatar_path),
        created_at=user.created_at,
    )


@router.post("/auth/register", response_model=UserOut)
def register(payload: RegisterRequest, db: Session = Depends(get_db)):
    if payload.password != payload.confirm_password:
        raise HTTPException(status_code=400, detail="Passwords do not match.")
    role = payload.role.upper()
    if role not in VALID_ROLES:
        raise HTTPException(status_code=400, detail="Invalid role.")
    if role == "ADMIN":
        raise HTTPException(status_code=403, detail="Administrator accounts cannot be self-registered.")
    if db.query(User).filter((User.username == payload.username) | (User.email == payload.email)).first():
        raise HTTPException(status_code=400, detail="Username or email already exists.")
    user = User(
        full_name=payload.full_name,
        username=payload.username,
        email=payload.email,
        password_hash=hash_password(payload.password),
        role=role,
        status="ACTIVE",
    )
    db.add(user)
    db.commit()
    db.refresh(user)
    return _serialize_user(user)


@router.post("/auth/login", response_model=Token)
def login(payload: LoginRequest, db: Session = Depends(get_db)):
    user = db.query(User).filter((User.username == payload.username) | (User.email == payload.username)).first()
    if not user or not verify_password(payload.password, user.password_hash):
        raise HTTPException(status_code=401, detail="Invalid username or password.")
    if user.status != "ACTIVE":
        raise HTTPException(status_code=403, detail="Account is not active.")
    minutes = 60 * 24 * 14 if payload.remember_me else None
    token = create_access_token({"sub": user.username, "role": user.role}, minutes=minutes)
    return Token(
        access_token=token,
        role=user.role,
        username=user.username,
        full_name=user.full_name,
        avatar_url=_avatar_url(user.avatar_path),
    )


@router.get("/auth/me", response_model=UserOut)
def me(user: User = Depends(get_current_user)):
    return _serialize_user(user)


@router.put("/auth/profile", response_model=UserOut)
def update_profile(
    payload: ProfileUpdate,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
):
    data = payload.model_dump(exclude_unset=True)
    if "email" in data and data["email"]:
        taken = (
            db.query(User)
            .filter(User.email == data["email"], User.id != user.id)
            .first()
        )
        if taken:
            raise HTTPException(status_code=400, detail="Email is already in use.")
    for key, value in data.items():
        setattr(user, key, value)
    db.commit()
    db.refresh(user)
    return _serialize_user(user)


@router.post("/auth/avatar", response_model=UserOut)
def upload_avatar(
    file: UploadFile = File(...),
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
):
    suffix = Path(file.filename or "avatar.jpg").suffix.lower()
    if suffix not in ALLOWED_AVATAR_EXT:
        raise HTTPException(status_code=400, detail="Use JPG, PNG, or WEBP for profile pictures.")
    content = file.file.read()
    max_bytes = min(settings.max_image_size_mb, 4) * 1024 * 1024
    if not content:
        raise HTTPException(status_code=400, detail="Empty image file.")
    if len(content) > max_bytes:
        raise HTTPException(status_code=400, detail="Profile picture is too large.")
    folder = Path(settings.upload_dir)
    folder.mkdir(parents=True, exist_ok=True)
    name = f"avatar_{user.id}_{uuid4().hex[:8]}{suffix}"
    path = folder / name
    path.write_bytes(content)
    user.avatar_path = str(path).replace("\\", "/")
    db.commit()
    db.refresh(user)
    return _serialize_user(user)


@router.delete("/auth/avatar", response_model=UserOut)
def remove_avatar(db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    user.avatar_path = None
    db.commit()
    db.refresh(user)
    return _serialize_user(user)


@router.get("/users", response_model=list[UserOut])
def list_users(db: Session = Depends(get_db), _: User = Depends(require_roles("ADMIN"))):
    return [_serialize_user(u) for u in db.query(User).order_by(User.id.desc()).all()]


@router.put("/users/{user_id}", response_model=UserOut)
def update_user(
    user_id: int,
    payload: UserUpdate,
    db: Session = Depends(get_db),
    _: User = Depends(require_roles("ADMIN")),
):
    user = db.query(User).filter(User.id == user_id).first()
    if not user:
        raise HTTPException(status_code=404, detail="User not found.")
    data = payload.model_dump(exclude_unset=True)
    if "password" in data and data["password"]:
        user.password_hash = hash_password(data.pop("password"))
    for key, value in data.items():
        setattr(user, key, value)
    db.commit()
    db.refresh(user)
    return _serialize_user(user)


@router.get("/dashboard/statistics")
def dashboard_statistics(db: Session = Depends(get_db), _: User = Depends(get_current_user)):
    total = db.query(Detection).count()
    healthy = db.query(Detection).filter(Detection.result_category == "HEALTHY").count()
    disease = db.query(Detection).filter(Detection.result_category == "DISEASE").count()
    insect = db.query(Detection).filter(Detection.result_category == "INSECT").count()
    unknown = db.query(Detection).filter(Detection.result_category == "UNKNOWN").count()
    active_devices = db.query(Device).filter(Device.status == "ONLINE").count()
    unread_alerts = db.query(Alert).filter(Alert.is_read.is_(False)).count()

    recent = (
        db.query(Detection)
        .order_by(Detection.created_at.desc())
        .limit(8)
        .all()
    )
    recent_payload = []
    for item in recent:
        pred = item.prediction
        rec = item.recommendations[0].recommendation_text if item.recommendations else ""
        recent_payload.append(
            {
                "id": item.id,
                "result": pred.prediction_class if pred else item.result_category,
                "category": item.result_category,
                "confidence": round((pred.confidence * 100) if pred else 0, 2),
                "severity": item.severity,
                "date": item.created_at.isoformat() if item.created_at else None,
                "image_path": item.image.image_path if item.image else None,
                "recommendation": rec,
            }
        )

    disease_dist = defaultdict(int)
    insect_dist = defaultdict(int)
    from backend.models import MlPrediction

    rows = (
        db.query(MlPrediction.prediction_class, Detection.result_category, func.count(Detection.id))
        .join(Detection, Detection.prediction_id == MlPrediction.id)
        .group_by(MlPrediction.prediction_class, Detection.result_category)
        .all()
    )
    for name, category, count in rows:
        if category == "DISEASE":
            disease_dist[name] = count
        elif category == "INSECT":
            insect_dist[name] = count

    months = []
    now = datetime.now(timezone.utc)
    for i in range(5, -1, -1):
        start = (now.replace(day=1) - timedelta(days=30 * i)).replace(day=1)
        label = start.strftime("%b")
        month_rows = db.query(Detection).all()

        def in_month(dt: datetime | None, month=start.month, year=start.year) -> bool:
            if not dt:
                return False
            value = dt.replace(tzinfo=timezone.utc) if dt.tzinfo is None else dt
            return value.month == month and value.year == year

        months.append(
            {
                "month": label,
                "healthy": sum(1 for d in month_rows if d.result_category == "HEALTHY" and in_month(d.created_at)),
                "disease": sum(1 for d in month_rows if d.result_category == "DISEASE" and in_month(d.created_at)),
                "insect": sum(1 for d in month_rows if d.result_category == "INSECT" and in_month(d.created_at)),
            }
        )

    return {
        "total_detections": total,
        "healthy": healthy,
        "disease": disease,
        "insect": insect,
        "unknown": unknown,
        "active_devices": active_devices,
        "sensor_alerts": unread_alerts,
        "recent": recent_payload,
        "disease_distribution": disease_dist,
        "insect_distribution": insect_dist,
        "monthly_trend": months,
    }
