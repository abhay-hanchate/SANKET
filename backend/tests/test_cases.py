from fastapi.testclient import TestClient

import app as app_module
import cases
import db


def _db(tmp_path):
    p = tmp_path / "t.sqlite"
    conn = db.connect(p)
    db.init_schema(conn)
    conn.close()
    return p


def test_empty_until_cases_exist(tmp_path):
    out = cases.CaseService(_db(tmp_path)).active()
    assert out["cases"] == []
    assert out["provenance"]["kind"] == "live"


def test_lists_only_open_cases_newest_first_with_hospital_names(tmp_path):
    p = _db(tmp_path)
    conn = db.connect(p)
    with conn:
        conn.execute("""INSERT INTO hospitals(id, name, lat, lon, location_from, names_seen, sources, loaded_at)
                        VALUES('h:1', 'A Hospital', 19.0, 72.8, 'https://www.openstreetmap.org/node/1', '[]', '[]', 'x')""")
        conn.execute("INSERT INTO cases(case_token, created_at, status, destination_hospital_id) VALUES('T1', '2026-12-12T10:00:00+00:00', 'open', 'h:1')")
        conn.execute("INSERT INTO cases(case_token, created_at, status) VALUES('T2', '2026-12-12T11:00:00+00:00', 'open')")
        conn.execute("INSERT INTO cases(case_token, created_at, status) VALUES('T3', '2026-12-12T12:00:00+00:00', 'closed')")
    conn.close()
    rows = cases.CaseService(p).active()["cases"]
    assert [r["case_token"] for r in rows] == ["T2", "T1"]
    assert rows[1]["destination_name"] == "A Hospital"
    assert rows[0]["destination_name"] is None and rows[0]["condition"] is None  # shown as unknown
    assert "name" not in rows[0]  # no patient name field exists


def test_route(tmp_path):
    p = _db(tmp_path)
    app_module.app.dependency_overrides[app_module.get_case_service] = lambda: cases.CaseService(p)
    try:
        assert TestClient(app_module.app).get("/api/cases/active").json()["cases"] == []
    finally:
        app_module.app.dependency_overrides.clear()
