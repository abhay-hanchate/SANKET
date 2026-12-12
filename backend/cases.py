"""Active cases for the dispatcher's side panel (S2.4), read from the `cases` table.

Cases are live input only (created from S3 on by crews / the dispatcher); the table starts empty,
so until then the panel shows "no active cases". A case has a token, never a patient name.
Missing fields stay None and are shown as "unknown".
"""
import json
import secrets
import sqlite3
from datetime import datetime, timezone
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field

import db
import handshake
import sms

# Conditions the ranking rules know (BUILD_SECTIONS.md 1.1). The first three use stabilise-first.
Condition = Literal["cardiac_arrest", "airway", "imminent_delivery", "stemi", "stroke", "major_trauma",
                    "obstetric", "burns", "other"]
STABILISE_FIRST = {"cardiac_arrest", "airway", "imminent_delivery"}
AgeBand = Literal["under_1", "1_12", "13_17", "18_39", "40_59", "60_plus"]
Sex = Literal["female", "male", "other"]


class Vitals(BaseModel):
    """Crew-measured vitals. Every field is optional: not measured = None = "unknown".
    The bounds only reject typing mistakes (values no living patient can have); they are not clinical cut-offs."""
    model_config = ConfigDict(extra="forbid")
    heart_rate: int | None = Field(None, ge=20, le=250)       # beats/min
    systolic_bp: int | None = Field(None, ge=40, le=300)      # mmHg
    diastolic_bp: int | None = Field(None, ge=20, le=200)     # mmHg
    spo2: int | None = Field(None, ge=50, le=100)             # %
    resp_rate: int | None = Field(None, ge=4, le=60)          # breaths/min
    gcs: int | None = Field(None, ge=3, le=15)                # Glasgow Coma Scale


class NewCase(BaseModel):
    """What the desk/crew enters. There is deliberately no name or phone field (privacy, BUILD_SECTIONS.md 1.5);
    extra fields are rejected so a name cannot be smuggled in."""
    model_config = ConfigDict(extra="forbid")
    condition: Condition
    age_band: AgeBand | None = None
    sex: Sex | None = None
    vitals: Vitals = Vitals()
    pickup_lat: float | None = Field(None, ge=18.8, le=19.5)  # device geolocation inside the MMR box, or unknown
    pickup_lon: float | None = Field(None, ge=72.6, le=73.4)
    family_language: Literal["en", "hi", "mr"] | None = None  # S8.1: language of the family's SMS


# Crockford base32 without look-alikes (no I, L, O, U): easy to read out over a phone line.
_ALPHABET = "0123456789ABCDEFGHJKMNPQRSTVWXYZ"


def new_token() -> str:
    return "C-" + "".join(secrets.choice(_ALPHABET) for _ in range(6))


def create(conn: sqlite3.Connection, case: NewCase) -> dict:
    now = datetime.now(timezone.utc).isoformat(timespec="seconds")
    vitals = case.vitals.model_dump(exclude_none=True)
    with conn:
        for _ in range(5):  # 32^6 ≈ 1e9 tokens; a clash is very unlikely, retry anyway
            token = new_token()
            try:
                conn.execute(
                    """INSERT INTO cases(case_token, created_at, status, condition, age_band, sex, vitals, pickup_lat, pickup_lon, family_language)
                       VALUES(?,?, 'open', ?,?,?,?,?,?,?)""",
                    (token, now, case.condition, case.age_band, case.sex, json.dumps(vitals) if vitals else None,
                     case.pickup_lat, case.pickup_lon, case.family_language))
                break
            except sqlite3.IntegrityError:
                continue
        else:
            raise RuntimeError("could not create a unique case token")
        conn.execute("INSERT INTO events(case_token, type, actor, payload, created_at) VALUES(?, 'case_created', 'dispatcher', ?, ?)",
                     (token, json.dumps({"condition": case.condition}), now))
    return {"case_token": token, "created_at": now}

ACTIVE = ("open",)


def list_active(conn: sqlite3.Connection) -> list[dict]:
    rows = conn.execute(
        f"""SELECT c.case_token, c.created_at, c.updated_at, c.status, c.condition, c.age_band, c.sex,
                   c.destination_hospital_id, d.name AS destination_name,
                   c.standby_hospital_id, s.name AS standby_name
            FROM cases c
            LEFT JOIN hospitals d ON d.id = c.destination_hospital_id
            LEFT JOIN hospitals s ON s.id = c.standby_hospital_id
            WHERE c.status IN ({','.join('?' * len(ACTIVE))})
            ORDER BY c.created_at DESC""", ACTIVE)
    return [{**dict(r), "switch": handshake.last_switch(conn, r["case_token"])} for r in rows]


def choose_destination(conn: sqlite3.Connection, case_token: str, hospital_id: str,
                       recommended_id: str | None) -> dict | None:
    """Crew/dispatcher pick (S3.5). Any hospital may be chosen: the override is always one tap.
    Returns None for an unknown case; raises ValueError for an unknown hospital."""
    if conn.execute("SELECT 1 FROM cases WHERE case_token = ?", (case_token,)).fetchone() is None:
        return None
    if conn.execute("SELECT 1 FROM hospitals WHERE id = ?", (hospital_id,)).fetchone() is None:
        raise ValueError("unknown hospital")
    now = datetime.now(timezone.utc).isoformat(timespec="seconds")
    override = recommended_id is not None and recommended_id != hospital_id
    before = conn.execute("SELECT destination_hospital_id FROM cases WHERE case_token = ?", (case_token,)).fetchone()[0]
    with conn:
        conn.execute("UPDATE cases SET destination_hospital_id = ?, updated_at = ? WHERE case_token = ?",
                     (hospital_id, now, case_token))
        if before != hospital_id:  # S8.1: tell the family (first choice, or a change by the dispatcher)
            sms.send_sms(conn, case_token, "destination_set" if before is None else "hospital_changed")
        conn.execute("INSERT INTO events(case_token, hospital_id, type, actor, payload, created_at) "
                     "VALUES(?, ?, 'destination_chosen', 'dispatcher', ?, ?)",
                     (case_token, hospital_id, json.dumps({"recommended_id": recommended_id, "override": override}), now))
    return {"case_token": case_token, "destination_hospital_id": hospital_id, "override": override, "chosen_at": now}


class Destination(BaseModel):
    model_config = ConfigDict(extra="forbid")
    hospital_id: str = Field(min_length=1, max_length=200)
    recommended_id: str | None = Field(None, max_length=200)
    standby_id: str | None = Field(None, max_length=200)  # next-ranked hospital: warm standby (S4.3)


class CaseService:
    def __init__(self, path=db.DEFAULT_DB):
        self.path = path

    def create(self, case: NewCase) -> dict:
        conn = db.connect(self.path)
        try:
            return create(conn, case)
        finally:
            conn.close()

    def choose(self, case_token: str, d: "Destination") -> dict | None:
        conn = db.connect(self.path)
        try:
            out = choose_destination(conn, case_token, d.hospital_id, d.recommended_id)
            changes = []
            if out is not None and d.standby_id and d.standby_id != d.hospital_id:
                if conn.execute("SELECT 1 FROM hospitals WHERE id = ?", (d.standby_id,)).fetchone() is None:
                    raise ValueError("unknown standby hospital")
                changes = handshake.assign_standby(conn, case_token, d.standby_id)
            return None if out is None else {**out, "standby_hospital_id": d.standby_id if d.standby_id != d.hospital_id else None,
                                             "changes": changes}
        finally:
            conn.close()

    def active(self) -> dict:
        conn = db.connect(self.path)
        try:
            return {"cases": list_active(conn),
                    "provenance": {"id": "sanket_cases", "name": "Goldline case log (this system's database)",
                                   "kind": "live", "url": None, "fetched_at": None, "licence": None}}
        finally:
            conn.close()
