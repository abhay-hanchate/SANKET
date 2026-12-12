import json

import pytest
from fastapi.testclient import TestClient

import app as app_module
import db
import hospitals


def _fc():
    return {"type": "FeatureCollection", "provenance": {"built_at": "2026-12-12T13:21:39+00:00"}, "features": [
        {"type": "Feature", "id": "h:osm:node/1", "geometry": {"type": "Point", "coordinates": [72.84, 19.09]},
         "properties": {"name": "A Hospital", "location_from": "https://www.openstreetmap.org/node/1",
                        "names_seen": ["A Hospital"],
                        "sources": [{"source": "osm", "ref": "node/1", "url": "https://www.openstreetmap.org/node/1",
                                     "name": "A Hospital", "tags": {"addr:full": "S V Road", "phone": "+91 22 1"}}],
                        "curated_key": "a", "same_as": [],
                        "capabilities": {"cath_lab": {"source_url": "https://a.example/cath", "evidence_quote": "cath lab",
                                                      "checked_on": "2026-12-12", "note": "", "machine_check": "verified",
                                                      "machine_checked_at": "2026-12-12T13:20:36+00:00"}}}},
        {"type": "Feature", "id": "h:la:2", "geometry": {"type": "Point", "coordinates": [72.9, 19.2]},
         "properties": {"name": "B Hospital", "location_from": "https://la.example/2", "names_seen": ["B"],
                        "sources": [{"source": "living_atlas", "ref": "objectid/2", "url": "https://la.example/2",
                                     "name": "B", "address": "Station Rd", "locality": "Mira Road",
                                     "landline_number": "022-1"}]}}]}


@pytest.fixture
def dbpath(tmp_path):
    f = tmp_path / "hospitals.geojson"
    f.write_text(json.dumps(_fc()), encoding="utf-8")
    p = tmp_path / "t.sqlite"
    conn = db.connect(p)
    db.init_schema(conn)
    db.load_hospitals(conn, f)
    conn.close()
    return p


def test_collection_marks_unknown_as_no_caps(dbpath):
    fc = hospitals.HospitalService(dbpath).collection()
    by = {f["id"]: f["properties"] for f in fc["features"]}
    assert by["h:osm:node/1"]["capabilities"] == "cath_lab" and by["h:osm:node/1"]["n_caps"] == 1
    assert by["h:la:2"]["capabilities"] == "" and by["h:la:2"]["n_caps"] == 0
    assert fc["provenance"]["built_at"] == "2026-12-12T13:21:39+00:00"
    assert fc["provenance"]["sources"] == ["living_atlas", "osm"]


def test_detail_keeps_capability_source(dbpath):
    d = hospitals.HospitalService(dbpath).get("h:osm:node/1")
    assert d["capabilities"][0]["source_url"] == "https://a.example/cath"
    assert d["capabilities"][0]["evidence_quote"] == "cath lab"
    assert d["sources"][0]["address"] == "S V Road" and d["sources"][0]["phone"] == "+91 22 1"
    la = hospitals.HospitalService(dbpath).get("h:la:2")
    assert la["capabilities"] == []
    assert la["sources"][0]["address"] == "Station Rd, Mira Road" and la["sources"][0]["phone"] == "022-1"


def test_api_routes(dbpath):
    app_module.app.dependency_overrides[app_module.get_hospital_service] = lambda: hospitals.HospitalService(dbpath)
    try:
        c = TestClient(app_module.app)
        assert len(c.get("/api/hospitals").json()["features"]) == 2
        assert c.get("/api/hospitals/h:osm:node/1").json()["name"] == "A Hospital"
        assert c.get("/api/hospitals/nope").status_code == 404
    finally:
        app_module.app.dependency_overrides.clear()


def test_source_provenance_from_real_file():
    ps = {p["id"]: p for p in hospitals.source_provenance()}
    assert ps["osm"]["licence"].startswith("ODbL") and ps["osm"]["fetched_at"]
    assert ps["living_atlas"]["licence"] is None  # the directory states no licence: stays unknown
    assert ps["curated"]["fetched_at"]
