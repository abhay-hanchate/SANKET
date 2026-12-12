import pytest

import candidates as cd
import db
import routing

LINE = [[72.80, 19.00], [72.82, 19.00], [72.84, 19.00]]  # west-east line, ~4.2 km


def _t(ratio, closure=False, error=None):
    seg = None if ratio is None else {"speed_ratio": ratio, "current_speed_kmh": 20, "free_flow_speed_kmh": 30,
                                      "road_closure": closure}
    return {"segment": seg, "stale": False, "error": error}


def test_points_along_line():
    pts = routing.points_along(LINE)
    assert len(pts) == 3
    assert pts[1] == pytest.approx((19.00, 72.82), abs=1e-4)


def test_range_spans_slowest_and_fastest_sampled_roads():
    ratios = iter([0.5, 0.8, 1.0])
    r = routing.drive_range({"time_s": 600, "distance_m": 4200, "coordinates": LINE}, lambda la, lo: _t(next(ratios)))
    assert r["free_flow_min"] == 10.0 and r["range_min"] == [10, 20] and r["samples_used"] == 3


def test_no_traffic_means_unknown_range_not_free_flow():
    r = routing.drive_range({"time_s": 600, "distance_m": 4200, "coordinates": LINE},
                            lambda la, lo: _t(None, error="TomTom key not configured"))
    assert r["range_min"] is None and r["free_flow_min"] == 10.0
    assert r["traffic_errors"] == ["TomTom key not configured"]


def test_closure_is_reported_and_zero_ratio_ignored():
    ratios = iter([0.0, 0.5, 0.5])
    r = routing.drive_range({"time_s": 600, "distance_m": 4200, "coordinates": LINE},
                            lambda la, lo: _t(next(ratios), closure=True))
    assert r["road_closure_reported"] is True and r["range_min"] == [20, 20]


def test_with_ranges_applies_60_min_limit_on_real_shortlist(tmp_path):
    p = tmp_path / "t.sqlite"
    c = db.connect(p)
    db.init_schema(c)
    db.load_hospitals(c)
    with c:
        c.execute("INSERT INTO cases(case_token, created_at, condition, pickup_lat, pickup_lon) VALUES('C-AAAAAA','x','stroke',19.009618,72.842035)")
    c.close()
    far = {"Kokilaben"}

    def fake_route(o, d, cm=None):
        # free-flow time grows with straight-line distance; Kokilaben made slow to cross the limit
        km = cd.haversine_m(o[0], o[1], d[0], d[1]) / 1000
        return {"time_s": km * 120, "distance_m": km * 1300, "coordinates": [[o[1], o[0]], [d[1], d[0]]]}

    names = {}
    svc = cd.CandidateService(p)
    out = svc.get("C-AAAAAA")
    for g in out["confirmed"]:
        names[g["hospital_id"]] = g["name"]
    kok = next(h for h, n in names.items() if n.startswith("Kokilaben"))

    def traffic(la, lo):
        return _t(0.4)

    def route(o, d, cm=None):
        r = fake_route(o, d)
        if (d[0], d[1]) == next((x["lat"], x["lon"]) for x in out["confirmed"] if x["hospital_id"] == kok):
            r["time_s"] = 30 * 60  # 30 min free-flow / 0.4 = 75 min slow end
        return r

    res = svc.with_routes("C-AAAAAA", traffic, route)
    assert kok in {x["hospital_id"] for x in res["over_limit"]}
    assert all(x["route"]["range_min"][1] <= 60 for x in res["confirmed"])
    assert res["time_limit_min"] == 60 and far


def test_graphhopper_instructions_keep_language_neutral_fields():
    import httpx
    import routing
    # Shape copied from a live GraphHopper 11.1 /route answer, Hindmata -> Hinduja (2026-12-13).
    body = {"paths": [{"distance": 3600.3, "time": 222000, "points": {"coordinates": [[72.842, 19.0096], [72.84, 19.02], [72.838, 19.033]]},
                       "instructions": [
                           {"sign": 6, "street_name": "Tilak Road", "distance": 693.172, "interval": [0, 1], "exit_number": 1, "text": "At roundabout, take exit 1 onto Tilak Road"},
                           {"sign": 4, "street_name": "", "distance": 0.0, "interval": [2, 2], "text": "Arrive at destination"}]}]}
    seen = {}
    def handler(req):
        seen["body"] = req.content; return httpx.Response(200, json=body)
    r = routing.graphhopper_route((19.0096, 72.842), (19.033, 72.838), client=httpx.Client(transport=httpx.MockTransport(handler)))
    assert b'"instructions":true' in seen["body"].replace(b" ", b"")
    assert r["instructions"] == [
        {"sign": 6, "street_name": "Tilak Road", "distance_m": 693.172, "interval": [0, 1], "exit_number": 1},
        {"sign": 4, "street_name": None, "distance_m": 0.0, "interval": [2, 2], "exit_number": None}]
