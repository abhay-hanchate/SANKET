"""Active cases for the dispatcher's side panel (S2.4), read from the `cases` table.

Cases are live input only (created from S3 on by crews / the dispatcher); the table starts empty,
so until then the panel shows "no active cases". A case has a token, never a patient name.
Missing fields stay None and are shown as "unknown".
"""
import sqlite3

import db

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
    return [dict(r) for r in rows]


class CaseService:
    def __init__(self, path=db.DEFAULT_DB):
        self.path = path

    def active(self) -> dict:
        conn = db.connect(self.path)
        try:
            return {"cases": list_active(conn),
                    "provenance": {"id": "sanket_cases", "name": "SANKET case log (this system's database)",
                                   "kind": "live", "url": None, "fetched_at": None, "licence": None}}
        finally:
            conn.close()
