"""S5.4 tunnel ahead: GraphHopper tunnel spans, OSM tunnel match, dead-zone message to the hospital."""
from datetime import datetime, timezone

import pytest

import db
import deadzones
import eta
import handshake as hs
import routing


def test_spans_merge_adjacent_tunnel_segments_and_sum_their_time():
    # Shape of GraphHopper 11.1 path details (road_environment, time) — values are test input.
    d = {"road_environment": [[0, 13, "road"], [13, 20, "tunnel"], [20, 35, "tunnel"], [35, 40, "road"]],
         "time": [[0, 13, 30000], [13, 20, 50000], [20, 35, 70000], [35, 40, 9000]]}
    assert routing.tunnel_spans(d) == [{"from": 13, "to": 35, "time_s": 120.0}]
    assert routing.tunnel_spans({"road_environment": [[0, 3, "tunnel"]]}) == [{"from": 0, "to": 3, "time_s": None}]


def test_real_coastal_road_tunnel_is_matched_and_short_underpasses_are_skipped():
    data = deadzones.load()
    coastal = next(f for f in data["features"] if f["id"] == "t:way/1078682564")
    line = coastal["geometry"]["coordinates"][0]  # real OSM geometry
    route = {"coordinates": line, "tunnel_spans": [{"from": 0, "to": len(line) - 1, "time_s": 180.0}]}
    [t] = routing.tunnels_on(route)
    assert t["osm"]["name"] == "Mumbai Coastal Road" and t["length_m"] >= deadzones.WARN_MIN_M
    assert t["osm"]["signal"]["reports"][0]["finding"] == "no_signal_reported"
    short = {"coordinates": [[72.84, 19.0], [72.8401, 19.0]], "tunnel_spans": [{"from": 0, "to": 1, "time_s": 2.0}]}
    assert routing.tunnels_on(short) == []  # ~10 m: below WARN_MIN_M


@pytest.fixture
def env(tmp_path):
    conn = db.connect(tmp_path / "t.sqlite"); db.init_schema(conn); db.load_hospitals(conn)
    a = conn.execute("SELECT id FROM hospitals LIMIT 1").fetchone()[0]
    with conn:
        conn.execute("INSERT INTO cases(case_token, created_at, condition, pickup_lat, pickup_lon, destination_hospital_id) "
                     "VALUES('C-TEST01', ?, 'stemi', 18.944, 72.8235, ?)", (hs.now_iso(), a))
    hs.apply(conn, "C-TEST01", a, "hold_sent"); hs.apply(conn, "C-TEST01", a, "accepted")
    yield conn, a
    conn.close()


def test_dead_zone_tells_the_hospital_when_the_ambulance_is_back(env):
    conn, a = env
    t = datetime(2026, 12, 13, 9, 0, tzinfo=timezone.utc)
    m = eta.record_dead_zone(conn, "C-TEST01", {"tunnel_id": "t:way/1078682564", "name": "Mumbai Coastal Road", "length_m": 2900,
                                                "entry_in_s": 40, "time_in_s": 180}, t)
    assert m["hospital_id"] == a and m["expected_back_at"] == "2026-12-13T09:03:40+00:00"
    [c] = eta.incoming(conn, a, t.replace(minute=2))
    assert c["dead_zone"]["name"] == "Mumbai Coastal Road"
    [c] = eta.incoming(conn, a, t.replace(minute=5))  # back in signal: no longer shown
    assert c["dead_zone"] is None
    assert eta.record_dead_zone(conn, "C-NONE00", {"length_m": 300}, t) is None
