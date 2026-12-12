import json
from datetime import datetime, timedelta, timezone

import pytest
from fastapi.testclient import TestClient

import app as app_module
import db
import handshake as hs


def test_transition_table():
    assert hs.next_state(None, "heads_up_sent") == "heads_up"
    assert hs.next_state("heads_up", "hold_sent") == "hold_pending"
    assert hs.next_state(None, "hold_sent") == "hold_pending"
    for final in ("accepted", "declined", "timeout"):
        assert hs.next_state("hold_pending", final) == final
    bad = [("heads_up", "accepted"), (None, "accepted"), ("accepted", "declined"), ("declined", "accepted"),
           ("timeout", "accepted"), ("accepted", "timeout"), ("hold_pending", "hold_sent"), ("heads_up", "heads_up_sent")]
    for s, e in bad:
        with pytest.raises(hs.InvalidTransition):
            hs.next_state(s, e)


@pytest.fixture
def env(tmp_path):
    p = tmp_path / "t.sqlite"
    conn = db.connect(p); db.init_schema(conn); db.load_hospitals(conn)
    a, b = [r[0] for r in conn.execute("SELECT id FROM hospitals LIMIT 2")]
    with conn:
        conn.execute("INSERT INTO cases(case_token, created_at, condition, age_band, sex, vitals) VALUES('C-TEST01', ?, 'stroke', '60_plus', 'female', ?)",
                     (hs.now_iso(), json.dumps({"hr": 96, "gcs": 13})))
    yield conn, a, b, p
    conn.close()


def test_replayed_state_deadline_and_privacy(env):
    conn, a, _, _ = env
    t = datetime(2026, 12, 13, 10, 0, tzinfo=timezone.utc)
    hs.apply(conn, "C-TEST01", a, "heads_up_sent", at=t)
    assert hs.inbox(conn, a)[0]["card"] == {"case_token": "C-TEST01", "condition": "stroke"}  # heads-up: no personal data
    st = hs.apply(conn, "C-TEST01", a, "hold_sent", at=t + timedelta(seconds=5))
    assert st["state"] == "hold_pending" and st["deadline"] == "2026-12-13T10:01:35+00:00"
    c = hs.inbox(conn, a)[0]["card"]
    assert c["age_band"] == "60_plus" and c["vitals"] == {"hr": 96, "gcs": 13} and "name" not in c
    assert hs.apply(conn, "C-TEST01", a, "accepted")["state"] == "accepted"
    assert hs.inbox(conn, a) == []


def test_decline_needs_reason_and_double_answer_rejected(env):
    conn, a, _, _ = env
    hs.apply(conn, "C-TEST01", a, "hold_sent")
    with pytest.raises(hs.InvalidTransition):
        hs.apply(conn, "C-TEST01", a, "declined")
    assert hs.apply(conn, "C-TEST01", a, "declined", {"reason": "no_bed"})["reason"] == "no_bed"
    with pytest.raises(hs.InvalidTransition):
        hs.apply(conn, "C-TEST01", a, "accepted")
    with pytest.raises(LookupError):
        hs.apply(conn, "C-NOPE00", a, "hold_sent")


def test_api_and_websocket_push(env):
    _, a, b, p = env
    app_module.app.dependency_overrides[app_module.get_handshake_service] = lambda: app_module.HandshakeService(p)
    try:
        cl = TestClient(app_module.app)
        with cl.websocket_connect(f"/ws/hospital/{a}") as hws, cl.websocket_connect("/ws/case/C-TEST01") as cws:
            r = cl.post("/api/cases/C-TEST01/handshake", json={"hospital_id": a, "event": "hold_sent"})
            assert r.status_code == 200
            assert hws.receive_json()["state"] == "hold_pending" and cws.receive_json()["hospital_id"] == a
            assert cl.get(f"/api/inbox/{a}").json()["requests"][0]["card"]["sex"] == "female"
            r = cl.post("/api/cases/C-TEST01/handshake", json={"hospital_id": a, "event": "declined", "reason": "team_unavailable"})
            assert r.status_code == 200 and cws.receive_json()["state"] == "declined"
        assert cl.post("/api/cases/C-TEST01/handshake", json={"hospital_id": a, "event": "timeout"}).status_code == 422
        assert cl.post("/api/cases/C-TEST01/handshake", json={"hospital_id": a, "event": "accepted"}).status_code == 409
        assert cl.post("/api/cases/C-TEST01/handshake", json={"hospital_id": "nope", "event": "hold_sent"}).status_code == 404
        assert cl.get(f"/api/inbox/{b}").json()["requests"] == []
    finally:
        app_module.app.dependency_overrides.clear()
