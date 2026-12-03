# API documentation

Interactive OpenAPI UI: `/api/docs` in development.

## Auth
POST `/api/auth/register` — public. Body: full_name, username, email, password, confirm_password, role (FARMER or AGRICULTURAL_STAFF).  
POST `/api/auth/login` — public. Body: username, password, remember_me. Returns JWT.  
GET `/api/auth/me` — Bearer token.

## Detection
POST `/api/detection/analyze` — multipart file + image_source. JWT required.  
GET `/api/detection/history` — filters q, category, start, end, min_confidence, page.  
GET `/api/detection/{id}`  
GET `/api/recommendations/{detection_id}`  
GET `/api/dashboard/statistics`

## Catalog
GET/POST `/api/diseases`  
PUT/DELETE `/api/diseases/{id}`  
GET/POST `/api/insects`  
PUT/DELETE `/api/insects/{id}`  
GET/POST `/api/treatments`  
PUT `/api/treatments/{id}`

## Devices (device key or JWT)
POST `/api/device/register`  
POST `/api/device/heartbeat`  
POST `/api/sensor/readings`  
POST `/api/device/images`  
GET `/api/devices`  
POST `/api/monitoring/command`  
GET `/api/monitoring/{device_code}`  
GET `/api/alerts`

## Reports
GET `/api/reports/summary`  
GET `/api/reports/export.csv`  
GET `/api/reports/export.pdf`

Error responses use `{"detail": "user-friendly message"}`.
