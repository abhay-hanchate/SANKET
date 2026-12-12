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
