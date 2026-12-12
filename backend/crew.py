"""S5.6 crew condition update in 3 taps (02 §3 "event-driven: vitals deteriorate, diagnosis changes"; 02 §5).

Tap 1 condition (the case's current one pre-selected), tap 2 trend (better / same / worse), tap 3 send.
The case's condition is updated if it changed, a crew_update event is logged for the destination hospital,
and the message is pushed live. Only crew input: nothing is inferred.
"""
from __future__ import annotations

import json
import sqlite3
from datetime import datetime, timezone
from typing import Literal

import handshake
import sms

Trend = Literal["better", "same", "worse"]


def record_update(conn: sqlite3.Connection, token: str, condition: str, trend: str, now: datetime | None = None) -> dict | None:
    case = conn.execute("SELECT condition, destination_hospital_id FROM cases WHERE case_token = ?", (token,)).fetchone()
    if case is None:
        return None
    at = (now or datetime.now(timezone.utc)).isoformat(timespec="seconds")
    payload = {"condition": condition, "previous_condition": case["condition"], "trend": trend,
               "condition_changed": condition != case["condition"]}
    with conn:
        if payload["condition_changed"]:
            conn.execute("UPDATE cases SET condition = ? WHERE case_token = ?", (condition, token))
        conn.execute("INSERT INTO events(case_token, hospital_id, type, actor, payload, created_at) VALUES(?, ?, 'crew_update', 'crew', ?, ?)",
                     (token, case["destination_hospital_id"], json.dumps(payload), at))
    return {"type": "crew_update", "case_token": token, "hospital_id": case["destination_hospital_id"], **payload, "at": at}


def latest(conn: sqlite3.Connection, token: str) -> dict | None:
    e = conn.execute("SELECT payload, created_at FROM events WHERE case_token = ? AND type = 'crew_update' ORDER BY id DESC LIMIT 1",
                     (token,)).fetchone()
    return {**json.loads(e["payload"]), "at": e["created_at"]} if e else None


def arrive(conn: sqlite3.Connection, token: str, now: datetime | None = None) -> dict | None:
    """S8.1: the crew taps Arrived. The case becomes 'arrived' (no longer active), an arrived event is logged,
    and the family is told. Tapping again changes nothing."""
    case = conn.execute("SELECT status, destination_hospital_id FROM cases WHERE case_token = ?", (token,)).fetchone()
    if case is None:
        return None
    at = (now or datetime.now(timezone.utc)).isoformat(timespec="seconds")
    if case["status"] != "open":
        return {"type": "arrived", "case_token": token, "hospital_id": case["destination_hospital_id"], "already": True, "at": at}
    with conn:
        conn.execute("UPDATE cases SET status = 'arrived', updated_at = ? WHERE case_token = ?", (at, token))
        conn.execute("INSERT INTO events(case_token, hospital_id, type, actor, payload, created_at) VALUES(?, ?, 'arrived', 'crew', NULL, ?)",
                     (token, case["destination_hospital_id"], at))
        sms.send_sms(conn, token, "arrived", now)
    return {"type": "arrived", "case_token": token, "hospital_id": case["destination_hospital_id"], "already": False, "at": at}


def turned_away(conn: sqlite3.Connection, token: str, now: datetime | None = None) -> tuple[dict, list[dict]] | None:
    """S9.1: the crew was refused at the door of the current destination. Logged as turned_away (the trust score's
    "not matched"), then the case re-routes to the standby at once, as for a decline (Never-Wait)."""
    case = conn.execute("SELECT status, destination_hospital_id FROM cases WHERE case_token = ?", (token,)).fetchone()
    if case is None or case["destination_hospital_id"] is None:
        return None
    t = now or datetime.now(timezone.utc)
    at = t.isoformat(timespec="seconds")
    hid = case["destination_hospital_id"]
    with conn:
        conn.execute("INSERT INTO events(case_token, hospital_id, type, actor, payload, created_at) VALUES(?, ?, 'turned_away', 'crew', NULL, ?)",
                     (token, hid, at))
        if case["status"] == "arrived":  # refused after the Arrived tap: the case is active again
            conn.execute("UPDATE cases SET status = 'open', updated_at = ? WHERE case_token = ?", (at, token))
    return {"type": "turned_away", "case_token": token, "hospital_id": hid, "at": at}, handshake.after_no(conn, token, hid, t)
