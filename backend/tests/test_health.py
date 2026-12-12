from fastapi.testclient import TestClient

from app import app
from config import Settings, get_settings

client = TestClient(app)


def test_health_ok():
    r = client.get("/health")
    assert r.status_code == 200
    body = r.json()
    assert body["status"] == "ok"
    assert isinstance(body["tomtom_key_configured"], bool)


def test_health_never_exposes_key():
    fake = "THIS-IS-A-TEST-SECRET-123"
    app.dependency_overrides[get_settings] = lambda: Settings(tomtom_api_key=fake)
    try:
        r = client.get("/health")
        assert fake not in r.text
        assert r.json()["tomtom_key_configured"] is True
    finally:
        app.dependency_overrides.clear()


def test_secret_not_in_repr():
    s = Settings(tomtom_api_key="ANOTHER-SECRET-456")
    assert "ANOTHER-SECRET-456" not in repr(s)
    assert "ANOTHER-SECRET-456" not in str(s.tomtom_api_key)
