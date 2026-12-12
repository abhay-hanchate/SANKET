from fastapi.testclient import TestClient

import app as app_module
import deadzones
import weather


def test_tunnels_real_file_has_named_bores_and_provenance():
    d = deadzones.load()
    names = {f["properties"].get("name") for f in d["features"]}
    assert "Mumbai Coastal Road" in names
    assert all(f["properties"]["id"] == f["id"] for f in d["features"])
    coastal = next(f for f in d["features"] if f["properties"].get("name") == "Mumbai Coastal Road")
    assert coastal["properties"]["n_reports"] >= 1
    assert coastal["properties"]["signal"]["reports"][0]["source_url"].startswith("https://")
    ids = {p["id"] for p in d["provenance"]["inputs"]}
    assert ids == {"osm_tunnels", "tunnel_reports"}


def test_tunnels_route():
    r = TestClient(app_module.app).get("/api/tunnels")
    assert r.status_code == 200 and len(r.json()["features"]) == len(deadzones.load()["features"])


def test_spots_carry_their_sources():
    spots = weather.load_spots()
    assert len(spots) == 10
    assert all(s["sources"] and s["sources"][0]["url"].startswith("https://") for s in spots)
