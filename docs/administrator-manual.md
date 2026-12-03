# Administrator manual

1. Set `SECRET_KEY`, `ADMIN_PASSWORD`, `DEVICE_API_KEY`, and `DATABASE_URL` in `.env` before production use.
2. Create the database and start FastAPI.
3. Log in as administrator.
4. Change the default admin password after first login.
5. Register ESP32 devices on the Devices page. Share `DEVICE_API_KEY` only with firmware.
6. Review Diseases, Insects, and Treatments. Edit records so recommendations stay local and accurate.
7. Use Users to activate or suspend accounts. Admin self-registration is disabled.
8. Reports can be exported as CSV or PDF by agricultural staff and admins.
9. Live Monitor queues CAPTURE, START/STOP MONITORING, TEST_BUZZER, TEST_LED, SERVO_LEFT, SERVO_RIGHT, and SERVO_CENTER commands. Firmware must poll `/api/device/heartbeat`.
10. Keep Swagger enabled only in development (`APP_ENV=development`).
