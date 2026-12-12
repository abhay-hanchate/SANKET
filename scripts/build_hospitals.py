"""S1.4: hospitals = OSM (routing/mmr.osm.pbf) + Living Atlas hospital-class rows, deduplicated.

    backend\\.venv\\Scripts\\python scripts\\build_hospitals.py

Inputs (made by earlier steps):
  routing/mmr.osm.pbf                          (scripts/fetch_osm.py)
  data/sources/living_atlas_hospitals.geojson  (scripts/fetch_living_atlas.py)
Output:
  data/derived/hospitals.geojson
    one Feature per hospital; properties.sources lists every record it came from
    with a URL, so each name and location is traceable. Nothing is invented:
    tags OSM does not have stay absent (= "unknown").

OSM selection: amenity=hospital, healthcare=hospital, or building=hospital with a
name (KEM is only tagged building=hospital). Records without a name are skipped
and counted: a hospital nobody can name cannot be shown to a dispatcher.
Living Atlas selection: facility types that are hospitals; health posts,
dispensaries, PHCs, sub-centres and maternity homes are left out and counted.
Merge rule: scripts/hospital_merge.py (same name within 150 m).
S1.5: then the reviewed same-as list (data/curated/curated_hospitals.csv) joins records of
one hospital that the rule left split (big campuses), and curated capabilities
(data/curated/hospital_capabilities.csv, one source URL + quote each) are attached.
A capability that is not listed is absent from the output, which means "unknown".
Machine-check status comes from data/sources/curated_checks.json (scripts/verify_curated.py).
"""
import json
import sys
from collections import Counter
from datetime import datetime, timezone
from importlib.metadata import version as pkg_version
from pathlib import Path

import osmium

import curated
from hospital_merge import MERGE_RADIUS_M, cluster, distance_m

ROOT = Path(__file__).resolve().parent.parent
PBF = ROOT / "routing" / "mmr.osm.pbf"
LA = ROOT / "data" / "sources" / "living_atlas_hospitals.geojson"
OUT = ROOT / "data" / "derived" / "hospitals.geojson"
CHECKS = ROOT / "data" / "sources" / "curated_checks.json"

LA_HOSPITAL_TYPES = {
    "District Hospital", "Sub-District Hospital", "Civil Hospital/General Hospital", "Medical Colleges Hospital",
    "100-500 Bedded Hospital", "<100 Bedded Hospital", "Women Hospital", "Community Health Center",
}
OSM_KEEP_TAGS = ["amenity", "healthcare", "building", "emergency", "operator", "operator:type", "beds",
                 "healthcare:speciality", "website", "addr:full", "addr:street", "addr:postcode"]
# Location precedence when records merge: the mapped building outline is the most exact.
RANK = {"osm_area": 0, "osm_node": 1, "living_atlas": 2}


def is_hospital(tags, named):
    return (tags.get("amenity") == "hospital" or tags.get("healthcare") == "hospital"
            or (tags.get("building") == "hospital" and named))


def osm_records():
    recs, unnamed = [], 0
    for o in osmium.FileProcessor(str(PBF)).with_locations().with_areas():
        if o.is_way() or o.is_relation():
            continue  # closed ways / multipolygons arrive again as areas
        tags = o.tags
        name = tags.get("name") or tags.get("name:en")
        if not is_hospital(tags, bool(name)):
            continue
        if not name:
            unnamed += 1
            continue
        if o.is_node():
            if not o.location.valid():
                continue
            lon, lat, kind, ref = o.location.lon, o.location.lat, "osm_node", f"node/{o.id}"
        else:
            rings = [[(p.lon, p.lat) for p in ring] for ring in o.outer_rings()]
            pts = [p for ring in rings for p in ring]
            if not pts:
                continue
            lon, lat = sum(p[0] for p in pts) / len(pts), sum(p[1] for p in pts) / len(pts)
            kind = "osm_area"
            ref = f"{'way' if o.from_way() else 'relation'}/{o.orig_id()}"
        recs.append({
            "name": name, "lon": lon, "lat": lat, "kind": kind, "rings": rings if kind == "osm_area" else None,
            "source": {
                "source": "osm", "ref": ref, "url": f"https://www.openstreetmap.org/{ref}", "name": name,
                "tags": {k: tags.get(k) for k in OSM_KEEP_TAGS if tags.get(k)},
            },
        })
    return recs, unnamed


def la_records():
    data = json.loads(LA.read_text(encoding="utf-8"))
    recs, skipped = [], Counter()
    for f in data["features"]:
        p = f["properties"]
        if p["facility_type"] not in LA_HOSPITAL_TYPES:
            skipped[p["facility_type"] or "unknown"] += 1
            continue
        lon, lat = f["geometry"]["coordinates"]
        recs.append({
            "name": p["health_facility_name"], "lon": lon, "lat": lat, "kind": "living_atlas",
            "source": {
                "source": "living_atlas", "ref": f"objectid/{p['objectid']}",
                "url": f"{data['provenance']['url']}/query?where=objectid%3D{p['objectid']}&outFields=*&f=json",
                "name": p["health_facility_name"], "facility_type": p["facility_type"],
                "address": p["address"], "locality": p["locality"], "landline_number": p["landline_number"],
            },
        })
    return recs, skipped, data["provenance"]


def curated_properties(key, cur_hosp, cur_caps, checks):
    """Properties added to a curated hospital: official name, same-as evidence, confirmed capabilities."""
    rows = [h for h in cur_hosp if h["key"] == key]
    caps = {}
    for c in (c for c in cur_caps if c["key"] == key):
        chk = checks.get((key, c["capability"]), {})
        caps[c["capability"]] = {
            "source_url": c["source_url"], "evidence_quote": c["evidence_quote"],
            "checked_on": c["checked_on"], "note": c["note"] or None,
            "machine_check": chk.get("status", "not_run"), "machine_checked_at": chk.get("fetched_at"),
        }
    return {
        "curated_key": key,
        "name": rows[0]["official_name"],
        "same_as": [{"member": f"{r['member_source']}:{r['member_ref']}",
                     "address_source_url": r["address_source_url"] or None,
                     "address_quote": r["address_quote"] or None, "note": r["note"] or None} for r in rows],
        "capabilities": caps,
    }


def main():
    osm, unnamed = osm_records()
    la, la_skipped, la_prov = la_records()
    recs = osm + la
    groups, near = cluster(recs)
    rule_groups = len(groups)

    cur_hosp, cur_caps = curated.load()
    errors = curated.validate(cur_hosp, cur_caps)
    groups, key_of_group, link_errors = curated.apply_same_as(groups, recs, cur_hosp)
    if errors + link_errors:
        print("BUILD FAILED: curated data:\n  " + "\n  ".join(errors + link_errors))
        sys.exit(1)
    checks, checked_at = {}, None
    if CHECKS.exists():
        cj = json.loads(CHECKS.read_text(encoding="utf-8"))
        checked_at = cj["checked_at"]
        checks = {(r["key"], r["capability"]): r for r in cj["capabilities"]}

    features, spreads = [], {}
    for g in groups:
        members = sorted((recs[i] for i in g), key=lambda r: (RANK[r["kind"]], r["source"]["ref"]))
        best = members[0]
        props = {
            "name": best["name"],
            "location_from": best["source"]["url"],
            "names_seen": sorted({m["name"] for m in members}),
            "sources": [m["source"] for m in members],
        }
        key = key_of_group.get(tuple(sorted(g)))
        if key:
            props.update(curated_properties(key, cur_hosp, cur_caps, checks))
            spreads[key] = (len(members), max(distance_m(a["lon"], a["lat"], b["lon"], b["lat"])
                                             for a in members for b in members))
        features.append({
            "type": "Feature",
            "id": f"h:{best['source']['source']}:{best['source']['ref']}",
            "geometry": {"type": "Point", "coordinates": [round(best["lon"], 6), round(best["lat"], 6)]},
            "properties": props,
        })
    features.sort(key=lambda f: f["id"])
    id_of = {}
    for f in features:
        for s in f["properties"]["sources"]:
            id_of[(s["source"], s["ref"])] = f["id"]

    both = sum(1 for f in features if {s["source"] for s in f["properties"]["sources"]} == {"osm", "living_atlas"})
    la_only = sum(1 for f in features if {s["source"] for s in f["properties"]["sources"]} == {"living_atlas"})
    near_list = sorted({
        tuple(sorted((recs[i]["name"], recs[j]["name"]))) + (d,) for i, j, d in near
        if id_of[(recs[i]["source"]["source"], recs[i]["source"]["ref"])]
        != id_of[(recs[j]["source"]["source"], recs[j]["source"]["ref"])]
    })
    prov = {
        "id": "hospitals",
        "name": "SANKET hospital list (OSM + India Hospital Directory, merged)",
        "kind": "computed",
        "built_at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "tool": f"pyosmium {pkg_version('osmium')}; scripts/build_hospitals.py",
        "inputs": {
            "osm": {"file": "routing/mmr.osm.pbf", "licence": "ODbL 1.0 (OpenStreetMap contributors)",
                    "see": "data/sources/osm_extract.json"},
            "living_atlas": {"url": la_prov["url"], "fetched_at": la_prov["fetched_at"], "licence": None},
            "curated": {"files": ["data/curated/curated_hospitals.csv", "data/curated/hospital_capabilities.csv"],
                        "kind": "real (hand-curated; every value has a source URL and quote)",
                        "machine_checked_at": checked_at, "checks": "data/sources/curated_checks.json"},
        },
        "merge_rule": f"same name (scripts/hospital_merge.py) and within {MERGE_RADIUS_M:.0f} m or inside the other's OSM outline; "
                      "then the reviewed same-as list in data/curated/curated_hospitals.csv",
        "capability_rule": "a capability is listed only with a source URL and verbatim quote; anything not listed is unknown",
        "counts": {
            "osm_records": len(osm), "osm_unnamed_skipped": unnamed,
            "living_atlas_hospital_records": len(la), "living_atlas_non_hospital_skipped": dict(la_skipped),
            "hospitals": len(features), "in_both_sources": both, "living_atlas_only": la_only,
            "osm_only": len(features) - both - la_only,
            "merged_groups": sum(1 for g in groups if len(g) > 1),
            "groups_before_same_as": rule_groups, "joined_by_same_as": rule_groups - len(groups),
            "curated_hospitals": len(key_of_group), "curated_capabilities": len(cur_caps),
        },
        "near_different_name": [{"a": a, "b": b, "metres": d} for a, b, d in near_list],
    }
    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_text(json.dumps({"type": "FeatureCollection", "provenance": prov, "features": features},
                              ensure_ascii=False, indent=1), encoding="utf-8")

    print(json.dumps(prov["counts"], indent=1))
    print(f"near_different_name pairs (not merged, for review): {len(near_list)}")
    probes = ["kem", "king edward", "sion hospital", "nair", "j.j", "jj", "rajawadi", "cooper", "lilavati", "hinduja", "kokilaben"]
    for pr in probes:
        hits = [f for f in features if any(pr in n.lower() for n in f["properties"]["names_seen"])]
        print(f"  probe '{pr}': {len(hits)} ->",
              "; ".join(f"{h['properties']['name']} [{'+'.join(sorted({s['source'] for s in h['properties']['sources']}))}]"
                        for h in hits[:3]))
    print(f"curated hospitals ({len(spreads)}): records joined / max distance between them")
    for key, (n, spread) in sorted(spreads.items()):
        f = next(f for f in features if f["properties"].get("curated_key") == key)
        caps = f["properties"]["capabilities"]
        print(f"  {key:<26} {n} rec, {spread:6.0f} m, {len(caps):2d} capabilities: {', '.join(sorted(caps)) or '-'}")
    print("Wrote", OUT.relative_to(ROOT))

    missing_src = [f for f in features if not all(s.get("url") for s in f["properties"]["sources"])]
    if missing_src or not features:
        print("BUILD FAILED: features without source URLs:", len(missing_src))
        sys.exit(1)
    print("BUILD OK")


if __name__ == "__main__":
    main()
