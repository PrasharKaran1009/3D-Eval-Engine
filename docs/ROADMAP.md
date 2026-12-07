# Engineering Roadmap — 3D Model Evaluation Engine

Prioritized remaining work and future improvements, reconciled with `task.md` and `docs/PROJECT_AUDIT.md`.

> **Status note on `task.md`:** Item #1 from `task.md` (wizard step gating and stale leaderboard detection) was already implemented in `frontend/index.html` and its remaining gate-refresh bugs were fixed in this cycle. Items #2 and #3 remain open below.

---

## Priority 1 — Product Completeness (Short-Term)

1. **Wire Judge Registry (`judge.json`) & Honest VLM Availability (`task.md` #2)**
   - Add a `GET /api/judge-status` (or field on `/api/registry`) reporting whether `.env` VLM credentials and Playwright are configured; disable or badge VLM/Hybrid tiles in Setup Studio accordingly.
   - Update `5A - Subjective Pipeline/vlm_judge.py` to honor `maxTokens` and provider metadata from `1 - Registry Layer/judge.json` (keeping API keys strictly in `.env`).
   - Optionally expose a `POST /api/vlm-pass` action (background job with status polling) to run `render_views.py` → `vlm_judge.py` from Setup Studio.

2. **Multi-Judge Identity & Append-Only Ballot Audit Trail (`task.md` #3)**
   - Add a judge name/session-ID input (persisted in cookie/`localStorage`) in `5A - Subjective Pipeline/preview.html` instead of hardcoding `voter: "human"`, unlocking inter-rater agreement in `aggregate.py`.
   - Keep upsert semantics in `runs/session/votes.json` for active ballots while appending every submission to `runs/session/ballot_log.jsonl` for full auditability.

3. **Connect `objective_weights` from `settings.py` to `5B - Objective Pipeline/score.py`**
   - Have `score.py` read `objective_weights` from `6 - Fusion Layer/settings.py` instead of duplicating hardcoded `WEIGHTS`, eliminating config drift.

---

## Priority 2 — Core Extensibility (Medium-Term)

4. **Implement `BYOAGenerator.resolve()` (`4 - Generation Prep Scheduler/providers.py`)**
   - Energize the open BYOA socket: check `cache/<TC>/<M>/model.glb`, read `endpoint` + `os.environ[api_key_env]`, submit prompt + parameters, poll with retry/backoff, download GLB into cache, and record generation latency/credits.

5. **Async Background Job Execution for `/api/schedule` and `/api/refresh`**
   - Move long-running mesh extraction and refresh chains onto a background worker queue with job IDs and progress polling (`GET /api/jobs/<id>`) so multi-minute runs cannot time out behind reverse proxies.

6. **CI / Automated Quality Gate**
   - Add a GitHub Actions workflow running `pytest`, `byom_validator.py`, `ruff` linting, and SVG/JSON schema validation on every pull request.

---

## Priority 3 — Structural Refactoring (Requires Explicit Approval — Breaking Paths)

7. **Modularize `main.py` (1,200+ lines) and `frontend/index.html` (1,800+ lines)**
   - Split `main.py` into focused internal modules (`api_server.py`, `run_manager.py`, `registry_service.py`, `pipeline_runner.py`) while keeping `main.py` as the thin CLI entrypoint.
   - Split `frontend/index.html` into ES modules (`frontend/js/{api,state,charts,wizard,zip}.js` and `frontend/styles.css`) — zero build step still preserved via native browser ES modules.
   - Deduplicate shared SVG chart and Three.js viewer logic between `frontend/`, `5A`, and `docs/` via a build/export script for GitHub Pages.

8. **Normalize Space-Prefixed Layer Directories (Breaking Change)**
   - Migrate `1 - Registry Layer/` … `7 - Leaderboard/` and `Cache Storage Layer/` into a clean Python package layout (`src/eval_engine/...`), removing all `sys.path.insert()` hacks. Requires updating HTTP routes, `.gitignore`, `Dockerfile`, and documentation together.

9. **Authentication & Deployment Hardening (For Multi-User / Public Hosting)**
   - Add optional token/session auth middleware, CORS policy, and rate limiting if the live server is deployed on a public host rather than localhost.

10. **Clean Up Unreferenced Root Assets**
    - Confirm with maintainers whether `Screenshot 2026-07-21 at 12.18.07 PM.png` and `updated.png` / `archive/architecture.png` can be archived or removed.
