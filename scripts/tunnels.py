"""S1.7 tunnels / dead zones: pure helpers for scripts/build_deadzones.py.

A "dead zone" in SANKET is a road tunnel from OSM (plan.md: OSM tunnel=yes roads). That a road
is in a tunnel is a fact from OSM. Whether the phone has signal there is NOT assumed:
it is "unknown" unless data/curated/tunnel_reports.csv cites a dated report, with a quote.

tunnel_reports.csv columns:
  tunnel_key     our id for the reported tunnel
  osm_refs       the OSM way(s) of the tunnel bore the report is about (';'-separated way/N)
  finding        one of FINDINGS
  reported_on    date of the report (YYYY-MM-DD); old reports stay old, the UI shows the date
  source_url, evidence_quote, checked_on, note
"""
import math
import re
from pathlib import Path

from curated import CURATED_DIR, read_csv

REPORT_COLS = ["tunnel_key", "osm_refs", "finding", "reported_on", "source_url", "evidence_quote", "checked_on", "note"]
FINDINGS = {
    "no_signal_reported": "A report says there was no mobile network inside (on the report date)",
    "antennas_planned": "A report says antennas / boosters were being installed (not confirmed working)",
    "signal_confirmed": "A report says mobile network works inside (on the report date)",
}
# Roads an ambulance can drive on. building_passage (under a building) and culverts are not tunnels.
ROAD_HIGHWAYS = {"motorway", "trunk", "primary", "secondary", "tertiary", "unclassified", "residential",
                 "service", "living_street", "motorway_link", "trunk_link", "primary_link",
                 "secondary_link", "tertiary_link"}
_WAY = re.compile(r"^way/\d+$")
_DATE = re.compile(r"^\d{4}-\d{2}-\d{2}$")


def load_reports(directory: Path = CURATED_DIR) -> list[dict]:
    return read_csv(directory / "tunnel_reports.csv", REPORT_COLS)


def is_road_tunnel(tags: dict) -> bool:
    return tags.get("highway") in ROAD_HIGHWAYS and tags.get("tunnel") == "yes"


def group_connected(ways: dict[int, list[int]]) -> list[set[int]]:
    """Ways that share a node are one tunnel (e.g. a bore split into several OSM ways)."""
    parent = {w: w for w in ways}

    def find(w):
        while parent[w] != w:
            parent[w] = parent[parent[w]]
            w = parent[w]
        return w

    first_way_at = {}
    for w, nodes in ways.items():
        for n in nodes:
            if n in first_way_at:
                parent[find(w)] = find(first_way_at[n])
            else:
                first_way_at[n] = w
    groups = {}
    for w in ways:
        groups.setdefault(find(w), set()).add(w)
    return list(groups.values())


def line_length_m(coords: list[tuple[float, float]]) -> float:
    total = 0.0
    for (lon1, lat1), (lon2, lat2) in zip(coords, coords[1:]):
        p1, p2 = math.radians(lat1), math.radians(lat2)
        dp, dl = p2 - p1, math.radians(lon2 - lon1)
        a = math.sin(dp / 2) ** 2 + math.cos(p1) * math.cos(p2) * math.sin(dl / 2) ** 2
        total += 2 * 6371008.8 * math.asin(math.sqrt(a))
    return total


def validate_reports(rows: list[dict]) -> list[str]:
    errors = []
    for r in rows:
        k = r["tunnel_key"] or "?"
        if r["finding"] not in FINDINGS:
            errors.append(f"{k}: unknown finding '{r['finding']}' (use {', '.join(FINDINGS)})")
        if not r["osm_refs"] or not all(_WAY.match(p.strip()) for p in r["osm_refs"].split(";")):
            errors.append(f"{k}: osm_refs must be way/N[;way/N]")
        if not r["source_url"].startswith("https://") or not r["evidence_quote"] or not r["checked_on"]:
            errors.append(f"{k}: needs an https source_url, an evidence_quote and checked_on")
        if not _DATE.match(r["reported_on"]):
            errors.append(f"{k}: reported_on must be YYYY-MM-DD")
    return errors
