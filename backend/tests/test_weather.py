from datetime import datetime, timezone

import pytest

import weather

SPOTS = [{"spot_id": "hindmata", "name": "Hindmata", "lat": 19.009618, "lon": 72.842035},
         {"spot_id": "andheri_subway", "name": "Andheri Subway", "lat": 19.124205, "lon": 72.847254}]
NOW = datetime(2026, 12, 12, 12, 20, tzinfo=timezone.utc)


def _cell(values, lat=19.0158, lon=72.8698):
    # shape of a real Open-Meteo response (timezone GMT, hourly=precipitation, past_hours=2, forecast_hours=2)
    return {"latitude": lat, "longitude": lon, "elevation": 12.0, "utc_offset_seconds": 0, "timezone": "GMT",
            "hourly_units": {"time": "iso8601", "precipitation": "mm"},
            "hourly": {"time": ["2026-12-12T11:00", "2026-12-12T12:00", "2026-12-12T13:00", "2026-12-12T14:00"],
                       "precipitation": values}}


class FakeFetch:
    def __init__(self, payload=None, error=None):
        self.payload, self.error, self.calls = payload, error, 0

    def __call__(self, lats, lons):
        self.calls += 1
        if self.error:
            raise self.error
        return self.payload


class Clock:
    def __init__(self, t):
        self.t = t

    def __call__(self):
        return self.t


@pytest.mark.parametrize("mm,level", [(0.0, "low"), (24.9, "low"), (25.0, "flood_risk"), (49.9, "flood_risk"),
                                      (50.0, "severe"), (None, "unknown")])
def test_level_thresholds(mm, level):
    assert weather.level(mm) == level


def test_pick_hours_previous_and_in_progress():
    times = ["2026-12-12T11:00", "2026-12-12T12:00", "2026-12-12T13:00", "2026-12-12T14:00"]
    prev, cur = weather.pick_hours(times, [1.0, 2.0, 3.0, 4.0], NOW)
    # 12:00 = rain 11:00-12:00 (last complete hour); 13:00 = rain 12:00-13:00 (hour in progress at 12:20)
    assert prev == ("2026-12-12T12:00Z", 2.0) and cur == ("2026-12-12T13:00Z", 3.0)


def test_service_returns_mm_per_hour_per_spot_and_level_from_the_wetter_hour():
    fetch = FakeFetch([_cell([0.0, 30.0, 4.0, 0.0]), _cell([0.0, 0.0, 0.2, 0.0], lat=19.12, lon=72.85)])
    out = weather.RainService(SPOTS, fetch=fetch, clock=Clock(NOW)).get()
    h, a = out["spots"]
    assert (h["previous_hour_mm"], h["current_hour_mm"], h["mm_per_h"], h["level"]) == (30.0, 4.0, 30.0, "flood_risk")
    assert (a["mm_per_h"], a["level"]) == (0.2, "low")
    assert h["grid_cell"] == {"lat": 19.0158, "lon": 72.8698, "elevation_m": 12.0}
    assert out["provenance"]["id"] == "open_meteo" and out["provenance"]["fetched_at"] == NOW.isoformat()


def test_cache_holds_for_ten_minutes():
    fetch, clock = FakeFetch([_cell([0, 0, 0, 0]), _cell([0, 0, 0, 0])]), Clock(NOW)
    svc = weather.RainService(SPOTS, fetch=fetch, clock=clock)
    svc.get()
    clock.t = NOW.replace(minute=29)  # 9 min later
    assert svc.get()["cache_age_s"] == 540 and fetch.calls == 1
    clock.t = NOW.replace(minute=31)  # 11 min later
    svc.get()
    assert fetch.calls == 2


def test_failure_without_cache_gives_unknown_never_a_number():
    out = weather.RainService(SPOTS, fetch=FakeFetch(error=weather.FetchError("timeout")), clock=Clock(NOW)).get()
    assert all(s["mm_per_h"] is None and s["level"] == "unknown" for s in out["spots"])
    assert out["error"] == "timeout" and out["provenance"]["fetched_at"] is None


def test_failure_with_cache_keeps_last_values_marked_stale():
    fetch, clock = FakeFetch([_cell([0, 5.0, 0, 0]), _cell([0, 0, 0, 0])]), Clock(NOW)
    svc = weather.RainService(SPOTS, fetch=fetch, clock=clock)
    svc.get()
    fetch.error, clock.t = weather.FetchError("HTTP 503"), NOW.replace(minute=45)
    out = svc.get()
    assert out["stale"] is True and out["error"] == "HTTP 503" and out["spots"][0]["mm_per_h"] == 5.0
    assert out["provenance"]["fetched_at"] == NOW.isoformat()


def test_missing_value_in_response_is_unknown():
    fetch = FakeFetch([_cell([0, None, None, 0]), _cell([0, 0, 0, 0])])
    h = weather.RainService(SPOTS, fetch=fetch, clock=Clock(NOW)).get()["spots"][0]
    assert h["mm_per_h"] is None and h["level"] == "unknown"


def test_endpoint_returns_every_flood_spot():
    from fastapi.testclient import TestClient

    from app import app, get_rain_service
    fetch = FakeFetch([_cell([0, 30.0, 4.0, 0]), _cell([0, 0, 0, 0])])
    app.dependency_overrides[get_rain_service] = lambda: weather.RainService(SPOTS, fetch=fetch, clock=Clock(NOW))
    try:
        body = TestClient(app).get("/api/flood-spots/rain").json()
    finally:
        app.dependency_overrides.clear()
    assert [s["spot_id"] for s in body["spots"]] == ["hindmata", "andheri_subway"]
    assert body["spots"][0]["level"] == "flood_risk" and body["provenance"]["licence"] == "CC BY 4.0"


def test_real_flood_spot_file_loads():
    spots = weather.load_spots()
    assert len(spots) >= 10 and all(-90 < s["lat"] < 90 and s["spot_id"] for s in spots)
