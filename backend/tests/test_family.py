from datetime import datetime, timezone

import pytest

import db
import eta
import family
import handshake as hs


@pytest.fixture
def env(tmp_path):
    conn = db.connect(tmp_path / "t.sqlite"); db.init_schema(conn); db.load_hospitals(conn)
    a = "h:osm:way/113716576"  # Hinduja, real record
    with conn:
        conn.execute("INSERT INTO cases(case_token, created_at, condition, age_band, sex, vitals, pickup_lat, pickup_lon, destination_hospital_id) "
                     "VALUES('C-FAM001', ?, 'stroke', '60_plus', 'female', '{\"spo2\": 91}', 19.0096, 72.842, ?)", (hs.now_iso(), a))
    yield conn, a
    conn.close()


def test_family_sees_hospital_answer_and_eta_but_never_the_diagnosis(env):
    conn, a = env
    hs.apply(conn, "C-FAM001", a, "hold_sent"); hs.apply(conn, "C-FAM001", a, "accepted")
    eta.update(conn, eta.accepted_cases(conn)[0], lambda o, d: {h: {"range_min": [3, 5], "free_flow_min": 3.4, "error": None} for h in d},
               datetime(2026, 12, 13, 9, 0, tzinfo=timezone.utc))
    v = family.view(conn, "C-FAM001")
    assert v["hospital"]["name"].startswith("P D Hinduja") and v["answer"] == "confirmed"
    assert v["eta"]["range_min"] == [3, 5] and v["eta"]["basis"] == "pickup_to_hospital"
    if v["hospital"]["address"]:
        assert v["hospital"]["address"]["source"]  # every shown value keeps its source
    text = repr(v).lower()
    for secret in ("stroke", "60_plus", "female", "spo2", "condition", "vitals"):
        assert secret not in text
    assert family.view(conn, "C-NONE00") is None
