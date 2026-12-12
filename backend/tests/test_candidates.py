"""S3.2 tests on the REAL hospital list (data/derived/hospitals.geojson) loaded into a temporary database."""
import json

import pytest
from fastapi.testclient import TestClient

import app as app_module
import candidates as cd
import db


@pytest.fixture(scope="module")
def conn(tmp_path_factory):
    p = tmp_path_factory.mktemp("cand") / "t.sqlite"
    c = db.connect(p)
    db.init_schema(c)
    db.load_hospitals(c)  # real file
    yield c
    c.close()


def _coords(conn, name_start):
    r = conn.execute("SELECT id, lat, lon FROM hospitals WHERE name LIKE ?", (name_start + "%",)).fetchone()
    assert r, name_start
    return r["id"], r["lat"], r["lon"]


def test_stemi_from_nanavati_puts_nanavati_first_confirmed(conn):
    hid, lat, lon = _coords(conn, "Nanavati Max")
    out = cd.shortlist(conn, "stemi", lat, lon)
    assert out["confirmed"][0].hospital_id == hid and out["confirmed"][0].straight_line_m < 50
    assert all("cath_lab" in c.confirmed for c in out["confirmed"])


def test_stroke_confirmed_only_with_ct_and_thrombolysis(conn):
    _, lat, lon = _coords(conn, "P D Hinduja")
    out = cd.shortlist(conn, "stroke", lat, lon, each=50)
    names = {c.name.split(" ")[0] for c in out["confirmed"]}
    assert out["counts"]["confirmed"] == 4
    assert names == {"P", "Kokilaben", "Bombay", "Sir"}  # Hinduja, Kokilaben, Bombay Hospital, Reliance
    # Nanavati has thrombolysis but no CT source: kept as unconfirmed with the gap named, never hidden
    out_n = cd.shortlist(conn, "stroke", *_coords(conn, "Nanavati Max")[1:])
    first_unconf = out_n["unconfirmed"][0]
    assert first_unconf.name.startswith("Nanavati") and first_unconf.missing == ["ct_scan"]


def test_obstetric_needs_all_three_and_states_the_ot_substitute(conn):
    _, lat, lon = _coords(conn, "Lokmanya Tilak")
    out = cd.shortlist(conn, "obstetric", lat, lon)
    assert [c.name[:14] for c in out["confirmed"]] == ["Lokmanya Tilak"]
    assert "OT" in out["requirement_note"]


def test_stabilise_first_uses_emergency_and_everyone_is_kept(conn):
    _, lat, lon = _coords(conn, "Dr R N Cooper")
    out = cd.shortlist(conn, "cardiac_arrest", lat, lon)
    assert out["stabilise_first"] is True and out["required"] == ["emergency_24x7"]
    assert out["counts"]["confirmed"] + out["counts"]["unconfirmed"] == 1570  # nobody hidden by the gate


def test_declined_hospital_is_excluded(conn):
    hid, lat, lon = _coords(conn, "Nanavati Max")
    out = cd.shortlist(conn, "stemi", lat, lon, exclude={hid})
    assert hid not in {c.hospital_id for c in out["confirmed"] + out["unconfirmed"]}
    assert out["excluded"] == [hid]


def test_time_limit_uses_slow_end_and_keeps_unknown():
    mk = lambda i: cd.Candidate(i, i, 19.0, 72.8, "confirmed", ["cath_lab"], ["cath_lab"], [], 1000)
    kept, over = cd.apply_time_limit([mk("a"), mk("b"), mk("c")], {"a": (40, 60), "b": (45, 61), "c": None})
    assert [c.hospital_id for c in kept] == ["a", "c"] and [c.hospital_id for c in over] == ["b"]
    assert kept[1].within_limit is None and "drive_time_unknown" in kept[1].notes


def test_case_endpoint(tmp_path):
    p = tmp_path / "t.sqlite"
    c = db.connect(p)
    db.init_schema(c)
    db.load_hospitals(c)
    hid, lat, lon = _coords(c, "Nanavati Max")
    with c:
        c.execute("INSERT INTO cases(case_token, created_at, condition, pickup_lat, pickup_lon) VALUES('C-AAAAAA','x','stemi',?,?)", (lat, lon))
        c.execute("INSERT INTO cases(case_token, created_at, condition) VALUES('C-BBBBBB','x','stemi')")
        c.execute("INSERT INTO events(case_token, hospital_id, type, actor, created_at) VALUES('C-AAAAAA', ?, 'declined', 'hospital_screen', 'x')", (hid,))
    c.close()
    app_module.app.dependency_overrides[app_module.get_candidate_service] = lambda: cd.CandidateService(p)
    try:
        cl = TestClient(app_module.app)
        r = cl.get("/api/cases/C-AAAAAA/candidates").json()
        assert r["excluded"] == [hid] and r["confirmed"][0]["hospital_id"] != hid
        assert cl.get("/api/cases/C-BBBBBB/candidates").json()["error"] == "pickup_unknown"
        assert cl.get("/api/cases/C-ZZZZZZ/candidates").status_code == 404
    finally:
        app_module.app.dependency_overrides.clear()
    json.dumps(r)  # serialisable
