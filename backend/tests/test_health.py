from fastapi.testclient import TestClient

from app.main import app, settings


def test_health():
    with TestClient(app) as client:
        response = client.get("/health", headers={"Origin": settings.frontend_origin})
        assert response.status_code == 200
        assert response.json() == {"status": "ok"}
        assert response.headers["access-control-allow-origin"] == settings.frontend_origin
