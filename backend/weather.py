"""S1.9 live rain at each flood spot, from the Open-Meteo Forecast API (no key; CC BY 4.0).

One request covers all spots (comma-separated coordinates -> list of results). Results are cached
for 10 minutes. `hourly=precipitation` is the sum over the PRECEDING hour in mm, i.e. mm/h.
Over India Open-Meteo has hourly model data (15-minutely is native only for Europe/North America),
so hourly is used and not extrapolated.

Per spot we return:
  previous_hour_mm   rain in the last complete hour (ending at the last full hour)
  current_hour_mm    rain in the hour in progress (ending at the next full hour; model forecast)
  mm_per_h           the wetter of the two: standing water from the last hour still matters for
                     an ambulance, and the hour in progress is what it will drive into
  level              BUILD_SECTIONS.md 1.2: < 25 low, >= 25 flood_risk (avoid), >= 50 severe
  grid_cell          the model grid cell used (can be a few km from the spot)

Values are model output for a grid cell, not a rain gauge at the spot, and there is no tide data;
both are stated in the provenance. If Open-Meteo cannot be reached, the last good values are
returned marked stale, or every value is null / "unknown" if there are none. Never a made-up number.
"""
import json
import threading
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Callable

import httpx

ROOT = Path(__file__).resolve().parent.parent
FLOOD_SPOTS = ROOT / "data" / "derived" / "flood_spots.geojson"
API_URL = "https://api.open-meteo.com/v1/forecast"
TTL = timedelta(minutes=10)
FLOOD_RISK_MM_H = 25.0  # Mumbai storm drains designed for 25 mm/h at low tide (BUILD_SECTIONS.md 1.2)
SEVERE_MM_H = 50.0      # BMC BRIMSTOWAD upgrade standard (BUILD_SECTIONS.md 1.2)
THRESHOLD_SOURCES = [
    "https://india.mongabay.com/2019/07/why-the-city-that-never-stops-comes-to-a-standstill-when-it-rains/",
    "https://nidm.gov.in/journal/PDF/Journal/Journal20092/Journal20092b.pdf",
]


class FetchError(Exception):
    pass


def level(mm: float | None) -> str:
    if mm is None:
        return "unknown"
    if mm >= SEVERE_MM_H:
        return "severe"
    if mm >= FLOOD_RISK_MM_H:
        return "flood_risk"
    return "low"


def _utc(t: str) -> datetime:
    return datetime.fromisoformat(t).replace(tzinfo=timezone.utc)  # we request timezone=GMT


def pick_hours(times: list[str], values: list, now: datetime):
    """((end, mm) of the last complete hour, (end, mm) of the hour in progress). Each may be None."""
    prev = cur = None
    for t, v in zip(times, values):
        end = _utc(t)
        stamp = end.strftime("%Y-%m-%dT%H:%MZ")
        if end <= now:
            prev = (stamp, v)
        elif cur is None:
            cur = (stamp, v)
    return prev, cur


def fetch_open_meteo(lats: list[float], lons: list[float]) -> list[dict]:
    params = {"latitude": ",".join(f"{x:.6f}" for x in lats), "longitude": ",".join(f"{x:.6f}" for x in lons),
              "hourly": "precipitation", "past_hours": 2, "forecast_hours": 2, "timezone": "GMT"}
    try:
        r = httpx.get(API_URL, params=params, timeout=15.0)
    except httpx.HTTPError as e:
        raise FetchError(type(e).__name__) from e
    if r.status_code != 200:
        raise FetchError(f"HTTP {r.status_code}")
    data = r.json()
    return data if isinstance(data, list) else [data]  # one location -> a single object


def load_spots(path: Path = FLOOD_SPOTS) -> list[dict]:
    data = json.loads(path.read_text(encoding="utf-8"))
    # anchor + sources pass through so the map can show why each spot is a flood spot (S2.3)
    return [{"spot_id": f["properties"]["spot_id"], "name": f["properties"]["name"],
             "lon": f["geometry"]["coordinates"][0], "lat": f["geometry"]["coordinates"][1],
             "anchor": f["properties"].get("anchor"), "sources": f["properties"].get("sources", [])}
            for f in data["features"]]


class RainService:
    def __init__(self, spots: list[dict], fetch: Callable = fetch_open_meteo,
                 clock: Callable[[], datetime] = lambda: datetime.now(timezone.utc)):
        self.spots, self.fetch, self.clock = spots, fetch, clock
        self._cache: tuple[datetime, list[dict]] | None = None  # (fetched_at, per-spot results)
        self._lock = threading.Lock()

    def _provenance(self, fetched_at: datetime | None) -> dict:
        return {"id": "open_meteo", "name": "Open-Meteo Forecast API", "kind": "live",
                "url": "https://open-meteo.com/en/docs", "licence": "CC BY 4.0",
                "fetched_at": fetched_at.isoformat() if fetched_at else None,
                "notes": ["Model precipitation for the grid cell, not a rain gauge at the spot",
                          "Grid cells over Mumbai are about 7-8 km apart: spots in the same cell show the same value",
                          "No tide data: the threshold ignores tide timing"]}

    def _parse(self, cells: list[dict], now: datetime) -> list[dict]:
        if len(cells) != len(self.spots):
            raise FetchError(f"expected {len(self.spots)} locations, got {len(cells)}")
        out = []
        for spot, cell in zip(self.spots, cells):
            if cell.get("hourly_units", {}).get("precipitation") != "mm":
                raise FetchError("precipitation unit is not mm")
            prev, cur = pick_hours(cell["hourly"]["time"], cell["hourly"]["precipitation"], now)
            known = [v for v in (prev and prev[1], cur and cur[1]) if v is not None]
            mm = max(known) if known else None
            out.append({**spot,
                        "previous_hour_mm": prev[1] if prev else None, "previous_hour_ending": prev[0] if prev else None,
                        "current_hour_mm": cur[1] if cur else None, "current_hour_ending": cur[0] if cur else None,
                        "mm_per_h": mm, "level": level(mm),
                        "grid_cell": {"lat": cell.get("latitude"), "lon": cell.get("longitude"),
                                      "elevation_m": cell.get("elevation")}})
        return out

    def get(self) -> dict:
        with self._lock:
            now = self.clock()
            error = None
            if self._cache is None or now - self._cache[0] >= TTL:
                try:
                    cells = self.fetch([s["lat"] for s in self.spots], [s["lon"] for s in self.spots])
                    self._cache = (now, self._parse(cells, now))
                except (FetchError, KeyError, TypeError, ValueError) as e:
                    error = str(e) or type(e).__name__
            if self._cache is None:
                spots = [{**s, "previous_hour_mm": None, "previous_hour_ending": None, "current_hour_mm": None,
                          "current_hour_ending": None, "mm_per_h": None, "level": "unknown", "grid_cell": None}
                         for s in self.spots]
                fetched_at = None
            else:
                fetched_at, spots = self._cache
            return {
                "spots": spots,
                "thresholds_mm_per_h": {"flood_risk": FLOOD_RISK_MM_H, "severe": SEVERE_MM_H,
                                        "sources": THRESHOLD_SOURCES},
                "cache_age_s": int((now - fetched_at).total_seconds()) if fetched_at else None,
                "stale": error is not None and fetched_at is not None,
                "error": error,
                "provenance": self._provenance(fetched_at),
            }
