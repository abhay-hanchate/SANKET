from datetime import datetime, timezone

import pytest

import app as app_module
import db
import eta
import handshake as hs


@pytest.fixture
def env(tmp_path):
    conn = db.connect(tmp_path / "t.sqlite"); db.init_schema(conn); db.load_hospitals(conn)
    a = conn.execute("SELECT id FROM hospitals LIMIT 1").fetchone()[0]
    with conn:
        conn.execute("INSERT INTO cases(case_token, created_at, condition, pickup_lat, pickup_lon, destination_hospital_id) "
                     "VALUES('C-TEST01', ?, 'other', 19.0096, 72.842, ?)", (hs.now_iso(), a))
    hs.apply(conn, "C-TEST01", a, "hold_sent"); hs.apply(conn, "C-TEST01", a, "accepted")
    yield conn, a
    conn.close()


def test_update_changes_condition_and_reaches_the_hospital_card(env):
    import crew
    conn, a = env
    t = datetime(2026, 12, 13, 9, 0, tzinfo=timezone.utc)
    m = crew.record_update(conn, "C-TEST01", "stroke", "worse", t)
    assert (m["hospital_id"], m["previous_condition"], m["condition_changed"]) == (a, "other", True)
    assert conn.execute("SELECT condition FROM cases WHERE case_token = 'C-TEST01'").fetchone()[0] == "stroke"
    [c] = eta.incoming(conn, a)
    assert c["condition"] == "stroke" and c["crew_update"]["trend"] == "worse" and c["crew_update"]["at"] == t.isoformat()
    assert crew.record_update(conn, "C-NONE00", "stroke", "same") is None


def test_endpoint_refuses_unknown_values():
    from fastapi.testclient import TestClient
    r = TestClient(app_module.app).post("/api/cases/C-NONE00/update", json={"condition": "flu", "trend": "worse"})
    assert r.status_code == 422
