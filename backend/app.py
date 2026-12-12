"""SANKET MVP backend entry point. Run: uvicorn app:app --reload (from backend/)."""
from functools import lru_cache

from fastapi import Depends, FastAPI, HTTPException, Query
from fastapi.middleware.cors import CORSMiddleware

import candidates
import cases
import deadzones
import floodblock
import hospitals
import traffic
import weather
from config import Settings, get_settings

settings = get_settings()

app = FastAPI(title=settings.app_name)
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
def choose_destination(case_token: str, d: cases.Destination, svc: cases.CaseService = Depends(get_case_service)) -> dict:
    """Record the chosen hospital (recommended or override) and log a destination_chosen event (S3.5)."""
    try:
        out = svc.choose(case_token, d)
    except ValueError as e:
        raise HTTPException(status_code=422, detail=str(e))
    if out is None:
        raise HTTPException(status_code=404, detail="unknown case token")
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
