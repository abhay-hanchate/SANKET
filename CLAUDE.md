# SANKET MVP: instructions for Claude

Hackathon prototype for Singularity 2.0 PS-01 (Golden-Hour Ambulance Routing & Hospital Pre-Alert, Mumbai).
Design and research docs live in `../PS01_GoldenHour_Ambulance/`. **`BUILD_SECTIONS.md` (this folder) is the working order and holds the research-based decisions; `plan.md` gives scope and data rules.** Report to the user after every section.
All code lives in this folder (`MVP/`), using the structure from plan.md §9: `backend/ frontend/ scripts/ data/ routing/`.

## Session start (always)
1. Read this file, `PROJECT_PROGRESS.md`, `features.csv`.
2. Run `git status` and `git log --oneline -10`.
3. Continue from "Next steps" in `PROJECT_PROGRESS.md`.

## Non-negotiable product rules
- **Real data only.** Every on-screen value is real fetched data with its source stored, or live human input. No random, mock, placeholder or invented numbers. Missing → show "unknown".
- Hospital capabilities are added only with a confirming source URL (stored).
- Every screen has an ⓘ "Data sources" panel.
- English / हिंदी / मराठी on every screen via i18next; no hard-coded UI text.
- Tablet-first: big text, ≥48 px targets, colour + icon + word, WCAG AA. Test at 1280×800, 1024×768, 768 portrait, 390 phone.
- Flooding is not a mode: flood spots are always shown and avoided automatically when live rain crosses the threshold.
- SMS = message log only (`sms_log` table + screen).
- Routing = GraphHopper jar (no Docker). Traffic = TomTom; key in `backend/.env`. Never print, log or commit it.
- Never-Wait Rule: the driver gets a destination immediately; the 90 s hospital request never holds the ambulance; a decline only re-routes to the standby.
- Check current library docs (Context7) before using any library.
- Build in plan.md §10 order; after each step show how to run/check it and wait for the user's OK.
- Ask when unclear; no major architectural change without approval.

## Git workflow
- Never work directly on `main`. One feature branch per feature: `feat/<id>-<slug>` (e.g. `feat/f01-data-pipeline`).
- Small subtasks; commit after each completed **and tested** subtask, using Conventional Commits (`feat:`, `fix:`, `docs:`, `chore:`, `test:`, `refactor:`).
- After a major feature: run tests, review the diff, push the branch, open a PR to `main` with a summary and real test output.
- **Never merge a PR without the user's explicit approval.**
- Never commit `.env`, keys or credentials. Check `git diff --cached` before each commit.
- Preserve existing user changes; don't overwrite work.

## Tracking
- `features.csv`: update Status (Planned / In Progress / Testing / Completed / Blocked) and Related PR whenever it changes. Completed only after testing.
- `PROJECT_PROGRESS.md`: update after every major task and before ending a session (unfinished work included).
- Never claim tests passed without running them.

## Environment notes (Windows)
- Java: Temurin 21 (new terminals pick it up). Python 3.13, Node 24, pnpm 12.
- pyosmium installed for OSM cropping. shadcn MCP configured in `.mcp.json`.
