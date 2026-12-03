from fastapi.testclient import TestClient

from backend.main import app


def test_health():
    with TestClient(app) as client:
        res = client.get("/api/health")
        assert res.status_code == 200
        assert res.json()["status"] == "ok"


def test_login_and_dashboard():
    with TestClient(app) as client:
        res = client.post("/api/auth/login", json={"username": "admin", "password": "ChangeMe123!"})
        assert res.status_code == 200
        token = res.json()["access_token"]
        stats = client.get("/api/dashboard/statistics", headers={"Authorization": f"Bearer {token}"})
        assert stats.status_code == 200
        body = stats.json()
        assert "total_detections" in body


def test_register_farmer():
    with TestClient(app) as client:
        res = client.post(
            "/api/auth/register",
            json={
                "full_name": "Test Farmer",
                "username": "testfarmer1",
                "email": "testfarmer1@example.com",
                "password": "TestPass123",
                "confirm_password": "TestPass123",
                "role": "FARMER",
            },
        )
        assert res.status_code in (200, 400)


def test_analyze_image(tmp_path):
    from PIL import Image
    import numpy as np

    with TestClient(app) as client:
        login = client.post("/api/auth/login", json={"username": "farmer", "password": "Farmer123!"})
        token = login.json()["access_token"]
        img = Image.fromarray(np.zeros((224, 224, 3), dtype=np.uint8) + np.array([30, 140, 40], dtype=np.uint8))
        path = tmp_path / "leaf.jpg"
        img.save(path)
        with path.open("rb") as handle:
            res = client.post(
                "/api/detection/analyze",
                headers={"Authorization": f"Bearer {token}"},
                files={"file": ("leaf.jpg", handle, "image/jpeg")},
                data={"image_source": "UPLOAD"},
            )
        assert res.status_code == 200
        data = res.json()
        assert "prediction" in data
        assert "confidence" in data
        assert "recommendation" in data


def test_device_heartbeat_requires_key():
    with TestClient(app) as client:
        res = client.post(
            "/api/device/heartbeat",
            json={"device_code": "ESP32-CAM-001", "api_key": "wrong"},
        )
        assert res.status_code == 401


def test_diseases_seeded():
    with TestClient(app) as client:
        login = client.post("/api/auth/login", json={"username": "admin", "password": "ChangeMe123!"})
        token = login.json()["access_token"]
        res = client.get("/api/diseases", headers={"Authorization": f"Bearer {token}"})
        assert res.status_code == 200
        names = [item["name"] for item in res.json()]
        assert "Rice Blast" in names
