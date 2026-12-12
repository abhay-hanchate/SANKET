"""S1.2 check: GraphHopper (localhost:8989) routes KEM -> Sion on real OSM roads.

Start GraphHopper first (routing/README.md). Then:
    backend\\.venv\\Scripts\\python scripts\\route_smoke_test.py

Endpoints are real OSM objects (centroid of the hospital outline), not typed-in guesses:
  KEM:  OSM way 113570526 "King Edward Memorial Hospital" (building=hospital)
  Sion: OSM way 1413471846 "Sion Hospital" (amenity=hospital)

Checks:
  1. /info answers and lists the car profile.
  2. KEM -> Sion returns a route whose distance/time are in a sane band for a
     ~4 km straight-line hop inside the city (catches a broken graph or a detour
     around the whole region). The band is a sanity bound, not data shown to users.
  3. A per-request custom_model that blocks a small area on that route makes
     GraphHopper return a different route that avoids it. This is the mechanism
     S3 uses for flood spots, so it must work with our hybrid (LM) setup.
Exit code 1 on any failure.
"""
import json
import math
import sys
import urllib.request

GH = "http://localhost:8989"
KEM = {"osm": "way/113570526", "lat": 19.001652, "lon": 72.841811}
SION = {"osm": "way/1413471846", "lat": 19.034825, "lon": 72.858042}


def post_route(body):
    req = urllib.request.Request(
        f"{GH}/route", data=json.dumps(body).encode(), headers={"Content-Type": "application/json"}
    )
    with urllib.request.urlopen(req, timeout=30) as r:
        return json.load(r)


def haversine_km(a, b):
    la1, lo1, la2, lo2 = map(math.radians, (a["lat"], a["lon"], b["lat"], b["lon"]))
    h = math.sin((la2 - la1) / 2) ** 2 + math.cos(la1) * math.cos(la2) * math.sin((lo2 - lo1) / 2) ** 2
    return 2 * 6371 * math.asin(math.sqrt(h))


def square(lon, lat, half_deg):
    return [[
        [lon - half_deg, lat - half_deg], [lon + half_deg, lat - half_deg],
        [lon + half_deg, lat + half_deg], [lon - half_deg, lat + half_deg],
        [lon - half_deg, lat - half_deg],
    ]]


def main():
    failures = []
    with urllib.request.urlopen(f"{GH}/info", timeout=10) as r:
        info = json.load(r)
    profiles = [p["name"] for p in info.get("profiles", [])]
    print("GraphHopper version:", info.get("version"), "| profiles:", profiles, "| bbox:", info.get("bbox"))
    if "car" not in profiles:
        failures.append("car profile missing")

    base = {
        "points": [[KEM["lon"], KEM["lat"]], [SION["lon"], SION["lat"]]],
        "profile": "car",
        "points_encoded": False,
        "instructions": False,
        "details": ["road_class", "road_environment"],
    }
    res = post_route(base)
    path = res["paths"][0]
    km, minutes = path["distance"] / 1000, path["time"] / 60000
    straight = haversine_km(KEM, SION)
    print(f"KEM -> Sion: {km:.2f} km road, {minutes:.1f} min (GraphHopper free-flow), straight line {straight:.2f} km")
    print("  snapped to:", path["snapped_waypoints"]["coordinates"])
    if not (straight <= km <= 3 * straight):
        failures.append(f"road distance {km:.2f} km not within 1-3x straight line")
    if not (3 <= minutes <= 30):
        failures.append(f"time {minutes:.1f} min outside 3-30 min sanity band")

    # Block a ~300 m box around the middle point of the route and expect a different route.
    coords = path["points"]["coordinates"]
    mid_lon, mid_lat = coords[len(coords) // 2][:2]
    blocked = dict(base)
    blocked["custom_model"] = {
        "priority": [{"if": "in_flood_test", "multiply_by": "0"}],
        "areas": {"type": "FeatureCollection", "features": [{
            "type": "Feature", "id": "flood_test", "properties": {},
            "geometry": {"type": "Polygon", "coordinates": square(mid_lon, mid_lat, 0.0015)},
        }]},
    }
    res2 = post_route(blocked)
    p2 = res2["paths"][0]
    inside = [c for c in p2["points"]["coordinates"]
              if abs(c[0] - mid_lon) < 0.0015 and abs(c[1] - mid_lat) < 0.0015]
    print(f"With area blocked at ({mid_lat:.5f}, {mid_lon:.5f}): {p2['distance']/1000:.2f} km, "
          f"{p2['time']/60000:.1f} min, points inside blocked box: {len(inside)}")
    if inside:
        failures.append("route still passes through the blocked area")
    if p2["distance"] == path["distance"]:
        failures.append("blocked-area route identical to base route")

    if failures:
        print("ROUTE TEST FAILED:", *failures, sep="\n  ")
        sys.exit(1)
    print("ROUTE TEST OK")


if __name__ == "__main__":
    main()
