"""S1.1 check: is routing/mmr.osm.pbf complete, compact and covering Mumbai/MMR?

Checks
 1. Referential completeness: every node referenced by a way exists in the file.
 2. Coverage: probe roads/hospitals spread across the region exist (regex on OSM name tag).
 3. Road extent: every node of every highway way lies within the MMR box +/- 0.5 deg.
    (Non-road ways such as 220 kV power lines, the FLAG Europe-Asia submarine cable and the
    Mumbai-Ahmedabad HSR construction cross the box and reach far away; they are listed in the
    report, are ignored by routing, and are not part of this check.)
Exit code 1 if any check fails. The report is stored in data/sources/osm_extract.json.

Finding (run 1, 12 Dec 2026): KEM Hospital is NOT tagged amenity=hospital in OSM under any
spelling (KEM / K.E.M / King Edward), so it is not a probe; S1.5 curated list must add it.
"""
from __future__ import annotations

import json
import re
import sys
from pathlib import Path

import osmium

ROOT = Path(__file__).resolve().parents[1]
PBF = ROOT / "routing" / "mmr.osm.pbf"
META = ROOT / "data" / "sources" / "osm_extract.json"
BBOX = (72.77, 18.89, 73.20, 19.35)
MARGIN = 0.5

# Probes spread over the region (south, central, east, west suburbs, Navi Mumbai, Thane side).
ROAD_PROBES = {
    "Western Express Highway": r"western express highway",
    "Eastern Express Highway": r"eastern express highway",
    "LBS Marg": r"lal bahadur shastri",
    "JVLR": r"jogeshwari.{0,3}vikh?roli link road",
    "Sion-Panvel Highway": r"sion.{0,3}panvel",
}
HOSPITAL_PROBES = {
    "Sion Hospital (LTMGH)": r"sion hospital",
    "Nair Hospital": r"nair hospital",
    "Rajawadi Hospital": r"rajawadi",
    "Jogeshwari Hospital": r"jogeshwari hospital",
    "MGM New Bombay Hospital (Navi Mumbai)": r"mahatma gandhi mission",
}


def main() -> int:
    node_ids: set[int] = set()
    missing = ways = in_box = out_box = 0
    lon, lat = [180.0, -180.0], [90.0, -90.0]          # all nodes (info)
    rlon, rlat = [180.0, -180.0], [90.0, -90.0]        # nodes of highway ways (checked)
    far_nonroad: list[dict] = []
    roads: set[str] = set()
    hospitals: set[str] = set()
    for o in osmium.FileProcessor(str(PBF)).with_locations():
        if o.is_node():
            node_ids.add(o.id)
            loc = o.location
            if loc.valid():
                lon = [min(lon[0], loc.lon), max(lon[1], loc.lon)]
                lat = [min(lat[0], loc.lat), max(lat[1], loc.lat)]
                if BBOX[0] <= loc.lon <= BBOX[2] and BBOX[1] <= loc.lat <= BBOX[3]:
                    in_box += 1
                else:
                    out_box += 1
        elif o.is_way():
            ways += 1
            missing += sum(1 for r in o.nodes if r.ref not in node_ids)
            pts = [(n.lon, n.lat) for n in o.nodes if n.location.valid()]
            if "highway" in o.tags:
                for x, y in pts:
                    rlon = [min(rlon[0], x), max(rlon[1], x)]
                    rlat = [min(rlat[0], y), max(rlat[1], y)]
                if "name" in o.tags:
                    roads.add(o.tags["name"])
            elif any(not (BBOX[0] - MARGIN <= x <= BBOX[2] + MARGIN and BBOX[1] - MARGIN <= y <= BBOX[3] + MARGIN)
                     for x, y in pts):
                far_nonroad.append({"way_id": o.id, "name": o.tags.get("name", ""),
                                    "kind": next((f"{k}={o.tags[k]}" for k in ("power", "communication", "railway", "seamark:type")
                                                  if k in o.tags), "untagged")})
        if o.tags.get("amenity") == "hospital" and "name" in o.tags:
            hospitals.add(o.tags["name"])

    def probe(probes: dict[str, str], names: set[str]) -> dict[str, list[str]]:
        return {k: sorted(n for n in names if re.search(rx, n, re.I))[:3] for k, rx in probes.items()}

    road_hits, hosp_hits = probe(ROAD_PROBES, roads), probe(HOSPITAL_PROBES, hospitals)
    checks = {
        "referential_completeness": missing == 0,
        "road_probes_found": all(road_hits.values()),
        "hospital_probes_found": all(hosp_hits.values()),
        "road_extent_within_box_plus_margin": rlon[0] >= BBOX[0] - MARGIN and rlon[1] <= BBOX[2] + MARGIN
                                              and rlat[0] >= BBOX[1] - MARGIN and rlat[1] <= BBOX[3] + MARGIN,
    }
    report = {
        "checks": checks,
        "ways": ways,
        "missing_way_node_refs": missing,
        "nodes_in_box": in_box,
        "nodes_outside_box_from_boundary_ways": out_box,
        "road_extent_lon": [round(x, 4) for x in rlon],
        "road_extent_lat": [round(x, 4) for x in rlat],
        "all_nodes_extent_lon": [round(x, 4) for x in lon],
        "all_nodes_extent_lat": [round(x, 4) for x in lat],
        "far_reaching_nonroad_ways": far_nonroad,
        "named_highways": len(roads),
        "named_hospitals": len(hospitals),
        "road_probes": road_hits,
        "hospital_probes": hosp_hits,
        "notes": ["KEM Hospital not tagged amenity=hospital in OSM; add via curated list (S1.5)."],
    }
    print(json.dumps(report, indent=2, ensure_ascii=False))
    meta = json.loads(META.read_text(encoding="utf-8")) if META.exists() else {}
    meta["verification"] = report
    META.write_text(json.dumps(meta, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    ok = all(checks.values())
    print("VERIFY OK" if ok else "VERIFY FAILED", flush=True)
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
