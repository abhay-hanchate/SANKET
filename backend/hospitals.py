"""Hospitals for the dispatcher map (S2.2), read from backend/sanket.sqlite (loaded by db.py).

GET /api/hospitals        light GeoJSON for the map: id, name, capability names (or none = unknown)
GET /api/hospitals/{id}   full record: every source record and every capability with its URL + quote

A hospital with no capability rows has capabilities "unknown" (never "none"): rows exist only
with a confirming source URL and verbatim quote (db.py).
"""
import json
import sqlite3

import db


def _loaded(conn: sqlite3.Connection) -> dict:
    r = conn.execute("SELECT built_at, loaded_at, counts FROM loaded_files WHERE file = 'hospitals.geojson'").fetchone()
    return {"built_at": r["built_at"], "loaded_at": r["loaded_at"]} if r else {"built_at": None, "loaded_at": None}


def _source_names(conn: sqlite3.Connection) -> list[str]:
    seen: set[str] = set()
    for (s,) in conn.execute("SELECT sources FROM hospitals"):
        seen.update(x["source"] for x in json.loads(s))
    return sorted(seen)


def source_provenance(geojson=db.DEFAULT_HOSPITALS, osm_extract=db.ROOT / "data" / "sources" / "osm_extract.json") -> list[dict]:
    """Provenance of each input of the hospital list, for the ⓘ panel. Missing values stay None (= unknown)."""
    inputs = json.loads(geojson.read_bytes()).get("provenance", {}).get("inputs", {})
    out = []
    if "osm" in inputs:
        ex = json.loads(osm_extract.read_bytes()) if osm_extract.exists() else {}
        out.append({"id": "osm", "name": "OpenStreetMap (Geofabrik western-zone extract)", "kind": "real",
                    "url": "https://www.openstreetmap.org/copyright",
                    "fetched_at": ex.get("download", {}).get("downloaded_at"), "licence": inputs["osm"].get("licence")})
    if "living_atlas" in inputs:
        la = inputs["living_atlas"]
        out.append({"id": "living_atlas", "name": "India Hospital Directory (Esri India Living Atlas)", "kind": "real",
                    "url": la.get("url"), "fetched_at": la.get("fetched_at"), "licence": la.get("licence")})
    if "curated" in inputs:
        out.append({"id": "curated", "name": "Goldline curated capabilities (hospital web pages, quoted)", "kind": "real",
                    "url": None, "fetched_at": inputs["curated"].get("machine_checked_at"), "licence": None})
    return out


def feature_collection(conn: sqlite3.Connection) -> dict:
    caps: dict[str, list[str]] = {}
    for r in conn.execute("SELECT hospital_id, capability FROM hospital_capabilities ORDER BY capability"):
        caps.setdefault(r["hospital_id"], []).append(r["capability"])
    features = []
    for r in conn.execute("SELECT id, name, lat, lon FROM hospitals ORDER BY id"):
        c = caps.get(r["id"], [])
        features.append({
            "type": "Feature", "id": r["id"],
            "geometry": {"type": "Point", "coordinates": [r["lon"], r["lat"]]},
            # MapLibre feature-state/filters need flat properties; capabilities joined by ","
            "properties": {"id": r["id"], "name": r["name"], "n_caps": len(c), "capabilities": ",".join(c)},
        })
    return {"type": "FeatureCollection", "features": features,
            "provenance": {**_loaded(conn), "sources": _source_names(conn), "inputs": source_provenance()}}


def detail(conn: sqlite3.Connection, hospital_id: str) -> dict | None:
    r = conn.execute("SELECT * FROM hospitals WHERE id = ?", (hospital_id,)).fetchone()
    if r is None:
        return None
    caps = [dict(c) for c in conn.execute(
        """SELECT capability, source_url, evidence_quote, checked_on, note, machine_check, machine_checked_at
           FROM hospital_capabilities WHERE hospital_id = ? ORDER BY capability""", (hospital_id,))]
    sources = []
    for s in json.loads(r["sources"]):
        tags = s.get("tags") or {}
        sources.append({"source": s["source"], "url": s.get("url"), "name": s.get("name"),
                        "address": tags.get("addr:full") or ", ".join(x for x in (s.get("address"), s.get("locality")) if x) or None,
                        "facility_type": s.get("facility_type"),
                        "phone": tags.get("phone") or tags.get("contact:phone") or s.get("landline_number") or None,
                        "website": tags.get("website") or tags.get("contact:website") or None})
    return {"id": r["id"], "name": r["name"], "lat": r["lat"], "lon": r["lon"],
            "location_from": r["location_from"], "names_seen": json.loads(r["names_seen"]),
            "sources": sources, "capabilities": caps, "loaded": _loaded(conn)}


class HospitalService:
    """Hospitals don't change while the app runs; the map collection is built once."""

    def __init__(self, path=db.DEFAULT_DB):
        self.path = path
        self._fc: dict | None = None

    def _conn(self) -> sqlite3.Connection:
        return db.connect(self.path)

    def collection(self) -> dict:
        if self._fc is None:
            conn = self._conn()
            try:
                self._fc = feature_collection(conn)
            finally:
                conn.close()
        return self._fc

    def get(self, hospital_id: str) -> dict | None:
        conn = self._conn()
        try:
            return detail(conn, hospital_id)
        finally:
            conn.close()
