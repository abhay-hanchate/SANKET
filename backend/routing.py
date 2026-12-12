"""S3.3 drive-time RANGE per candidate: GraphHopper route x sampled TomTom live traffic.

For each candidate hospital:
  1. GraphHopper (localhost, real OSM roads) gives the route and its free-flow time T.
  2. TomTom flowSegmentData is sampled at SAMPLE_FRACTIONS of the route length. Each sample gives
     speed_ratio = currentSpeed / freeFlowSpeed on the road segment there (live, real).
  3. Range = T / (fastest sampled ratio) .. T / (slowest sampled ratio), rounded out to whole minutes.
     The spread between sampled roads is the uncertainty we show ("14-19 min"); nothing is invented.
  4. No usable sample (no key, TomTom down, no segment) -> range is None ("traffic unknown") and only
     the free-flow time is shown, labelled as such. A reported road closure on a sample is passed on.

Limits stated on screen: GraphHopper free-flow times come from OSM road speeds and are optimistic for
Mumbai; a handful of samples cannot see every junction.
"""
import math
from concurrent.futures import ThreadPoolExecutor
from typing import Callable

import httpx

import deadzones
import floodblock
from config import get_settings

SAMPLE_FRACTIONS = (1 / 6, 1 / 2, 5 / 6)
MAX_WORKERS = 8


class RouteError(Exception):
    pass


def graphhopper_route(origin: tuple[float, float], dest: tuple[float, float],
                      custom_model: dict | None = None, client: httpx.Client | None = None) -> dict:
    """origin/dest are (lat, lon). Returns {distance_m, time_s, coordinates[[lon, lat], ...], instructions}.

    S5.2: instructions keep only GraphHopper's language-neutral fields (sign, street_name, interval into
    coordinates, distance, roundabout exit). GraphHopper 11.1 has no hi/mr translation, so the screen builds the
    sentence itself in en/hi/mr; street names stay as written in OpenStreetMap."""
    body = {"points": [[origin[1], origin[0]], [dest[1], dest[0]]], "profile": "car",
            "points_encoded": False, "instructions": True,
            "details": ["road_environment", "time"]}  # S5.4: tunnel spans and the time spent in them
    if custom_model:
        body["custom_model"] = custom_model
    c = client or httpx.Client(timeout=30.0)
    try:
        r = c.post(f"{get_settings().graphhopper_url}/route", json=body)
    except httpx.HTTPError as e:
        raise RouteError(f"GraphHopper not reachable: {type(e).__name__}") from e
    if r.status_code != 200:
        msg = r.json().get("message", "") if r.headers.get("content-type", "").startswith("application/json") else ""
        raise RouteError(f"GraphHopper HTTP {r.status_code}: {msg}"[:200])
    p = r.json()["paths"][0]
    return {"distance_m": p["distance"], "time_s": p["time"] / 1000, "coordinates": p["points"]["coordinates"],
            "instructions": [{"sign": i["sign"], "street_name": i.get("street_name") or None, "distance_m": i["distance"],
                              "interval": i["interval"], "exit_number": i.get("exit_number")} for i in p.get("instructions", [])],
            "tunnel_spans": tunnel_spans(p.get("details", {}))}


def tunnel_spans(details: dict) -> list[dict]:
    """[{from, to, time_s}] point-index spans where GraphHopper's road_environment is "tunnel" (adjacent ones merged);
    time_s = GraphHopper's free-flow time over the span (sum of its `time` detail, ms), or None if not given."""
    spans: list[dict] = []
    for a, b, v in details.get("road_environment", []):
        if v != "tunnel":
            continue
        if spans and spans[-1]["to"] == a:
            spans[-1]["to"] = b
        else:
            spans.append({"from": a, "to": b})
    times = details.get("time")
    for sp in spans:
        sp["time_s"] = None if times is None else round(sum(ms for a, b, ms in times if a >= sp["from"] and b <= sp["to"]) / 1000, 1)
    return spans


def tunnels_on(route: dict, match=deadzones.match) -> list[dict]:
    """Tunnels of at least deadzones.WARN_MIN_M on this route, in route order, each with its OSM record if matched."""
    c = route["coordinates"]
    out = []
    for sp in route.get("tunnel_spans", []):
        length = sum(_hav_m(c[i], c[i + 1]) for i in range(sp["from"], sp["to"]))
        if length < deadzones.WARN_MIN_M:
            continue
        mid = c[(sp["from"] + sp["to"]) // 2]
        out.append({"from": sp["from"], "to": sp["to"], "length_m": round(length), "time_s": sp["time_s"],
                    "osm": match(mid), "source": "GraphHopper road_environment=tunnel (OSM tunnel tag)"})
    return out


def _hav_m(a: list[float], b: list[float]) -> float:
    lo1, la1, lo2, la2 = map(math.radians, (a[0], a[1], b[0], b[1]))
    h = math.sin((la2 - la1) / 2) ** 2 + math.cos(la1) * math.cos(la2) * math.sin((lo2 - lo1) / 2) ** 2
    return 2 * 6371008.8 * math.asin(math.sqrt(h))


def points_along(coords: list[list[float]], fractions=SAMPLE_FRACTIONS) -> list[tuple[float, float]]:
    """(lat, lon) at the given fractions of the line's length."""
    if len(coords) < 2:
        return [(coords[0][1], coords[0][0])] if coords else []
    seg = [_hav_m(coords[i], coords[i + 1]) for i in range(len(coords) - 1)]
    total = sum(seg)
    out = []
    for f in fractions:
        target, acc = f * total, 0.0
        for i, d in enumerate(seg):
            if acc + d >= target or i == len(seg) - 1:
                t = 0 if d == 0 else min(1, (target - acc) / d)
                lon = coords[i][0] + t * (coords[i + 1][0] - coords[i][0])
                lat = coords[i][1] + t * (coords[i + 1][1] - coords[i][1])
                out.append((lat, lon))
                break
            acc += d
    return out


def drive_range(route: dict, traffic_get: Callable[[float, float], dict]) -> dict:
    samples, ratios, closures, errors = [], [], 0, set()
    for lat, lon in points_along(route["coordinates"]):
        t = traffic_get(lat, lon)
        seg = t.get("segment")
        ratio = seg.get("speed_ratio") if seg else None
        if seg and seg.get("road_closure"):
            closures += 1
        if t.get("error"):
            errors.add(t["error"])
        samples.append({"lat": round(lat, 6), "lon": round(lon, 6), "speed_ratio": ratio,
                        "current_speed_kmh": seg.get("current_speed_kmh") if seg else None,
                        "free_flow_speed_kmh": seg.get("free_flow_speed_kmh") if seg else None,
                        "stale": t.get("stale", False)})
        if ratio:  # None or 0 (closed) cannot scale a time
            ratios.append(ratio)
    free_min = route["time_s"] / 60
    rng = None
    if ratios:
        rng = [math.floor(free_min / max(ratios)), math.ceil(free_min / min(ratios))]
        rng[0] = max(rng[0], 1)
        rng[1] = max(rng[1], rng[0])
    return {"free_flow_min": round(free_min, 1), "range_min": rng, "distance_km": round(route["distance_m"] / 1000, 2),
            "samples": samples, "samples_used": len(ratios), "road_closure_reported": closures > 0,
            "traffic_errors": sorted(errors)}


def ranges_for(origin: tuple[float, float], dests: dict[str, tuple[float, float]],
               traffic_get: Callable[[float, float], dict], route_fn: Callable = graphhopper_route,
               flood_areas: list[dict] | None = None, geometry: bool = False) -> dict[str, dict]:
    """hospital_id -> drive_range(...) or {"error": ...}. Routes and samples are fetched in parallel.

    S3.4: if the normal route passes through an active flood area, it is re-routed with those areas
    blocked and the route says which spots it avoided. If no route avoids them, the normal route is kept
    and flood_not_avoided names the spots, so the crew sees it.
    """
    areas = flood_areas or []

    def one(item):
        hid, dest = item
        try:
            route = route_fn(origin, dest, None)
            avoided, not_avoided = [], []
            hit = floodblock.crossed(route["coordinates"], areas)
            if hit:
                try:
                    route = route_fn(origin, dest, floodblock.custom_model(areas))
                    still = floodblock.crossed(route["coordinates"], hit)
                    avoided = [a["name"] for a in hit if a not in still]
                    not_avoided = [a["name"] for a in still]
                except RouteError:
                    not_avoided = [a["name"] for a in hit]
            out = {**drive_range(route, traffic_get), "error": None,
                   "flood_avoided": avoided, "flood_not_avoided": not_avoided}
            if geometry:  # the driver map needs the line itself (S5.1)
                out["coordinates"] = route["coordinates"]
                out["instructions"] = route.get("instructions", [])
                out["tunnels"] = tunnels_on(route)
            return hid, out
        except RouteError as e:
            return hid, {"error": str(e), "range_min": None, "free_flow_min": None}
    with ThreadPoolExecutor(MAX_WORKERS) as ex:
        return dict(ex.map(one, dests.items()))
