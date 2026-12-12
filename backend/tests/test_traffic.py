import json
import logging
from datetime import datetime, timedelta, timezone

import httpx
import pytest
from pydantic import SecretStr

import traffic

KEY = "TEST-KEY-abc123-NEVER-SHOW"
NOW = datetime(2026, 12, 12, 14, 0, tzinfo=timezone.utc)
# shape of a real flowSegmentData response (probed live 2026-12-12 near Hindmata)
BODY = {"flowSegmentData": {"frc": "FRC4", "currentSpeed": 18, "freeFlowSpeed": 24, "currentTravelTime": 59,
                            "freeFlowTravelTime": 44, "confidence": 0.9, "roadClosure": False, "@version": "4",
                            "coordinates": {"coordinate": [{"latitude": 19.0037, "longitude": 72.8420},
                                                           {"latitude": 19.0041, "longitude": 72.8422}]}}}


class Clock:
    def __init__(self, t):
        self.t = t

    def __call__(self):
        return self.t


def _service(handler, key=KEY, clock=None):
    calls = []

    def wrapped(request):
        calls.append(request)
        return handler(request)

    client = httpx.Client(transport=httpx.MockTransport(wrapped))
    svc = traffic.TrafficService(SecretStr(key) if key else None, client=client, clock=clock or Clock(NOW))
    return svc, calls


def test_returns_live_speeds_for_the_segment():
    svc, calls = _service(lambda r: httpx.Response(200, json=BODY))
    out = svc.get(19.004, 72.842)
    seg = out["segment"]
    assert (seg["current_speed_kmh"], seg["free_flow_speed_kmh"], seg["frc"], seg["road_closure"]) == (18, 24, "FRC4", False)
    assert seg["speed_ratio"] == 0.75 and seg["coordinates"][0] == [72.842, 19.0037]
    assert out["provenance"]["id"] == "tomtom_flow" and out["provenance"]["fetched_at"] == NOW.isoformat()
    q = calls[0].url
    assert q.path == "/traffic/services/4/flowSegmentData/absolute/10/json"
    assert q.params["point"] == "19.004000,72.842000" and q.params["unit"] == "KMPH"


def test_cache_holds_for_two_minutes_per_point():
    clock = Clock(NOW)
    svc, calls = _service(lambda r: httpx.Response(200, json=BODY), clock=clock)
    svc.get(19.004, 72.842)
    clock.t = NOW + timedelta(seconds=119)
    assert svc.get(19.004, 72.842)["cache_age_s"] == 119 and len(calls) == 1
    svc.get(19.1, 72.85)  # another point -> its own request
    assert len(calls) == 2
    clock.t = NOW + timedelta(seconds=121)
    svc.get(19.004, 72.842)
    assert len(calls) == 3


def test_key_never_appears_in_result_error_or_logs(caplog):
    caplog.set_level(logging.DEBUG)
    svc, _ = _service(lambda r: httpx.Response(403, text=f"Forbidden for key={r.url.params['key']}"))
    out = svc.get(19.004, 72.842)
    assert out["segment"] is None and "403" in out["error"]
    assert KEY not in json.dumps(out) and KEY not in caplog.text and KEY not in repr(svc)


def test_network_error_text_is_redacted():
    def boom(request):
        raise httpx.ConnectError(f"cannot reach {request.url}")
    svc, _ = _service(boom)
    out = svc.get(19.004, 72.842)
    assert out["segment"] is None and KEY not in json.dumps(out)


def test_no_key_configured_gives_unknown():
    svc, calls = _service(lambda r: httpx.Response(200, json=BODY), key=None)
    out = svc.get(19.004, 72.842)
    assert out["segment"] is None and out["error"] == "TomTom key not configured" and calls == []


def test_rate_limit_keeps_last_values_marked_stale():
    clock, state = Clock(NOW), {"code": 200}
    svc, _ = _service(lambda r: httpx.Response(state["code"], json=BODY), clock=clock)
    svc.get(19.004, 72.842)
    state["code"], clock.t = 429, NOW + timedelta(minutes=5)
    out = svc.get(19.004, 72.842)
    assert out["stale"] is True and "429" in out["error"] and out["segment"]["current_speed_kmh"] == 18
    assert out["provenance"]["fetched_at"] == NOW.isoformat()


def test_missing_free_flow_speed_gives_no_ratio():
    body = json.loads(json.dumps(BODY))
    del body["flowSegmentData"]["freeFlowSpeed"]
    svc, _ = _service(lambda r: httpx.Response(200, json=body))
    seg = svc.get(19.004, 72.842)["segment"]
    assert seg["free_flow_speed_kmh"] is None and seg["speed_ratio"] is None


def test_endpoint_validates_coordinates_and_returns_flow():
    from fastapi.testclient import TestClient

    from app import app, get_traffic_service
    svc, _ = _service(lambda r: httpx.Response(200, json=BODY))
    app.dependency_overrides[get_traffic_service] = lambda: svc
    try:
        c = TestClient(app)
        ok = c.get("/api/traffic/flow", params={"lat": 19.004, "lon": 72.842})
        bad = c.get("/api/traffic/flow", params={"lat": 95, "lon": 72.842})
    finally:
        app.dependency_overrides.clear()
    assert ok.status_code == 200 and ok.json()["segment"]["current_speed_kmh"] == 18
    assert bad.status_code == 422
