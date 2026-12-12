# SANKET MVP: project progress

_Last updated: 2026-12-12_

## Completed
- **F00 Workflow setup:** git repo, `CLAUDE.md`, `features.csv`, `PROJECT_PROGRESS.md`, `.gitignore`.
- Tooling: Context7, Playwright MCP, Chrome DevTools MCP, shadcn MCP, Java (Temurin 21), pyosmium.
- Full read of PS-01 and all research docs; requirement checklist done (in chat, 2026-12-12).

## Current tasks
- Waiting for the user's answers to the open questions below before starting F01.

## Pending features
F01 Data pipeline + GraphHopper → F02 Dispatcher map → F03 Top-3 recommendation → F04 Hospital handshake → F05 Driver dashboard → F06 Backup switch → F07 Family dashboard → F08 Message log → F09 Trust dashboard → F10 Polish. Cross-cutting: F11 Data-sources panel, F12 i18n. See `features.csv`.

## Known blockers / open questions
1. Confirm all code goes in `MVP/` (not `PS01_GoldenHour_Ambulance/prototype/`); copy `backend/.env` here.
2. TomTom key is in plain text in `plan.md` §11.1: remove it?
3. Ranking without invented numbers: tiered (confirmed > unconfirmed > declined), then slow-end drive time?
4. Flood rain threshold source (proposed: IMD "heavy rain").
5. Traffic range method: sample route points, high end = time × worst freeFlow/current ratio?
6. BMC flood-spot list: user-provided or researched?
7. Curated hospital capabilities: Claude to research URLs?
8. "No deposit" wording: general legal statement only?

## Next steps
1. Get answers to the questions above.
2. Branch `feat/f01-data-pipeline`; start plan.md §10 step 1.
