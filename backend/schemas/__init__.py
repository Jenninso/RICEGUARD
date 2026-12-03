from datetime import datetime
from typing import Optional

from pydantic import BaseModel, EmailStr, Field


class Token(BaseModel):
    access_token: str
    token_type: str = "bearer"
    role: str
    username: str
    full_name: str
    avatar_url: Optional[str] = None


class LoginRequest(BaseModel):
    username: str
    password: str
    remember_me: bool = False


class RegisterRequest(BaseModel):
    full_name: str = Field(min_length=2, max_length=150)
    username: str = Field(min_length=3, max_length=100)
    email: EmailStr
    password: str = Field(min_length=8, max_length=128)
    confirm_password: str
    role: str = "FARMER"


class UserOut(BaseModel):
    id: int
    full_name: str
    username: str
    email: str
    role: str
    status: str
    avatar_url: Optional[str] = None
    created_at: datetime

    class Config:
        from_attributes = True


class ProfileUpdate(BaseModel):
    full_name: Optional[str] = Field(default=None, min_length=2, max_length=150)
    email: Optional[EmailStr] = None


class UserUpdate(BaseModel):
    full_name: Optional[str] = None
    email: Optional[EmailStr] = None
    role: Optional[str] = None
    status: Optional[str] = None
    password: Optional[str] = None


class DiseaseIn(BaseModel):
    name: str
    slug: Optional[str] = None
    description: Optional[str] = None
    symptoms: Optional[str] = None
    severity_info: Optional[str] = None
    prevention: Optional[str] = None


class InsectIn(BaseModel):
    name: str
    slug: Optional[str] = None
    description: Optional[str] = None
    damage_symptoms: Optional[str] = None
    prevention: Optional[str] = None


class TreatmentIn(BaseModel):
    target_type: str
    target_id: Optional[int] = None
    title: str
    description: Optional[str] = None
    management: Optional[str] = None
    prevention: Optional[str] = None
    warning: Optional[str] = None


class DeviceIn(BaseModel):
    device_code: str
    device_name: str
    location: Optional[str] = None
    ip_address: Optional[str] = None


class DeviceRegister(BaseModel):
    device_code: str
    device_name: str
    location: Optional[str] = None
    ip_address: Optional[str] = None
    api_key: str


class HeartbeatIn(BaseModel):
    device_code: str
    api_key: str
    ip_address: Optional[str] = None
    camera_status: str = "ACTIVE"
    wifi_status: str = "CONNECTED"
    insect_sensor_status: str = "NORMAL"
    pir_sensor_status: str = "NORMAL"
    buzzer_status: str = "STANDBY"
    led_status: str = "MONITORING"
    client: str = ""
    servo_angle: Optional[int] = None


class SensorReadingIn(BaseModel):
    device_code: str
    api_key: str
    sensor_type: str
    reading_value: Optional[float] = None
    unit: Optional[str] = None
    detected: bool = False


class CommandIn(BaseModel):
    device_code: str
    command: str


class AnalyzeResponse(BaseModel):
    detection_id: int
    prediction: str
    category: str
    confidence: float
    severity: Optional[str]
    model_version: str
    recommendation: str
    warning: Optional[str]
    low_confidence: bool
    image_url: str
