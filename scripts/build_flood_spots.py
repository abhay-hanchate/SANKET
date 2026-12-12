"""S1.6: flood spots with coordinates taken from OpenStreetMap objects.

    backend\\.venv\\Scripts\\python scripts\\build_flood_spots.py

Input:
  data/curated/flood_spots.csv   spots, their OSM object refs, source URL + quote (scripts/flood.py)
  routing/mmr.osm.pbf            OSM extract (scripts/fetch_osm.py)
  data/sources/curated_checks.json  (optional) quote checks from scripts/verify_curated.py
Output:
  data/derived/flood_spots.geojson  one Point per spot (mean of the member objects' coordinates)
                                    + the member geometries, OSM tags and sources
  data/derived/flood_spots.csv      flat table: spot_id, name, lat, lon, osm_refs, source_url

Coordinates are never typed by hand: a ref that is not in the OSM file fails the build.
The rain threshold (25 / 50 mm/h, BUILD_SECTIONS.md 1.2) is applied later (S1.9, S3.4), not here.
"""
import csv
import json
import sys
from datetime import datetime, timezone
from importlib.metadata import version as pkg_version

import osmium

import flood
from curated import ROOT
from hospital_merge import distance_m

PBF = ROOT / "routing" / "mmr.osm.pbf"
CHECKS = ROOT / "data" / "sources" / "curated_checks.json"
OUT_GEOJSON = ROOT / "data" / "derived" / "flood_spots.geojson"
OUT_CSV = ROOT / "data" / "derived" / "flood_spots.csv"
KEEP_TAGS = ("name", "highway", "junction", "tunnel", "bridge", "layer", "place", "public_transport", "railway")


def read_osm(wanted: set[tuple[str, int]]) -> dict[tuple[str, int], dict]:
    """Coordinates + a few tags of the wanted nodes/ways. FileProcessor, not osmium.apply()
    (apply() with a Python handler hangs at exit on this Windows machine)."""
    found = {}
    for o in osmium.FileProcessor(str(PBF), osmium.osm.NODE | osmium.osm.WAY).with_locations():
        kind = "node" if o.is_node() else "way"
        if (kind, o.id) not in wanted:
            continue
        if kind == "node":
            coords = [(o.location.lon, o.location.lat)]
        else:
            coords = [(n.lon, n.lat) for n in o.nodes if n.location.valid()]
        found[(kind, o.id)] = {"coords": coords, "tags": {k: v for k, v in o.tags if k in KEEP_TAGS}}
    return found


def main():
    rows = flood.load()
    errors = flood.validate_spots(rows)
    if errors:
        print("BUILD FAILED: data/curated/flood_spots.csv:\n  " + "\n  ".join(errors))
        sys.exit(1)
    wanted = {ref for r in rows for ref in flood.parse_refs(r["osm_refs"])}
    osm = read_osm(wanted)
    missing = sorted(f"{k}/{i}" for k, i in wanted - set(osm))
    if missing:
        print("BUILD FAILED: OSM refs not in routing/mmr.osm.pbf (stale or wrong ref):", ", ".join(missing))
        sys.exit(1)

    checks, checked_at = {}, None
    if CHECKS.exists():
        cj = json.loads(CHECKS.read_text(encoding="utf-8"))
        checked_at = cj["checked_at"]
        checks = {(r["spot_id"], r["kind"]): r for r in cj.get("flood_spots", [])}

    features, flat = [], []
    for r in rows:
        refs = flood.parse_refs(r["osm_refs"])
        lon, lat = flood.representative_point([osm[ref]["coords"] for ref in refs])
        members = []
        for kind, num in refs:
            m = osm[(kind, num)]
            geom = ({"type": "Point", "coordinates": [round(m["coords"][0][0], 7), round(m["coords"][0][1], 7)]}
                    if kind == "node" else
                    {"type": "LineString", "coordinates": [[round(x, 7), round(y, 7)] for x, y in m["coords"]]})
            members.append({"ref": f"{kind}/{num}", "url": f"https://www.openstreetmap.org/{kind}/{num}",
                            "tags": m["tags"], "geometry": geom})
        extent = max(distance_m(lon, lat, x, y) for ref in refs for x, y in osm[ref]["coords"])
        sources = [{"role": "flooding", "url": r["source_url"], "quote": r["evidence_quote"],
                    "checked_on": r["checked_on"], "machine_check": checks.get((r["spot_id"], "flooding"), {}).get("status")}]
        if r["location_source_url"]:
            sources.append({"role": "location", "url": r["location_source_url"], "quote": r["location_quote"],
                            "checked_on": r["checked_on"],
                            "machine_check": checks.get((r["spot_id"], "location"), {}).get("status")})
        features.append({
            "type": "Feature",
            "id": f"f:{r['spot_id']}",
            "geometry": {"type": "Point", "coordinates": [round(lon, 6), round(lat, 6)]},
            "properties": {
                "spot_id": r["spot_id"], "name": r["name"], "anchor": r["anchor"], "note": r["note"] or None,
                "point_rule": "mean of the coordinates of the OSM member objects",
                "members_extent_m": round(extent),
                "osm_members": members, "sources": sources,
            },
        })
        flat.append({"spot_id": r["spot_id"], "name": r["name"], "lat": f"{lat:.6f}", "lon": f"{lon:.6f}",
                     "osm_refs": r["osm_refs"], "anchor": r["anchor"], "source_url": r["source_url"],
                     "location_source_url": r["location_source_url"]})

    prov = {
        "id": "flood_spots",
        "name": "SANKET chronic flooding spots (named by BMC / news; located on OSM objects)",
        "kind": "computed",
        "built_at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "tool": f"pyosmium {pkg_version('osmium')}; scripts/build_flood_spots.py",
        "inputs": {
            "curated": {"file": "data/curated/flood_spots.csv",
                        "kind": "real (hand-curated; every spot has a source URL and verbatim quote)",
                        "machine_checked_at": checked_at, "checks": "data/sources/curated_checks.json"},
            "osm": {"file": "routing/mmr.osm.pbf", "licence": "ODbL 1.0 (OpenStreetMap contributors)",
                    "see": "data/sources/osm_extract.json"},
        },
        "coverage": "Not a complete list: BMC counts about 450-500 waterlogging spots and publishes no "
                    "consolidated list (BUILD_SECTIONS.md 1.3). Spots we could not place are in data/curated/README.md.",
        "counts": {"spots": len(features), "osm_objects": len(wanted)},
    }
    OUT_GEOJSON.parent.mkdir(parents=True, exist_ok=True)
    OUT_GEOJSON.write_text(json.dumps({"type": "FeatureCollection", "provenance": prov, "features": features},
                                      ensure_ascii=False, indent=1), encoding="utf-8")
    with open(OUT_CSV, "w", encoding="utf-8", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(flat[0]))
        w.writeheader()
        w.writerows(flat)

    print(f"flood spots: {len(features)} (OSM objects: {len(wanted)})")
    for f in features:
        p = f["properties"]
        lon, lat = f["geometry"]["coordinates"]
        checks_txt = ", ".join(f"{s['role']}={s['machine_check'] or 'not checked'}" for s in p["sources"])
        print(f"  {p['spot_id']:<16} {lat:.5f}, {lon:.5f}  extent {p['members_extent_m']:4d} m  "
              f"{len(p['osm_members'])} OSM obj  [{checks_txt}]")
    print("Wrote", OUT_GEOJSON.relative_to(ROOT), "and", OUT_CSV.relative_to(ROOT))
    if not all(s["url"] for f in features for s in f["properties"]["sources"]):
        print("BUILD FAILED: spot without a source URL")
        sys.exit(1)
    print("BUILD OK")


if __name__ == "__main__":
    main()
