"""S8.1 message log (plan.md §5): every SMS Goldline would send is written to sms_log. No SMS provider.

send_sms() is the single swap-in point: a provider (MSG91, Twilio) would be called here later.
Family messages are written in the family's language and never mention a diagnosis or payment.

Recipient (MVP, user decision 2026-12-13): no family phone number is collected, so every family message goes to
DEMO_RECIPIENT, a fully masked placeholder that the log screen labels "demo: no number collected".
It is deliberately not a realistic number.
"""
from __future__ import annotations

import sqlite3
from datetime import datetime, timezone

from config import get_settings

DEMO_RECIPIENT = "XXXXXXXXXX"
TRIGGERS = ("destination_set", "hospital_changed", "arrived")

TEXT = {
    "en": {"destination_set": "Goldline: The ambulance is taking your family member to {hospital}. Live updates: {link}",
           "hospital_changed": "Goldline: Change of hospital. The ambulance is now going to {hospital}. Live updates: {link}",
           "arrived": "Goldline: The ambulance has reached {hospital}. Please go to the emergency department. {link}"},
    "hi": {"destination_set": "Goldline: एम्बुलेंस आपके परिजन को {hospital} ले जा रही है। लाइव जानकारी: {link}",
           "hospital_changed": "Goldline: अस्पताल बदला गया है। एम्बुलेंस अब {hospital} जा रही है। लाइव जानकारी: {link}",
           "arrived": "Goldline: एम्बुलेंस {hospital} पहुँच गई है। कृपया इमरजेंसी विभाग में जाएँ। {link}"},
    "mr": {"destination_set": "Goldline: रुग्णवाहिका तुमच्या कुटुंबातील व्यक्तीला {hospital} येथे नेत आहे. लाइव्ह माहिती: {link}",
           "hospital_changed": "Goldline: रुग्णालय बदलले आहे. रुग्णवाहिका आता {hospital} येथे जात आहे. लाइव्ह माहिती: {link}",
           "arrived": "Goldline: रुग्णवाहिका {hospital} येथे पोहोचली आहे. कृपया आपत्कालीन विभागात जा. {link}"},
}


def family_link(token: str) -> str:
    return f"{get_settings().public_url.rstrip('/')}/family/{token}"


def send_sms(conn: sqlite3.Connection, token: str, trigger: str, now: datetime | None = None) -> dict | None:
    """Write one family message for `trigger` to sms_log (inside the caller's transaction is fine). None if no destination."""
    case = conn.execute("SELECT c.family_language, c.family_phone_masked, h.name FROM cases c "
                        "LEFT JOIN hospitals h ON h.id = c.destination_hospital_id WHERE c.case_token = ?", (token,)).fetchone()
    if case is None or case["name"] is None:
        return None
    lang = case["family_language"] or "en"
    text = TEXT[lang][trigger].format(hospital=case["name"], link=family_link(token))
    at = (now or datetime.now(timezone.utc)).isoformat(timespec="seconds")
    phone = case["family_phone_masked"] or DEMO_RECIPIENT
    cur = conn.execute("INSERT INTO sms_log(case_token, recipient_role, phone_masked, language, text, channel, trigger, created_at) "
                       "VALUES(?, 'family', ?, ?, ?, 'sms', ?, ?)", (token, phone, lang, text, trigger, at))
    return {"type": "sms", "id": cur.lastrowid, "case_token": token, "recipient_role": "family", "phone_masked": phone,
            "demo_recipient": phone == DEMO_RECIPIENT, "language": lang, "text": text, "channel": "sms", "trigger": trigger,
            "created_at": at, "status": "logged"}


def listing(conn: sqlite3.Connection, case: str | None = None, role: str | None = None, language: str | None = None,
            limit: int = 500) -> list[dict]:
    """S8.2: logged messages, newest first, optionally filtered by case token, recipient role and language."""
    where, args = [], []
    for col, v in (("case_token", case), ("recipient_role", role), ("language", language)):
        if v:
            where.append(f"{col} = ?"); args.append(v)
    q = "SELECT * FROM sms_log" + (" WHERE " + " AND ".join(where) if where else "") + " ORDER BY id DESC LIMIT ?"
    return [{**dict(r), "demo_recipient": r["phone_masked"] == DEMO_RECIPIENT} for r in conn.execute(q, (*args, limit))]
