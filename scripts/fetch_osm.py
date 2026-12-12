"""S1.1: download the Geofabrik India western-zone OSM extract and crop it to the MMR box.

Usage (from MVP/):
    backend\\.venv\\Scripts\\python scripts\\fetch_osm.py            # download (if needed) + crop
    backend\\.venv\\Scripts\\python scripts\\fetch_osm.py --crop-only

Outputs:
    data/raw/western-zone-latest.osm.pbf      (git-ignored, ~224 MB)
    routing/mmr.osm.pbf                       (git-ignored, used by GraphHopper)
    data/sources/osm_extract.json             (committed provenance + counts)
"""
from __future__ import annotations

import argparse
import hashlib
import json
import sys
import time
import urllib.request
from datetime import datetime, timezone
from pathlib import Path

import osmium
from importlib.metadata import version as pkg_version

ROOT = Path(__file__).resolve().parents[1]
URL = "https://download.geofabrik.de/asia/india/western-zone-latest.osm.pbf"
RAW = ROOT / "data" / "raw" / "western-zone-latest.osm.pbf"
OUT = ROOT / "routing" / "mmr.osm.pbf"
META = ROOT / "data" / "sources" / "osm_extract.json"

# Mumbai Metropolitan Region box from plan.md §7: (min_lon, min_lat, max_lon, max_lat).
# Covers Mumbai city + suburbs, Thane, Navi Mumbai, Kalyan-Dombivli, Panvel.
BBOX = (72.77, 18.89, 73.20, 19.35)


def download() -> dict:
    RAW.parent.mkdir(parents=True, exist_ok=True)
    req = urllib.request.Request(URL, headers={"User-Agent": "sanket-mvp-data-pipeline"})
    tmp = RAW.with_suffix(".part")
    sha = hashlib.sha256()
    with urllib.request.urlopen(req, timeout=60) as r, open(tmp, "wb") as f:
        total = int(r.headers.get("Content-Length", 0))
        last_modified = r.headers.get("Last-Modified")
        done, t0, last_print = 0, time.time(), 0.0
        while chunk := r.read(1 << 20):
            f.write(chunk)
            sha.update(chunk)
            done += len(chunk)
            if time.time() - last_print > 5:
                last_print = time.time()
                print(f"  {done / 1e6:.0f} / {total / 1e6:.0f} MB", flush=True)
    if total and done != total:
        raise SystemExit(f"Incomplete download: {done} of {total} bytes")
    tmp.replace(RAW)
    print(f"Downloaded {done / 1e6:.1f} MB in {time.time() - t0:.0f} s")
    return {
        "url": URL,
        "last_modified": last_modified,
        "bytes": done,
        "sha256": sha.hexdigest(),
        "downloaded_at": datetime.now(timezone.utc).isoformat(),
    }


def keep_relation(r) -> bool:
    """Only relations the MVP needs: turn restrictions (routing) and hospital outlines.
    Boundaries, bus/train routes etc. are dropped: completing them pulled in members from
    all over India (verify run 1: extent lon 68-100, lat 4-25)."""
    t = r.tags.get("type")
    return t == "restriction" or (t == "multipolygon" and r.tags.get("amenity") == "hospital")


def crop() -> dict:
    """Keep nodes inside the box, then ways that reference them, then needed relations.
    BackReferenceWriter adds the out-of-box nodes those ways need, so roads crossing the
    box edge stay complete (pyosmium 'Filter data by geometry' cookbook).
    Uses FileProcessor iteration: osmium.apply() with a Python handler hangs at
    interpreter exit on this Windows setup (tested: exit 124 vs FileProcessor exit 0)."""
    if not RAW.exists():
        raise SystemExit(f"Missing {RAW}; run without --crop-only first")
    OUT.parent.mkdir(parents=True, exist_ok=True)
    minlon, minlat, maxlon, maxlat = BBOX
    ids = osmium.IdTracker()
    sel = {"nodes_in_box": 0, "ways": 0, "relations": 0}
    t0 = time.time()
    with osmium.BackReferenceWriter(str(OUT), ref_src=str(RAW), overwrite=True) as writer:
        for o in osmium.FileProcessor(str(RAW)):  # file order: nodes, ways, relations
            if o.is_node():
                loc = o.location
                if loc.valid() and minlon <= loc.lon <= maxlon and minlat <= loc.lat <= maxlat:
                    writer.add(o)
                    ids.add_node(o.id)
                    sel["nodes_in_box"] += 1
            elif o.is_way():
                if ids.contains_any_references(o):
                    writer.add(o)
                    ids.add_way(o.id)
                    sel["ways"] += 1
            elif o.is_relation():
                if keep_relation(o) and ids.contains_any_references(o):
                    writer.add(o)
                    sel["relations"] += 1
    print(f"Cropped in {time.time() - t0:.0f} s -> {OUT} ({OUT.stat().st_size / 1e6:.1f} MB)", flush=True)

    c = {"nodes": 0, "ways": 0, "relations": 0, "highway_ways": 0,
         "hospital_objects": 0, "tunnel_highway_ways": 0}
    for o in osmium.FileProcessor(str(OUT)):
        kind = "nodes" if o.is_node() else "ways" if o.is_way() else "relations" if o.is_relation() else None
        if kind is None:
            continue
        c[kind] += 1
        if o.tags.get("amenity") == "hospital":
            c["hospital_objects"] += 1
        if kind == "ways" and "highway" in o.tags:
            c["highway_ways"] += 1
            if o.tags.get("tunnel") in ("yes", "building_passage"):
                c["tunnel_highway_ways"] += 1
    return {"selection": sel, "output_counts": c, "output_bytes": OUT.stat().st_size}


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--crop-only", action="store_true")
    args = ap.parse_args()

    meta = json.loads(META.read_text(encoding="utf-8")) if META.exists() else {}
    if not args.crop_only:
        meta["download"] = download()
    result = crop()
    meta.update({
        "source": "OpenStreetMap contributors, extract by Geofabrik GmbH",
        "licence": "ODbL 1.0 (https://www.openstreetmap.org/copyright)",
        "bbox_min_lon_min_lat_max_lon_max_lat": list(BBOX),
        "tool": f"pyosmium {pkg_version('osmium')} BackReferenceWriter",
        "cropped_at": datetime.now(timezone.utc).isoformat(),
        **result,
    })
    META.parent.mkdir(parents=True, exist_ok=True)
    META.write_text(json.dumps(meta, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(result, indent=2))


if __name__ == "__main__":
    sys.exit(main())
