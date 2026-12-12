"""S1.10 live traffic speed from the TomTom Traffic Flow API (flowSegmentData), 2-minute cache.

    GET https://api.tomtom.com/traffic/services/4/flowSegmentData/absolute/10/json?point=lat,lon&unit=KMPH&key=...

For a point, TomTom returns the road segment closest to it with currentSpeed and freeFlowSpeed
(km/h), travel times (s), confidence (0-1), roadClosure and the segment geometry. We add
speed_ratio = currentSpeed / freeFlowSpeed (computed), used in S3 to scale GraphHopper's
free-flow drive times.

The key lives in backend/.env (Settings.tomtom_api_key, a SecretStr). It is never returned,
printed or logged:
  - it is sent only as a query parameter inside this module;
  - the "httpx" logger, which logs every request URL at INFO, is raised to WARNING;
  - any error text is passed through _redact() before it is returned.
Failure: the last values for that point are returned marked stale, else segment = null.
"""
import logging
import threading
from collections import OrderedDict
from datetime import datetime, timedelta, timezone
from typing import Callable

import httpx
from pydantic import SecretStr

API_URL = "https://api.tomtom.com/traffic/services/4/flowSegmentData/absolute/10/json"
TTL = timedelta(minutes=2)
MAX_POINTS = 2000  # cache size bound (oldest dropped first)
ERRORS = {400: "bad request", 403: "TomTom refused the key", 429: "TomTom rate limit reached",
          500: "TomTom server error", 503: "TomTom unavailable"}

logging.getLogger("httpx").setLevel(logging.WARNING)
logging.getLogger("httpcore").setLevel(logging.WARNING)


class TrafficService:
    def __init__(self, api_key: SecretStr | None, client: httpx.Client | None = None,
                 clock: Callable[[], datetime] = lambda: datetime.now(timezone.utc)):
        self._key = api_key
        self._client = client or httpx.Client(timeout=10.0)
        self._clock = clock
        self._cache: OrderedDict[tuple[float, float], tuple[datetime, dict]] = OrderedDict()
        self._lock = threading.Lock()

    def __repr__(self) -> str:
        return f"TrafficService(key_configured={self._key is not None}, cached_points={len(self._cache)})"

    def _redact(self, text: str) -> str:
        k = self._key.get_secret_value() if self._key else ""
        return text.replace(k, "***") if k else text

    @staticmethod
    def _provenance(fetched_at: datetime | None) -> dict:
        return {"id": "tomtom_flow", "name": "TomTom Traffic Flow API (flowSegmentData)", "kind": "live",
                "url": "https://developer.tomtom.com/traffic-api/documentation/traffic-flow/flow-segment-data",
                "licence": "TomTom API terms (evaluation key)",
                "fetched_at": fetched_at.isoformat() if fetched_at else None,
                "notes": ["Speeds are for the TomTom road segment nearest the point",
                          "speed_ratio = currentSpeed / freeFlowSpeed is computed by Goldline"]}

    @staticmethod
    def _parse(body: dict) -> dict:
        f = body["flowSegmentData"]
        cur, free = f.get("currentSpeed"), f.get("freeFlowSpeed")
        return {
            "frc": f.get("frc"),
            "current_speed_kmh": cur, "free_flow_speed_kmh": free,
            "current_travel_time_s": f.get("currentTravelTime"), "free_flow_travel_time_s": f.get("freeFlowTravelTime"),
            "confidence": f.get("confidence"), "road_closure": f.get("roadClosure"),
            "speed_ratio": round(cur / free, 3) if cur is not None and free else None,
            "coordinates": [[c["longitude"], c["latitude"]] for c in f.get("coordinates", {}).get("coordinate", [])],
        }

    def _fetch(self, lat: float, lon: float) -> dict:
        r = self._client.get(API_URL, params={"point": f"{lat:.6f},{lon:.6f}", "unit": "KMPH",
                                              "key": self._key.get_secret_value()})
        if r.status_code != 200:
            raise RuntimeError(f"{ERRORS.get(r.status_code, 'TomTom error')} (HTTP {r.status_code})")
        return self._parse(r.json())

    def get(self, lat: float, lon: float) -> dict:
        point = (round(lat, 5), round(lon, 5))  # ~1 m: same point -> same cache entry
        # the network call happens outside the lock so several route samples can be fetched in parallel
        with self._lock:
            now = self._clock()
            hit = self._cache.get(point)
            need = self._key is not None and (hit is None or now - hit[0] >= TTL)
        error = None
        if self._key is None:
            error = "TomTom key not configured"
        elif need:
            try:
                fresh = self._fetch(lat, lon)
                with self._lock:
                    self._cache[point] = (now, fresh)
                    self._cache.move_to_end(point)
                    while len(self._cache) > MAX_POINTS:
                        self._cache.popitem(last=False)
            except (httpx.HTTPError, RuntimeError, KeyError, TypeError, ValueError) as e:
                error = self._redact(str(e) or type(e).__name__)
        with self._lock:
            hit = self._cache.get(point)
        fetched_at, segment = hit if hit else (None, None)
        return {
            "point": {"lat": lat, "lon": lon},
            "segment": segment,
            "cache_age_s": int((now - fetched_at).total_seconds()) if fetched_at else None,
            "stale": error is not None and fetched_at is not None,
            "error": error,
            "provenance": self._provenance(fetched_at),
        }
