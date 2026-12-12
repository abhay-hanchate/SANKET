import json
from datetime import datetime, timezone

import pytest

import db
import eta
import handshake as hs


@pytest.fixture
def env(tmp_path):
    conn = db.connect(tmp_path / "t.sqlite"); db.init_schema(conn); db.load_hospitals(conn)
    a = conn.execute("SELECT id FROM hospitals LIMIT 1").fetchone()[0]
    with conn:
        conn.execute("INSERT INTO cases(case_token, created_at, condition, pickup_lat, pickup_lon, destination_hospital_id) "
                     "VALUES('C-TEST01', ?, 'stroke', 19.0096, 72.842, ?)", (hs.now_iso(), a))
    yield conn, a
    conn.close()


def fixed(range_min):  # stands in for routing.ranges_for (test input)
    return lambda origin, dests: {h: {"range_min": range_min, "free_flow_min": range_min[0] if range_min else None, "error": None} for h in dests}


def test_no_eta_before_accept(env):
    conn, a = env
    hs.apply(conn, "C-TEST01", a, "hold_sent")
    assert eta.beat(conn, fixed([12, 15])) == []


def test_eta_logged_then_team_ready_once_at_10(env):
    conn, a = env
    hs.apply(conn, "C-TEST01", a, "hold_sent"); hs.apply(conn, "C-TEST01", a, "accepted")
    t = datetime(2026, 12, 13, 10, 0, tzinfo=timezone.utc)
    m = eta.beat(conn, fixed([12, 15]), t)
    assert [x["type"] for x in m] == ["eta"] and m[0]["basis"] == "pickup_to_hospital"
    m = eta.beat(conn, fixed([10, 13]), t)
    assert m[1] == {"type": "team_ready", "case_token": "C-TEST01", "hospital_id": a,
                    "checklist": ["stroke_code", "ct_on_hold"], "at": "2026-12-13T10:00:00+00:00"}
    assert [x["type"] for x in eta.beat(conn, fixed([8, 9]), t)] == ["eta"]  # checklist sent once
    inc = eta.incoming(conn, a)[0]
    assert inc["eta"]["range_min"] == [8, 9] and inc["team_ready"]["checklist"] == ["stroke_code", "ct_on_hold"]


def test_unknown_eta_never_triggers_and_unlisted_condition_has_no_items(env):
    conn, a = env
    with conn:
        conn.execute("UPDATE cases SET condition = 'burns'")
    hs.apply(conn, "C-TEST01", a, "hold_sent"); hs.apply(conn, "C-TEST01", a, "accepted")
    assert [x["type"] for x in eta.beat(conn, fixed(None))] == ["eta"]
    m = eta.beat(conn, fixed([3, 5]))
    assert m[1]["checklist"] == []
    p = json.loads(conn.execute("SELECT payload FROM events WHERE type='team_ready'").fetchone()[0])
    assert p == {"checklist": [], "eta_fast_min": 3}


def test_eta_uses_fresh_ambulance_position_and_falls_back_to_pickup_when_stale(env):
    conn, a = env
    hs.apply(conn, "C-TEST01", a, "hold_sent"); hs.apply(conn, "C-TEST01", a, "accepted")
    seen = []
    def ranges(origin, dests):  # records the origin it was asked for (test input)
        seen.append(origin); return fixed([8, 9])(origin, dests)
    t0 = datetime(2026, 12, 13, 10, 0, tzinfo=timezone.utc)
    eta.record_position(conn, "C-TEST01", 19.02, 72.845, 10.0, t0)
    m = eta.beat(conn, ranges, t0.replace(minute=2))
    assert seen[-1] == (19.02, 72.845) and m[0]["basis"] == "ambulance_position" and m[0]["position_at"] == t0.isoformat()
    m = eta.beat(conn, ranges, t0.replace(minute=4))  # 240 s old > 180 s
    assert seen[-1] == (19.0096, 72.842) and m[0]["basis"] == "pickup_to_hospital" and m[0]["position_at"] is None
