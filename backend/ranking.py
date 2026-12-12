"""S3.5: tier, then time (BUILD_SECTIONS.md 1.1 steps 4-6). No scores, no weights.

T1 = this hospital accepted this case (hospital-screen event). T2 = capability confirmed, readiness unknown.
T3 = capability unconfirmed. Within a tier: slow end of the drive-time range; unknown range last.
"Reported ready recently" needs the hospital screen (S4) and a sourced window, so it is not used yet.
Reasons are returned as codes + values; the screen turns them into words in the user's language.
"""
from __future__ import annotations

import math
import sqlite3

TOP_N = 3

# Bypass-check thresholds. Only conditions with a published figure; everything else shows the difference only.
BYPASS_THRESHOLDS = {
    "stroke": {"minutes": 43, "source": "D'Anna et al., JAHA 2026 (19 studies, 16,485 patients)",
               "url": "https://doi.org/10.1161/JAHA.125.044364",
               "note": "Large-vessel stroke: go direct to the specialist centre when the transfer delay it avoids exceeds ~43 min."},
}


def accepted_for_case(conn: sqlite3.Connection, case_token: str) -> set[str]:
    rows = conn.execute("SELECT DISTINCT hospital_id FROM events WHERE case_token = ? AND type = 'accepted' "
                        "AND actor = 'hospital_screen' AND hospital_id IS NOT NULL", (case_token,)).fetchall()
    return {r[0] for r in rows}


def _slow(c: dict) -> float:
    r = c["route"].get("range_min")
    return r[1] if r else math.inf


def rank(out: dict, accepted: set[str]) -> dict:
    """Adds ranked (all within-limit candidates in order, each with tier + reason), top, bypass."""
    if out.get("error"):
        return out
    ranked = []
    for c in out["confirmed"] + out["unconfirmed"]:
        tier = 1 if c["hospital_id"] in accepted else 2 if c["gate"] == "confirmed" else 3
        ranked.append({**c, "tier": tier})
    ranked.sort(key=lambda c: (c["tier"], _slow(c), c["route"].get("free_flow_min") or math.inf))
    for i, c in enumerate(ranked):
        c["rank"] = i + 1
        c["reason"] = {
            "tier": c["tier"], "stabilise_first": bool(out.get("stabilise_first")),
            "confirmed": c["confirmed"], "missing": c["missing"],
            "range_min": c["route"].get("range_min"), "fastest_in_tier": i == 0 or ranked[i - 1]["tier"] != c["tier"],
            "flood_avoided": c["route"].get("flood_avoided") or [],
        }
    out["ranked"] = ranked
    out["top"] = ranked[:TOP_N]
    out["bypass"] = bypass(ranked, out.get("condition"))
    return out


def bypass(ranked: list[dict], condition: str | None) -> dict | None:
    """If a closer hospital exists than the recommended one, say how much further the recommendation is."""
    known = [c for c in ranked if _slow(c) != math.inf]
    if not ranked or not known or _slow(ranked[0]) == math.inf:
        return None
    nearest = min(known, key=_slow)
    if nearest["hospital_id"] == ranked[0]["hospital_id"]:
        return None
    extra = _slow(ranked[0]) - _slow(nearest)
    if extra <= 0:
        return None
    th = BYPASS_THRESHOLDS.get(condition or "")
    return {"recommended_id": ranked[0]["hospital_id"], "nearest_id": nearest["hospital_id"], "nearest_name": nearest["name"],
            "nearest_gate": nearest["gate"], "extra_min": extra, "threshold": th,
            "within_threshold": None if th is None else extra <= th["minutes"]}
