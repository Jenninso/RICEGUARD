# Testing plan

## Automated
- Authentication login and JWT-protected dashboard
- Farmer registration validation
- Image analyze endpoint returns prediction and recommendation
- Device heartbeat rejects invalid API keys
- Seeded disease catalog

Run: `python -m pytest -q`

## Manual UI
Check layouts at 320, 375, 768, 1024, 1366, and 1920 px:
- Login / register
- Dashboard cards and charts
- Identify Rice upload, camera, analyze, low-confidence copy
- History filters
- Live monitor command buttons
- Treatments disclaimer

## Hardware
- ESP32 connects to Wi-Fi
- Heartbeat marks device online
- PIR/insect reading creates alerts
- Capture command results in an uploaded image and detection row
