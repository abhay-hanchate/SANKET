"""Shared data models. Provenance is attached to every value the API returns (plan.md §7 rule)."""
from datetime import datetime
from typing import Literal

from pydantic import BaseModel, HttpUrl

SourceKind = Literal["real", "live", "computed"]
# real     = fetched from an external real source (OSM, Living Atlas, TomTom, Open-Meteo...)
# live     = live human input (hospital screen, crew taps, device geolocation)
# computed = derived by our code from real data (e.g. GraphHopper route on OSM roads)


class Provenance(BaseModel):
    """Where a value came from. `fetched_at` None means unknown (shown as "unknown")."""

    id: str                      # stable source id, e.g. "osm", "living_atlas", "tomtom_flow"
    name: str                    # proper name of the source, not translated
    kind: SourceKind
    url: HttpUrl | None = None   # where a person can verify it
    fetched_at: datetime | None = None
    licence: str | None = None
