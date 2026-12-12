# Curated hospital data (S1.5)

Hand-curated files, reviewed in git. Every value cites a public source.

## `curated_hospitals.csv` (the same-as list)
- One row per source record (`osm` way/node, `living_atlas` objectid) of a curated hospital.
- Rows with the same `key` are the **same hospital**. This joins big campuses that the 150 m name rule in S1.4 left split (KEM, Sion, Nair, JJ, Jogeshwari Trauma, Bhabha Bandra, Kalwa).
- A key with two or more records must cite the hospital's official address (`address_source_url`, `address_quote`).
- `official_name` replaces the OSM/directory name on screen. The original names stay in `names_seen`.
- Records that look related but are **not** linked are named in `note`: Hinduja Khar, Bhabha Kurla, the second "Jaslok" node, Nair Dental College and Shatabdi Kandivali.

## `hospital_capabilities.csv`
- One row per **confirmed** capability: `source_url` plus `evidence_quote`, the exact words found on that page.
- There are no "no" rows. A capability that is not listed is **unknown** and must be shown as "unconfirmed", never as "absent".
- Vocabulary (defined in `scripts/curated.py`):
  - `emergency_24x7`
  - `trauma_centre`
  - `cath_lab`
  - `cath_lab_24x7`
  - `stroke_thrombolysis`
  - `stroke_thrombectomy`
  - `ct_scan`
  - `neurosurgery`
  - `burns`
  - `nicu`
  - `picu`
  - `obstetrics_emergency`
  - `blood_bank`
- The rule is literal. Example: a cath lab that runs 8 AM–5 PM gets `cath_lab` but not `cath_lab_24x7`. Caveats go in `note`.

## Checks
```
backend\.venv\Scripts\python scripts\verify_curated.py   # fetches every page (HTML/PDF), looks for each quote
backend\.venv\Scripts\python scripts\build_hospitals.py  # applies same-as + capabilities -> data/derived/hospitals.geojson
```
- `verify_curated.py` writes `data/sources/curated_checks.json`.
- Each row gets one of three statuses:
  - `verified`
  - `quote_missing` (fails the run)
  - `not_reachable` (the site refuses scripted requests, so the quote was read by hand on `checked_on`)

## flood_spots.csv (S1.6)
One row per chronic flooding / waterlogging spot that BMC or the news names repeatedly (BUILD_SECTIONS.md 1.3).
BMC counts about 450-500 spots but publishes no consolidated list, so this is a short list of well-known spots, not a complete one.

| Column | Meaning |
|---|---|
| `spot_id`, `name` | Our id and the name used in the news |
| `osm_refs` | The OSM object(s) that are the spot, `;`-separated (`way/N`, `node/N`). Coordinates come only from these. |
| `anchor` | What the OSM object is. Precision differs: an underpass way is exact; a bus stop marks the named junction; a `place` label is area-level. |
| `source_url`, `evidence_quote`, `checked_on` | A page naming the spot as a flooding / waterlogging spot, with the exact sentence |
| `location_source_url`, `location_quote` | Only when the OSM object does not carry the spot's name: a page saying where the spot is |
| `note` | How the object was picked, flyovers over the spot, caveats |

- `scripts/build_flood_spots.py` reads the coordinates from `routing/mmr.osm.pbf`.
  - It writes `data/derived/flood_spots.geojson` and `data/derived/flood_spots.csv`.
  - The point is the mean of the member objects' coordinates.
  - A ref missing from the OSM file fails the build.
- Flyovers: Hindmata, King's Circle and Dadar TT have flyovers (OSM `bridge=yes`) over or beside the flooded road.
  - Only the road below floods.
  - S3.4 must not block the flyover when it blocks the spot.

**Andheri Subway** has no named object in OSM. It is placed on way/1122281531:
- Between Andheri station and the Balasaheb Thackeray Flyover, this is the only motor road that crosses the railway where the rail ways are tagged `bridge=yes`.
- The source puts the subway "between Andheri and Jogeshwari railway stations".

**Named in sources but not placed (left out; location unknown):**
- Kurla LBS Road: the source names a road several km long, not a point.
- Wadala Fire Station Road: there is no OSM road with this name.
- Khar Subway, Dahisar Subway: named in the 2016 BMC list, but no source said which underpass it is.
- Parel, Dadar station area: area names only. Hindmata, in Parel, is in the list.
- Sion Junction: "Sion Junction" may be Sion Circle, but no source said so.

## tunnel_reports.csv (S1.7)
Dated reports about mobile signal inside a road tunnel. `scripts/build_deadzones.py` builds `data/derived/deadzones.geojson`:
- It includes every OSM road with `tunnel=yes` (building passages, footways and culverts are left out).
- Ways that share a node are joined into one bore.
- Each bore keeps its length, OSM ways and any reports.

| Column | Meaning |
|---|---|
| `tunnel_key` | Our id for the reported tunnel |
| `osm_refs` | The OSM way(s) of the bore the report is about (`way/N;way/N`) |
| `finding` | `no_signal_reported`, `antennas_planned` or `signal_confirmed` |
| `reported_on` | Date of the report. Old reports stay old, and the UI shows the date. |
| `source_url`, `evidence_quote`, `checked_on`, `note` | As in the other files |

- **Signal is never assumed.** `signal.current` is always `unknown`; reports are listed with their dates.
- Coastal Road, the southbound bore (way/1266293268 + way/1078682564):
  - no signal reported in April 2024 (TOI; Indian Express / PTI);
  - antennas planned for both bores by 20 May 2024 (Lokmat).
- No later report confirms that coverage works, so the current state is unknown.
- Eastern Freeway tunnels: no report found.
