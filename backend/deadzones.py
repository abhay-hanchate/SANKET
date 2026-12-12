"""Road tunnels (possible GPS / mobile-signal loss) for the dispatcher map (S2.3).

Serves data/derived/deadzones.geojson as built by scripts/build_deadzones.py (S1.7). Each bore keeps
its OSM ways and any dated signal reports with source URL + quote; signal.current is "unknown"
unless a report says otherwise. Nothing is added here.
"""
import json
import math
from functools import lru_cache
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DEADZONES = ROOT / "data" / "derived" / "deadzones.geojson"
OSM_EXTRACT = ROOT / "data" / "sources" / "osm_extract.json"


@lru_cache
def load(path: Path = DEADZONES, osm_extract: Path = OSM_EXTRACT) -> dict:
    data = json.loads(path.read_bytes())
    prov = data.get("provenance", {})
    ex = json.loads(osm_extract.read_bytes()) if osm_extract.exists() else {}
    inputs = [{"id": "osm_tunnels", "name": "OpenStreetMap road tunnels (Geofabrik western-zone extract)", "kind": "real",
               "url": "https://www.openstreetmap.org/copyright",
               "fetched_at": ex.get("download", {}).get("downloaded_at"),
               "licence": prov.get("inputs", {}).get("osm", {}).get("licence")}]
    if "curated" in prov.get("inputs", {}):
        inputs.append({"id": "tunnel_reports", "name": "Goldline tunnel signal reports (news, quoted)", "kind": "real",
                       "url": None, "fetched_at": prov["inputs"]["curated"].get("machine_checked_at"), "licence": None})
    for f in data["features"]:
        # flat copies for map filters/labels; the full records stay in the properties
        f["properties"]["id"] = f["id"]
        f["properties"]["n_reports"] = len(f["properties"].get("signal", {}).get("reports", []))
    return {"type": "FeatureCollection", "features": data["features"],
            "provenance": {"built_at": prov.get("built_at"), "rule": prov.get("rule"), "inputs": inputs}}


# ---- S5.4 tunnel ahead ----------------------------------------------------------------------
WARN_MIN_M = 200   # our choice: shorter tunnels (most are 20-60 m underpasses) do not warn the crew
MATCH_M = 40       # a route tunnel span is matched to an OSM tunnel record if its midpoint is this close


def _seg_dist_m(p, a, b) -> float:
    """Distance from p to segment a-b; points are [lon, lat]; local flat projection (city scale)."""
    kx = math.cos(math.radians(p[1])) * 111320.0
    ky = 110540.0
    ax, ay, bx, by = (a[0] - p[0]) * kx, (a[1] - p[1]) * ky, (b[0] - p[0]) * kx, (b[1] - p[1]) * ky
    dx, dy = bx - ax, by - ay
    L = dx * dx + dy * dy
    t = 0.0 if L == 0 else max(0.0, min(1.0, -(ax * dx + ay * dy) / L))
    return math.hypot(ax + t * dx, ay + t * dy)


def match(point: list[float], data: dict | None = None) -> dict | None:
    """The OSM tunnel record nearest to `point` within MATCH_M, as {id, name, length_m, signal}, else None."""
    best, best_d = None, MATCH_M
    for f in (data or load())["features"]:
        for line in f["geometry"]["coordinates"]:
            for a, b in zip(line, line[1:]):
                d = _seg_dist_m(point, a, b)
                if d <= best_d:
                    best, best_d = f, d
    if best is None:
        return None
    pr = best["properties"]
    return {"id": best["id"], "name": pr.get("name"), "length_m": pr.get("length_m"), "signal": pr.get("signal")}
