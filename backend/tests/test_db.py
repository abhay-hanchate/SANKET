import json
import sqlite3

import pytest

import db

ROOT_GEOJSON = db.DEFAULT_HOSPITALS


def _geojson(tmp_path, features, built_at="2026-12-12T10:00:00+00:00"):
    p = tmp_path / "hospitals.geojson"
    p.write_text(json.dumps({"type": "FeatureCollection", "provenance": {"id": "hospitals", "built_at": built_at},
                             "features": features}), encoding="utf-8")
    return p


def _feature(fid, name="A Hospital", caps=None, key=None):
    props = {"name": name, "location_from": "https://www.openstreetmap.org/way/1", "names_seen": [name],
             "sources": [{"source": "osm", "ref": fid.split(":", 2)[2], "url": "https://www.openstreetmap.org/way/1"}]}
    if key:
        props |= {"curated_key": key, "same_as": [], "capabilities": caps or {}}
    return {"type": "Feature", "id": fid, "geometry": {"type": "Point", "coordinates": [72.84, 19.0]},
            "properties": props}


def _cap(url="https://example.org/kem"):
    return {"source_url": url, "evidence_quote": "two cardiac catheterization labs", "checked_on": "2026-12-12",
            "note": "", "machine_check": "verified", "machine_checked_at": "2026-12-12T10:00:00+00:00"}


@pytest.fixture
def conn(tmp_path):
    c = db.connect(tmp_path / "t.sqlite")
    db.init_schema(c)
    yield c
    c.close()


def test_schema_has_the_five_tables(conn):
    names = {r[0] for r in conn.execute("SELECT name FROM sqlite_master WHERE type='table'")}
    assert {"hospitals", "hospital_capabilities", "cases", "events", "sms_log"} <= names


def test_foreign_keys_are_on(conn):
    assert conn.execute("PRAGMA foreign_keys").fetchone()[0] == 1


def test_load_counts_match_file(conn, tmp_path):
    p = _geojson(tmp_path, [_feature("h:osm:way/1", key="kem", caps={"cath_lab": _cap(), "nicu": _cap()}),
                            _feature("h:osm:way/2")])
    counts = db.load_hospitals(conn, p)
    assert counts == {"hospitals": 2, "capabilities": 2, "removed_stale": 0}
    row = conn.execute("SELECT name, lat, lon, curated_key FROM hospitals WHERE id='h:osm:way/1'").fetchone()
    assert tuple(row) == ("A Hospital", 19.0, 72.84, "kem")


def test_reload_is_idempotent_and_drops_stale_hospitals(conn, tmp_path):
    db.load_hospitals(conn, _geojson(tmp_path, [_feature("h:osm:way/1"), _feature("h:osm:way/2")]))
    counts = db.load_hospitals(conn, _geojson(tmp_path, [_feature("h:osm:way/1")]))
    assert counts["hospitals"] == 1 and counts["removed_stale"] == 1
    assert conn.execute("SELECT COUNT(*) FROM hospitals").fetchone()[0] == 1


def test_stale_hospital_used_by_a_case_is_kept_and_reported(conn, tmp_path):
    db.load_hospitals(conn, _geojson(tmp_path, [_feature("h:osm:way/1"), _feature("h:osm:way/2")]))
    conn.execute("INSERT INTO cases(case_token, created_at, destination_hospital_id) VALUES('C1','2026-12-12T10:00:00Z','h:osm:way/2')")
    with pytest.raises(db.LoadError, match="h:osm:way/2"):
        db.load_hospitals(conn, _geojson(tmp_path, [_feature("h:osm:way/1")]))
    assert conn.execute("SELECT COUNT(*) FROM hospitals").fetchone()[0] == 2  # rolled back


def test_capability_without_source_is_refused(conn, tmp_path):
    bad = _cap(url="")
    with pytest.raises(db.LoadError, match="source"):
        db.load_hospitals(conn, _geojson(tmp_path, [_feature("h:osm:way/1", key="kem", caps={"cath_lab": bad})]))


def test_sms_log_only_takes_masked_phones_and_known_values(conn):
    ok = ("C1", "family", "98XXXXXX21", "hi", "text", "sms", "destination_set", "2026-12-12T10:00:00Z")
    conn.execute("INSERT INTO cases(case_token, created_at) VALUES('C1','2026-12-12T10:00:00Z')")
    sql = ("INSERT INTO sms_log(case_token, recipient_role, phone_masked, language, text, channel, trigger, created_at)"
           " VALUES(?,?,?,?,?,?,?,?)")
    conn.execute(sql, ok)
    assert conn.execute("SELECT status FROM sms_log").fetchone()[0] == "logged"
    for bad in [ok[:2] + ("9876543221",) + ok[3:],         # unmasked phone
                ok[:3] + ("fr",) + ok[4:],                  # language not en/hi/mr
                ok[:5] + ("email",) + ok[6:],               # channel
                ok[:1] + ("police",) + ok[2:]]:             # role
        with pytest.raises(sqlite3.IntegrityError):
            conn.execute(sql, bad)


def test_event_needs_an_existing_case(conn):
    with pytest.raises(sqlite3.IntegrityError):
        conn.execute("INSERT INTO events(case_token, type, actor, created_at) VALUES('NOPE','accepted','hospital_screen','2026-12-12T10:00:00Z')")


@pytest.mark.skipif(not ROOT_GEOJSON.exists(), reason="run scripts/build_hospitals.py first")
def test_real_hospital_file_loads_with_matching_counts(conn):
    data = json.loads(ROOT_GEOJSON.read_text(encoding="utf-8"))
    n_caps = sum(len(f["properties"].get("capabilities", {})) for f in data["features"])
    counts = db.load_hospitals(conn, ROOT_GEOJSON)
    assert counts["hospitals"] == len(data["features"]) and counts["capabilities"] == n_caps
    assert db.verify_counts(conn, ROOT_GEOJSON) == []
