import json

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


def _client(p):
    app_module.app.dependency_overrides[app_module.get_case_service] = lambda: cases.CaseService(p)
    return TestClient(app_module.app)


def test_create_case_returns_token_and_appears_in_active_list(tmp_path):
    p = _db(tmp_path)
    try:
        c = _client(p)
        r = c.post("/api/cases", json={"condition": "stemi", "age_band": "60_plus", "sex": "male",
                                       "vitals": {"heart_rate": 112, "systolic_bp": 92}})
        assert r.status_code == 201
        token = r.json()["case_token"]
        assert token.startswith("C-") and len(token) == 8
        active = c.get("/api/cases/active").json()["cases"]
        assert [a["case_token"] for a in active] == [token]
        assert active[0]["condition"] == "stemi"
    finally:
        app_module.app.dependency_overrides.clear()
    conn = db.connect(p)
    ev = conn.execute("SELECT type, actor FROM events WHERE case_token = ?", (token,)).fetchall()
    vit = conn.execute("SELECT vitals FROM cases WHERE case_token = ?", (token,)).fetchone()[0]
    conn.close()
    assert [tuple(e) for e in ev] == [("case_created", "dispatcher")]
    assert json.loads(vit) == {"heart_rate": 112, "systolic_bp": 92}  # unmeasured vitals are not stored as numbers


def test_create_case_rejects_names_typos_and_unknown_conditions(tmp_path):
    p = _db(tmp_path)
    try:
        c = _client(p)
        assert c.post("/api/cases", json={"condition": "stroke", "name": "Ravi"}).status_code == 422
        assert c.post("/api/cases", json={"condition": "stroke", "vitals": {"spo2": 190}}).status_code == 422
        assert c.post("/api/cases", json={"condition": "headache"}).status_code == 422
        assert c.post("/api/cases", json={"condition": "other"}).status_code == 201  # everything else optional
    finally:
        app_module.app.dependency_overrides.clear()


def test_tokens_use_readable_alphabet():
    for _ in range(200):
        t = cases.new_token()
        assert not set(t[2:]) & set("ILOU")
