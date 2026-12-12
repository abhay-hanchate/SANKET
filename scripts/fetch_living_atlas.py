"""S1.3: fetch hospitals from the India Hospital Directory (Esri India Living Atlas), no key.

    backend\\.venv\\Scripts\\python scripts\\fetch_living_atlas.py

Queries every facility inside the MMR box with the ArcGIS REST layer query,
paging with resultOffset/resultRecordCount until exceededTransferLimit is gone
(per the ArcGIS "Query (Map Service/Layer)" docs). Records are stored exactly as
served (empty strings become null = "unknown"); nothing is filled in or guessed.

Output: data/sources/living_atlas_hospitals.geojson
        (FeatureCollection; top-level "provenance" holds source URL, fetch time, counts)
"""
import json
import math
import sys
import urllib.parse
import urllib.request
from collections import Counter
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "data" / "sources" / "living_atlas_hospitals.geojson"
LAYER = "https://livingatlas.esri.in/server/rest/services/LivingAtlas/IND_Hospital_Directory/MapServer/0"
BBOX = (72.77, 18.89, 73.20, 19.35)  # same box as scripts/fetch_osm.py
PAGE = 200

FIELDS = [
    "objectid", "health_facility_name", "facility_type", "address", "street", "landmark",
    "locality", "posatalcode", "landline_number", "state_name", "district_name", "taluka_name", "block_name",
]


def get(params):
    url = f"{LAYER}/query?{urllib.parse.urlencode(params)}"
    with urllib.request.urlopen(url, timeout=60) as r:
        data = json.load(r)
    if "error" in data:
        raise RuntimeError(f"ArcGIS error: {data['error']}")
    return data


def common():
    return {
        "where": "1=1",
        "geometry": ",".join(map(str, BBOX)),
        "geometryType": "esriGeometryEnvelope",
        "inSR": 4326,
        "spatialRel": "esriSpatialRelIntersects",
        "f": "json",
    }


def clean(v):
    if isinstance(v, str):
        v = v.strip()
        return v or None
    return v


def main():
    expected = get({**common(), "returnCountOnly": "true"})["count"]
    print(f"Server count in MMR box: {expected}")

    feats, offset = [], 0
    while True:
        data = get({
            **common(), "outFields": ",".join(FIELDS + ["lat", "lon"]), "returnGeometry": "true",
            "outSR": 4326, "orderByFields": "objectid", "resultOffset": offset, "resultRecordCount": PAGE,
        })
        page = data.get("features", [])
        feats.extend(page)
        offset += len(page)
        print(f"  page: {len(page)} records (total {len(feats)})")
        if not data.get("exceededTransferLimit"):
            break

    features, coord_mismatch, ids = [], 0, set()
    for f in feats:
        a = {k: clean(v) for k, v in f["attributes"].items()}
        g = f.get("geometry") or {}
        x, y = g.get("x"), g.get("y")
        if a.get("lat") is not None and a.get("lon") is not None and x is not None:
            # attribute lat/lon vs shape: >100 m apart is worth knowing about
            d = math.hypot((a["lon"] - x) * 105000, (a["lat"] - y) * 111000)
            coord_mismatch += d > 100
        ids.add(a["objectid"])
        features.append({
            "type": "Feature",
            "id": f"livingatlas:{a['objectid']}",
            "geometry": {"type": "Point", "coordinates": [x, y]} if x is not None else None,
            "properties": {k: a.get(k) for k in FIELDS},
        })

    types = Counter(ft["properties"]["facility_type"] or "unknown" for ft in features)
    no_name = sum(1 for ft in features if not ft["properties"]["health_facility_name"])
    no_geom = sum(1 for ft in features if ft["geometry"] is None)
    fetched_at = datetime.now(timezone.utc).isoformat(timespec="seconds")
    provenance = {
        "id": "living_atlas_hospitals",
        "name": "Hospital Directory of India (Esri India Living Atlas)",
        "kind": "real",
        "url": LAYER,
        "fetched_at": fetched_at,
        "licence": None,  # the service publishes no licence/copyright text: shown as "unknown"
        "notes": "Service keywords: India, Hospital Directory, Health Facility, NHP. Public REST, no key.",
        "bbox": BBOX,
        "server_count": expected,
        "fetched_count": len(features),
        "unique_objectids": len(ids),
        "facility_types": dict(types.most_common()),
        "records_without_name": no_name,
        "records_without_geometry": no_geom,
        "attr_latlon_vs_shape_over_100m": coord_mismatch,
    }
    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_text(json.dumps({"type": "FeatureCollection", "provenance": provenance, "features": features},
                              ensure_ascii=False, indent=1), encoding="utf-8")

    print(json.dumps({k: v for k, v in provenance.items() if k not in ("notes",)}, indent=1, ensure_ascii=False))
    print("Sample records:")
    for ft in features[:: max(1, len(features) // 5)][:5]:
        p = ft["properties"]
        print(f"  {p['objectid']}: {p['health_facility_name']} | {p['facility_type']} | "
              f"{p['locality'] or 'unknown'} | {ft['geometry']['coordinates'] if ft['geometry'] else 'unknown'}")
    print("Wrote", OUT.relative_to(ROOT))

    if len(features) != expected or len(ids) != len(features):
        print("FETCH FAILED: count mismatch or duplicate objectids")
        sys.exit(1)
    print("FETCH OK")


if __name__ == "__main__":
    main()
