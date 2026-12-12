"""S4.4 ETA heartbeat (every 60 s) and team-ready checklist at ETA <= 10 min.

Source: 02_SOLUTION_SANKET.md §3 (T2 Activate row; update frequency) and BUILD_SECTIONS.md 1.5.
S5.2: the origin is the ambulance's latest device position (driver screen, `driver_position` events) when it is
at most POSITION_MAX_AGE_S old: basis="ambulance_position". Otherwise the live drive time from the PICKUP point,
basis="pickup_to_hospital", so no screen presents it as the ambulance's position.
"""
from __future__ import annotations

import json
import sqlite3
from datetime import datetime, timedelta, timezone
from typing import Callable

import crew

HEARTBEAT_S = 60          # 02 §3: "60 s ETA heartbeat"
TEAM_READY_MIN = 10       # 02 §3: T2 Activate at ETA <= 10 min
POSITION_MAX_AGE_S = 180  # our choice: 3 missed heartbeats; older positions are not "live"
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


def record_position(conn: sqlite3.Connection, token: str, lat: float, lon: float, accuracy_m: float | None,
                    now: datetime | None = None) -> None:
    t = (now or datetime.now(timezone.utc)).isoformat(timespec="seconds")
    with conn:
        conn.execute("INSERT INTO events(case_token, hospital_id, type, actor, payload, created_at) VALUES(?, NULL, 'driver_position', 'crew', ?, ?)",
                     (token, json.dumps({"lat": lat, "lon": lon, "accuracy_m": accuracy_m, "source": "device_geolocation"}), t))


def latest_position(conn: sqlite3.Connection, token: str, now: datetime | None = None) -> dict | None:
    """The newest driver position if it is at most POSITION_MAX_AGE_S old, else None."""
    e = conn.execute("SELECT payload, created_at FROM events WHERE case_token = ? AND type = 'driver_position' ORDER BY id DESC LIMIT 1",
                     (token,)).fetchone()
    if e is None:
        return None
    age = ((now or datetime.now(timezone.utc)) - datetime.fromisoformat(e["created_at"])).total_seconds()
    return {**json.loads(e["payload"]), "at": e["created_at"]} if age <= POSITION_MAX_AGE_S else None


def record_dead_zone(conn: sqlite3.Connection, token: str, d: dict, now: datetime | None = None) -> dict | None:
    """S5.4 / 02 §6 pre-flush: the crew is about to enter a tunnel. Logs a dead_zone event for the case's destination and
    returns the message for the hospital: name, length, and when the ambulance should be back in signal
    (now + entry_in_s from the device + time_in_s from GraphHopper, both free-flow estimates)."""
    case = conn.execute("SELECT destination_hospital_id FROM cases WHERE case_token = ?", (token,)).fetchone()
    if case is None:
        return None
    t = now or datetime.now(timezone.utc)
    back = None
    if d.get("time_in_s") is not None and d.get("entry_in_s") is not None:
        back = (t + timedelta(seconds=d["entry_in_s"] + d["time_in_s"])).isoformat(timespec="seconds")
    payload = {"tunnel_id": d.get("tunnel_id"), "name": d.get("name"), "length_m": d.get("length_m"), "entry_in_s": d.get("entry_in_s"),
               "time_in_s": d.get("time_in_s"), "expected_back_at": back, "basis": "free_flow_estimate"}
    at = t.isoformat(timespec="seconds")
    with conn:
        conn.execute("INSERT INTO events(case_token, hospital_id, type, actor, payload, created_at) VALUES(?, ?, 'dead_zone', 'crew', ?, ?)",
                     (token, case["destination_hospital_id"], json.dumps(payload), at))
    return {"type": "dead_zone", "case_token": token, "hospital_id": case["destination_hospital_id"], **payload, "at": at}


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
    pos = latest_position(conn, case["case_token"], now)
    if pos:
        origin, basis = (pos["lat"], pos["lon"]), "ambulance_position"
    else:
        origin, basis = (case["pickup_lat"], case["pickup_lon"]), "pickup_to_hospital"
    r = ranges(origin, {hid: (h["lat"], h["lon"])})[hid]
    eta = {"type": "eta", "case_token": case["case_token"], "hospital_id": hid, "range_min": r.get("range_min"),
           "free_flow_min": r.get("free_flow_min"), "error": r.get("error"), "basis": basis,
           "position_at": pos["at"] if pos else None, "at": t}
    out = [eta]
    with conn:
        conn.execute("INSERT INTO events(case_token, hospital_id, type, actor, payload, created_at) VALUES(?, ?, 'eta_update', 'system', ?, ?)",
                     (case["case_token"], hid, json.dumps({k: eta[k] for k in ("range_min", "free_flow_min", "error", "basis", "position_at")}), t))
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


def incoming(conn: sqlite3.Connection, hospital_id: str, now: datetime | None = None) -> list[dict]:
    """Accepted cases heading to this hospital, with the latest ETA and the team-ready checklist if triggered."""
    out = []
    for c in accepted_cases(conn):
        if c["destination_hospital_id"] != hospital_id:
            continue
        e = conn.execute("SELECT payload, created_at FROM events WHERE case_token = ? AND hospital_id = ? AND type = 'eta_update' "
                         "ORDER BY id DESC LIMIT 1", (c["case_token"], hospital_id)).fetchone()
        tr = conn.execute("SELECT payload, created_at FROM events WHERE case_token = ? AND hospital_id = ? AND type = 'team_ready' "
                          "ORDER BY id DESC LIMIT 1", (c["case_token"], hospital_id)).fetchone()
        dz = conn.execute("SELECT payload, created_at FROM events WHERE case_token = ? AND type = 'dead_zone' ORDER BY id DESC LIMIT 1",
                          (c["case_token"],)).fetchone()
        dzp = {**json.loads(dz["payload"]), "at": dz["created_at"]} if dz else None
        if dzp and not (dzp["expected_back_at"] and dzp["expected_back_at"] > (now or datetime.now(timezone.utc)).isoformat(timespec="seconds")):
            dzp = None  # only while the ambulance is expected to be inside or just entering
        out.append({"case_token": c["case_token"], "condition": c["condition"], "age_band": c["age_band"], "sex": c["sex"], "dead_zone": dzp, "crew_update": crew.latest(conn, c["case_token"]),
                    "eta": {**json.loads(e["payload"]), "at": e["created_at"]} if e else None,
                    "team_ready": {**json.loads(tr["payload"]), "at": tr["created_at"]} if tr else None})
    return out
