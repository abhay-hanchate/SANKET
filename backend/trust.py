"""S9.1 trust metrics (plan.md §7; 00 "Truth check"), computed only from this session's events.

Claim       = a hospital answered "accepted" to a hold request.
Matched     = the ambulance then arrived at that hospital (crew tapped Arrived).
Not matched = the crew was turned away at that hospital's door (crew tapped Turned away).
Pending     = accepted, neither yet: counts for neither side.
Trust score = matched / (matched + not matched); None (shown as "unknown") with no settled claim.
2+ tried    = cases whose hold requests went to two or more different hospitals.
"""
from __future__ import annotations

import sqlite3


def per_hospital(conn: sqlite3.Connection) -> list[dict]:
    rows = conn.execute("""
        SELECT a.hospital_id, h.name,
               COUNT(*) AS claims,
               SUM(EXISTS (SELECT 1 FROM events e WHERE e.case_token = a.case_token AND e.hospital_id = a.hospital_id
                                                    AND e.type = 'arrived' AND e.id > a.id)) AS matched,
               SUM(EXISTS (SELECT 1 FROM events e WHERE e.case_token = a.case_token AND e.hospital_id = a.hospital_id
                                                    AND e.type = 'turned_away' AND e.id > a.id)) AS turned_away
        FROM events a JOIN hospitals h ON h.id = a.hospital_id
        WHERE a.type = 'accepted'
        GROUP BY a.hospital_id ORDER BY h.name""").fetchall()
    out = []
    for r in rows:
        settled = r["matched"] + r["turned_away"]
        out.append({"hospital_id": r["hospital_id"], "name": r["name"], "claims": r["claims"], "matched": r["matched"],
                    "turned_away": r["turned_away"], "pending": r["claims"] - settled,
                    "score": round(r["matched"] / settled, 3) if settled else None})
    return out


def tried_two_plus(conn: sqlite3.Connection) -> dict:
    r = conn.execute("""
        SELECT COUNT(*) AS cases, COALESCE(SUM(n >= 2), 0) AS two_plus FROM (
          SELECT c.case_token, (SELECT COUNT(DISTINCT e.hospital_id) FROM events e
                                WHERE e.case_token = c.case_token AND e.type = 'hold_sent') AS n
          FROM cases c)""").fetchone()
    return {"cases": r["cases"], "two_plus": r["two_plus"]}


def summary(conn: sqlite3.Connection) -> dict:
    hs = per_hospital(conn)
    m, t = sum(h["matched"] for h in hs), sum(h["turned_away"] for h in hs)
    return {"hospitals": hs, "overall": {"claims": sum(h["claims"] for h in hs), "matched": m, "turned_away": t,
                                         "score": round(m / (m + t), 3) if m + t else None},
            "tried": tried_two_plus(conn)}
