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
        conn.execute("INSERT INTO cases(case_token, created_at, condition, pickup_lat, pickup_lon) VALUES('C-TEST01', ?, 'stroke', 19.0096, 72.842)",
                     (hs.now_iso(),))
    yield conn, a
    conn.close()


def fake(origin, dests, geometry=False):  # test input in place of live routing
    return {h: {"range_min": [4, 7], "error": None, "coordinates": [[origin[1], origin[0]], [d[1], d[0]]] if geometry else None}
            for h, d in dests.items()}


def test_no_destination_yet(env):
    conn, _ = env
    v = app_module.drive_view(conn, "C-TEST01", None, None, fake)
    assert v["destination"] is None and v["route"] is None


def test_pickup_basis_then_device_basis_and_chip(env):
    conn, a = env
    with conn:
        conn.execute("UPDATE cases SET destination_hospital_id = ?", (a,))
    hs.apply(conn, "C-TEST01", a, "hold_sent")
    v = app_module.drive_view(conn, "C-TEST01", None, None, fake)
    assert v["origin"]["basis"] == "pickup" and v["hold"]["chip"] == "waiting" and v["route"]["range_min"] == [4, 7]
    hs.apply(conn, "C-TEST01", a, "accepted")
    v = app_module.drive_view(conn, "C-TEST01", 19.02, 72.85, fake)
    assert v["origin"] == {"lat": 19.02, "lon": 72.85, "basis": "device"} and v["hold"]["chip"] == "confirmed"
    assert v["route"]["coordinates"][0] == [72.85, 19.02]
    assert app_module.drive_view(conn, "C-NONE00", None, None, fake) is None


def test_device_position_is_recorded_for_the_eta_heartbeat(env):
    conn, a = env
    conn.execute("UPDATE cases SET destination_hospital_id = ? WHERE case_token = 'C-TEST01'", (a,)); conn.commit()
    app_module.drive_view(conn, "C-TEST01", 19.02, 72.85, fake, accuracy_m=12.0)
    p = eta.latest_position(conn, "C-TEST01")
    assert (p["lat"], p["lon"], p["accuracy_m"], p["source"]) == (19.02, 72.85, 12.0, "device_geolocation")
    app_module.drive_view(conn, "C-TEST01", None, None, fake)  # no position: nothing new recorded
    assert conn.execute("SELECT COUNT(*) FROM events WHERE type = 'driver_position'").fetchone()[0] == 1
