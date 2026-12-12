# Goldline

**The golden hour, routed.** Goldline gets a Mumbai ambulance to a hospital that can treat the patient, has the team at that hospital ready at the door, and tells the family where to go.

Built for Singularity 2.0, problem statement PS-01: *Golden-Hour Ambulance Routing & Hospital Pre-Alert, Mumbai*.

![Goldline home](docs/screenshots/home-1280.png)

## What it does

| Who | Screen | What they get |
|---|---|---|
| Control room | **Dispatcher** | A Mumbai map with 1,570 hospitals, flood spots under live rain and tunnels. Logs a case without asking for a name, ranks the hospitals that can treat it and sends the ambulance at once. |
| Emergency desk | **Hospital** | Incoming patients with a live arrival time, plus a 90-second Yes/No. A "no" or no answer moves the ambulance to the standby hospital. |
| Ambulance crew | **Driver** | The destination straight away (it never waits for the hospital's answer), turn-by-turn directions, spoken prompts, tunnel warnings, a 3-tap condition update, and Arrived / Turned away buttons. |
| Relatives | **Family** | Which hospital, the arrival time, directions in Maps and what to bring. Opens in the phone's language and shows no diagnosis. |
| Anyone | **Trust** | How often each hospital's "yes" held up at the door. Counts are always shown beside the score. |
| Anyone | **Message log** | Every SMS the system would send. There is no SMS provider in the MVP, so messages are only logged. |

Every screen works in **English, हिंदी and मराठी** and has an ⓘ **Data sources** panel listing where each value comes from.

## Screens

| Dispatcher | Driver | Hospital |
|---|---|---|
| ![](docs/screenshots/dispatcher-1280.png) | ![](docs/screenshots/driver-1280.png) | ![](docs/screenshots/hospital-1280.png) |
| **New case** | **Trust** | **Message log** |
| ![](docs/screenshots/newcase-1280.png) | ![](docs/screenshots/trust-1280.png) | ![](docs/screenshots/messages-1280.png) |

On a phone:

| Home | Driver | Family |
|---|---|---|
| ![](docs/screenshots/home-390.png) | ![](docs/screenshots/driver-390.png) | ![](docs/screenshots/family-390.png) |

## Data rules

- **Real data only.** Every number on screen is fetched data with its source stored, or something a person typed in. If a value is missing, the screen shows "unknown". Nothing is invented.
- A hospital's capabilities are listed only when a source URL confirms them (the URL is stored).
- No patient names are collected. A case is identified by a token such as `C-AB9HVA`.

## Stack

| Part | Tech |
|---|---|
| Frontend | React 19, Vite, TypeScript, Tailwind 4, MapLibre GL, i18next |
| Backend | FastAPI (Python 3.13), SQLite, WebSockets for live updates |
| Routing | GraphHopper 11 (local jar) on OpenStreetMap; avoids flood spots under heavy rain |
| Traffic | TomTom Traffic Flow |
| Weather | Live rain for flood avoidance |

## Run it locally

You need Java 21, Python 3.13 and Node 24.

```bash
# 1. Routing engine (port 8989): see routing/ for the jar and Mumbai map data
# 2. Backend (port 8000)
cd backend
python -m venv .venv && .venv/Scripts/pip install -r requirements.txt
cp .env.example .env        # add your TomTom key; never commit .env
.venv/Scripts/python -m uvicorn app:app --port 8000

# 3. Frontend (port 5173)
cd frontend
npm install
node node_modules/vite/bin/vite.js --port 5173
```

Open http://localhost:5173.

### Checks

```bash
cd backend  && .venv/Scripts/python -m pytest
cd frontend && npx vitest run && npm run check:i18n && npx tsc -b
```

## Repository layout

```
backend/    FastAPI app: cases, routing, hospital handshake, ETA, SMS log, trust
frontend/   React app: one screen per role, i18n in src/i18n/{en,hi,mr}.json
routing/    GraphHopper config (the jar and map data are not committed)
scripts/    Data pipeline (OSM crop, hospital import)
data/       Processed open data with its sources
docs/       Design notes and screenshots
research/   Source sheet for every data and library choice
```

## Project docs

- [docs/story/STORY.md](docs/story/STORY.md): the demo story, 17 screenshots in slide order with speaker lines
- [docs/DESIGN.md](docs/DESIGN.md): the visual system (colour, type, layout, motion)
- [BUILD_SECTIONS.md](BUILD_SECTIONS.md): build order and the decisions behind it
- [PROJECT_PROGRESS.md](PROJECT_PROGRESS.md): progress log
- [features.csv](features.csv): feature tracker

## Known limits (MVP)

- Offline mode and the crew voice note are planned but not built.
- SMS is logged, not sent. The family's number is not collected.
- Some tunnels are missing from the tunnel file, and many hospitals have no address or phone in open data.
- Hindi and Marathi speech has not been tested with a real voice on the device.

Internal identifiers still use the working name `sanket` (for example `SANKET_DB` and the `sanket.lang` storage key). The product name is Goldline.
