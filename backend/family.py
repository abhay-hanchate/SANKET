"""S7.1 family page data (02 §5 "Family view"; plan.md screen 4).

What the family sees for a case token: the hospital (name, address, phone, each with its source),
the latest ETA from the 60 s heartbeat with its basis and time, the hospital's answer, any switch to the backup,
and a tunnel pause. Never the condition, vitals, age band or sex (no diagnosis), and no payment text (features.csv S7.1).
"""
from __future__ import annotations

import json
import sqlite3
from datetime import datetime, timezone

import handshake
import hospitals

CHIP = {"accepted": "confirmed", "hold_pending": "waiting", "heads_up": "waiting", "cannot_take": "waiting",
        "declined": "rerouting", "timeout": "rerouting", None: "not_asked"}


def _first(sources: list[dict], key: str) -> dict | None:
    s = next((s for s in sources if s.get(key)), None)
    return {"value": s[key], "source": s["source"], "url": s.get("url")} if s else None


def view(conn: sqlite3.Connection, token: str, now: datetime | None = None) -> dict | None:
    case = conn.execute("SELECT case_token, status, destination_hospital_id FROM cases WHERE case_token = ?", (token,)).fetchone()
    if case is None:
        return None
    out = {"case_token": token, "case_status": case["status"], "hospital": None, "answer": None, "eta": None,
           "switch": handshake.last_switch(conn, token), "dead_zone": None}
    hid = case["destination_hospital_id"]
    if hid is None:
        return out
    h = hospitals.detail(conn, hid)
    out["hospital"] = {"id": hid, "name": h["name"], "lat": h["lat"], "lon": h["lon"], "location_from": h["location_from"],
                       "address": _first(h["sources"], "address"), "phone": _first(h["sources"], "phone")}
    out["answer"] = CHIP[handshake.state_of(conn, token, hid)["state"]]
    e = conn.execute("SELECT payload, created_at FROM events WHERE case_token = ? AND hospital_id = ? AND type = 'eta_update' "
                     "ORDER BY id DESC LIMIT 1", (token, hid)).fetchone()
    if e:
        p = json.loads(e["payload"])
        out["eta"] = {"range_min": p.get("range_min"), "basis": p.get("basis"), "at": e["created_at"]}
    dz = conn.execute("SELECT payload FROM events WHERE case_token = ? AND type = 'dead_zone' ORDER BY id DESC LIMIT 1", (token,)).fetchone()
    if dz:
        p = json.loads(dz["payload"])
        if p.get("expected_back_at") and p["expected_back_at"] > (now or datetime.now(timezone.utc)).isoformat(timespec="seconds"):
            out["dead_zone"] = {"expected_back_at": p["expected_back_at"]}
    return out
