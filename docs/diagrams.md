# RiceGuard AI diagrams

## System architecture
```mermaid
flowchart TD
  user[User / Farmer] --> web[Responsive Web App]
  web --> api[FastAPI Backend]
  api --> auth[Authentication]
  api --> ml[ML Prediction]
  api --> db[(PostgreSQL / SQLite)]
  ml --> rec[Treatment Recommendation Engine]
  rec --> db
  cam[ESP32-CAM] --> wifi[Wi-Fi]
  sensors[PIR / Insect sensors] --> esp[ESP32]
  esp --> wifi
  wifi --> api
  led[LED / Buzzer] --> esp
```

## Data flow level 0
```mermaid
flowchart LR
  farmer[Farmer] -->|image / request| system[RiceGuard AI]
  system --> pred[ML Classification]
  system --> store[Database History]
  system --> hw[Hardware Sensor Data]
  pred --> rec[Treatment Recommendation]
  store --> rec
  hw --> rec
  rec --> farmer
```

## Hardware
```mermaid
flowchart TD
  psu[Power Supply] --> esp[ESP32]
  cam[ESP32-CAM] --> esp
  pir[PIR / IR] --> esp
  insect[Insect Sensor] --> esp
  esp --> led[LED]
  esp --> buzzer[Buzzer]
  esp -->|Wi-Fi API| server[Web Server / API]
```

## Use cases
- Farmer: login, upload/capture image, analyze, view recommendation, history, monitoring, alerts
- Agricultural staff: detections, disease/insect/treatment records, reports
- Administrator: users, devices, sensors, catalog, analytics, system settings
