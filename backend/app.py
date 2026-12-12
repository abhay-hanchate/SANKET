"""Goldline MVP backend entry point. Run: uvicorn app:app --reload (from backend/)."""
import asyncio
import logging
from contextlib import asynccontextmanager
from functools import lru_cache

from typing import Literal

from fastapi import Depends, FastAPI, HTTPException, Query, WebSocket, WebSocketDisconnect
from pydantic import BaseModel, ConfigDict, Field
from fastapi.middleware.cors import CORSMiddleware

import candidates
import crew
import cases
import deadzones
import eta
import family
import db
import floodblock
import handshake
import sms
import trust
import hospitals
import routing
import traffic
import weather
from config import Settings, get_settings

settings = get_settings()

log = logging.getLogger("sanket")


async def _sweep_holds():
    """S4.3: every SWEEP_S seconds, turn holds past their 90 s deadline into 'timeout' and switch to the standby."""
    while True:
        try:
            conn = db.connect(db.DEFAULT_DB)
            try:
                changes = handshake.expire_due(conn)
            finally:
                conn.close()
            await handshake.publish_all(changes)
        except Exception:  # keep the timer alive; the next sweep retries
            log.exception("hold sweep failed")
        await asyncio.sleep(handshake.SWEEP_S)


def live_ranges(origin, dests, geometry: bool = False):
    """Live drive-time range with TomTom traffic and active flood areas, as used for the case options."""
    areas = floodblock.active_areas(get_rain_service().get()["spots"])
    return routing.ranges_for(origin, dests, lambda la, lo: get_traffic_service().get(la, lo), flood_areas=areas,
                              geometry=geometry)


async def publish_eta(msgs: list[dict]):
    for m in msgs:
        await asyncio.gather(handshake.hub.send(f"hospital:{m['hospital_id']}", m), handshake.hub.send(f"case:{m['case_token']}", m),
                             handshake.hub.send("dispatcher", m))


def _beat_once(case_token: str | None = None) -> list[dict]:
    conn = db.connect(db.DEFAULT_DB)
    try:
        if case_token is None:
            return eta.beat(conn, live_ranges)
        return [m for c in eta.accepted_cases(conn) if c["case_token"] == case_token for m in eta.update(conn, c, live_ranges)]
    finally:
        conn.close()


async def _eta_heartbeat():
    """S4.4: every 60 s, a fresh ETA for every accepted case; team-ready checklist at ETA <= 10 min."""
    while True:
        await asyncio.sleep(eta.HEARTBEAT_S)
        try:
            await publish_eta(await asyncio.to_thread(_beat_once))  # routing calls block: keep them off the event loop
        except Exception:
            log.exception("eta heartbeat failed")


@asynccontextmanager
async def lifespan(_app: FastAPI):
    tasks = [asyncio.create_task(_sweep_holds()), asyncio.create_task(_eta_heartbeat())]
    yield
    for t in tasks:
        t.cancel()


app = FastAPI(title=settings.app_name, lifespan=lifespan)
app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origins,
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.get("/health")
def health(s: Settings = Depends(get_settings)) -> dict:
    """Liveness check. Reports only whether keys are configured, never their values."""
    return {
        "status": "ok",
        "app": s.app_name,
        "tomtom_key_configured": s.tomtom_api_key is not None and bool(s.tomtom_api_key.get_secret_value()),
    }


@lru_cache
def get_rain_service() -> weather.RainService:
    """One service (and one 10-minute cache) per process."""
    return weather.RainService(weather.load_spots())


@app.get("/api/flood-spots/rain")
def flood_spot_rain(svc: weather.RainService = Depends(get_rain_service)) -> dict:
    """Live rain (mm/h) and flood level at every flood spot, from Open-Meteo (S1.9)."""
    return svc.get()


@lru_cache
def get_traffic_service() -> traffic.TrafficService:
    """One service (and one 2-minute cache) per process. The key never leaves the service."""
    return traffic.TrafficService(get_settings().tomtom_api_key)


@app.get("/api/traffic/flow")
def traffic_flow(lat: float = Query(ge=-90, le=90), lon: float = Query(ge=-180, le=180),
                 svc: traffic.TrafficService = Depends(get_traffic_service)) -> dict:
    """Live TomTom speed on the road segment nearest the point (S1.10)."""
    return svc.get(lat, lon)


@lru_cache
def get_hospital_service() -> hospitals.HospitalService:
    return hospitals.HospitalService()


@app.get("/api/hospitals")
def hospital_list(svc: hospitals.HospitalService = Depends(get_hospital_service)) -> dict:
    """All hospitals as GeoJSON for the map, with capability names; none listed = unknown (S2.2)."""
    return svc.collection()


@app.get("/api/hospitals/{hospital_id:path}")
def hospital_detail(hospital_id: str, svc: hospitals.HospitalService = Depends(get_hospital_service)) -> dict:
    """One hospital with every source record and each capability's source URL and quote (S2.2)."""
    d = svc.get(hospital_id)
    if d is None:
        raise HTTPException(status_code=404, detail="unknown hospital id")
    return d


@app.get("/api/tunnels")
def tunnels() -> dict:
    """Road tunnels from OSM with any dated signal reports (S1.7 data, S2.3 map layer)."""
    return deadzones.load()


@lru_cache
def get_case_service() -> cases.CaseService:
    return cases.CaseService()


@app.get("/api/cases/active")
def active_cases(svc: cases.CaseService = Depends(get_case_service)) -> dict:
    """Open cases, newest first; empty until cases are created (S3). No patient names exist (S2.4)."""
    return svc.active()


@app.post("/api/cases", status_code=201)
def create_case(case: cases.NewCase, svc: cases.CaseService = Depends(get_case_service)) -> dict:
    """Create a case from the desk form (S3.1). Returns its token; no patient name is ever stored."""
    return svc.create(case)


@lru_cache
@app.post("/api/cases/{case_token}/destination")
async def choose_destination(case_token: str, d: cases.Destination, svc: cases.CaseService = Depends(get_case_service)) -> dict:
    """Record the chosen hospital (recommended or override), log destination_chosen (S3.5),
    and give the standby a heads-up (S4.3)."""
    try:
        out = svc.choose(case_token, d)
    except ValueError as e:
        raise HTTPException(status_code=422, detail=str(e))
    if out is None:
        raise HTTPException(status_code=404, detail="unknown case token")
    await handshake.publish_all(out.pop("changes"))
    return out


def get_candidate_service() -> candidates.CandidateService:
    return candidates.CandidateService()


@app.get("/api/cases/{case_token}/candidates")
def case_candidates(case_token: str, svc: candidates.CandidateService = Depends(get_candidate_service)) -> dict:
    """Capability-gated shortlist for a case (S3.2). Unconfirmed hospitals are kept and labelled."""
    out = svc.get(case_token)
    if out is None:
        raise HTTPException(status_code=404, detail="unknown case token")
    return out


@app.get("/api/cases/{case_token}/routes")
def case_routes(case_token: str, svc: candidates.CandidateService = Depends(get_candidate_service),
                tsvc: traffic.TrafficService = Depends(get_traffic_service),
                rsvc: weather.RainService = Depends(get_rain_service)) -> dict:
    """Shortlist + GraphHopper route + TomTom-sampled drive-time range per hospital, 60-min limit (S3.3),
    avoiding flood spots whose live rain is at or above the flood-risk level (S3.4)."""
    rain = rsvc.get()
    areas = floodblock.active_areas(rain["spots"])
    out = svc.with_routes(case_token, lambda la, lo: tsvc.get(la, lo), flood_areas=areas)
    if out is None:
        raise HTTPException(status_code=404, detail="unknown case token")
    out["flood"] = {"active": areas, "block_radius_m": floodblock.BLOCK_RADIUS_M,
                    "threshold_mm_per_h": rain["thresholds_mm_per_h"]["flood_risk"],
                    "rain_fetched_at": rain["provenance"]["fetched_at"], "rain_error": rain["error"], "stale": rain["stale"]}
    return out


# ---- S4.1 readiness handshake -------------------------------------------------------------
class HandshakeService:
    def __init__(self, path=db.DEFAULT_DB):
        self.path = path

    def run(self, fn, *a):
        conn = db.connect(self.path)
        try:
            return fn(conn, *a)
        finally:
            conn.close()


def get_handshake_service() -> HandshakeService:
    return HandshakeService()


class HandshakeEvent(BaseModel):
    model_config = ConfigDict(extra="forbid")
    hospital_id: str
    # "timeout" is never accepted from a client: only the server's 90 s timer writes it
    event: Literal["heads_up_sent", "hold_sent", "accepted", "declined", "cannot_take"]
    reason: Literal[handshake.DECLINE_REASONS] | None = None  # type: ignore[valid-type]


@app.post("/api/cases/{case_token}/handshake")
async def handshake_event(case_token: str, e: HandshakeEvent, svc: HandshakeService = Depends(get_handshake_service)) -> dict:
    """Record one handshake step and push the new state to the hospital, case and dispatcher channels."""
    try:
        st = svc.run(handshake.apply, case_token, e.hospital_id, e.event, {"reason": e.reason} if e.reason else None)
        extra = svc.run(handshake.after_no, case_token, e.hospital_id) if e.event == "declined" else []
    except LookupError as err:
        raise HTTPException(status_code=404, detail=str(err))
    except handshake.InvalidTransition as err:
        raise HTTPException(status_code=409, detail=str(err))
    await handshake.hub.publish(st)
    await handshake.publish_all(extra)
    if e.event == "accepted":  # first ETA (and checklist if already <= 10 min) right away, not after 60 s
        asyncio.create_task(_first_eta(case_token))
    return {**st, "rerouted": next((c for c in extra if c.get("type") == "destination"), None)}


async def _first_eta(case_token: str):
    try:
        await publish_eta(await asyncio.to_thread(_beat_once, case_token))
    except Exception:
        log.exception("first eta failed")


class CrewUpdate(BaseModel):
    model_config = ConfigDict(extra="forbid")
    condition: cases.Condition
    trend: crew.Trend


@app.post("/api/cases/{case_token}/update")
async def crew_update(case_token: str, u: CrewUpdate, svc: HandshakeService = Depends(get_handshake_service)) -> dict:
    """S5.6: 3-tap condition update from the crew; pushed live to the hospital, case and dispatcher channels."""
    m = svc.run(crew.record_update, case_token, u.condition, u.trend)
    if m is None:
        raise HTTPException(status_code=404, detail="unknown case token")
    await publish_eta([m])
    return m


@app.post("/api/cases/{case_token}/turned-away")
async def turned_away(case_token: str, svc: HandshakeService = Depends(get_handshake_service)) -> dict:
    """S9.1: refused at the door. Logged for the trust score, then re-routed to the standby at once."""
    r = svc.run(crew.turned_away, case_token)
    if r is None:
        raise HTTPException(status_code=404, detail="unknown case token or no destination")
    m, changes = r
    await publish_eta([m])
    await handshake.publish_all(changes)
    return {**m, "rerouted": next((c for c in changes if c.get("type") == "destination"), None)}


@app.get("/api/trust")
def trust_summary(svc: HandshakeService = Depends(get_handshake_service)) -> dict:
    """S9.1 trust metrics from this session's events (claims matched at the door; 2+ hospitals tried)."""
    return {**svc.run(trust.summary),
            "provenance": {"id": "sanket_events", "name": "Goldline event log (this system's database)", "kind": "live",
                           "url": None, "fetched_at": None, "licence": None}}


@app.post("/api/cases/{case_token}/arrived")
async def arrived(case_token: str, svc: HandshakeService = Depends(get_handshake_service)) -> dict:
    """S8.1: crew taps Arrived; the case leaves the active list and the family message is logged."""
    m = svc.run(crew.arrive, case_token)
    if m is None:
        raise HTTPException(status_code=404, detail="unknown case token")
    await publish_eta([m])
    return m


class DeadZone(BaseModel):
    model_config = ConfigDict(extra="forbid")
    tunnel_id: str | None = Field(None, max_length=100)
    name: str | None = Field(None, max_length=200)
    length_m: int = Field(ge=0, le=20000)
    entry_in_s: float | None = Field(None, ge=0, le=3600)
    time_in_s: float | None = Field(None, ge=0, le=3600)


@app.post("/api/cases/{case_token}/dead-zone")
async def dead_zone(case_token: str, d: DeadZone, svc: HandshakeService = Depends(get_handshake_service)) -> dict:
    """S5.4: the driver screen says a tunnel is next; tell the hospital and dispatcher to expect silence (02 §6)."""
    m = svc.run(eta.record_dead_zone, case_token, d.model_dump())
    if m is None:
        raise HTTPException(status_code=404, detail="unknown case token")
    await publish_eta([m])
    return m


@app.get("/api/messages")
def messages(case: str | None = Query(None, max_length=20), role: Literal["family", "hospital", "crew"] | None = None,
             language: Literal["en", "hi", "mr"] | None = None, svc: HandshakeService = Depends(get_handshake_service)) -> dict:
    """S8.2 message log: every SMS Goldline would send (plan.md §5), newest first."""
    return {"messages": svc.run(sms.listing, case.upper() if case else None, role, language),
            "provenance": {"id": "sanket_sms_log", "name": "Goldline message log (this system's database)", "kind": "live",
                           "url": None, "fetched_at": None, "licence": None},
            "demo_recipient": sms.DEMO_RECIPIENT}


@app.get("/api/family/{case_token}")
def family_view(case_token: str, svc: HandshakeService = Depends(get_handshake_service)) -> dict:
    """S7.1 family page: hospital, ETA, answer, switch; no diagnosis, no payment text."""
    out = svc.run(family.view, case_token)
    if out is None:
        raise HTTPException(status_code=404, detail="unknown case token")
    return out


@app.get("/api/inbox/{hospital_id:path}")
def hospital_inbox(hospital_id: str, svc: HandshakeService = Depends(get_handshake_service)) -> dict:
    """Open heads-ups and holds for one hospital screen. Holds carry age band, sex, condition, vitals; never a name."""
    return {"hospital_id": hospital_id, "requests": svc.run(handshake.inbox, hospital_id),
            "incoming": svc.run(eta.incoming, hospital_id), "team_ready_min": eta.TEAM_READY_MIN, "heartbeat_s": eta.HEARTBEAT_S,
            "hold_timeout_s": handshake.HOLD_TIMEOUT_S, "decline_reasons": list(handshake.DECLINE_REASONS)}


async def _listen(channel: str, ws: WebSocket):
    await handshake.hub.join(channel, ws)
    try:
        while True:
            await ws.receive_text()  # clients only listen; actions go through POST so they are validated and logged
    except WebSocketDisconnect:
        handshake.hub.leave(channel, ws)


@app.websocket("/ws/hospital/{hospital_id:path}")
async def ws_hospital(ws: WebSocket, hospital_id: str):
    await _listen(f"hospital:{hospital_id}", ws)


@app.websocket("/ws/case/{case_token}")
async def ws_case(ws: WebSocket, case_token: str):
    await _listen(f"case:{case_token}", ws)


@app.websocket("/ws/dispatcher")
async def ws_dispatcher(ws: WebSocket):
    await _listen("dispatcher", ws)


# ---- S5.1 driver ------------------------------------------------------------------------
CHIP = {"accepted": "confirmed", "hold_pending": "waiting", "heads_up": "waiting", "cannot_take": "waiting",
        "declined": "rerouting", "timeout": "rerouting", None: "not_asked"}


def drive_view(conn, case_token: str, lat: float | None, lon: float | None, ranges=live_ranges,
               accuracy_m: float | None = None) -> dict | None:
    case = conn.execute("SELECT * FROM cases WHERE case_token = ?", (case_token,)).fetchone()
    if case is None:
        return None
    out = {"case_token": case_token, "condition": case["condition"], "destination": None, "route": None, "hold": None,
           "switch": handshake.last_switch(conn, case_token)}
    hid = case["destination_hospital_id"]
    if hid is None:
        return out
    h = conn.execute("SELECT id, name, lat, lon FROM hospitals WHERE id = ?", (hid,)).fetchone()
    out["destination"] = dict(h)
    st = handshake.state_of(conn, case_token, hid)
    out["hold"] = {"state": st["state"], "chip": CHIP[st["state"]], "deadline": st["deadline"]}
    if lat is not None and lon is not None:
        origin, basis = (lat, lon), "device"
        eta.record_position(conn, case_token, lat, lon, accuracy_m)  # the ETA heartbeat uses it (S5.2)
    elif case["pickup_lat"] is not None:
        origin, basis = (case["pickup_lat"], case["pickup_lon"]), "pickup"
    else:
        out["origin"] = None
        return out
    out["origin"] = {"lat": origin[0], "lon": origin[1], "basis": basis}
    out["route"] = ranges(origin, {hid: (h["lat"], h["lon"])}, geometry=True)[hid]
    return out


@app.get("/api/cases/{case_token}/drive")
def case_drive(case_token: str, lat: float | None = Query(None, ge=18.8, le=19.5), lon: float | None = Query(None, ge=72.6, le=73.4),
               acc: float | None = Query(None, ge=0, le=100000), svc: HandshakeService = Depends(get_handshake_service)) -> dict:
    """Driver view: destination, live route + drive-time range from the device position (or the pickup point), hospital answer."""
    out = svc.run(lambda c: drive_view(c, case_token, lat, lon, accuracy_m=acc))
    if out is None:
        raise HTTPException(status_code=404, detail="unknown case token")
    return out
