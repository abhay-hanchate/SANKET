"""SANKET MVP backend entry point. Run: uvicorn app:app --reload (from backend/)."""
import asyncio
import logging
from contextlib import asynccontextmanager
from functools import lru_cache

from typing import Literal

from fastapi import Depends, FastAPI, HTTPException, Query, WebSocket, WebSocketDisconnect
from pydantic import BaseModel, ConfigDict
from fastapi.middleware.cors import CORSMiddleware

import candidates
import cases
import deadzones
import db
import floodblock
import handshake
import hospitals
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


@asynccontextmanager
async def lifespan(_app: FastAPI):
    task = asyncio.create_task(_sweep_holds())
    yield
    task.cancel()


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
    return {**st, "rerouted": next((c for c in extra if c.get("type") == "destination"), None)}


@app.get("/api/inbox/{hospital_id:path}")
def hospital_inbox(hospital_id: str, svc: HandshakeService = Depends(get_handshake_service)) -> dict:
    """Open heads-ups and holds for one hospital screen. Holds carry age band, sex, condition, vitals; never a name."""
    return {"hospital_id": hospital_id, "requests": svc.run(handshake.inbox, hospital_id),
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
