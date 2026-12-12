"""Road tunnels (possible GPS / mobile-signal loss) for the dispatcher map (S2.3).

Serves data/derived/deadzones.geojson as built by scripts/build_deadzones.py (S1.7). Each bore keeps
its OSM ways and any dated signal reports with source URL + quote; signal.current is "unknown"
unless a report says otherwise. Nothing is added here.
"""
import json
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
        inputs.append({"id": "tunnel_reports", "name": "SANKET tunnel signal reports (news, quoted)", "kind": "real",
                       "url": None, "fetched_at": prov["inputs"]["curated"].get("machine_checked_at"), "licence": None})
    for f in data["features"]:
        # flat copies for map filters/labels; the full records stay in the properties
        f["properties"]["id"] = f["id"]
        f["properties"]["n_reports"] = len(f["properties"].get("signal", {}).get("reports", []))
    return {"type": "FeatureCollection", "features": data["features"],
            "provenance": {"built_at": prov.get("built_at"), "rule": prov.get("rule"), "inputs": inputs}}
