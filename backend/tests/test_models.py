import pytest
from pydantic import ValidationError

from models import Provenance


def test_provenance_minimal_unknown_fetch_time():
    p = Provenance(id="osm", name="OpenStreetMap", kind="real")
    assert p.fetched_at is None and p.url is None


def test_provenance_full_roundtrip():
    p = Provenance(id="osm", name="OpenStreetMap", kind="real",
                   url="https://www.openstreetmap.org", fetched_at="2026-12-12T10:00:00+05:30", licence="ODbL")
    d = p.model_dump(mode="json")
    assert d["url"] == "https://www.openstreetmap.org/" and d["fetched_at"].startswith("2026-12-12T10:00:00")


@pytest.mark.parametrize("bad", [{"kind": "mock"}, {"kind": "random"}, {"url": "not a url"}])
def test_provenance_rejects_invalid(bad):
    base = {"id": "x", "name": "X", "kind": "real"} | bad
    with pytest.raises(ValidationError):
        Provenance(**base)
