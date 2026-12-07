# Development Log — Audit, Refactoring & Hardening

## 2026-12-07 — Comprehensive Codebase Audit, Architecture Discovery, Hardening & Documentation

### Security & Configuration Hardening
- **`main.py` (`_is_allowed_static_path`, `ViewerHandler.do_GET`):** Added strict static file allowlist blocking `.env*`, `.git`, `.py`/`.pyc`/`.key`/`.pem`, `..` traversal, and internal directories (`runs/`, `ksquare/`, `tests/`, `tools/`, `archive/`) with HTTP `403`.
- **`main.py` (`ViewerHandler._body`, `_do_upload`, `save_upload`):** Added request body size limits (`1 MB` JSON API, `100 MB` base64 upload -> HTTP `413`), strict base64 validation (`400` on malformed data), strict filename sanitization (rejecting `..`, control chars, Windows-illegal chars, and realpath escapes), atomic temp-file upload writes, and accurate `"replaced"` reporting.
- **`main.py` (`record_vote`):** Added schema validation for `matchup_id`, `ballots` (valid axes and choices `A`/`B`/`tie`), and `voter` string.
- **`main.py` (`ViewerHandler._respond`, `logging`):** Replaced HTML `send_error()` responses on API endpoints with consistent JSON `{"ok": false, "error": ...}` payloads; added server-side `logging` for unhandled exceptions while returning generic `"internal server error"` to HTTP clients (no stack/internal detail leakage).
- **`6 - Fusion Layer/settings.py`:** Added `validate()` enforcing valid MCDA methods, `[0, 1]` weight bounds, positive weight sums, and threshold ranges before persisting.
- **`7 - Leaderboard/build_leaderboard.py`:** Escaped `name`, `vendor`, and `credits` with `html.escape()` to prevent stored XSS in generated `leaderboard.html`.
- **`frontend/index.html`:** Escaped model names/IDs in `drawPodium`, `drawRadar`, and `drawPairwise`; added RFC-4180 CSV quoting + spreadsheet formula-injection neutralization (`csvCell`); stripped BYOA `apiKey` fields from `localStorage` persistence in `save()`.
- **`5A - Subjective Pipeline/preview.html` & `docs/viewer.html`:** Replaced `innerHTML` string interpolation for reference `<img>` elements with safe DOM `createElement('img')`.
- **`.env.example`:** Documented optional `HOST` and `PORT` environment variables alongside VLM Judge variables.

### Concurrency, Reliability & Portability
- **`main.py` & `6 - Fusion Layer/settings.py`:** Added `threading.RLock` locks and atomic UTF-8 temp-file writes (`os.replace`) across all state mutations (`votes.json`, `models.json`, `prompts.json`, `judge.json`, `current.json`, `settings.json`, `enriched_matchups.json`).
- **`Cache Storage Layer/metrics_extractor.py`:** Replaced PID-only temporary PLY path (`_l5_{pid}.ply`) with unique `tempfile.mkstemp(prefix="_l5_", suffix=".ply")` to prevent thread collisions.
- **`main.py` (`_get_cache_module`):** Converted top-level `import cache` to a lazy import so `main.py --viewer-only`, API routes, and unit tests run cleanly without `trimesh`/`pymeshlab` installed.
- **`main.py` (`_testcase_zips`):** Added support for split test-case archives (`TC00x.partNN.zip`) matching `tools/pack_testcases.py`.
- **Cross-module file I/O hygiene:** Closed bare `open()` calls using `with open(..., encoding="utf-8")` across `byom_validator.py`, `pair_generator.py`, `generate_matchups.py`, `asset_indexer.py`, `scheduler.py`, `build_viewer_data.py`, `hybrid.py`, `aggregate.py`, `score.py`, `constraints.py`, `fuse.py`, and `build_leaderboard.py`.

### Bug Fixes & Dead Code Cleanup
- **`frontend/index.html`:**
  - Fixed stuck `Continue` button gates by calling `refreshAdvanceGate()` after typing in `byomRegistry`, typing in `byoaModelRow`, and completing `runAndVote()`.
  - Fixed `boot()` and Results settings UI to persist and reflect `fusion.pareto_filter` in `#setPareto`.
  - Replaced byte-by-byte string concatenation in `pushUpload()` with 32 KB chunked base64 encoding.
  - Updated `_readApiError()` to parse structured JSON `{error}` payloads.
  - Removed unused `drawBar()` dead function, unused `locked`/`cls`/`done` variables in `renderNav()`, updated stale `FAKE / MOCK REST LAYER` comment, and fixed hardcoded `<b id="ftot">8</b>` to `6`.
- **`requirements.txt`:** Removed duplicate `Pillow>=10.0` declaration.
- **`.gitignore`:** Removed duplicate `4 - Generation Prep Scheduler/manifest.json` line (preserving local `ksquare/` entry).
- **`4 - Generation Prep Scheduler/scheduler.py`:** Removed unused `_lookup()` helper.
- **`5B - Objective Pipeline/score.py`:** Removed dead no-op `_name_from_metadata()`.
- **`5A - Subjective Pipeline/preview.html` & `docs/viewer.html`:** Removed dead `#sync.active` CSS rule.
- **`7 - Leaderboard/build_leaderboard.py`:** Fixed stale `/Layer 6A...` URL in refresh alert and avoided double-reading `objective_scores.json`.
- **`run.md`:** Corrected stale note describing `votes.json` path and deduplication.

### Documentation & Architecture Diagrams
- Created `docs/PROJECT_AUDIT.md`, `docs/ARCHITECTURE.md`, `docs/architecture.mmd`, `docs/architecture.svg`, `docs/API.md`, `docs/DESIGN_DECISIONS.md`, `docs/DEVELOPMENT_LOG.md`, `docs/ROADMAP.md`, and `docs/FINAL_ENGINEERING_REPORT.md`.
- Updated root `README.md` to embed `docs/architecture.svg` and align all feature/parameter/export descriptions with actual source code.
