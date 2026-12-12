"""SANKET MVP backend entry point. Run: uvicorn app:app --reload (from backend/)."""
from functools import lru_cache

from fastapi import Depends, FastAPI
from fastapi.middleware.cors import CORSMiddleware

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
