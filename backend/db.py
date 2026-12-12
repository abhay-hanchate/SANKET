"""Goldline database: plain SQLite (BUILD_SECTIONS.md 1.5: no SpatiaLite), stdlib sqlite3.

    cd backend
    .venv\\Scripts\\python db.py          # create backend/sanket.sqlite, load hospitals, check counts

Tables
  hospitals, hospital_capabilities  loaded from data/derived/hospitals.geojson (S1.4/S1.5).
                                    Every row keeps its source (JSON) so the ⓘ panel can show it.
                                    A capability row exists only with a source URL + quote;
                                    no row = "unknown" (never "no").
  cases, events, sms_log            live data; start empty. Filled only by real use
                                    (hospital screen, crew taps, dispatcher) from S3 on.
  loaded_files                      which build of each data file is loaded (built_at, sha256).

Privacy (BUILD_SECTIONS.md 1.5): a case has a token, never a name; phones are stored masked only.
The loader only touches hospitals/capabilities. A hospital that disappeared from the file but is
still used by a case or event is not deleted: the load stops with a LoadError and rolls back.
"""
import hashlib
import os
import json
import sqlite3
import sys
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
# SANKET_DB lets tests and demos use a copy instead of the real database
DEFAULT_DB = Path(os.environ.get("SANKET_DB") or Path(__file__).resolve().parent / "sanket.sqlite")
DEFAULT_HOSPITALS = ROOT / "data" / "derived" / "hospitals.geojson"

SCHEMA = """
CREATE TABLE IF NOT EXISTS hospitals (
    id            TEXT PRIMARY KEY,          -- feature id, e.g. h:osm:way/113570526
    name          TEXT NOT NULL,
    lat           REAL NOT NULL,
    lon           REAL NOT NULL,
    location_from TEXT NOT NULL,             -- URL of the record whose point is used
    curated_key   TEXT UNIQUE,               -- data/curated key, NULL if not curated
    names_seen    TEXT NOT NULL,             -- JSON list
    sources       TEXT NOT NULL,             -- JSON list of source records (source, ref, url, ...)
    same_as       TEXT,                      -- JSON list, curated hospitals only
    loaded_at     TEXT NOT NULL
) STRICT;

CREATE TABLE IF NOT EXISTS hospital_capabilities (
    hospital_id        TEXT NOT NULL REFERENCES hospitals(id) ON DELETE CASCADE,
    capability         TEXT NOT NULL,
    source_url         TEXT NOT NULL CHECK (source_url LIKE 'https://%'),
    evidence_quote     TEXT NOT NULL CHECK (length(evidence_quote) > 0),
    checked_on         TEXT NOT NULL,
    note               TEXT,
    machine_check      TEXT,                 -- verified / not_reachable / NULL (not run)
    machine_checked_at TEXT,
    PRIMARY KEY (hospital_id, capability)
) STRICT;

CREATE TABLE IF NOT EXISTS cases (
    case_token              TEXT PRIMARY KEY,   -- no patient name anywhere
    created_at              TEXT NOT NULL,
    updated_at              TEXT,
    status                  TEXT NOT NULL DEFAULT 'open' CHECK (status IN ('open', 'arrived', 'closed')),
    condition               TEXT,               -- crew input; NULL = unknown
    age_band                TEXT,
    sex                     TEXT,
    vitals                  TEXT,               -- JSON, crew input
    pickup_lat              REAL,               -- driver device geolocation; NULL = unknown
    pickup_lon              REAL,
    destination_hospital_id TEXT REFERENCES hospitals(id),
    standby_hospital_id     TEXT REFERENCES hospitals(id),
    family_phone_masked     TEXT CHECK (family_phone_masked IS NULL OR family_phone_masked GLOB '*XX*'),
    family_language         TEXT CHECK (family_language IS NULL OR family_language IN ('en', 'hi', 'mr'))
) STRICT;

CREATE TABLE IF NOT EXISTS events (
    id          INTEGER PRIMARY KEY,
    case_token  TEXT REFERENCES cases(case_token),
    hospital_id TEXT REFERENCES hospitals(id),
    type        TEXT NOT NULL,                  -- e.g. request_sent, accepted, declined, timeout, ready_status
    actor       TEXT NOT NULL CHECK (actor IN ('hospital_screen', 'crew', 'dispatcher', 'system')),
    payload     TEXT,                           -- JSON
    created_at  TEXT NOT NULL
) STRICT;
CREATE INDEX IF NOT EXISTS events_case ON events(case_token, created_at);
CREATE INDEX IF NOT EXISTS events_hospital ON events(hospital_id, created_at);

-- plan.md §5 message log (no SMS provider)
CREATE TABLE IF NOT EXISTS sms_log (
    id             INTEGER PRIMARY KEY,
    case_token     TEXT NOT NULL REFERENCES cases(case_token),
    recipient_role TEXT NOT NULL CHECK (recipient_role IN ('family', 'hospital', 'crew')),
    phone_masked   TEXT NOT NULL CHECK (phone_masked GLOB '*XX*'),
    language       TEXT NOT NULL CHECK (language IN ('en', 'hi', 'mr')),
    text           TEXT NOT NULL,
    channel        TEXT NOT NULL CHECK (channel IN ('sms', 'voice')),
    trigger        TEXT NOT NULL,               -- destination_set / hospital_changed / arrived
    created_at     TEXT NOT NULL,
    status         TEXT NOT NULL DEFAULT 'logged' CHECK (status IN ('logged'))
) STRICT;
CREATE INDEX IF NOT EXISTS sms_case ON sms_log(case_token, created_at);

CREATE TABLE IF NOT EXISTS loaded_files (
    file      TEXT PRIMARY KEY,
    built_at  TEXT,
    sha256    TEXT NOT NULL,
    loaded_at TEXT NOT NULL,
    counts    TEXT NOT NULL                     -- JSON
) STRICT;
"""


class LoadError(Exception):
    pass


def connect(path: Path = DEFAULT_DB) -> sqlite3.Connection:
    conn = sqlite3.connect(path)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON")  # off by default, per connection
    return conn


def init_schema(conn: sqlite3.Connection) -> None:
    conn.executescript(SCHEMA)


def _now() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def load_hospitals(conn: sqlite3.Connection, path: Path = DEFAULT_HOSPITALS) -> dict:
    """Replace hospitals + capabilities with the file's content in one transaction."""
    raw = path.read_bytes()
    data = json.loads(raw)
    now = _now()
    ids = [f["id"] for f in data["features"]]
    if len(ids) != len(set(ids)):
        raise LoadError(f"{path.name}: duplicate feature ids")
    n_caps = 0
    try:
        with conn:  # commit on success, roll back on any exception
            for f in data["features"]:
                p = f["properties"]
                lon, lat = f["geometry"]["coordinates"]
                conn.execute(
                    """INSERT INTO hospitals(id, name, lat, lon, location_from, curated_key, names_seen, sources, same_as, loaded_at)
                       VALUES(?,?,?,?,?,?,?,?,?,?)
                       ON CONFLICT(id) DO UPDATE SET name=excluded.name, lat=excluded.lat, lon=excluded.lon,
                         location_from=excluded.location_from, curated_key=excluded.curated_key,
                         names_seen=excluded.names_seen, sources=excluded.sources, same_as=excluded.same_as,
                         loaded_at=excluded.loaded_at""",
                    (f["id"], p["name"], lat, lon, p["location_from"], p.get("curated_key"),
                     json.dumps(p["names_seen"], ensure_ascii=False), json.dumps(p["sources"], ensure_ascii=False),
                     json.dumps(p["same_as"], ensure_ascii=False) if "same_as" in p else None, now))
                conn.execute("DELETE FROM hospital_capabilities WHERE hospital_id = ?", (f["id"],))
                for cap, c in p.get("capabilities", {}).items():
                    if not c.get("source_url", "").startswith("https://") or not c.get("evidence_quote"):
                        raise LoadError(f"{f['id']} {cap}: capability without a source URL and quote")
                    conn.execute(
                        """INSERT INTO hospital_capabilities(hospital_id, capability, source_url, evidence_quote,
                             checked_on, note, machine_check, machine_checked_at) VALUES(?,?,?,?,?,?,?,?)""",
                        (f["id"], cap, c["source_url"], c["evidence_quote"], c["checked_on"], c.get("note") or None,
                         c.get("machine_check"), c.get("machine_checked_at")))
                    n_caps += 1
            conn.execute("CREATE TEMP TABLE IF NOT EXISTS _ids(id TEXT PRIMARY KEY)")
            conn.execute("DELETE FROM _ids")
            conn.executemany("INSERT INTO _ids VALUES(?)", ((i,) for i in ids))
            stale = [r[0] for r in conn.execute("SELECT id FROM hospitals WHERE id NOT IN (SELECT id FROM _ids)")]
            in_use = [r[0] for r in conn.execute(
                f"""SELECT id FROM hospitals WHERE id IN ({','.join('?' * len(stale))}) AND (
                      id IN (SELECT destination_hospital_id FROM cases WHERE destination_hospital_id IS NOT NULL)
                      OR id IN (SELECT standby_hospital_id FROM cases WHERE standby_hospital_id IS NOT NULL)
                      OR id IN (SELECT hospital_id FROM events WHERE hospital_id IS NOT NULL))""", stale)] if stale else []
            if in_use:
                raise LoadError("hospitals gone from the file but used by cases/events: " + ", ".join(in_use))
            conn.executemany("DELETE FROM hospitals WHERE id = ?", ((i,) for i in stale))
            counts = {"hospitals": len(ids), "capabilities": n_caps, "removed_stale": len(stale)}
            conn.execute(
                """INSERT INTO loaded_files(file, built_at, sha256, loaded_at, counts) VALUES(?,?,?,?,?)
                   ON CONFLICT(file) DO UPDATE SET built_at=excluded.built_at, sha256=excluded.sha256,
                     loaded_at=excluded.loaded_at, counts=excluded.counts""",
                (path.name, data.get("provenance", {}).get("built_at"), hashlib.sha256(raw).hexdigest(), now,
                 json.dumps(counts)))
    except sqlite3.IntegrityError as e:
        raise LoadError(f"{path.name}: {e}") from e
    return counts


def verify_counts(conn: sqlite3.Connection, path: Path = DEFAULT_HOSPITALS) -> list[str]:
    """Compare table contents with the file. Returns a list of mismatches (empty = OK)."""
    data = json.loads(path.read_text(encoding="utf-8"))
    want_h = {f["id"] for f in data["features"]}
    want_c = {(f["id"], c) for f in data["features"] for c in f["properties"].get("capabilities", {})}
    got_h = {r[0] for r in conn.execute("SELECT id FROM hospitals")}
    got_c = {(r[0], r[1]) for r in conn.execute("SELECT hospital_id, capability FROM hospital_capabilities")}
    problems = []
    if got_h != want_h:
        problems.append(f"hospitals: file {len(want_h)}, table {len(got_h)}, "
                        f"missing {len(want_h - got_h)}, extra {len(got_h - want_h)}")
    if got_c != want_c:
        problems.append(f"capabilities: file {len(want_c)}, table {len(got_c)}")
    return problems


def main() -> None:
    conn = connect()
    init_schema(conn)
    counts = load_hospitals(conn)
    problems = verify_counts(conn)
    tables = {t: conn.execute(f"SELECT COUNT(*) FROM {t}").fetchone()[0]
              for t in ("hospitals", "hospital_capabilities", "cases", "events", "sms_log")}
    curated = conn.execute("SELECT COUNT(*) FROM hospitals WHERE curated_key IS NOT NULL").fetchone()[0]
    print(f"Loaded {DEFAULT_HOSPITALS.relative_to(ROOT)} -> {DEFAULT_DB.relative_to(ROOT)}: {counts}")
    print("table rows:", tables, f"(curated hospitals: {curated})")
    if problems:
        print("COUNT MISMATCH:\n  " + "\n  ".join(problems))
        sys.exit(1)
    print("COUNTS MATCH")
    conn.close()


if __name__ == "__main__":
    main()
