"""S1.5 curated hospital data: loading, validation and the reviewed same-as links.

Files (data/curated/, edited by hand, reviewed in git):
  curated_hospitals.csv     one row per source record (OSM way/node, Living Atlas objectid)
                            that belongs to a curated hospital `key`. Rows with the same key
                            are the SAME hospital: this is the reviewed "same-as" list that
                            joins big campuses split by the 150 m name rule in S1.4.
                            A key with 2+ records must cite the hospital's official address.
  hospital_capabilities.csv one row per CONFIRMED capability, with the URL and the verbatim
                            quote that confirms it. A capability that has no row is "unknown".
                            There are no "no" rows: we never infer absence.

Pure functions only (no network); scripts/verify_curated.py checks quotes against the pages.
"""
import csv
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
CURATED_DIR = ROOT / "data" / "curated"

# Capability vocabulary. Wording follows the S3 capability gate (BUILD_SECTIONS.md 1.1, 02 §4).
# A row is added only when the source says it in so many words; e.g. a cath lab with
# day-time hours is `cath_lab` but not `cath_lab_24x7`.
CAPABILITIES = {
    "emergency_24x7": "Emergency department / casualty stated to be open 24 hours",
    "trauma_centre": "Stated to be a trauma centre (any level; level kept in the note/quote)",
    "cath_lab": "Has a cardiac catheterisation lab doing angioplasty (STEMI gate)",
    "cath_lab_24x7": "Cath lab / emergency angioplasty stated to be available round the clock",
    "stroke_thrombolysis": "Gives thrombolysis for acute ischaemic stroke",
    "stroke_thrombectomy": "Performs mechanical thrombectomy for stroke",
    "ct_scan": "Has a CT scanner",
    "neurosurgery": "Has a neurosurgery service",
    "burns": "Has a burns ward / burns unit",
    "nicu": "Has a neonatal intensive care unit",
    "picu": "Has a paediatric intensive care unit",
    "obstetrics_emergency": "Obstetric / gynaecology emergency stated to be available 24 hours",
    "blood_bank": "Has a blood bank / blood centre",
}
HOSPITAL_COLS = ["key", "official_name", "member_source", "member_ref", "address_source_url", "address_quote", "note"]
CAPABILITY_COLS = ["key", "capability", "source_url", "evidence_quote", "checked_on", "note"]
SOURCES = {"osm", "living_atlas"}


def read_csv(path: Path, cols: list[str]) -> list[dict]:
    with open(path, encoding="utf-8", newline="") as f:
        reader = csv.DictReader(f)
        if reader.fieldnames != cols:
            raise ValueError(f"{path.name}: columns {reader.fieldnames} != {cols}")
        rows = []
        for row in reader:
            if None in row:  # more fields than columns: an unquoted comma
                raise ValueError(f"{path.name} line {reader.line_num}: too many fields (quote text containing commas)")
            rows.append({k: (v or "").strip() for k, v in row.items()})
        return rows


def load(directory: Path = CURATED_DIR) -> tuple[list[dict], list[dict]]:
    return (read_csv(directory / "curated_hospitals.csv", HOSPITAL_COLS),
            read_csv(directory / "hospital_capabilities.csv", CAPABILITY_COLS))


def validate(hospitals: list[dict], capabilities: list[dict]) -> list[str]:
    errors = []
    members_of: dict[str, list[dict]] = {}
    owner: dict[tuple[str, str], str] = {}
    for i, h in enumerate(hospitals, 2):  # line numbers as seen in the CSV
        where = f"curated_hospitals.csv line {i}"
        if not h["key"] or not h["official_name"]:
            errors.append(f"{where}: key and official_name are required")
        if h["member_source"] not in SOURCES or "/" not in h["member_ref"]:
            errors.append(f"{where}: bad member {h['member_source']}:{h['member_ref']}")
        ref = (h["member_source"], h["member_ref"])
        if ref in owner and owner[ref] != h["key"]:
            errors.append(f"{where}: {ref[0]}:{ref[1]} already belongs to '{owner[ref]}'")
        owner[ref] = h["key"]
        members_of.setdefault(h["key"], []).append(h)
    for key, rows in members_of.items():
        if len({r["official_name"] for r in rows}) != 1:
            errors.append(f"hospital '{key}': rows disagree on official_name")
        if len(rows) > 1 and not all(r["address_source_url"].startswith("https://") and r["address_quote"] for r in rows):
            errors.append(f"hospital '{key}': linking {len(rows)} records needs address_source_url + address_quote on every row")

    seen = set()
    for i, c in enumerate(capabilities, 2):
        where = f"hospital_capabilities.csv line {i}"
        if c["key"] not in members_of:
            errors.append(f"{where}: unknown hospital key '{c['key']}'")
        if c["capability"] not in CAPABILITIES:
            errors.append(f"{where}: unknown capability '{c['capability']}'")
        if not c["source_url"].startswith(("https://", "http://")):
            errors.append(f"{where}: source_url missing")
        if not c["evidence_quote"].strip():
            errors.append(f"{where}: evidence_quote missing")
        if not c["checked_on"]:
            errors.append(f"{where}: checked_on missing")
        if (c["key"], c["capability"]) in seen:
            errors.append(f"{where}: duplicate {c['key']}/{c['capability']}")
        seen.add((c["key"], c["capability"]))
    return errors


def apply_same_as(groups: list[list[int]], recs: list[dict], hospitals: list[dict]):
    """Join the S1.4 merge groups that the reviewed list says are one hospital.

    groups: lists of indexes into recs (from hospital_merge.cluster)
    recs:   records with rec["source"]["source"] and rec["source"]["ref"]
    Returns (new_groups, {tuple(sorted(group)): key}, errors). A listed ref that is not in
    the data, or a group that would carry two curated keys, is an error (never guessed).
    """
    group_of = {}
    for gi, g in enumerate(groups):
        for i in g:
            group_of[(recs[i]["source"]["source"], recs[i]["source"]["ref"])] = gi

    errors, groups_for_key = [], {}
    for h in hospitals:
        ref = (h["member_source"], h["member_ref"])
        if ref not in group_of:
            errors.append(f"'{h['key']}': {ref[0]}:{ref[1]} is not in the hospital data (stale or wrong ref)")
            continue
        groups_for_key.setdefault(h["key"], set()).add(group_of[ref])

    key_of_group = {}
    for key, gis in groups_for_key.items():
        for gi in gis:
            if gi in key_of_group and key_of_group[gi] != key:
                errors.append(f"group {gi} would belong to both '{key_of_group[gi]}' and '{key}'")
            key_of_group[gi] = key

    joined: dict[str, list[int]] = {}
    out = []
    for gi, g in enumerate(groups):
        key = key_of_group.get(gi)
        if key is None:
            out.append(sorted(g))
        else:
            joined.setdefault(key, []).extend(g)
    keyed = {}
    for key, members in joined.items():
        g = sorted(members)
        out.append(g)
        keyed[tuple(g)] = key
    return out, keyed, errors
