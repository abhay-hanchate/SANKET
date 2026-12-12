"""S4.1 readiness handshake: state machine per (case, hospital) + WebSocket hub.

Protocol (02_SOLUTION_SANKET.md §3):
  T0 heads-up  -> condition category only, no personal data; hospital may flag "cannot take".
  T1 hold      -> age band, sex, condition, vitals (no name); ACK or decline within 90 s; silence = decline.
The state is never stored separately: it is replayed from the events table, so the log is the truth.
"""
from __future__ import annotations

import asyncio
import json
import sqlite3
from datetime import datetime, timedelta, timezone

from fastapi import WebSocket

HOLD_TIMEOUT_S = 90  # [ASM default] in 02_SOLUTION_SANKET.md §3, T1 row

# event type -> (states it may follow, resulting state)
TRANSITIONS: dict[str, tuple[tuple[str | None, ...], str]] = {
    "heads_up_sent": ((None,), "heads_up"),
    "cannot_take": (("heads_up",), "cannot_take"),
    "hold_sent": ((None, "heads_up", "cannot_take"), "hold_pending"),
    "accepted": (("hold_pending",), "accepted"),
    "declined": (("hold_pending",), "declined"),
    "timeout": (("hold_pending",), "timeout"),
}
HANDSHAKE_EVENTS = tuple(TRANSITIONS)
FINAL = {"accepted", "declined", "timeout"}
DECLINE_REASONS = ("no_bed", "team_unavailable", "equipment_down", "on_diversion", "other")
ACTOR = {"heads_up_sent": "dispatcher", "hold_sent": "dispatcher", "timeout": "system",
         "cannot_take": "hospital_screen", "accepted": "hospital_screen", "declined": "hospital_screen"}


class InvalidTransition(ValueError):
    pass


def next_state(state: str | None, event: str) -> str:
    if event not in TRANSITIONS:
        raise InvalidTransition(f"unknown event {event}")
    allowed, to = TRANSITIONS[event]
    if state not in allowed:
        raise InvalidTransition(f"{event} not allowed from {state or 'none'}")
    return to


def now_iso() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def history(conn: sqlite3.Connection, case_token: str, hospital_id: str) -> list[sqlite3.Row]:
    q = f"SELECT * FROM events WHERE case_token = ? AND hospital_id = ? AND type IN ({','.join('?' * len(HANDSHAKE_EVENTS))}) ORDER BY id"
    return conn.execute(q, (case_token, hospital_id, *HANDSHAKE_EVENTS)).fetchall()


def state_of(conn: sqlite3.Connection, case_token: str, hospital_id: str) -> dict:
    s, deadline, reason, at = None, None, None, None
    for e in history(conn, case_token, hospital_id):
        s = next_state(s, e["type"])
        p = json.loads(e["payload"] or "{}")
        at = e["created_at"]
        if e["type"] == "hold_sent":
            deadline = p.get("deadline")
        if e["type"] in ("declined", "cannot_take"):
            reason = p.get("reason")
    return {"case_token": case_token, "hospital_id": hospital_id, "state": s, "deadline": deadline,
            "reason": reason, "updated_at": at}


def _case(conn, token):
    return conn.execute("SELECT * FROM cases WHERE case_token = ?", (token,)).fetchone()


def card(conn: sqlite3.Connection, case_token: str, level: str) -> dict:
    """What the hospital is shown. Heads-up: condition only. Hold: + age band, sex, vitals. Never a name."""
    c = _case(conn, case_token)
    out = {"case_token": case_token, "condition": c["condition"]}
    if level == "hold":
        out |= {"age_band": c["age_band"], "sex": c["sex"], "vitals": json.loads(c["vitals"]) if c["vitals"] else None}
    return out


def apply(conn: sqlite3.Connection, case_token: str, hospital_id: str, event: str, payload: dict | None = None,
          at: datetime | None = None) -> dict:
    """Validate and record one handshake event. Raises LookupError (unknown case/hospital) or InvalidTransition."""
    if _case(conn, case_token) is None:
        raise LookupError("unknown case token")
    if conn.execute("SELECT 1 FROM hospitals WHERE id = ?", (hospital_id,)).fetchone() is None:
        raise LookupError("unknown hospital")
    payload = dict(payload or {})
    if event in ("declined", "cannot_take") and payload.get("reason") not in DECLINE_REASONS:
        raise InvalidTransition("a decline needs a reason from the list")
    t = at or datetime.now(timezone.utc)
    with conn:  # the check and the insert in one transaction
        cur = state_of(conn, case_token, hospital_id)["state"]
        next_state(cur, event)
        if event == "hold_sent":
            payload["deadline"] = (t + timedelta(seconds=HOLD_TIMEOUT_S)).isoformat(timespec="seconds")
        conn.execute("INSERT INTO events(case_token, hospital_id, type, actor, payload, created_at) VALUES(?, ?, ?, ?, ?, ?)",
                     (case_token, hospital_id, event, ACTOR[event], json.dumps(payload), t.isoformat(timespec="seconds")))
    return state_of(conn, case_token, hospital_id)


def inbox(conn: sqlite3.Connection, hospital_id: str) -> list[dict]:
    """Open requests for a hospital screen (heads-up or hold pending), newest first, with the allowed card."""
    rows = conn.execute("SELECT DISTINCT case_token FROM events WHERE hospital_id = ? AND type IN ('heads_up_sent','hold_sent')",
                        (hospital_id,)).fetchall()
    out = []
    for (tok,) in rows:
        st = state_of(conn, tok, hospital_id)
        if st["state"] in ("heads_up", "hold_pending"):
            out.append({**st, "card": card(conn, tok, "hold" if st["state"] == "hold_pending" else "heads_up")})
    return sorted(out, key=lambda r: r["updated_at"], reverse=True)


class Hub:
    """In-memory WebSocket channels: 'hospital:<id>', 'case:<token>', 'dispatcher'. One process only."""

    def __init__(self):
        self.channels: dict[str, set[WebSocket]] = {}

    async def join(self, channel: str, ws: WebSocket):
        await ws.accept()
        self.channels.setdefault(channel, set()).add(ws)

    def leave(self, channel: str, ws: WebSocket):
        self.channels.get(channel, set()).discard(ws)

    async def send(self, channel: str, message: dict):
        dead = []
        for ws in list(self.channels.get(channel, ())):
            try:
                await ws.send_json(message)
            except Exception:  # closed socket: drop it, others still get the message
                dead.append(ws)
        for ws in dead:
            self.leave(channel, ws)

    async def publish(self, st: dict):
        msg = {"type": "handshake", **st}
        await asyncio.gather(self.send(f"hospital:{st['hospital_id']}", msg),
                             self.send(f"case:{st['case_token']}", msg), self.send("dispatcher", msg))


hub = Hub()
