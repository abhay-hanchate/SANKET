"""S4.4 ETA heartbeat (every 60 s) and team-ready checklist at ETA <= 10 min.

Source: 02_SOLUTION_SANKET.md §3 (T2 Activate row; update frequency) and BUILD_SECTIONS.md 1.5.
Until the driver screen (S5) sends the ambulance's live position, the ETA is the live drive time from the
PICKUP point to the hospital, labelled basis="pickup_to_hospital" so no screen presents it as the ambulance's position.
"""
from __future__ import annotations

import json
import sqlite3
from datetime import datetime, timezone
from typing import Callable

HEARTBEAT_S = 60          # 02 §3: "60 s ETA heartbeat"
TEAM_READY_MIN = 10       # 02 §3: T2 Activate at ETA <= 10 min
# 02 §3 T2 row, word for word as checklist items. Conditions without a listed checklist get none (shown as such).
CHECKLISTS = {
    "stemi": ["activate_cath_lab"],
    "stroke": ["stroke_code", "ct_on_hold"],
    "major_trauma": ["trauma_call", "o_neg_2_units"],
    "obstetric": ["ot_ready", "nicu_ready"],
}


def accepted_cases(conn: sqlite3.Connection) -> list[sqlite3.Row]:
    """Open cases whose current destination accepted the hold."""
    return conn.execute("""
        SELECT c.* FROM cases c WHERE c.status = 'open' AND c.destination_hospital_id IS NOT NULL
          AND c.pickup_lat IS NOT NULL AND EXISTS (
            SELECT 1 FROM events e WHERE e.case_token = c.case_token AND e.hospital_id = c.destination_hospital_id
              AND e.type = 'accepted')""").fetchall()


def team_ready_sent(conn, token, hid) -> bool:
    return conn.execute("SELECT 1 FROM events WHERE case_token = ? AND hospital_id = ? AND type = 'team_ready'",
                        (token, hid)).fetchone() is not None


def update(conn: sqlite3.Connection, case: sqlite3.Row, ranges: Callable[[tuple, dict], dict],
           now: datetime | None = None) -> list[dict]:
    """One heartbeat for one case: log eta_update; the first time the fast end is <= 10 min, log team_ready.
    `ranges(origin, {hid: (lat, lon)})` is routing.ranges_for with live traffic bound in."""
    t = (now or datetime.now(timezone.utc)).isoformat(timespec="seconds")
    hid = case["destination_hospital_id"]
    h = conn.execute("SELECT lat, lon FROM hospitals WHERE id = ?", (hid,)).fetchone()
    r = ranges((case["pickup_lat"], case["pickup_lon"]), {hid: (h["lat"], h["lon"])})[hid]
    eta = {"type": "eta", "case_token": case["case_token"], "hospital_id": hid, "range_min": r.get("range_min"),
           "free_flow_min": r.get("free_flow_min"), "error": r.get("error"), "basis": "pickup_to_hospital", "at": t}
    out = [eta]
    with conn:
        conn.execute("INSERT INTO events(case_token, hospital_id, type, actor, payload, created_at) VALUES(?, ?, 'eta_update', 'system', ?, ?)",
                     (case["case_token"], hid, json.dumps({k: eta[k] for k in ("range_min", "free_flow_min", "error", "basis")}), t))
        fast = r["range_min"][0] if r.get("range_min") else None
        if fast is not None and fast <= TEAM_READY_MIN and not team_ready_sent(conn, case["case_token"], hid):
            items = CHECKLISTS.get(case["condition"] or "", [])
            conn.execute("INSERT INTO events(case_token, hospital_id, type, actor, payload, created_at) VALUES(?, ?, 'team_ready', 'system', ?, ?)",
                         (case["case_token"], hid, json.dumps({"checklist": items, "eta_fast_min": fast}), t))
            out.append({"type": "team_ready", "case_token": case["case_token"], "hospital_id": hid, "checklist": items, "at": t})
    return out


def beat(conn: sqlite3.Connection, ranges: Callable[[tuple, dict], dict], now: datetime | None = None) -> list[dict]:
    out = []
    for c in accepted_cases(conn):
        out += update(conn, c, ranges, now)
    return out


def incoming(conn: sqlite3.Connection, hospital_id: str) -> list[dict]:
    """Accepted cases heading to this hospital, with the latest ETA and the team-ready checklist if triggered."""
    out = []
    for c in accepted_cases(conn):
        if c["destination_hospital_id"] != hospital_id:
            continue
        e = conn.execute("SELECT payload, created_at FROM events WHERE case_token = ? AND hospital_id = ? AND type = 'eta_update' "
                         "ORDER BY id DESC LIMIT 1", (c["case_token"], hospital_id)).fetchone()
        tr = conn.execute("SELECT payload, created_at FROM events WHERE case_token = ? AND hospital_id = ? AND type = 'team_ready' "
                          "ORDER BY id DESC LIMIT 1", (c["case_token"], hospital_id)).fetchone()
        out.append({"case_token": c["case_token"], "condition": c["condition"], "age_band": c["age_band"], "sex": c["sex"],
                    "eta": {**json.loads(e["payload"]), "at": e["created_at"]} if e else None,
                    "team_ready": {**json.loads(tr["payload"]), "at": tr["created_at"]} if tr else None})
    return out
