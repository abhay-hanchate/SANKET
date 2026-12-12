"""S3.4 flood avoidance: flood spots at or above the flood-risk level become blocked areas in GraphHopper.

Rule (BUILD_SECTIONS.md 1.2): live rain >= 25 mm/h at a spot ("flood_risk" or "severe" from backend/weather.py)
-> routes avoid that spot. The blocked area is a circle of BLOCK_RADIUS_M around the spot's point.

BLOCK_RADIUS_M is a stated design setting, not a measurement: the spots are junctions/underpasses located on
OSM objects a few tens of metres apart (members_extent_m <= ~60 m), and 150 m covers the junction and its
approaches. It is shown on screen. GraphHopper applies it per request through a custom_model
(priority x0 inside the area), which works with our hybrid/LM setup (scripts/route_smoke_test.py check 3).
"""
import math

BLOCK_RADIUS_M = 150
BLOCKING_LEVELS = ("flood_risk", "severe")
_SIDES = 24


def active_areas(spots: list[dict]) -> list[dict]:
    return [{"spot_id": s["spot_id"], "name": s["name"], "lat": s["lat"], "lon": s["lon"],
             "mm_per_h": s.get("mm_per_h"), "level": s["level"]}
            for s in spots if s.get("level") in BLOCKING_LEVELS]


def _circle(lat: float, lon: float, r_m: float) -> list[list[float]]:
    dlat = r_m / 111_320
    dlon = r_m / (111_320 * math.cos(math.radians(lat)))
    ring = [[lon + dlon * math.cos(2 * math.pi * i / _SIDES), lat + dlat * math.sin(2 * math.pi * i / _SIDES)]
            for i in range(_SIDES)]
    return ring + [ring[0]]


def custom_model(areas: list[dict], r_m: float = BLOCK_RADIUS_M) -> dict | None:
    if not areas:
        return None
    feats = [{"type": "Feature", "id": f"flood_{a['spot_id']}", "properties": {},
              "geometry": {"type": "Polygon", "coordinates": [_circle(a["lat"], a["lon"], r_m)]}} for a in areas]
    return {"priority": [{"if": f"in_flood_{a['spot_id']}", "multiply_by": "0"} for a in areas],
            "areas": {"type": "FeatureCollection", "features": feats}}


def _dist_point_segment_m(p, a, b) -> float:
    """Metres from point p to segment a-b; all (lon, lat); local flat projection (fine at <20 km)."""
    k = 111_320 * math.cos(math.radians(p[1]))
    px, py = 0.0, 0.0
    ax, ay = (a[0] - p[0]) * k, (a[1] - p[1]) * 111_320
    bx, by = (b[0] - p[0]) * k, (b[1] - p[1]) * 111_320
    dx, dy = bx - ax, by - ay
    L2 = dx * dx + dy * dy
    t = 0.0 if L2 == 0 else max(0.0, min(1.0, ((px - ax) * dx + (py - ay) * dy) / L2))
    return math.hypot(ax + t * dx - px, ay + t * dy - py)


def crossed(coords: list[list[float]], areas: list[dict], r_m: float = BLOCK_RADIUS_M) -> list[dict]:
    """Areas the route line passes through."""
    hit = []
    for a in areas:
        p = (a["lon"], a["lat"])
        if any(_dist_point_segment_m(p, coords[i], coords[i + 1]) <= r_m for i in range(len(coords) - 1)):
            hit.append(a)
    return hit
