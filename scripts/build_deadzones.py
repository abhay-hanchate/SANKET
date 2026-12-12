"""S1.7: road tunnels from OSM -> data/derived/deadzones.geojson.

    backend\\.venv\\Scripts\\python scripts\\build_deadzones.py

Input:
  routing/mmr.osm.pbf               OSM extract (scripts/fetch_osm.py)
  data/curated/tunnel_reports.csv   dated reports about mobile signal in a tunnel (scripts/tunnels.py)
  data/sources/curated_checks.json  (optional) quote checks from scripts/verify_curated.py
Output:
  data/derived/deadzones.geojson    one feature per tunnel bore: OSM ways tagged highway=<road> +
                                    tunnel=yes that share a node are joined into one bore.

Signal inside a tunnel is "unknown" unless a dated report says otherwise; reports are listed with
their dates and never turned into a current claim. Short underpasses are kept too (with their
length): the S5.4 warning decides which lengths to warn for.
"""
import json
import sys
from datetime import datetime, timezone
from importlib.metadata import version as pkg_version

import osmium

import tunnels
from curated import ROOT

PBF = ROOT / "routing" / "mmr.osm.pbf"
CHECKS = ROOT / "data" / "sources" / "curated_checks.json"
OUT = ROOT / "data" / "derived" / "deadzones.geojson"
MUST_HAVE = ["Mumbai Coastal Road", "Eastern Freeway"]  # BUILD_SECTIONS.md S1.7 acceptance


def read_tunnel_ways():
    """FileProcessor, not osmium.apply() (apply() hangs at exit on this Windows machine)."""
    ways, skipped = {}, {}
    for o in osmium.FileProcessor(str(PBF), osmium.osm.NODE | osmium.osm.WAY).with_locations():
        if not o.is_way() or o.tags.get("tunnel") in (None, "no"):
            continue
        tags = dict(o.tags)
        if not tunnels.is_road_tunnel(tags):
            why = f"tunnel={tags.get('tunnel')}" if tags.get("highway") in tunnels.ROAD_HIGHWAYS else \
                  (f"highway={tags['highway']}" if tags.get("highway") else "not a road (railway, waterway, ...)")
            skipped[why] = skipped.get(why, 0) + 1
            continue
        nodes = [n for n in o.nodes if n.location.valid()]
        ways[o.id] = {"node_ids": [n.ref for n in nodes], "coords": [(n.lon, n.lat) for n in nodes],
                      "tags": tags}
    return ways, skipped


def main():
    reports = tunnels.load_reports()
    errors = tunnels.validate_reports(reports)
    if errors:
        print("BUILD FAILED: data/curated/tunnel_reports.csv:\n  " + "\n  ".join(errors))
        sys.exit(1)
    ways, skipped = read_tunnel_ways()
    missing = sorted({p.strip() for r in reports for p in r["osm_refs"].split(";")
                      if int(p.strip().split("/")[1]) not in ways})
    if missing:
        print("BUILD FAILED: report refs that are not road tunnels in routing/mmr.osm.pbf:", ", ".join(missing))
        sys.exit(1)

    checks, checked_at = {}, None
    if CHECKS.exists():
        cj = json.loads(CHECKS.read_text(encoding="utf-8"))
        checked_at = cj["checked_at"]
        checks = {(r["tunnel_key"], r["source_url"]): r["status"] for r in cj.get("tunnel_reports", [])}

    features = []
    for group in tunnels.group_connected({w: v["node_ids"] for w, v in ways.items()}):
        ids = sorted(group)
        members = []
        for w in ids:
            t = ways[w]["tags"]
            members.append({"ref": f"way/{w}", "url": f"https://www.openstreetmap.org/way/{w}",
                            "name": t.get("name"), "highway": t["highway"], "oneway": t.get("oneway"),
                            "length_m": round(tunnels.line_length_m(ways[w]["coords"]))})
        refs = {m["ref"] for m in members}
        reps = sorted(({"finding": r["finding"], "reported_on": r["reported_on"], "source_url": r["source_url"],
                        "quote": r["evidence_quote"], "checked_on": r["checked_on"], "note": r["note"] or None,
                        "machine_check": checks.get((r["tunnel_key"], r["source_url"]))}
                       for r in reports if refs & {p.strip() for p in r["osm_refs"].split(";")}),
                      key=lambda x: x["reported_on"])
        names = sorted({m["name"] for m in members if m["name"]})
        features.append({
            "type": "Feature",
            "id": f"t:way/{ids[0]}",
            "geometry": {"type": "MultiLineString",
                         "coordinates": [[[round(x, 7), round(y, 7)] for x, y in ways[w]["coords"]] for w in ids]},
            "properties": {
                "name": names[0] if names else None,
                "length_m": sum(m["length_m"] for m in members),
                "highways": sorted({m["highway"] for m in members}),
                "osm_ways": members,
                "signal": {"current": "unknown", "reports": reps},
            },
        })
    features.sort(key=lambda f: -f["properties"]["length_m"])

    found = {n: [f for f in features if f["properties"]["name"] == n] for n in MUST_HAVE}
    prov = {
        "id": "deadzones",
        "name": "SANKET road tunnels (possible GPS / mobile-signal loss), from OpenStreetMap",
        "kind": "computed",
        "built_at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "tool": f"pyosmium {pkg_version('osmium')}; scripts/build_deadzones.py",
        "inputs": {
            "osm": {"file": "routing/mmr.osm.pbf", "licence": "ODbL 1.0 (OpenStreetMap contributors)",
                    "see": "data/sources/osm_extract.json"},
            "curated": {"file": "data/curated/tunnel_reports.csv",
                        "kind": "real (dated reports with source URL and verbatim quote)",
                        "machine_checked_at": checked_at, "checks": "data/sources/curated_checks.json"},
        },
        "rule": "highway in a road class (scripts/tunnels.py ROAD_HIGHWAYS) and tunnel=yes; ways sharing a node "
                "form one bore; tunnel=building_passage, footways and culverts are not included",
        "signal_rule": "signal.current is always 'unknown'; dated reports are listed, never turned into a current claim",
        "counts": {"tunnel_bores": len(features), "osm_ways": len(ways),
                   "bores_over_100_m": sum(f["properties"]["length_m"] > 100 for f in features),
                   "bores_with_reports": sum(bool(f["properties"]["signal"]["reports"]) for f in features),
                   "skipped_tunnel_ways": dict(sorted(skipped.items()))},
    }
    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_text(json.dumps({"type": "FeatureCollection", "provenance": prov, "features": features},
                              ensure_ascii=False, indent=1), encoding="utf-8")

    print(json.dumps(prov["counts"], indent=1))
    print("longest bores:")
    for f in features[:12]:
        p = f["properties"]
        lon, lat = f["geometry"]["coordinates"][0][0]
        print(f"  {p['length_m']:5d} m  {p['name'] or '(unnamed)':<28} {len(p['osm_ways'])} way(s)  "
              f"{lat:.4f},{lon:.4f}  reports: {', '.join(r['finding'] + ' ' + r['reported_on'] for r in p['signal']['reports']) or '-'}")
    print("Wrote", OUT.relative_to(ROOT))
    for n, fs in found.items():
        print(f"  check '{n}': {len(fs)} bore(s), {', '.join(str(f['properties']['length_m']) + ' m' for f in fs)}")
    if not all(found.values()):
        print("BUILD FAILED: missing", [n for n, fs in found.items() if not fs])
        sys.exit(1)
    print("BUILD OK")


if __name__ == "__main__":
    main()
