# Routing: GraphHopper 11.1 (self-hosted, no Docker)

Real road routes on our OpenStreetMap crop of the Mumbai region (`mmr.osm.pbf`, made by `scripts/fetch_osm.py`).

## Setup (once)
1. Java 21 (Temurin) on PATH.
2. Download the jar into this folder (git-ignored, 47 MB):
   https://github.com/graphhopper/graphhopper/releases/download/11.1/graphhopper-web-11.1.jar
   sha256 `8462f758d9ea49edaded557cec5c687a0a24f004ec371cd4daaeb0534824ea33`
3. `mmr.osm.pbf` must exist here (run `scripts/fetch_osm.py`).

## Run
```
cd routing
java -Xmx3g -jar graphhopper-web-11.1.jar server config.yml
```
First start builds `graph-cache/` (~20 s); wait for `Started Server`. Then http://localhost:8989 (map UI) and
`backend\.venv\Scripts\python scripts\route_smoke_test.py` from the MVP folder.
Delete `graph-cache/` after any change to `mmr.osm.pbf` or `config.yml`.

## Config choices (`config.yml`)
- `car` profile with OSM turn restrictions (1,634 turn-cost entries imported).
- Hybrid mode (landmarks), no speed mode: speed mode rejects per-request `custom_model`, which we need to
  avoid flood-spot areas when live rain crosses the threshold (BUILD_SECTIONS.md §1.2).
- GraphHopper times are free-flow estimates from OSM road speeds; live traffic (TomTom) is applied on top in S3.
- Bound to localhost only.
