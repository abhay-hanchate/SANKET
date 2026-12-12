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

import sms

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
          at: datetime | None = None, actor: str | None = None) -> dict:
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
                     (case_token, hospital_id, event, actor or ACTOR[event], json.dumps(payload), t.isoformat(timespec="seconds")))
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


# ---- S4.3 silence = decline, standby ----------------------------------------------------
SWEEP_S = 1  # how often the server checks for expired holds (design setting; the 90 s rule is the sourced part)


def pending_holds(conn: sqlite3.Connection) -> list[tuple[str, str]]:
    rows = conn.execute("SELECT DISTINCT case_token, hospital_id FROM events WHERE type = 'hold_sent'").fetchall()
    return [(r[0], r[1]) for r in rows]


def expire_due(conn: sqlite3.Connection, now: datetime | None = None) -> list[dict]:
    """Write 'timeout' for every hold whose 90 s passed with no answer, then switch to the standby.
    Returns every state/destination change, for pushing to screens."""
    now = now or datetime.now(timezone.utc)
    changes = []
    for tok, hid in pending_holds(conn):
        st = state_of(conn, tok, hid)
        if st["state"] == "hold_pending" and st["deadline"] and datetime.fromisoformat(st["deadline"]) <= now:
            try:
                changes.append(apply(conn, tok, hid, "timeout", at=now))
            except InvalidTransition:  # answered in the same instant: the answer wins
                continue
            changes += after_no(conn, tok, hid, now)
    return changes


def assign_standby(conn: sqlite3.Connection, case_token: str, standby_id: str, now: datetime | None = None) -> list[dict]:
    """Warm standby: store it on the case, log it, and give it a heads-up (condition only)."""
    t = now or datetime.now(timezone.utc)
    with conn:
        conn.execute("UPDATE cases SET standby_hospital_id = ?, updated_at = ? WHERE case_token = ?",
                     (standby_id, t.isoformat(timespec="seconds"), case_token))
        conn.execute("INSERT INTO events(case_token, hospital_id, type, actor, payload, created_at) "
                     "VALUES(?, ?, 'standby_assigned', 'dispatcher', NULL, ?)", (case_token, standby_id, t.isoformat(timespec="seconds")))
    if state_of(conn, case_token, standby_id)["state"] is None:
        return [apply(conn, case_token, standby_id, "heads_up_sent", at=t)]
    return []


def after_no(conn: sqlite3.Connection, case_token: str, hospital_id: str, now: datetime | None = None) -> list[dict]:
    """A decline or timeout from the destination re-routes to the standby at once (Never-Wait rule).
    The standby gets the hold request. With no usable standby the case stays put and the screens say so."""
    t = now or datetime.now(timezone.utc)
    case = _case(conn, case_token)
    if case is None or case["destination_hospital_id"] != hospital_id:
        return []
    sb = case["standby_hospital_id"]
    usable = sb is not None and sb != hospital_id and state_of(conn, case_token, sb)["state"] in (None, "heads_up")
    ts = t.isoformat(timespec="seconds")
    with conn:
        if usable:
            conn.execute("UPDATE cases SET destination_hospital_id = ?, standby_hospital_id = NULL, updated_at = ? WHERE case_token = ?",
                         (sb, ts, case_token))
            sms.send_sms(conn, case_token, "hospital_changed", t)  # S8.1
        conn.execute("INSERT INTO events(case_token, hospital_id, type, actor, payload, created_at) VALUES(?, ?, ?, 'system', ?, ?)",
                     (case_token, sb if usable else None, "destination_changed" if usable else "no_standby",
                      json.dumps({"from": hospital_id, "to": sb if usable else None}), ts))
    out = [{"type": "destination", "case_token": case_token, "from": hospital_id, "to": sb if usable else None, "at": ts}]
    if usable:
        out.append(apply(conn, case_token, sb, "hold_sent", at=t, actor="system"))
    return out


def last_switch(conn: sqlite3.Connection, case_token: str) -> dict | None:
    """S6.1: the latest automatic switch for a case, for the driver and dispatcher screens:
    who said no (declined with reason / cannot_take / timeout = no answer in 90 s), and the new destination (None = no standby)."""
    e = conn.execute("SELECT type, payload, created_at FROM events WHERE case_token = ? AND type IN ('destination_changed', 'no_standby') "
                     "ORDER BY id DESC LIMIT 1", (case_token,)).fetchone()
    if e is None:
        return None
    p = json.loads(e["payload"])
    name = lambda hid: (conn.execute("SELECT name FROM hospitals WHERE id = ?", (hid,)).fetchone() or [None])[0] if hid else None
    st = state_of(conn, case_token, p["from"])
    return {"from": {"id": p["from"], "name": name(p["from"])}, "to": {"id": p["to"], "name": name(p["to"])} if p["to"] else None,
            "why": st["state"], "reason": st["reason"], "at": e["created_at"]}


async def publish_all(changes: list[dict]):
    for c in changes:
        if c.get("type") == "destination":
            await asyncio.gather(hub.send(f"case:{c['case_token']}", c), hub.send("dispatcher", c))
        else:
            await hub.publish(c)
