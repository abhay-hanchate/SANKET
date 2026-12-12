# SANKET MVP: build sections

_v1, 12 Dec 2026._ This replaces plan.md §10 as the working order. plan.md is still the source for scope and data rules. Where this file differs, the reason comes from the research in §1.

Each section is small, so it gets its own commits and its own report to the user. Feature branches group the sections, and each feature ends in a PR to `main`, which the user approves before any merge.

---

## 1. Research-based decisions (what changed from plan.md, and why)

### 1.1 Hospital ranking: filter, then tier, then time (no invented weights)
**What others do.**
- Hackathon and GitHub projects (LifeRoute, BedLink, Ambulance-Dispatcher, T20-BedLink, hospital-bed-routing-system) all follow the same pattern. They apply hard filters first (capability, a free bed), then a **weighted score** of ETA, load and staleness.
- The weights in those projects (for example 0.60 ETA, 25% travel, 10% load) are invented.
- Real systems decide differently:
  - **ACS 2021 field triage guidelines (US):** high-risk patients go to the *highest-level capable centre* within the region's geographic constraints. Capability first, then time.
  - **Japan:** ML predicts acceptance (Maeda & Kubota), but the residual uncertainty stays.
  - **Korea:** a coordination centre designates the hospital.
  - Field rules are lexicographic: a capability gate, then distance/time limits (ACS; Cabot 2026 trauma < 60 min; D'Anna 2026 stroke 43 min; TN-STEMI 30 min).

**Our rule (lexicographic, every step sourced).**
1. **Stabilise-first override.** For cardiac arrest, unmanageable airway or imminent delivery, show the nearest ED with any emergency service first (02 §4, cashless-scheme stabilisation rule).
2. **Capability gate** for the condition (ACS/02 §4 ontology):
   - STEMI → cath lab;
   - stroke → CT + thrombolysis;
   - major trauma → trauma centre;
   - obstetric → OT + blood + NICU.

   Hospitals whose capability is **unknown are kept**, marked "unconfirmed" and never hidden (PS key question 2).
3. **Reachability limit:** the slow end of the drive time ≤ 60 min (Cabot 2026 / ACS regional constraint).
4. **Tier by live readiness** (from real hospital-screen events only):
   - T1: accepted this case, or reported ready recently.
   - T2: capability confirmed, readiness unknown.
   - T3: capability unconfirmed.
   - Excluded for this case: declined, or timed out.
5. **Within a tier, sort by the slow end of the drive-time range** (the PS asks for decisions robust to Mumbai variability; 02 §5 uses P90).
6. **Bypass check, shown as text and not applied silently.** For example: "Stroke centre is 38 min further; the threshold is 43 min (D'Anna 2026)." The crew decides, and a one-tap override is always available.

Every top-3 card shows a one-line reason built from these steps. No numeric score and no weights.

### 1.2 Flood avoidance threshold (rain intensity, from Open-Meteo hourly precipitation)
- Mumbai's old storm drains were designed for **25 mm/h at low tide**. Rain above that, combined with high tide, causes the familiar flooding (Mongabay/PreventionWeb 2019; NIDM journal).
- BMC's upgrade standard is **50 mm/h** (BRIMSTOWAD; later revised to 55 mm/h after the Chitale Committee).
- **Rule:**
  - < 25 mm/h: spot shown light blue, "low risk".
  - **≥ 25 mm/h:** dark blue, "flood risk", and **avoided in routing**. Chronic spots are chronic precisely because local drainage is below the upgraded standard.
  - ≥ 50 mm/h: "severe", above even the upgraded design capacity.
- **Limitation, stated in ⓘ:** we have no tide feed, so the threshold does not include tide timing.

### 1.3 Flood spots
- There is no consolidated public BMC list (BMC counts 453 → 498 spots, 2025).
- We use **named spots that BMC or the news reports repeatedly record**, each with its source URL:
  - Hindmata;
  - Gandhi Market (Sion);
  - King's Circle;
  - Andheri Subway;
  - Milan Subway (Vile Parle);
  - Parel;
  - Wadala (Fire Station Road);
  - Kurla LBS Road;
  - Chunabhatti;
  - Masjid Bunder;
  - Dadar station area;
  - Malad Subway;
  - and others found in A6.
- Coordinates come from OSM, with the OSM object ID stored.

### 1.4 Payment and "no deposit"
**Removed.** The PS does not mention payment, so no cashless/deposit text appears anywhere. The family screen shows four things only: hospital, ETA, status, and what to bring/do. This overrides plan.md §1 screen 5.

### 1.5 Other decisions
- **Ambulance position:** the driver tablet's own browser geolocation (live, real). If permission is denied, show "unknown"; it is never simulated.
- **Database:** plain SQLite + shapely, with no SpatiaLite (Windows setup cost; it is not needed at MVP scale).
- **Hospital update frequency (PS Q4):**
  - event-driven (accept/decline, re-route, ETA shift > 2 min);
  - 60 s ETA heartbeat (09 §3);
  - team-ready alert at ETA ≤ 10 min.
- **Privacy:**
  - case token only;
  - the hold request carries age band, sex, condition and vitals, with no name;
  - phones are masked in the log;
  - the family screen never shows a diagnosis.

**Sources:**
- [Mongabay 2019](https://india.mongabay.com/2019/07/why-the-city-that-never-stops-comes-to-a-standstill-when-it-rains/)
- [PreventionWeb](https://www.preventionweb.net/news/india-why-city-never-stops-comes-standstill-when-it-rains)
- [NIDM journal](https://nidm.gov.in/journal/PDF/Journal/Journal20092/Journal20092b.pdf)
- [FPJ 498 spots](https://www.freepressjournal.in/mumbai/bmc-boosts-dewatering-pumps-to-547-mithi-river-desilting-pending-as-waterlogging-spots-rise-10)
- [FPJ dewatering plan](https://www.freepressjournal.in/mumbai/mumbai-monsoon-preparedness-bmc-proposes-110-crore-dewatering-pump-plan-to-tackle-flooding-at-key-waterlogging-hotspots)
- [Citizen Matters](https://citizenmatters.in/mumbai-flood-mitigation-bmc/)
- [india.com Aug 2025](https://www.india.com/news/india/mumbai-rains-roads-subways-closed-mumbai-palghar-thane-raigad-nasik-pune-satara-mrunaltai-gore-flyover-at-goregaon-lokhandwala-veera-desai-roadandheri-matunga-chembur-khar-dadar-east-kurla-8019474/)
- [ACS field triage](https://www.facs.org/quality-programs/trauma/systems/field-triage-guidelines/)
- [Hospital selection review](https://www.researchgate.net/publication/353282369_Hospital_selection_in_emergency_medical_service_systems_A_literature_review)
- [LifeRoute](https://github.com/Nitinmurali5/LifeRoute)
- [BedLink](https://github.com/Shreyas-84524/BedLink)
- [Ambulance-Dispatcher](https://github.com/ShreyaKorde/Ambulance-Dispatcher)
- Research docs: E1–E4 and 02 §4.

---

## 2. Sections

Status lives in `features.csv`. The branch is named in brackets.

### S0 Foundation [`feat/s0-foundation`]
| # | Section | Done when |
|---|---|---|
| S0.1 | Backend skeleton: FastAPI app, `/health`, `.env` loading, requirements.txt | `/health` returns ok; the key is never logged |
| S0.2 | Frontend skeleton: Vite + React + TS, Tailwind, shadcn init, router with 6 empty screens | `npm run dev` opens; all routes load |
| S0.3 | i18n: i18next with en/hi/mr JSON, language toggle component | Toggle switches the text on every route |
| S0.4 | ⓘ Data-sources panel component + provenance format (`source`, `url`, `fetched_at`) | The panel opens on every route |

### S1 Data and routing [`feat/s1-data`]
| # | Section | Done when |
|---|---|---|
| S1.1 | Download the Geofabrik western-zone PBF and crop it to MMR with pyosmium | `routing/mmr.osm.pbf` exists; size printed |
| S1.2 | GraphHopper jar + config (car profile, custom models enabled), first import | KEM → Sion route returns a sensible time |
| S1.3 | Living Atlas hospitals fetch (REST, no key) | Count printed; sample records shown |
| S1.4 | OSM `amenity=hospital` from the PBF + dedupe (same name within 150 m) | `hospitals.geojson` with sources; counts |
| S1.5 | Curated capabilities for about 25 key hospitals, a URL for each value | CSV; every capability has a URL; others "unknown" |
| S1.6 | Flood spots CSV (§1.3), OSM coordinates + source URL | Every row has a source |
| S1.7 | OSM tunnels → `deadzones.geojson` | Coastal Road and Eastern Freeway tunnels present |
| S1.8 | SQLite schema (hospitals, capabilities, cases, events, sms_log) + loader | Tables loaded; counts match |
| S1.9 | Open-Meteo service (per flood spot, 10-min cache) | Live mm/h per spot returned |
| S1.10 | TomTom flow service (2-min cache, key hidden) | Live currentSpeed/freeFlowSpeed returned |
| S1.11 | `titco_facts.json` from `sim/out_titco.json` | Facts file with citation |

### S2 Dispatcher map [`feat/s2-dispatcher-map`]
| # | Section | Done when |
|---|---|---|
| S2.1 | MapLibre + OpenFreeMap base map, Mumbai view | Map renders at all 4 viewports |
| S2.2 | Hospitals layer (icon + colour + label; unknown shown as such) | Click shows details and capability sources |
| S2.3 | Flood layer coloured by live rain + tunnels layer | Colours match the live rain values |
| S2.4 | Active-cases side panel (empty state until S3) | Panel shows "no active cases" |

### S3 New case + recommendation [`feat/s3-recommendation`]
| # | Section | Done when |
|---|---|---|
| S3.1 | Case form: condition, age band, sex, vitals; no name | A case is created with a token |
| S3.2 | Candidate filter: stabilise-first, capability gate, 60-min limit | Unit tests pass on real data |
| S3.3 | Route + traffic range per candidate (GraphHopper × sampled TomTom) | Ranges shown, e.g. "14–19 min" |
| S3.4 | Flood avoidance: spots ≥ 25 mm/h become blocked areas in the custom model | The route changes and an "avoided X" note appears |
| S3.5 | Tiered ranking + one-line reasons + top-3 cards + override | The top 3 show with reasons |

### S4 Hospital handshake [`feat/s4-handshake`]
| # | Section | Done when |
|---|---|---|
| S4.1 | WebSocket hub + case state machine (heads-up / hold / ack / decline / timeout) | State transitions are unit-tested |
| S4.2 | Hospital screen: incoming card, 90 s countdown, Accept / Decline + reason | Works across two devices |
| S4.3 | Silence = decline at 90 s; standby assigned; events logged | Timeout tested live |
| S4.4 | Team-ready checklist at ETA ≤ 10 min, plus the 60 s ETA heartbeat | The checklist appears at the threshold |

### S5 Driver dashboard [`feat/s5-driver`]
| # | Section | Done when |
|---|---|---|
| S5.1 | Driver layout: big map, "Go to X, N min", status chip | Readable at a glance on a tablet |
| S5.2 | Device geolocation + route progress + turn instructions | Position updates live; "unknown" if denied |
| S5.3 | Voice prompts (Web Speech, en/hi/mr; text fallback when no voice) | Spoken in the chosen language |
| S5.4 | Tunnel-ahead detection → DEAD_ZONE message | Warning shown before a tunnel |
| S5.5 | PWA offline: cached shell, tiles, route; outbox sync | Works in airplane mode, then syncs |
| S5.6 | 3-tap condition update + on-device voice note | The update reaches the hospital |

### S6 Backup switch [`feat/s6-backup`]
| # | Section | Done when |
|---|---|---|
| S6.1 | Decline or timeout → re-route to standby, pushed to dispatcher, driver and family | Seen on all three screens |

### S7 Family dashboard [`feat/s7-family`]
| # | Section | Done when |
|---|---|---|
| S7.1 | Token link page: hospital, ETA, status, what to do, Open in Maps | Opens on a phone at 390 px |
| S7.2 | Language from the phone + remembered choice | Opens in the phone's language |

### S8 Message log [`feat/s8-message-log`]
| # | Section | Done when |
|---|---|---|
| S8.1 | `send_sms()` writes `sms_log` on destination set, change and arrival (masked phone, family language) | Rows written for each event |
| S8.2 | Log screen: filters + phone-bubble preview; family link works | Every message listed |

### S9 Trust dashboard [`feat/s9-trust`]
| # | Section | Done when |
|---|---|---|
| S9.1 | Trust score (claims that matched ÷ all claims) + "2+ hospitals tried" counter, from events | Computed from real session events; "unknown" with none |
| S9.2 | Trust dashboard UI | Updates live |

### S10 Polish [`feat/s10-polish`]
| # | Section | Done when |
|---|---|---|
| S10.1 | Viewport tests (1280×800, 1024×768, 768, 390) with Playwright | Screenshots captured |
| S10.2 | Accessibility (Lighthouse/axe via Chrome DevTools): AA contrast, labels, 48 px targets | No AA failures |
| S10.3 | Hindi/Marathi review by a native speaker (team) | Sign-off noted |
| S10.4 | README "run in 3 commands" + final 2× screenshots | Fresh run works |

**Report cadence:** after each section I report what was built, how to run it, what to check, and the test output, then wait for your OK.
