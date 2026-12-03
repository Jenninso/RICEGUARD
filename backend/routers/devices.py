from datetime import datetime, timezone
from pathlib import Path
from uuid import uuid4

from fastapi import APIRouter, Depends, File, Form, HTTPException, UploadFile
from sqlalchemy.orm import Session

from backend.authentication.security import get_current_user, require_roles
from backend.config import get_settings
from backend.database import get_db
from backend.models import Alert, Device, Sensor, SensorReading, User
from backend.routers.detection import _public_url, run_detection
from backend.schemas import CommandIn, DeviceIn, DeviceRegister, HeartbeatIn, SensorReadingIn
from backend.services.recommendations import create_alert

router = APIRouter(prefix="/api", tags=["devices"])
settings = get_settings()

DEVICE_STATE: dict[str, dict] = {}
COMMAND_QUEUE: dict[str, list[str]] = {}


def _check_device_key(api_key: str) -> None:
    if api_key != settings.device_api_key:
        raise HTTPException(status_code=401, detail="Invalid device API key.")


def _paired_camera_code(device_code: str) -> str:
    """Map sensor node codes to the ESP32-CAM that should capture photos."""
    upper = device_code.upper()
    if "SENSOR" in upper:
        return upper.replace("SENSOR", "CAM")
    return device_code


def _paired_sensor_code(device_code: str) -> str:
    """Map camera codes to the sensor node that owns IR/PIR/buzzer/LED."""
    upper = device_code.upper()
    if "SENSOR" in upper:
        return device_code
    if "CAM" in upper:
        return upper.replace("CAM", "SENSOR")
    return "ESP32-SENSOR-001"


SENSOR_COMMANDS = {
    "START_MONITORING",
    "STOP_MONITORING",
    "TEST_BUZZER",
    "TEST_LED",
    "TEST_SERVO",
    "SERVO_LEFT",
    "SERVO_RIGHT",
    "SERVO_CENTER",
}


def _canonical_device_code(device_code: str, client: str = "") -> str:
    """Keep sensor heartbeats off the camera identity (legacy firmware used CAM code)."""
    if (client or "").lower() != "sensor":
        return device_code
    upper = device_code.upper()
    if "SENSOR" in upper:
        return device_code
    if "CAM" in upper:
        return upper.replace("CAM", "SENSOR")
    return "ESP32-SENSOR-001"


def _state(device_code: str) -> dict:
    state = DEVICE_STATE.setdefault(
        device_code,
        {
            "camera_status": "STANDBY",
            "wifi_status": "UNKNOWN",
            "insect_sensor_status": "NORMAL",
            "pir_sensor_status": "NORMAL",
            "buzzer_status": "STANDBY",
            "led_status": "MONITORING",
            "servo_angle": 90,
            "monitoring": False,
            "insect_events": 0,
            "latest_image": None,
            "stream_port": 81 if "CAM" in device_code.upper() else None,
            "has_stream": "CAM" in device_code.upper(),
        },
    )
    state.setdefault("servo_angle", 90)
    return state


@router.post("/device/register")
def register_device(payload: DeviceRegister, db: Session = Depends(get_db)):
    _check_device_key(payload.api_key)
    name = (payload.device_name or "").lower()
    client_hint = "sensor" if "sensor" in name else ""
    device_code = _canonical_device_code(payload.device_code, client_hint)
    device = db.query(Device).filter(Device.device_code == device_code).first()
    if not device:
        is_camera = "CAM" in device_code.upper()
        device = Device(
            device_code=device_code,
            device_name=payload.device_name,
            location=payload.location,
            ip_address=payload.ip_address,
            status="ONLINE",
            last_seen=datetime.now(timezone.utc),
        )
        db.add(device)
        db.flush()
        if is_camera:
            db.add(Sensor(device_id=device.id, sensor_type="CAMERA", sensor_name="ESP32-CAM"))
        else:
            db.add_all(
                [
                    Sensor(device_id=device.id, sensor_type="INSECT", sensor_name="Insect Activity Sensor"),
                    Sensor(device_id=device.id, sensor_type="PIR", sensor_name="PIR Motion Sensor"),
                ]
            )
    else:
        device.status = "ONLINE"
        device.ip_address = payload.ip_address or device.ip_address
        device.last_seen = datetime.now(timezone.utc)
    db.commit()
    return {"ok": True, "device_id": device.id, "device_code": device_code}


@router.post("/device/heartbeat")
def heartbeat(payload: HeartbeatIn, db: Session = Depends(get_db)):
    _check_device_key(payload.api_key)
    device_code = _canonical_device_code(payload.device_code, payload.client)
    device = db.query(Device).filter(Device.device_code == device_code).first()
    if not device:
        raise HTTPException(status_code=404, detail="Device is not registered.")
    device.status = "ONLINE"
    device.ip_address = payload.ip_address or device.ip_address
    device.last_seen = datetime.now(timezone.utc)
    state = _state(device_code)
    sent = payload.model_fields_set
    updates = {}
    for field in (
        "camera_status",
        "wifi_status",
        "insect_sensor_status",
        "pir_sensor_status",
        "buzzer_status",
        "led_status",
    ):
        if field in sent:
            updates[field] = getattr(payload, field)
    # Do NOT take servo_angle from the device — dashboard Left/Right is the source of truth.
    # (Old firmware kept posting 90 and wiped SERVO_LEFT/RIGHT targets every heartbeat.)
    if payload.client == "sensor":
        updates["camera_status"] = "N/A"
        updates["has_stream"] = False
        updates["stream_port"] = None
    if updates:
        state.update(updates)
    db.commit()
    queued = COMMAND_QUEUE.get(device_code, [])
    if payload.client == "sensor":
        alarm = bool(state.pop("alarm_pending", False))
        commands = [item for item in queued if item != "CAPTURE"]
        remaining = [item for item in queued if item == "CAPTURE"]
    else:
        alarm = False
        commands = [item for item in queued if item == "CAPTURE"]
        remaining = [item for item in queued if item != "CAPTURE"]
    if remaining:
        COMMAND_QUEUE[device_code] = remaining
    else:
        COMMAND_QUEUE.pop(device_code, None)
    capture_image = "CAPTURE" in commands
    return {
        "ok": True,
        "commands": commands,
        "monitoring": state["monitoring"],
        "capture_image": capture_image,
        "alarm": alarm,
        "device_code": device_code,
        "servo_angle": int(state.get("servo_angle", 90)),
    }


@router.post("/sensor/readings")
def sensor_readings(payload: SensorReadingIn, db: Session = Depends(get_db)):
    _check_device_key(payload.api_key)
    device_code = _canonical_device_code(payload.device_code, "sensor")
    device = db.query(Device).filter(Device.device_code == device_code).first()
    if not device:
        raise HTTPException(status_code=404, detail="Device is not registered.")
    sensor = (
        db.query(Sensor)
        .filter(Sensor.device_id == device.id, Sensor.sensor_type == payload.sensor_type.upper())
        .first()
    )
    if not sensor:
        sensor = Sensor(
            device_id=device.id,
            sensor_type=payload.sensor_type.upper(),
            sensor_name=payload.sensor_type,
        )
        db.add(sensor)
        db.flush()
    reading = SensorReading(
        sensor_id=sensor.id,
        reading_value=payload.reading_value,
        unit=payload.unit,
        detected=payload.detected,
    )
    db.add(reading)
    sensor.status = "ALERT" if payload.detected else "NORMAL"
    state = _state(device_code)
    if payload.sensor_type.upper() == "INSECT":
        state["insect_sensor_status"] = "ALERT" if payload.detected else "NORMAL"
        if payload.detected:
            state["insect_events"] += 1
            state["buzzer_status"] = "ACTIVE"
            state["led_status"] = "ALERT"
            camera_code = _paired_camera_code(device_code)
            COMMAND_QUEUE.setdefault(camera_code, []).append("CAPTURE")
    if payload.sensor_type.upper() == "PIR" and payload.detected:
        state["pir_sensor_status"] = "ALERT"
        create_alert(db, "SENSOR_ACTIVITY", "PIR/IR motion detected.", "MEDIUM", device.id, sensor.id)
        if state.get("monitoring"):
            COMMAND_QUEUE.setdefault(_paired_camera_code(device_code), []).append("CAPTURE")
    device.last_seen = datetime.now(timezone.utc)
    db.commit()
    return {"ok": True, "capture_image": bool(payload.detected and state["monitoring"])}


@router.post("/device/images")
def device_image(
    api_key: str = Form(...),
    device_code: str = Form(...),
    file: UploadFile = File(...),
    db: Session = Depends(get_db),
):
    _check_device_key(api_key)
    device = db.query(Device).filter(Device.device_code == device_code).first()
    if not device:
        raise HTTPException(status_code=404, detail="Device is not registered.")
    suffix = Path(file.filename or "capture.jpg").suffix.lower() or ".jpg"
    folder = Path(settings.upload_dir)
    folder.mkdir(parents=True, exist_ok=True)
    name = f"esp32_{datetime.now(timezone.utc).strftime('%Y%m%d%H%M%S')}_{uuid4().hex[:8]}{suffix}"
    path = folder / name
    path.write_bytes(file.file.read())
    result = run_detection(db, str(path).replace("\\", "/"), "ESP32_CAMERA", device_id=device.id)
    state = _state(device_code)
    state["latest_image"] = result["image_url"]
    if (
        result.get("category") == "INSECT"
        and not result.get("low_confidence")
        and float(result.get("confidence") or 0) >= 70
    ):
        state["alarm_pending"] = True
    return result


def _seconds_since(seen: datetime) -> float:
    """Age in seconds; tolerate naive DB values stored as UTC or local wall time."""
    if seen.tzinfo is not None:
        return (datetime.now(timezone.utc) - seen.astimezone(timezone.utc)).total_seconds()
    utc_age = (datetime.now(timezone.utc).replace(tzinfo=None) - seen).total_seconds()
    local_age = (datetime.now().replace(tzinfo=None) - seen).total_seconds()
    plausible = [age for age in (utc_age, local_age) if age >= -5]
    return min(plausible) if plausible else min(abs(utc_age), abs(local_age))


def _effective_status(device: Device, max_age_sec: int = 20) -> str:
    if not device.last_seen:
        return "OFFLINE"
    if _seconds_since(device.last_seen) > max_age_sec:
        return "OFFLINE"
    return device.status or "OFFLINE"


@router.get("/devices")
def list_devices(db: Session = Depends(get_db), _: User = Depends(get_current_user)):
    items = []
    for device in db.query(Device).order_by(Device.id).all():
        state = _state(device.device_code)
        items.append(
            {
                "id": device.id,
                "device_code": device.device_code,
                "device_name": device.device_name,
                "location": device.location,
                "ip_address": device.ip_address,
                "status": _effective_status(device),
                "last_seen": device.last_seen.isoformat() if device.last_seen else None,
                **state,
            }
        )
    return items


@router.post("/devices")
def create_device(payload: DeviceIn, db: Session = Depends(get_db), _: User = Depends(require_roles("ADMIN"))):
    if db.query(Device).filter(Device.device_code == payload.device_code).first():
        raise HTTPException(status_code=400, detail="Device code already exists.")
    device = Device(**payload.model_dump(), status="OFFLINE")
    db.add(device)
    db.commit()
    db.refresh(device)
    return {"id": device.id, "device_code": device.device_code}


@router.get("/monitoring/{device_code}")
def monitoring(device_code: str, db: Session = Depends(get_db), _: User = Depends(get_current_user)):
    device = db.query(Device).filter(Device.device_code == device_code).first()
    if not device:
        raise HTTPException(status_code=404, detail="Device is offline or not found.")
    return {
        "device_code": device.device_code,
        "device_name": device.device_name,
        "status": _effective_status(device),
        "last_seen": device.last_seen.isoformat() if device.last_seen else None,
        "ip_address": device.ip_address,
        **_state(device_code),
    }


@router.post("/monitoring/command")
def command(payload: CommandIn, _: User = Depends(get_current_user)):
    if payload.command == "CAPTURE":
        target = _paired_camera_code(payload.device_code)
    elif payload.command in SENSOR_COMMANDS:
        target = _paired_sensor_code(payload.device_code)
    else:
        target = payload.device_code
    COMMAND_QUEUE.setdefault(target, []).append(payload.command)
    state = _state(target)
    if payload.command == "START_MONITORING":
        state["monitoring"] = True
        state["led_status"] = "MONITORING"
    elif payload.command == "STOP_MONITORING":
        state["monitoring"] = False
        state["led_status"] = "STANDBY"
    elif payload.command == "TEST_BUZZER":
        state["buzzer_status"] = "ACTIVE"
    elif payload.command == "TEST_LED":
        state["led_status"] = "ALERT"
    elif payload.command == "SERVO_LEFT":
        state["servo_angle"] = max(0, int(state.get("servo_angle", 90)) - 30)
    elif payload.command == "SERVO_RIGHT":
        state["servo_angle"] = min(180, int(state.get("servo_angle", 90)) + 30)
    elif payload.command == "SERVO_CENTER":
        state["servo_angle"] = 90
    elif payload.command == "TEST_SERVO":
        state["servo_angle"] = 90
    elif payload.command == "CAPTURE":
        state["camera_status"] = "ACTIVE"
    return {"ok": True, "queued": payload.command, "device_code": target, "servo_angle": state.get("servo_angle")}


@router.get("/alerts")
def list_alerts(unread_only: bool = False, db: Session = Depends(get_db), _: User = Depends(get_current_user)):
    query = db.query(Alert).order_by(Alert.created_at.desc())
    if unread_only:
        query = query.filter(Alert.is_read.is_(False))
    return [
        {
            "id": item.id,
            "alert_type": item.alert_type,
            "message": item.message,
            "severity": item.severity,
            "is_read": item.is_read,
            "created_at": item.created_at.isoformat() if item.created_at else None,
        }
        for item in query.limit(50).all()
    ]


@router.post("/alerts/{alert_id}/read")
def read_alert(alert_id: int, db: Session = Depends(get_db), _: User = Depends(get_current_user)):
    alert = db.query(Alert).filter(Alert.id == alert_id).first()
    if not alert:
        raise HTTPException(status_code=404, detail="Alert not found.")
    alert.is_read = True
    db.commit()
    return {"ok": True}
