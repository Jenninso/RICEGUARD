# RiceGuard AI
ML-Based Rice Disease and Insect Damage Identification with Treatment Recommendations

RiceGuard AI is a decision-support system for farmers, agricultural staff, and administrators. Users can upload or capture a rice leaf image, receive an ML classification with a confidence score, and view treatment/management guidance stored in the database. ESP32 / ESP32-CAM nodes can send images and sensor events to the same API so field monitoring and classification stay in one workflow.

This is agricultural decision-support software. It does not replace professional diagnosis and does not prescribe pesticides.

## Features
- JWT authentication and role-based access (Admin, Agricultural Staff, Farmer)
- Responsive web app for mobile, tablet, laptop, and desktop
- Image upload, webcam capture, and ESP32-CAM ingest
- CNN-ready classifier with confidence threshold and Unknown / Low Confidence handling
- Treatment and management recommendations loaded from PostgreSQL/SQLite
- Device heartbeat, sensor readings, alerts, buzzer/LED commands
- Dashboard charts, detection history, CSV/PDF reports
- Seeded disease, insect, and treatment records

## Architecture
User / Farmer → Responsive Web App → FastAPI  
FastAPI → PostgreSQL or SQLite  
FastAPI → ML prediction service  
ESP32-CAM / sensors → Wi-Fi → FastAPI → Database → Dashboard

ESP32 does not run the large disease model. It captures and transmits images.

## Technology stack
Frontend: PHP, HTML5, CSS3, JavaScript, Chart.js  
Backend: Python, FastAPI, SQLAlchemy, JWT  
ML: OpenCV, NumPy, optional TensorFlow/Keras MobileNetV2 training  
Database: PostgreSQL (production) or SQLite (local demo)  
Hardware: ESP32, ESP32-CAM, PIR/IR, insect sensor, buzzer, LED

## Software requirements
- Python 3.11+
- pip
- Optional: PostgreSQL 14+
- Optional: Arduino IDE / ESP32 board support

## Quick start (XAMPP PHP frontend + FastAPI)

1. Start Apache in XAMPP.
2. Start the API (port comes from `PORT` in `.env`, currently **8010**) — run from the project root:
```powershell
cd "C:\xampp new\htdocs\MACHINELEARNING"
python -m uvicorn backend.main:app --host 0.0.0.0 --port 8010
```
   On Windows you can also run the helper: `start_api.bat`
3. If the API is not on port 8010, edit `frontend/config.php`.
4. Open http://localhost/MACHINELEARNING/frontend/index.php

Seeded accounts (change these in `.env` / after first login):
- Admin: `admin` / `ChangeMe123!`
- Staff: `agristaff` / `Staff1234!`
- Farmer: `farmer` / `Farmer123!`

API home page (development): http://127.0.0.1:8010/
API docs (development): http://127.0.0.1:8010/api/docs

### Port troubleshooting
`frontend/config.php` defines `RICEGUARD_API` and must match the uvicorn port.
If a page shows a connection error, check both:
1. `PORT` in `.env` (default in `backend/config.py` is `8000`; this project's `.env` sets `8010`).
2. `RICEGUARD_API` in `frontend/config.php`.
Then confirm the API is listening:
```powershell
netstat -ano | findstr /C:":8010"
curl http://127.0.0.1:8010/api/health
```
If nothing is listening, the FastAPI server is simply not running — start it with step 2 above.


## PostgreSQL / pgAdmin setup
1. In pgAdmin, connect to **PostgreSQL 16** (`localhost`, port `5432`, user `postgres`).
2. Create a database named `riceguard_db` if it does not exist (Query Tool: `CREATE DATABASE riceguard_db;`).
3. Set `.env`:
```
DATABASE_URL=postgresql+psycopg2://postgres@127.0.0.1:5432/riceguard_db
```
If your postgres user has a password:
```
DATABASE_URL=postgresql+psycopg2://postgres:YOUR_PASSWORD@127.0.0.1:5432/riceguard_db
```
4. Create tables and seed data:
```powershell
python -m backend.setup_postgres
```
5. Refresh pgAdmin. You should see `riceguard_db` with tables such as `users`, `diseases`, `detections`, and `treatments`.

You can also run `database/schema.sql` in the pgAdmin Query Tool instead of SQLAlchemy `create_all`. Do not paste production passwords into SQL seed files.

## ML model setup
Without a trained `.keras` file, the API uses a documented prototype heuristic so the full workflow can be demonstrated. This is not a published accuracy claim.

To train MobileNetV2:
1. Put images in `ml/dataset/train/<class>`, `validation/<class>`, `test/<class>`.
2. `pip install -r requirements-ml.txt`
3. `python -m ml.training.train --epochs 10`
4. `python -m ml.evaluation`
5. Set `ML_MODEL_PATH=ml/models/rice_model_v1.keras` in `.env`.

Classes:
healthy, rice_blast, bacterial_leaf_blight, brown_spot, sheath_blight, rice_bug_damage, leaf_folder_damage, stem_borer_damage, planthopper_damage, armyworm_damage

Do not report accuracy until `ml/models/evaluation.json` is produced from a real test set.

## ESP32 setup
1. Edit Wi-Fi SSID, password, server IP, and `DEVICE_API_KEY` in:
   - `esp32/esp32_camera/esp32_camera.ino`
   - `esp32/sensor_monitor/sensor_monitor.ino`
2. Match `DEVICE_API_KEY` to `.env`.
3. Pin assignments are in `esp32/sensor_monitor/pins.h` (servo signal on **GPIO 14**).
4. Flash ESP32-CAM for images and ESP32 for sensors/buzzer/LED/servo. Install the **ESP32Servo** library in Arduino IDE.
5. Wire the hobby servo: Brown/Black→GND, Red→5V (external preferred, common GND with ESP32), Orange/Yellow→GPIO 14.
6. On Live Monitor, use Start Monitoring / Capture Image / ← Left · Right → (or keyboard arrows). The firmware polls `/api/device/heartbeat` for commands.

## How to run tests
```powershell
python -m pytest -q
```

## Project structure
```
backend/     FastAPI app, models, routers, auth
frontend/     Responsive HTML/CSS/JS
ml/           Training, evaluation, prediction
esp32/        Camera and sensor firmware
database/     PostgreSQL schema
docs/         Diagrams and manuals
tests/        API tests
```

## Troubleshooting
- Login fails: confirm the server created the SQLite file `riceguard.db` and you are using seeded credentials.
- Image analysis error: use JPG/PNG under 8 MB.
- Device offline: ESP32 and PC must share a network; use the PC LAN IP, not localhost, in firmware.
- Charts empty: analyze at least one image first.
- TensorFlow install fails: keep using the prototype predictor until training extras install cleanly.

## Deployment
Use PostgreSQL, a strong `SECRET_KEY`, a unique `DEVICE_API_KEY`, HTTPS, and `APP_ENV=production` (this hides Swagger). Serve the FastAPI app with Uvicorn/Gunicorn behind a reverse proxy.
