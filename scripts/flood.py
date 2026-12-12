"""S1.6 flood spots: loading and validation of data/curated/flood_spots.csv (pure functions).

One row per chronic flooding / waterlogging spot that BMC or the news names repeatedly
(BUILD_SECTIONS.md 1.3). Every row carries:
  osm_refs          the OSM object(s) that ARE the spot (the underpass way, the roundabout,
                    the bus stop named after it), ';'-separated, e.g. "way/1;way/2".
                    Coordinates are taken from these objects by scripts/build_flood_spots.py;
                    no coordinate is typed by hand.
  anchor            what kind of OSM object it is (read by people; the precision differs:
                    an underpass way is exact, a bus stop marks the named junction).
  source_url +      a page that names the spot as a flooding / waterlogging spot, and the
  evidence_quote    verbatim sentence (checked by scripts/verify_curated.py).
  location_source_url + location_quote
                    only when the OSM object does not carry the spot's name: a page that
                    says where the spot is (e.g. "subway between Andheri and Jogeshwari
                    railway stations"); the note explains how the object was picked.
A spot we cannot place on one OSM object is left out and listed in data/curated/README.md.
"""
import re
from pathlib import Path

from curated import CURATED_DIR, read_csv

FLOOD_COLS = ["spot_id", "name", "osm_refs", "anchor", "source_url", "evidence_quote", "checked_on",
              "location_source_url", "location_quote", "note"]
_REF = re.compile(r"^(node|way)/(\d+)$")


def load(directory: Path = CURATED_DIR) -> list[dict]:
    return read_csv(directory / "flood_spots.csv", FLOOD_COLS)


def parse_refs(text: str) -> list[tuple[str, int]]:
    out = []
    for part in text.split(";"):
        m = _REF.match(part.strip())
        if not m:
            raise ValueError(part.strip())
        out.append((m.group(1), int(m.group(2))))
    return out


def validate_spots(rows: list[dict]) -> list[str]:
    errors, ids, owner = [], set(), {}
    for r in rows:
        sid = r["spot_id"] or "?"
        if not r["spot_id"] or not r["name"]:
            errors.append(f"{sid}: spot_id and name are required")
        if r["spot_id"] in ids:
            errors.append(f"{sid}: duplicate spot_id")
        ids.add(r["spot_id"])
        if not r["osm_refs"]:
            errors.append(f"{sid}: osm_refs is required (coordinates come only from OSM)")
        else:
            for part in r["osm_refs"].split(";"):
                try:
                    (kind, num), = parse_refs(part)
                except ValueError:
                    errors.append(f"{sid}: bad OSM ref '{part.strip()}' (use node/N or way/N)")
                    continue
                ref = f"{kind}/{num}"
                if ref in owner and owner[ref] != sid:
                    errors.append(f"{sid}: {ref} is already used by {owner[ref]}")
                owner[ref] = sid
        if not r["source_url"].startswith("https://") or not r["evidence_quote"] or not r["checked_on"]:
            errors.append(f"{sid}: needs an https source_url, an evidence_quote and checked_on")
        if bool(r["location_source_url"]) != bool(r["location_quote"]):
            errors.append(f"{sid}: location_source_url and location_quote go together")
    return errors


def representative_point(member_coords: list[list[tuple[float, float]]]) -> tuple[float, float]:
    """Mean of all coordinates of all member objects (node: its location; way: its nodes)."""
    pts = [p for coords in member_coords for p in coords]
    return sum(p[0] for p in pts) / len(pts), sum(p[1] for p in pts) / len(pts)
