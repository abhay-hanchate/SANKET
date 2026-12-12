from fastapi.testclient import TestClient

import app as app_module
import cases
import db
import ranking


def c(hid, gate, rng, ff=None):
    return {"hospital_id": hid, "name": hid, "gate": gate, "confirmed": [], "missing": [] if gate == "confirmed" else ["ct_scan"],
            "route": {"range_min": rng, "free_flow_min": ff if ff is not None else (rng[0] if rng else None)}}


# Ranges from the live S3.3 stroke run at Hindmata (2026-12-12); Tata's capability unconfirmed.
def base():
    return {"condition": "stroke", "confirmed": [c("bombay", "confirmed", [9, 14]), c("hinduja", "confirmed", [4, 7]),
                                                c("nodata", "confirmed", None, 5.0)],
            "unconfirmed": [c("tata", "unconfirmed", [1, 2])]}


def test_tier_then_slow_end_unknown_last():
    out = ranking.rank(base(), set())
    assert [x["hospital_id"] for x in out["ranked"]] == ["hinduja", "bombay", "nodata", "tata"]
    assert [x["tier"] for x in out["ranked"]] == [2, 2, 2, 3]
    assert [x["hospital_id"] for x in out["top"]] == ["hinduja", "bombay", "nodata"]
    assert out["top"][0]["reason"]["fastest_in_tier"] and not out["top"][1]["reason"]["fastest_in_tier"]


def test_accepted_is_t1_even_if_slower():
    out = ranking.rank(base(), {"bombay"})
    assert out["ranked"][0]["hospital_id"] == "bombay" and out["ranked"][0]["tier"] == 1


def test_bypass_check_text_data_with_sourced_threshold():
    b = ranking.rank(base(), set())["bypass"]
    assert b["nearest_id"] == "tata" and b["extra_min"] == 5 and b["within_threshold"] is True
    assert b["threshold"]["minutes"] == 43 and "JAHA" in b["threshold"]["source"]
    other = base() | {"condition": "burns"}
    assert ranking.rank(other, set())["bypass"]["threshold"] is None


def test_no_bypass_when_recommended_is_nearest():
    out = {"condition": "stroke", "confirmed": [c("a", "confirmed", [3, 4])], "unconfirmed": [c("b", "unconfirmed", [5, 9])]}
    assert ranking.rank(out, set())["bypass"] is None


def test_destination_override_logged(tmp_path):
    p = tmp_path / "t.sqlite"
    conn = db.connect(p); db.init_schema(conn); db.load_hospitals(conn)
    a, b = [r[0] for r in conn.execute("SELECT id FROM hospitals LIMIT 2")]
    conn.close()
    app_module.app.dependency_overrides[app_module.get_case_service] = lambda: cases.CaseService(p)
    try:
        cl = TestClient(app_module.app)
        tok = cl.post("/api/cases", json={"condition": "stroke", "pickup_lat": 19.0096, "pickup_lon": 72.842}).json()["case_token"]
        r = cl.post(f"/api/cases/{tok}/destination", json={"hospital_id": b, "recommended_id": a})
        assert r.status_code == 200 and r.json()["override"] is True
        assert cl.post(f"/api/cases/{tok}/destination", json={"hospital_id": "nope"}).status_code == 422
        assert cl.post("/api/cases/C-NONE00/destination", json={"hospital_id": a}).status_code == 404
    finally:
        app_module.app.dependency_overrides.clear()
    conn = db.connect(p)
    assert conn.execute("SELECT destination_hospital_id FROM cases WHERE case_token=?", (tok,)).fetchone()[0] == b
    ev = conn.execute("SELECT payload FROM events WHERE type='destination_chosen'").fetchone()[0]
    assert '"override": true' in ev
