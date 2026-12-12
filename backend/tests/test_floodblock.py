import floodblock as fb
import routing

HINDMATA = {"spot_id": "hindmata", "name": "Hindmata (Dadar East / Parel)", "lat": 19.009618, "lon": 72.842035}


def test_only_flood_risk_and_severe_block():
    spots = [{**HINDMATA, "level": "flood_risk", "mm_per_h": 31.0},
             {"spot_id": "milan_subway", "name": "Milan Subway", "lat": 19.08, "lon": 72.84, "level": "low", "mm_per_h": 2.0},
             {"spot_id": "x", "name": "X", "lat": 19.0, "lon": 72.8, "level": "unknown", "mm_per_h": None}]
    assert [a["spot_id"] for a in fb.active_areas(spots)] == ["hindmata"]


def test_custom_model_blocks_area():
    cm = fb.custom_model([{**HINDMATA, "level": "severe"}])
    assert cm["priority"] == [{"if": "in_flood_hindmata", "multiply_by": "0"}]
    ring = cm["areas"]["features"][0]["geometry"]["coordinates"][0]
    assert ring[0] == ring[-1] and len(ring) == 25
    assert fb.custom_model([]) is None


def test_crossed_detects_line_through_spot_only():
    through = [[72.842035, 19.000], [72.842035, 19.020]]
    beside = [[72.850, 19.000], [72.850, 19.020]]  # ~840 m east
    a = [{**HINDMATA, "level": "flood_risk"}]
    assert fb.crossed(through, a) == a and fb.crossed(beside, a) == []


def _flat(*_):
    return {"segment": {"speed_ratio": 1.0, "road_closure": False}, "stale": False, "error": None}


def test_reroutes_and_names_avoided_spot():
    through = {"time_s": 300, "distance_m": 2000, "coordinates": [[72.842035, 19.000], [72.842035, 19.020]]}
    around = {"time_s": 420, "distance_m": 2600, "coordinates": [[72.842035, 19.000], [72.85, 19.01], [72.842035, 19.020]]}
    calls = []

    def route(o, d, cm=None):
        calls.append(cm is not None)
        return around if cm else through
    out = routing.ranges_for((19.0, 72.842035), {"h": (19.02, 72.842035)}, _flat, route,
                             [{**HINDMATA, "level": "flood_risk"}])
    assert calls == [False, True]
    assert out["h"]["flood_avoided"] == ["Hindmata (Dadar East / Parel)"] and out["h"]["free_flow_min"] == 7.0


def test_no_rain_no_reroute_and_unavoidable_is_reported():
    through = {"time_s": 300, "distance_m": 2000, "coordinates": [[72.842035, 19.000], [72.842035, 19.020]]}
    calls = []

    def route(o, d, cm=None):
        calls.append(cm is not None)
        if cm:
            raise routing.RouteError("GraphHopper HTTP 400: Connection between locations not found")
        return through
    out = routing.ranges_for((19.0, 72.842035), {"h": (19.02, 72.842035)}, _flat, route, [])
    assert calls == [False] and out["h"]["flood_avoided"] == []
    calls.clear()
    out = routing.ranges_for((19.0, 72.842035), {"h": (19.02, 72.842035)}, _flat, route, [{**HINDMATA, "level": "severe"}])
    assert out["h"]["flood_not_avoided"] == ["Hindmata (Dadar East / Parel)"] and out["h"]["range_min"] == [5, 5]
