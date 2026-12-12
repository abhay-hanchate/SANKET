# SANKET MVP: project progress

_Last updated: 2026-12-12_

## Completed
- **F00 Workflow setup:** git repo, `CLAUDE.md`, `features.csv`, `PROJECT_PROGRESS.md`, `.gitignore` (on `main`).
- Tooling: Context7, Playwright MCP, Chrome DevTools MCP, shadcn MCP, frontend-design skill, Java (Temurin 21), pyosmium.
- TomTom key: `backend/.env` copied into MVP (git-ignored); key removed from `plan.md`, now present only in `.env` files.
- Research for ranking, flood threshold, flood spots, payment scope → `BUILD_SECTIONS.md` §1.

## Current tasks
- **F00c research register** (`research/`): waiting for user approval (PR #2). F00b merged as PR #1.

## Decisions taken (see BUILD_SECTIONS.md §1)
- Ranking is lexicographic, with no invented weights: stabilise-first → capability gate (unknown kept as "unconfirmed") → ≤ 60 min → live-readiness tier → slow-end drive time → bypass note.
- Flood avoidance at ≥ 25 mm/h (Mumbai drain design capacity); "severe" at ≥ 50 mm/h (BMC upgrade standard). No tide feed (stated).
- Flood spots: named spots repeatedly recorded by BMC and the news, each with a source.
- Payment / no-deposit removed (not in the PS).
- Ambulance position comes from driver-device geolocation, else "unknown". SQLite without SpatiaLite.

## Pending features
S0 Foundation → S1 Data → S2 Dispatcher map → S3 Recommendation → S4 Handshake → S5 Driver → S6 Backup → S7 Family → S8 Message log → S9 Trust → S10 Polish. See `features.csv`.

## Known blockers
- None technical. A native Hindi/Marathi reviewer is needed for S10.3.
- Open-Meteo has no tide data, so the flood threshold ignores tide.

## Next steps
1. User reviews and approves PR #2 (research register).
2. Start S0.1 on `feat/s0-foundation`.
