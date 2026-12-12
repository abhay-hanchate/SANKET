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


def _choose(conn, a, b):
    with conn:
        conn.execute("UPDATE cases SET destination_hospital_id = ? WHERE case_token = 'C-TEST01'", (a,))
    return hs.assign_standby(conn, "C-TEST01", b)


def test_silence_at_90s_is_timeout_and_reroutes_to_standby(env):
    conn, a, b, _ = env
    t = datetime(2026, 12, 13, 10, 0, tzinfo=timezone.utc)
    assert _choose(conn, a, b)[0]["state"] == "heads_up"  # standby warned, condition only
    hs.apply(conn, "C-TEST01", a, "hold_sent", at=t)
    assert hs.expire_due(conn, t + timedelta(seconds=89)) == []
    ch = hs.expire_due(conn, t + timedelta(seconds=90))
    assert ch[0]["state"] == "timeout" and ch[1] == {"type": "destination", "case_token": "C-TEST01", "from": a, "to": b,
                                                     "at": "2026-12-13T10:01:30+00:00"}
    assert ch[2]["hospital_id"] == b and ch[2]["state"] == "hold_pending"
    case = conn.execute("SELECT destination_hospital_id, standby_hospital_id FROM cases").fetchone()
    assert tuple(case) == (b, None)
    types = [r[0] for r in conn.execute("SELECT type FROM events ORDER BY id")]
    assert types == ["standby_assigned", "heads_up_sent", "hold_sent", "timeout", "destination_changed", "hold_sent"]
    assert conn.execute("SELECT actor FROM events ORDER BY id DESC").fetchone()[0] == "system"
    assert hs.expire_due(conn, t + timedelta(seconds=91)) == []  # the standby's own 90 s starts now


def test_answer_before_deadline_wins_and_no_standby_is_logged(env):
    conn, a, _, _ = env
    t = datetime(2026, 12, 13, 10, 0, tzinfo=timezone.utc)
    with conn:
        conn.execute("UPDATE cases SET destination_hospital_id = ? WHERE case_token = 'C-TEST01'", (a,))
    hs.apply(conn, "C-TEST01", a, "hold_sent", at=t)
    hs.apply(conn, "C-TEST01", a, "accepted", at=t + timedelta(seconds=80))
    assert hs.expire_due(conn, t + timedelta(seconds=200)) == []
    hs2 = "C-TEST01"
    with conn:
        conn.execute("DELETE FROM events")
    hs.apply(conn, hs2, a, "hold_sent", at=t)
    ch = hs.expire_due(conn, t + timedelta(seconds=95))
    assert ch[-1]["type"] == "destination" and ch[-1]["to"] is None
    assert conn.execute("SELECT type FROM events ORDER BY id DESC").fetchone()[0] == "no_standby"


def test_decline_via_api_reroutes(env):
    _, a, b, p = env
    app_module.app.dependency_overrides[app_module.get_handshake_service] = lambda: app_module.HandshakeService(p)
    app_module.app.dependency_overrides[app_module.get_case_service] = lambda: app_module.cases.CaseService(p)
    try:
        cl = TestClient(app_module.app)
        r = cl.post("/api/cases/C-TEST01/destination", json={"hospital_id": a, "recommended_id": a, "standby_id": b})
        assert r.json()["standby_hospital_id"] == b
        cl.post("/api/cases/C-TEST01/handshake", json={"hospital_id": a, "event": "hold_sent"})
        r = cl.post("/api/cases/C-TEST01/handshake", json={"hospital_id": a, "event": "declined", "reason": "no_bed"})
        assert r.json()["rerouted"]["to"] == b
        assert cl.get(f"/api/inbox/{b}").json()["requests"][0]["state"] == "hold_pending"
    finally:
        app_module.app.dependency_overrides.clear()


def test_last_switch_names_who_said_no_and_the_new_destination(tmp_path):
    import cases
    conn = db.connect(tmp_path / "s.sqlite"); db.init_schema(conn); db.load_hospitals(conn)
    a, b = [r[0] for r in conn.execute("SELECT id FROM hospitals LIMIT 2")]
    with conn:
        conn.execute("INSERT INTO cases(case_token, created_at, condition, destination_hospital_id, standby_hospital_id) "
                     "VALUES('C-SW0001', ?, 'stroke', ?, ?)", (hs.now_iso(), a, b))
    assert hs.last_switch(conn, "C-SW0001") is None
    hs.apply(conn, "C-SW0001", a, "hold_sent")
    hs.apply(conn, "C-SW0001", a, "declined", {"reason": "no_bed"})
    hs.after_no(conn, "C-SW0001", a)
    sw = hs.last_switch(conn, "C-SW0001")
    assert (sw["from"]["id"], sw["to"]["id"], sw["why"], sw["reason"]) == (a, b, "declined", "no_bed")
    assert sw["from"]["name"] and sw["to"]["name"]
    [row] = cases.list_active(conn)
    assert row["switch"]["to"]["id"] == b and row["destination_hospital_id"] == b
