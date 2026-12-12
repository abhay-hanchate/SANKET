"""S3.2 candidate filter: stabilise-first, capability gate, 60-minute limit (BUILD_SECTIONS.md 1.1).

Steps (lexicographic; no scores or weights):
  1. Stabilise-first: cardiac arrest, unmanageable airway, imminent delivery -> the nearest emergency
     department first (requirement: emergency_24x7).
  2. Capability gate per condition. A hospital is "confirmed" when every required capability has a
     quoted source, otherwise "unconfirmed". Unconfirmed hospitals are KEPT and labelled, never hidden
     (absence of a source means unknown, not "no").
  3. Excluded for this case: hospitals that declined it or let the request time out (events table).
  4. Shortlist for routing: the nearest N confirmed and the nearest N unconfirmed by straight-line
     distance. N only limits how many routes S3.3 computes; straight-line distance never ranks anything.
  5. 60-minute limit on the SLOW end of the drive-time range (Cabot 2026 / ACS regional constraint),
     applied once S3.3 supplies the ranges. A hospital whose range is unknown is kept and marked so.
"""
import math
import sqlite3
from dataclasses import asdict, dataclass, field
from typing import Callable

import db
import ranking
import routing

STABILISE_FIRST = {"cardiac_arrest", "airway", "imminent_delivery"}

# condition -> capabilities that must all be confirmed (BUILD_SECTIONS.md 1.1 step 2)
REQUIREMENTS: dict[str, list[str]] = {
    "cardiac_arrest": ["emergency_24x7"],
    "airway": ["emergency_24x7"],
    "imminent_delivery": ["emergency_24x7"],
    "stemi": ["cath_lab"],
    "stroke": ["ct_scan", "stroke_thrombolysis"],
    "major_trauma": ["trauma_centre"],
    # plan says OT + blood + NICU; we have no "OT" capability in the data, so the obstetric
    # emergency service stands in for it. Stated in REQUIREMENT_NOTES and on screen.
    "obstetric": ["obstetrics_emergency", "blood_bank", "nicu"],
    "burns": ["burns"],
    "other": ["emergency_24x7"],
}
REQUIREMENT_NOTES = {
    "obstetric": "OT (operating theatre) is not in our capability data; obstetric emergency service is used instead",
}
RULE_SOURCES = {
    "gate": "ACS 2021 field triage: highest-level capable centre within regional constraints (BUILD_SECTIONS.md 1.1)",
    "time_limit": "Cabot 2026 / ACS regional constraint: slow end of the drive time <= 60 min",
    "stabilise_first": "02 §4 stabilisation rule: nearest ED first for arrest, airway, imminent delivery",
}
TIME_LIMIT_MIN = 60
SHORTLIST_EACH = 8  # routing budget per group (confirmed / unconfirmed); not a ranking parameter
EXCLUDING_EVENTS = ("declined", "timeout")


def haversine_m(lat1: float, lon1: float, lat2: float, lon2: float) -> float:
    r = 6371008.8
    p1, p2 = math.radians(lat1), math.radians(lat2)
    a = math.sin((p2 - p1) / 2) ** 2 + math.cos(p1) * math.cos(p2) * math.sin(math.radians(lon2 - lon1) / 2) ** 2
    return 2 * r * math.asin(math.sqrt(a))


@dataclass
class Candidate:
    hospital_id: str
    name: str
    lat: float
    lon: float
    gate: str                      # "confirmed" | "unconfirmed"
    required: list[str]
    confirmed: list[str]           # required capabilities with a quoted source
    missing: list[str]             # required capabilities with no source (unknown)
    straight_line_m: int
    drive_min: tuple[float, float] | None = None   # (fast, slow) from S3.3; None = unknown
    within_limit: bool | None = None               # None until a drive-time range is known
    notes: list[str] = field(default_factory=list)


def gate(caps: set[str], condition: str) -> tuple[str, list[str], list[str]]:
    required = REQUIREMENTS[condition]
    have = [c for c in required if c in caps]
    missing = [c for c in required if c not in caps]
    return ("confirmed" if not missing else "unconfirmed"), have, missing


def excluded_for_case(conn: sqlite3.Connection, case_token: str) -> set[str]:
    rows = conn.execute(
        f"SELECT DISTINCT hospital_id FROM events WHERE case_token = ? AND hospital_id IS NOT NULL "
        f"AND type IN ({','.join('?' * len(EXCLUDING_EVENTS))})", (case_token, *EXCLUDING_EVENTS))
    return {r[0] for r in rows}


def shortlist(conn: sqlite3.Connection, condition: str, lat: float, lon: float,
              exclude: set[str] = frozenset(), each: int = SHORTLIST_EACH) -> dict:
    if condition not in REQUIREMENTS:
        raise ValueError(f"unknown condition {condition!r}")
    caps: dict[str, set[str]] = {}
    for r in conn.execute("SELECT hospital_id, capability FROM hospital_capabilities"):
        caps.setdefault(r[0], set()).add(r[1])
    groups: dict[str, list[Candidate]] = {"confirmed": [], "unconfirmed": []}
    for r in conn.execute("SELECT id, name, lat, lon FROM hospitals"):
        if r["id"] in exclude:
            continue
        g, have, missing = gate(caps.get(r["id"], set()), condition)
        groups[g].append(Candidate(r["id"], r["name"], r["lat"], r["lon"], g, REQUIREMENTS[condition], have, missing,
                                   round(haversine_m(lat, lon, r["lat"], r["lon"]))))
    for g in groups.values():
        g.sort(key=lambda c: c.straight_line_m)
    return {
        "condition": condition,
        "stabilise_first": condition in STABILISE_FIRST,
        "required": REQUIREMENTS[condition],
        "requirement_note": REQUIREMENT_NOTES.get(condition),
        "excluded": sorted(exclude),
        "confirmed": groups["confirmed"][:each],
        "unconfirmed": groups["unconfirmed"][:each],
        "counts": {k: len(v) for k, v in groups.items()},
        "rules": RULE_SOURCES,
    }


def apply_time_limit(cands: list[Candidate], ranges: dict[str, tuple[float, float] | None],
                     limit: float = TIME_LIMIT_MIN) -> tuple[list[Candidate], list[Candidate]]:
    """(kept, over_limit). Uses the slow end of each range; an unknown range is kept, never dropped."""
    kept, over = [], []
    for c in cands:
        rng = ranges.get(c.hospital_id)
        c.drive_min = rng
        if rng is None:
            c.within_limit = None
            c.notes.append("drive_time_unknown")
            kept.append(c)
        elif rng[1] <= limit:
            c.within_limit = True
            kept.append(c)
        else:
            c.within_limit = False
            over.append(c)
    return kept, over


def for_case(conn: sqlite3.Connection, case_token: str, each: int = SHORTLIST_EACH) -> dict | None:
    case = conn.execute("SELECT * FROM cases WHERE case_token = ?", (case_token,)).fetchone()
    if case is None:
        return None
    base = {"case_token": case_token, "condition": case["condition"]}
    if case["pickup_lat"] is None or case["pickup_lon"] is None:
        # no invented origin: without the device location there is nothing to measure from
        return {**base, "error": "pickup_unknown"}
    out = shortlist(conn, case["condition"], case["pickup_lat"], case["pickup_lon"],
                    excluded_for_case(conn, case_token), each)
    out["confirmed"] = [asdict(c) for c in out["confirmed"]]
    out["unconfirmed"] = [asdict(c) for c in out["unconfirmed"]]
    return {**base, **out, "pickup": {"lat": case["pickup_lat"], "lon": case["pickup_lon"]}}


def with_ranges(out: dict, traffic_get: Callable[[float, float], dict], route_fn: Callable = routing.graphhopper_route,
                flood_areas: list[dict] | None = None) -> dict:
    """S3.3/S3.4: drive-time range per shortlisted hospital (avoiding active flood areas), then the 60-min limit."""
    if out.get("error"):
        return out
    origin = (out["pickup"]["lat"], out["pickup"]["lon"])
    cands = out["confirmed"] + out["unconfirmed"]
    ranges = routing.ranges_for(origin, {c["hospital_id"]: (c["lat"], c["lon"]) for c in cands}, traffic_get,
                                route_fn, flood_areas)
    for group in ("confirmed", "unconfirmed"):
        objs = [Candidate(**{k: v for k, v in c.items() if k in Candidate.__dataclass_fields__}) for c in out[group]]
        rmap = {c.hospital_id: (tuple(ranges[c.hospital_id]["range_min"]) if ranges[c.hospital_id].get("range_min") else None)
                for c in objs}
        kept, over = apply_time_limit(objs, rmap)
        out[group] = [{**asdict(c), "route": ranges[c.hospital_id]} for c in kept]
        out.setdefault("over_limit", []).extend({**asdict(c), "route": ranges[c.hospital_id]} for c in over)
    out["time_limit_min"] = TIME_LIMIT_MIN
    return out


class CandidateService:
    def __init__(self, path=db.DEFAULT_DB):
        self.path = path

    def with_routes(self, case_token: str, traffic_get: Callable[[float, float], dict],
                    route_fn: Callable = routing.graphhopper_route, flood_areas: list[dict] | None = None) -> dict | None:
        out = self.get(case_token)
        if out is None:
            return None
        out = with_ranges(out, traffic_get, route_fn, flood_areas)
        conn = db.connect(self.path)
        try:
            return ranking.rank(out, ranking.accepted_for_case(conn, case_token))
        finally:
            conn.close()

    def get(self, case_token: str) -> dict | None:
        conn = db.connect(self.path)
        try:
            return for_case(conn, case_token)
        finally:
            conn.close()

