# SANKET MVP: project progress

_Last updated: 2026-12-12_

## Completed
- **F00 Workflow setup:** git repo, `CLAUDE.md`, `features.csv`, `PROJECT_PROGRESS.md`, `.gitignore` (on `main`).
- Tooling: Context7, Playwright MCP, Chrome DevTools MCP, shadcn MCP, frontend-design skill, Java (Temurin 21), pyosmium.
- TomTom key: `backend/.env` copied into MVP (git-ignored); key removed from `plan.md`, now present only in `.env` files.
- Research for ranking, flood threshold, flood spots, payment scope → `BUILD_SECTIONS.md` §1 (PR #1, merged).
- Research source register `research/` (PR #2, merged).
- **S0.1 Backend skeleton:** FastAPI `/health`, `.env` via pydantic-settings (SecretStr), CORS for Vite, `requirements*.txt`, 3 pytest tests passing; live check ok; key never in logs or responses.
- **S0.2 Frontend skeleton:** Vite 8 + React 19 + TS 7, Tailwind 4, shadcn (radix-nova), React Router 8; launcher + 6 empty screens (`/dispatcher`, `/hospital`, `/driver`, `/family[/:token]`, `/trust`, `/messages`). Build passes; Playwright checked 8 routes × 4 viewports (links ≥ 48 px, no sideways scroll, 0 errors).
- **S0.3 i18n:** i18next with bundled `src/i18n/{en,hi,mr}.json`; opens in the saved choice, else the phone's language (hi-IN → हिंदी, mr-IN → मराठी, others → English); toggle on every screen (labelled in its own script, 48 px); `<html lang>` kept in sync; Noto Sans Devanagari added; `npm run check:i18n` enforces identical keys. Browser-tested on all routes.
- **S0.4 Data-sources panel:** `Provenance` format (`id, name, kind, url, fetched_at, licence`) in `backend/models.py` + `frontend/src/lib/provenance.ts`; kind is only `real` / `live` / `computed`, so mock/random sources can't exist. ⓘ button in the shell on every screen; screens register their sources with `useScreenSources()`; panel shows each source's kind (colour + icon + word), what it is used for, fetch time (or "unknown"), licence and verify link. Empty screens say so. Tests: pytest 8/8, Vitest 3/3, Playwright 32/32.
- **S0 merged as PR #3.**
- **S1.1 OSM extract:** `scripts/fetch_osm.py` downloads Geofabrik India western-zone (224 MB, Last-Modified 12 Dec 2026) and crops to the MMR box with pyosmium → `routing/mmr.osm.pbf` (22.2 MB, git-ignored). Keeps only turn-restriction and hospital relations. `scripts/verify_osm_extract.py`: 0 missing way-node refs; WEH/EEH/LBS/JVLR/Sion-Panvel + Sion/Nair/Rajawadi/Jogeshwari/MGM Navi Mumbai found; road network within box ± 0.5°. Provenance + checksum in `data/sources/osm_extract.json`.
- **S1.2 GraphHopper:** 11.1 jar, `routing/config.yml` (car + OSM turn restrictions, hybrid/LM mode so per-request flood-area custom models work). Graph builds in ~20 s. `scripts/route_smoke_test.py`: KEM → Sion 4.85 km, 4.5 min free-flow; blocking an area on the route makes it reroute around it. See `routing/README.md`.
- **S1.3 Living Atlas hospitals:** `scripts/fetch_living_atlas.py` pages the Esri India Hospital Directory (no key) → `data/sources/living_atlas_hospitals.geojson`: 456 facilities in the box, all fetched, no duplicates; 48 hospital-class (KEM, Sion, Nair, JJ, Rajawadi, Cooper not listed); the rest are health posts/PHCs/sub-centres. Public facilities only.
- **S1.4 Merged hospital list:** `scripts/build_hospitals.py` → `data/derived/hospitals.geojson`: 1,581 hospitals, each with every source record + URL. OSM: amenity/healthcare=hospital or named building=hospital (35 unnamed skipped). Living Atlas: 48 hospital-class rows (health posts etc. left out, counted). Merge (`scripts/hospital_merge.py`, 7 tests): same name within 150 m or inside the matching OSM outline. 850 near-but-different-name pairs listed for review, not merged.

- **S1.5 Curated capabilities + same-as links:**
  - `data/curated/curated_hospitals.csv`: 24 key hospitals, 35 source records. It is the reviewed same-as list; every multi-record link cites the official address.
  - `data/curated/hospital_capabilities.csv`: 111 confirmed capabilities, each with a URL and a verbatim quote. Sources are official sites, BMC/DMER RTI PDFs and one FPJ news report. Anything not listed is unknown.
  - `scripts/verify_curated.py` (httpx + pypdf) checks each quote against the live page: 98/111 capability and 31/33 address quotes found, 0 missing. 13 rows are not machine-checkable (Nanavati and Fortis return 403, rgmctmc.edu.in is down) and were read by hand on 12 Dec.
  - `build_hospitals.py` applies the links and capabilities: 11 split records joined, 1,581 → 1,570 hospitals, and curated hospitals show their official name.
  - Tests: 22 script tests pass.
- **S1.6 Flood spots:**
  - `data/curated/flood_spots.csv`: 10 chronic spots (Hindmata, Gandhi Market, King's Circle, Dadar TT Circle, Road No. 24 Sion, Milan / Andheri / Malad subways, Chunabhatti, Masjid Bunder). Each row has a source URL and a verbatim quote; `verify_curated.py` found all 11 quotes (10 flooding + 1 location), 0 missing.
  - `scripts/build_flood_spots.py` takes coordinates only from the OSM objects named in the CSV (12 objects in `routing/mmr.osm.pbf`) → `data/derived/flood_spots.geojson` (point + member geometries + sources) and `data/derived/flood_spots.csv`.
  - Andheri Subway has no named OSM object: placed on way/1122281531, the only road under the railway bridges between Andheri and Jogeshwari (PTI: "between Andheri and Jogeshwari railway stations").
  - Not placed (named only as a long road or an area, or no source says which underpass): Kurla LBS Road, Wadala Fire Station Road, Khar and Dahisar subways, Parel / Dadar station areas, Sion Junction.
  - Tests: 29 script tests pass (7 new in `test_flood.py`).
- **S1.7 Tunnels / dead zones:**
  - `scripts/build_deadzones.py` → `data/derived/deadzones.geojson`: 140 road-tunnel bores from 147 OSM ways (road class + `tunnel=yes`; ways sharing a node are one bore; building passages, footways and culverts left out). 19 bores are longer than 100 m.
  - Acceptance check in the build: Mumbai Coastal Road (2 bores, 3,243 m and 3,116 m in OSM) and Eastern Freeway (2 bores, 578 m and 502 m) present.
  - Signal is never assumed: `signal.current` is always "unknown". `data/curated/tunnel_reports.csv` holds 3 dated reports: Coastal Road southbound had no signal (Apr 2024); antennas were planned for both bores by May 2024; no later confirmation found. All 3 quotes machine-verified.
  - Tests: 35 script tests pass (6 new in `test_tunnels.py`).
- **S1.8 SQLite schema + loader:** `backend/db.py` (stdlib sqlite3, SQLite 3.50.4, STRICT tables, foreign keys on per connection).
  - Tables: `hospitals`, `hospital_capabilities` (loaded), `cases`, `events`, `sms_log` (plan.md §5 columns; empty until live use), `loaded_files` (built_at + sha256 of the loaded file).
  - Privacy in the schema: cases have a token and no name; phones must be masked (`*XX*`); languages en/hi/mr only.
  - Loader: one transaction, upsert, refuses a capability without URL + quote; a hospital that left the file but is used by a case/event stops the load (rollback).
  - Real load: 1,570 hospitals, 111 capabilities, 24 curated → COUNTS MATCH; re-running gives the same counts. `backend/sanket.sqlite` is git-ignored (rebuild with `python db.py`).
  - Tests: 17 backend tests pass (9 new in `test_db.py`).
- **S1.9 Open-Meteo rain service:** `backend/weather.py` + `GET /api/flood-spots/rain`.
  - One request for all flood spots (comma-separated coordinates), cached 10 minutes. `hourly=precipitation` = mm in the preceding hour = mm/h (Open-Meteo docs via Context7; over India data is hourly, so 15-min values are not used).
  - Per spot: last complete hour, hour in progress, `mm_per_h` = the wetter of the two, level (< 25 low, ≥ 25 flood_risk, ≥ 50 severe), the model grid cell, and provenance (CC BY 4.0).
  - If Open-Meteo fails: last good values marked `stale`, or every value null / "unknown". Never a made-up number.
  - Live check (12 Dec, 13:46 UTC): all 10 spots 0.0 mm/h (dry season); second call served from cache (age 4 s).
  - Tests: 31 backend tests pass (14 new in `test_weather.py`, incl. endpoint test with an injected fetch).
- **S1.10 TomTom flow service:** `backend/traffic.py` + `GET /api/traffic/flow?lat=..&lon=..`.
  - TomTom flowSegmentData (absolute, zoom 10, km/h) for the segment nearest the point: frc, current / free-flow speed, travel times, confidence, road closure, segment geometry, plus computed `speed_ratio` (for scaling GraphHopper times in S3).
  - 2-minute cache per point (rounded to ~1 m, at most 2,000 points). On failure: last values marked stale, else segment null.
  - Key hidden: SecretStr from `backend/.env`; the httpx/httpcore loggers are raised to WARNING because httpx logs every request URL (with the key) at INFO — a test proves the leak exists without this guard; error text is redacted; `repr()` hides it.
  - Live check (12 Dec, 13:49 UTC): Hindmata 24/24 km/h, Andheri station 14/22 km/h, near Kala Nagar 27/42 km/h; repeat call from cache; key absent from responses and from the debug-level server log.
  - Tests: 39 backend tests pass (8 new in `test_traffic.py`).
- **S1.11 TITCO facts:** `scripts/build_titco_facts.py` → `data/derived/titco_facts.json`: 5 facts for the screens, each number read by JSON path from `data/sources/titco/out_titco.json` (copied with `titco_analysis.py` from `../PS01_GoldenHour_Ambulance/sim/`; sha256 stored). Citation: TITCO collaborators, Zenodo doi:10.5281/zenodo.7832819, CC BY 4.0. The mortality fact carries its caveat: adjusted transfer OR 1.068 (95% CI 0.936-1.22), not significant.
  - Tests: 39 script tests pass (4 new).

## Current tasks
- S1 complete on `feat/s1-data` (pushed); PR to `main` opened for review — do not merge without the user's approval. Next: **S2 Dispatcher map** after the user's OK.

## Decisions taken (see BUILD_SECTIONS.md §1)
- Ranking is lexicographic, with no invented weights: stabilise-first → capability gate (unknown kept as "unconfirmed") → ≤ 60 min → live-readiness tier → slow-end drive time → bypass note.
- Flood avoidance at ≥ 25 mm/h (Mumbai drain design capacity); "severe" at ≥ 50 mm/h (BMC upgrade standard). No tide feed (stated).
- Flood spots: named spots repeatedly recorded by BMC and the news, each with a source.
- Payment / no-deposit removed (not in the PS).
- Ambulance position comes from driver-device geolocation, else "unknown". SQLite without SpatiaLite.

## Pending features
S0 Foundation → S1 Data → S2 Dispatcher map → S3 Recommendation → S4 Handshake → S5 Driver → S6 Backup → S7 Family → S8 Message log → S9 Trust → S10 Polish. See `features.csv`.

## Known blockers
- None technical. A native Hindi/Marathi reviewer is needed for S10.3 (all hi/mr strings so far are Claude's drafts).
- Open-Meteo has no tide data, so the flood threshold ignores tide.
- Open-Meteo grid over Mumbai is about 7-8 km: the 10 flood spots fall in 3 cells (e.g. Hindmata, King's Circle, Sion Road 24, Chunabhatti, Masjid Bunder share one), so they always show the same rain value. Stated in the provenance notes. `cell_selection=nearest` was tried and puts Masjid Bunder on a sea cell, so the default (land) is kept.
- Rain level uses the wetter of the last complete hour and the hour in progress (standing water + what the ambulance drives into). This is our choice; change in `weather.py` if the team prefers one hour only.
- Tunnel warning (S5.4): the length that triggers a warning is not decided yet (140 bores, most are short railway underpasses). Coastal Road signal today is unknown: the "no signal" reports are from April 2024 and antennas were planned after that.
- Flood spots with a flyover over them (Hindmata, King's Circle, Dadar TT): the flyover stays dry. S3.4 must block only the road below (e.g. exclude `bridge=yes` edges from the avoid area), or flyovers get blocked too.
- Flood-spot precision differs: underpass ways are exact, bus stops mark the named junction, and Masjid Bunder is an area label. S3.4 picks the avoid-area size; no radius has been chosen yet.
- Big campuses split in S1.4 are now joined by the reviewed same-as list (S1.5), not by a bigger radius. Non-curated hospitals can still be split.
- Capability gaps, because no official page states them:
  - KEM: 24×7 casualty is unknown;
  - JJ: cath lab and burns are unknown (department pages are script-rendered);
  - Rajawadi: every capability is unknown.

  All of these show as "unconfirmed", never as "absent".
- CSMH Kalwa: the directory point and the OSM node are 934 m apart. The OSM node is used by the precedence rule, but which one marks the entrance is unconfirmed. rgmctmc.edu.in was unreachable on 12 Dec.
- OSM naming traps, noted in the curated CSV and not linked:
  - "PD Hinduja Hospital" (way/357472305) is the Khar branch; Mahim is the way tagged "Hinduja Clinic";
  - "bhabha hospital" near Kurla is the Kurla Bhabha, not Bandra Bhabha.
- Living Atlas lists public facilities only and states no licence (shown as "unknown" in the ⓘ panel); private hospitals come from OSM.
- GraphHopper free-flow times are optimistic for Mumbai (KEM → Sion 4.5 min); live TomTom factor applied in S3.
- KEM Hospital is tagged `building=hospital`, not `amenity=hospital`, in OSM: must be added via the curated list (S1.5) with a source.
- pyosmium `osmium.apply()` with a Python handler hangs at exit on this Windows machine; scripts use `FileProcessor` (exits cleanly).
- Nav wraps to 3 lines at 390 px; Driver/Family get their own compact layouts in S5/S7.

## Next steps
1. S1 merged (PR #4). S2 on `feat/s2-dispatcher-map`.
2. S2.1 done: MapLibre 6.22 + OpenFreeMap positron base map on /dispatcher (Mumbai bounds, checked at 4 viewports). Gaps: maplibre chunk >500 kB (lazy-load later); 2 harmless console warnings from the positron style itself.
3. S2.2 done: hospitals layer (blue H = capabilities confirmed with a quoted source, grey H = unknown), map key, tap → side panel with each capability's quote/URL/check status and every source record. Backend `GET /api/hospitals`, `GET /api/hospitals/{id}`; Vite proxies `/api` to the backend (override with `SANKET_API`). The ⓘ panel now shows a missing licence as "unknown". Gap: at city zoom, nearby dots overlap (labels appear from zoom 11/14).
4. S2.3 done: flood spots (always shown, coloured by live rain level: light blue low / blue flood risk / dark navy severe / grey unknown, "≈" mark, label name + mm/h + level word; rain re-asked every 5 min) and tunnels (dashed brown line, `GET /api/tunnels`). Tap panels for both; one tap goes to one layer (flood > hospital > tunnel). Map key is collapsible (closed on phones). On 2026-12-12 all spots read 0.0 mm/h (low), so the other colours are covered by unit tests only. Gaps: open map key covers part of the western suburbs at 1024 px (can be collapsed); first vitest run after adding files sometimes fails to start (passes on rerun).
5. Layer switches (user request 2026-12-12): map key has On/Off switches for hospitals, flood spots and tunnels. Display only, all on at every page load; when flood spots are off a warning stays visible ("Routing still avoids flooded spots", which applies from S3.4). Note: CLAUDE.md says flood spots are always shown; the user asked for the switch.
6. S2.4 done: active-cases panel from `GET /api/cases/active` (real `cases` table, empty until S3) → "No active cases (0)"; beside the map ≥1024 px, below it on smaller screens; refresh 15 s.
7. S2 merged (PR #5, 2026-12-12, approved by the user). S3 on `feat/s3-recommendation`.
8. S3.1 done: new-case form at /dispatcher/new (button on the cases panel). `POST /api/cases` validates input, refuses any extra field (no name can be stored), returns a token like C-V3Z9C7 and logs a `case_created` event. Vitals optional (blank = unknown; bounds only catch typos). Pickup = device geolocation or unknown. `SANKET_DB` env var points the backend at another database (used for browser tests so the real DB gets no test cases).
   Known gap: about one vitest run in five right after adding test files fails to start (duplicate-suite / jest-dom not loaded), then passes on rerun; not the dep optimizer (off by default) nor drive-letter case (tested).
9. S3.2 done: `backend/candidates.py`, `GET /api/cases/{token}/candidates`. Gate per condition (STEMI cath_lab; stroke CT + thrombolysis; trauma trauma_centre; obstetric obstetrics_emergency + blood_bank + NICU, standing in for "OT" which is not in our data; burns; stabilise-first/other emergency_24x7). Unconfirmed hospitals kept with the missing capability named. Real data from Hindmata: stroke confirmed = 4 (Hinduja 2.6 km first); STEMI confirmed = 15. Data gap seen: KEM has no quoted 24×7-emergency source, so it is "unconfirmed" for cardiac arrest.
10. S3.3 done: `backend/routing.py` + `GET /api/cases/{token}/routes`. Per shortlisted hospital: GraphHopper route, TomTom flow sampled at 3 points along it, range = free-flow ÷ fastest..slowest sampled speed ratio (e.g. "4–7 min"); no usable traffic → free-flow labelled "traffic unknown"; 60-min limit applied to the slow end. Case screen lists the options with ranges. TomTom calls now run outside the cache lock (parallel). Live: stroke from Hindmata 2026-12-12 day: Hinduja 4–7, Reliance 8–11, Bombay 9–14, Kokilaben 20–23 min; night re-run 3–5 … 14–17 min. Each case uses up to 48 TomTom calls (16 routes × 3 samples; 2-min cache).
    Gaps: GraphHopper free-flow is optimistic for Mumbai, so ranges lean short; 3 samples per route cannot see every junction.
11. S3.4 done: flood avoidance. Live rain ≥ 25 mm/h at a spot blocks a 150 m circle (GraphHopper custom model, priority 0); routes that cross it are re-routed and say "Avoids flooded X"; if no route avoids it, a warning names the spot. 69 backend + 24 frontend tests.
12. S3.5 done: tiered ranking (T1 accepted / T2 confirmed / T3 unconfirmed, then slow end of range), one-line reasons, top-3 cards, bypass-check text (stroke 43 min, D'Anna 2026), one-tap "Send here" override logged as destination_chosen. Live stroke case from Hindmata: Hinduja 3–5, Reliance 6–7, Bombay 7–8 min. 74 backend + 25 frontend tests.
13. S3 merged (PR #6). S4.1 done: handshake state machine + WebSocket hub (backend/handshake.py).
14. S4.2 done: hospital screen (live inbox, 90 s countdown, Accept / Decline + reason); dispatcher Send here sends the hold and shows the answer live. Countdown uses the device clock against the server deadline.
15. S4.3 done: server 90 s timer (silence = decline), warm standby with heads-up, automatic switch to standby on decline/timeout, all steps logged. Found the cause of the "flaky" vitest start: a stale node_modules/.vite/lock file left when the Vite dev server is force-stopped; delete it after stopping Vite.
16. S4.4 done: 60 s ETA heartbeat + team-ready checklist at ETA ≤ 10 min (basis: pickup→hospital drive time until S5 gives the live ambulance position).
17. S4 PR #7 open (awaiting approval). S5 started on feat/s5-driver, branched from feat/s4-handshake. S5.1 done: driver layout + /drive endpoint. Root cause of the vitest start failure: a Vite dev-server lock in node_modules/.vite; vitest now uses node_modules/.vite-vitest. A second dev server needs --bypass-lock (Vite 8 allows one per project).
18. S4 merged (PR #7). S5.2 done: live device geolocation on /driver ("unknown" when denied / no signal / unsupported), route progress (km left, next turn with distance), off-route re-ask, turn sentences in en/hi/mr built from GraphHopper sign + OSM street name (GraphHopper 11.1 has no hi/mr). ETA heartbeat now uses the latest driver position (≤180 s, basis ambulance_position), else pickup; hospital screen shows the basis.
    Gaps: each /drive call re-routes with TomTom (3 calls, 2-min cache), about once a minute per moving ambulance; first answer takes ~6 s cold; on phones the top nav pushes the map below the fold.
19. S5.3 done: voice prompts (Web Speech) behind a Voice on/off button: destination, each turn ahead and at ≤100 m, in the chosen language; if the device has no voice for that language nothing is spoken and the screen says so. This PC has only en-US voices, so Hindi/Marathi speech is untested on a real voice (needs a phone with hi-IN / mr-IN voices).
20. S5.4 done: tunnel-ahead warning on the driver screen from GraphHopper road_environment=tunnel spans (≥ 200 m, warn within 1 km), named from deadzones.geojson when matched; dead_zone message (02 §6 pre-flush) to hospital + dispatcher with an estimated "back in signal" time, shown on the hospital card. Not /api/tunnels as first planned: the routing graph marks tunnels on the exact route. Gaps: the S1.7 tunnel file misses some GraphHopper tunnels (e.g. 233 m near Haji Ali); dispatcher screen does not show the dead-zone message yet; the entry time uses the route's free-flow average speed.
21. S5.5 offline PWA: deferred after the MVP (user decision 2026-12-13). Not built; the pitch shows it with screenshots and the 02 §6 description only.
22. S5.6 part 1 done: 3-tap condition update on the driver screen (condition → trend → send), live on the hospital card; the case condition changes if the crew picks another. Gap: a changed condition does not re-check the hospital's capabilities yet (S6 backup switch).
23. S5.6 voice note deferred after the MVP (user decision 2026-12-13); pitch only. S5 PR opened (awaiting approval).
24. S5 merged (PR #8). S6.1 done on feat/s6-backup: the switch to the standby (or "no backup yet") is shown on the driver (banner + voice) and the dispatcher's active-cases panel (live). The family screen gets it in S7. Gap: the driver's new line takes ~8 s because /drive re-routes with live traffic.
25. S6 merged (PR #9). Fix PR #11 (closes issue #10): driver headline no longer marked lang=en. From now on one PR per subtask (user request).
26. S7.1 family page on feat/s7-family (PR open): /family/<token> with hospital, answer, ETA, switch, tunnel pause, Maps link, address/phone with source, what to do; no diagnosis or payment text. Gaps: staff nav visible to the family; many hospitals have no address/phone in our data.
27. S7.2 on feat/s7-family-lang (PR open, stacked on S7.1 PR #12): family page opens in the phone's language (hi-IN, mr-IN; others English) and remembers a choice; family routes show no staff screen links.
28. S7 merged (PRs #12, #13). S8.1 on feat/s8-sms-log (PR open): send_sms() logs family messages on destination set / hospital changed / arrived, in the family's language, to a fully masked demo recipient (no number collected; user decision). New: family language on the case form; driver Arrived button (case → arrived). Vitest's start failure lasted several runs this time (setup not loaded), then passed 3/3 with no change; still the known flake.
29. S8.1 merged (PR #14). S8.2 on feat/s8-message-log-screen (PR open, closes issue #15): message log screen with filters, bubble preview, working family link, demo recipient labelled. Each subtask now also gets a tracking issue closed by its PR (tidiness; no badge effect).
30. S8.2 merged (PR #16). S9.1 on feat/s9-trust-metrics (PR open, closes #17): trust score from accepted holds settled at the door (Arrived = matched, new Turned away tap = not matched, re-routes at once) and the 2+ hospitals counter. With few settled claims the score is fragile: S9.2 must show counts beside it.
31. S9.1 merged (PR #18). S9.2 on feat/s9-trust-ui (PR open, closes #19): /trust dashboard with counts always beside each score, unknown when unsettled, 2+ counter, live reload.
32. S9.2 merged (PR #20). UI redesign on feat/s10-ui-design (PR open): product renamed Goldline (user choice: English name; internal ids keep sanket), navy/gold palette, Anek Latin+Devanagari, home hero with live counts, phone-friendly header, README + docs/DESIGN.md + screenshots. User asked to keep test time minimal: suites still pass (101 + 59).
33. Pre-demo check (2026-12-14, branch fix/pre-demo-check, not pushed): 101 backend + 59 frontend tests, type check, i18n and build pass; full case flow and all screens checked live. Fixed: dispatcher map stretched by a long case list, blank page on unknown address, driver chip shown before data loaded, small family source link, stray decorator in app.py. Open: pickup location comes only from the desk device (no map pin); driver headline takes ~3.5 s (waits for live traffic).
34. Next: S10 remaining polish per BUILD_SECTIONS.md.

## How to run (so far)
Dispatcher map: start the backend (`cd backend; .venv\Scripts\python -m uvicorn app:app --port 8000`) and the frontend (`cd frontend; npm run dev`), then open /dispatcher.

```
cd backend
python -m venv .venv && .venv\Scripts\pip install -r requirements.txt -r requirements-dev.txt
.venv\Scripts\python -m pytest -q
.venv\Scripts\python -m uvicorn app:app --reload   # http://localhost:8000/health

cd ..\frontend
npm install
npm run dev        # http://localhost:5173 (also on LAN IP for tablets)
npm test           # Vitest component tests
npm run check:i18n # en/hi/mr key parity

cd ..
backend\.venv\Scripts\pip install -r scripts\requirements.txt
backend\.venv\Scripts\python scripts\fetch_osm.py          # download + crop (~7 min)
backend\.venv\Scripts\python scripts\verify_osm_extract.py # checks
cd routing && java -Xmx3g -jar graphhopper-web-11.1.jar server config.yml   # wait for 'Started Server'
backend\.venv\Scripts\python scripts\route_smoke_test.py   # from MVP, in another terminal
backend\.venv\Scripts\python scripts\fetch_living_atlas.py   # hospital directory -> data/sources/
backend\.venv\Scripts\python scripts\verify_curated.py       # check curated quotes on live pages -> data/sources/curated_checks.json
backend\.venv\Scripts\python scripts\build_hospitals.py      # merged list + same-as + capabilities -> data/derived/hospitals.geojson
backend\.venv\Scripts\python scripts\build_flood_spots.py    # flood spots, coords from OSM -> data/derived/flood_spots.geojson + .csv
backend\.venv\Scripts\python scripts\build_deadzones.py      # OSM road tunnels + dated signal reports -> data/derived/deadzones.geojson
cd backend && .venv\Scripts\python db.py && cd ..          # SQLite: load hospitals + capabilities, check counts -> backend/sanket.sqlite
# live rain: run the API (cd backend; .venv\Scripts\python -m uvicorn app:app --reload), then open http://localhost:8000/api/flood-spots/rain
# live traffic: http://localhost:8000/api/traffic/flow?lat=19.119&lon=72.847   (needs TOMTOM_API_KEY in backend/.env)
backend\.venv\Scripts\python scripts\build_titco_facts.py    # TITCO facts with citation -> data/derived/titco_facts.json
backend\.venv\Scripts\python -m pytest scripts\tests          # merge-rule tests
```
