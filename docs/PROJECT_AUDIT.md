# Project Audit — 3D Model Evaluation Engine

**Audit Date:** 2026-12-07
**Repository Branch:** `main` (HEAD `d2662f9`, preserving uncommitted local changes to `.gitignore` and untracked `AGENTS.md`)
**Audit Scope:** Full recursive inspection of Python backend/pipeline modules, vanilla JS/HTML/Three.js frontends, static GitHub Pages export, Docker/config files, tests, and tooling.
**Evidence Standard:** Every finding cites `filepath:line_number` and distinguishes `Observed` facts in code from `Inferred` architectural/runtime risks.

---

## 1. Project Overview

The **3D Model Evaluation Engine** (titled *3D Model Evaluation Leaderboard* in `README.md`) is a local-first, file-backed evaluation and benchmarking pipeline for generative 3D models (`.glb` meshes). It combines:

- **Subjective Evaluation (Layer 5A):** Blind A/B pairwise comparison via a Three.js WebGL viewer (`5A - Subjective Pipeline/preview.html`), optional VLM-as-a-Judge (`vlm_judge.py` + Playwright `render_views.py`), hybrid VLM-first-pass/human-override resolution (`hybrid.py`), and Bradley-Terry Maximum Likelihood Estimation (`aggregate.py`) mapped onto a 1300-centered ELO scale across five axes (`prompt_alignment`, `texture_material`, `form_proportion`, `mesh_integrity`, `overall`).
- **Objective Evaluation (Cache Layer + Layer 5B):** Deterministic 3D geometry extraction via `trimesh`, `pymeshlab`, `scipy`, and `Pillow` (`Cache Storage Layer/metrics_extractor.py`) cached per `(test_case, model_id)`, followed by rank-normalized rubric scoring and weighted geometric mean aggregation (`5B - Objective Pipeline/score.py`).
- **MCDA Fusion & Reporting (Layers 6–7):** Configurable hard constraints, optional Pareto dominance flagging, five Multi-Criteria Decision Analysis methods (`SAW`, `TOPSIS`, `PROMETHEE`, `VIKOR`, `ELECTRE`), sensitivity analysis (`6 - Fusion Layer/fuse.py`), a standalone generated HTML leaderboard (`7 - Leaderboard/build_leaderboard.py`), a live multi-step Setup Studio SPA (`frontend/index.html`), and a zero-backend static demo (`docs/`).

---

## 2. Actual Technology Stack

Discovered strictly from source files and runtime configuration (`requirements.txt`, `Dockerfile`, `main.py`, HTML import maps):

| Layer | Technology | Source Evidence |
| :--- | :--- | :--- |
| **Backend / CLI / Pipeline** | Python (`http.server.ThreadingHTTPServer`, stdlib `urllib`, `zipfile`, `subprocess`, `json`) | `main.py:29-42`, `5A - Subjective Pipeline/vlm_judge.py:36-43` |
| **3D Geometry Analysis** | `trimesh >= 4.0`, `pymeshlab >= 2022.2`, `numpy >= 1.24`, `scipy >= 1.10`, `Pillow >= 10.0` | `requirements.txt:5-16`, `Cache Storage Layer/metrics_extractor.py:25-28` |
| **Optional Headless Rendering** | `playwright >= 1.40` (Chromium, commented out / optional) | `requirements.txt:35`, `5A - Subjective Pipeline/render_views.py:68` |
| **Frontend UI** | Vanilla HTML5 / CSS3 / ES Modules (no build tool, no bundler, no React/Vue) | `frontend/index.html`, `5A - Subjective Pipeline/preview.html` |
| **3D Web Viewer** | `three@0.160.0` (`GLTFLoader`, `OrbitControls`) loaded via unpkg ESM import map | `frontend/index.html:288-298`, `5A - Subjective Pipeline/preview.html:169-179` |
| **Charts** | Custom inline SVG generators (no Chart.js/D3) | `frontend/index.html:1575-1729`, `docs/index.html:242-285` |
| **Persistence** | Local filesystem JSON files + directory-based mesh/metrics cache | `1 - Registry Layer/*.json`, `runs/`, `Cache Storage Layer/cache/` |
| **Asset Packing Tooling** | Node.js / `npx @gltf-transform/cli@latest` (offline developer script only) | `tools/pack_testcases.py:85` |
| **Containerization** | Docker (`python:3.11-slim` + OpenGL/GLib system libraries) | `Dockerfile:14-38` |
| **Testing** | `pytest` / standalone Python test runner (`tests/test_pipeline.py`) | `tests/test_pipeline.py:9,186-198` |

---

## 3. Framework and Runtime Versions

Measured directly in the active workspace environment and configuration files:

- **Host Python:** `3.11.9` (`Dockerfile` targets `python:3.11-slim`; `README.md` specifies Python `3.9+`)
- **Host Node.js / npm:** `v24.13.0` / `11.6.2` (used only by `tools/pack_testcases.py`)
- **Host `pytest`:** `9.2.0`
- **Host Python dependency status (Observed):** `numpy`, `scipy`, `PIL` (`Pillow`), and `pytest` are installed; `trimesh`, `pymeshlab`, and `playwright` are **not installed** in the host Python environment (which currently prevents `main.py` from even starting in `--viewer-only` mode due to eager top-level imports — see Finding F-06).
- **Frontend 3D library:** `three@0.160.0` via `https://unpkg.com/three@0.160.0/` CDN.
- **Database / Web Framework:** None (pure Python `http.server` + filesystem JSON).

---

## 4. Repository Structure

```text
3D-Eval-Engine/
├── main.py                           # Monolithic CLI driver + ThreadingHTTPServer + JSON API (1,212 lines)
├── run_pipeline.py                   # Legacy standalone L3->L4->L5 CLI script (82 lines)
├── index.html                        # Root HTML redirect -> frontend/index.html
├── requirements.txt                  # Python dependencies (contains duplicate Pillow entry)
├── Dockerfile / .dockerignore        # Self-contained BYOM container image
├── .env.example                      # VLM Judge env template (OpenRouter / Gemini)
├── benchmark/catalog.json            # Frozen read-only 7x5 demo benchmark catalog
├── benchmark_assets/                 # Reference images + generation_log.json
├── 1 - Registry Layer/               # Working models.json, prompts.json, judge.json (gitignored)
├── 2 - Input Layer/                  # byom_validator.py (strict pre-flight gate)
├── 3 - Round Robin Pair Generator/   # matchup.py, pair_generator.py, generate_matchups.py
├── 4 - Generation Prep Scheduler/    # asset_indexer.py, providers.py (BYOM + BYOA stub), scheduler.py
├── Cache Storage Layer/              # cache.py, metrics_extractor.py, cache/ (gitignored)
├── 5A - Subjective Pipeline/         # build_viewer_data.py, preview.html, render_views.py,
│                                     # vlm_judge.py, hybrid.py, aggregate.py, votes.json (demo)
├── 5B - Objective Pipeline/          # score.py (rank-normalized geometric mean scorer)
├── 6 - Fusion Layer/                 # settings.py, constraints.py, mcda.py, fuse.py
├── 7 - Leaderboard/                  # build_leaderboard.py (renders standalone leaderboard.html)
├── frontend/index.html               # Single-file Setup Studio wizard SPA (1,804 lines)
├── docs/                             # Static GitHub Pages demo (index.html, viewer.html, data/, models/)
├── runs/example/                     # Frozen restorable 105-ballot demo snapshot
├── TEST CASES/TC001..TC005 GLB/      # 35 committed texture-compressed GLB meshes (7 models x 5 cases)
├── tests/test_pipeline.py            # Unit tests (16 tests; passing)
├── tools/                            # pack_testcases.py + original_texture_resolutions.json
└── archive/                          # Old architecture.png diagram
```

---

## 5. Current Architecture

The repository implements a **staged batch-and-serve modular monolith** organized around a numbered **7-layer evaluation pipeline** coordinated by `main.py` and backed by local JSON/GLB files:

- **Pattern:** Pipeline / Layered Monolith with a File-Backed Read-Through / Write-Through HTTP API (`ThreadingHTTPServer`) and a Zero-Build Single-Page Frontend (`frontend/index.html`) that embeds the Blind Pair Viewer (`preview.html`) via an `<iframe>`.
- **Execution Model:**
  - *Ingest / Prep (`POST /api/schedule` or `python main.py`):* Runs in-process sequentially through Layer 2 (`byom_validator`) → Layer 3 (`generate_matchups`) → Layer 4 (`scheduler` + `providers`) → Cache Layer (`cache` + `metrics_extractor`) → Layer 5B (`score`) → Viewer Feed (`build_viewer_data`).
  - *Voting (`POST /api/vote`):* Persists de-randomized blind ballots into `runs/session/votes.json` (protecting the committed `5A - Subjective Pipeline/votes.json`).
  - *Scoring / Fusion (`POST /api/refresh`):* Invokes 5 Python layer scripts sequentially via `subprocess.run` (`hybrid.py` → `aggregate.py` → `score.py` → `fuse.py` → `build_leaderboard.py`).

*(See `docs/ARCHITECTURE.md` for full execution traces and dependency diagrams.)*

---

## 6. Major Modules and Responsibilities

| Module | File(s) | Responsibility |
| :--- | :--- | :--- |
| **Orchestrator & HTTP API** | `main.py` | CLI entry point, run snapshotting/forking, demo catalog seeding, upload persistence, HTTP static server + 14 JSON API endpoints |
| **Layer 1: Registry** | `1 - Registry Layer/*.json`, `benchmark/catalog.json` | Active model roster (`models.json`), benchmark prompts (`prompts.json`), judge config (`judge.json`), and immutable demo catalog |
| **Layer 2: Input Validation** | `2 - Input Layer/byom_validator.py` | Strict pre-flight gate (filename regex `TC\d{3}_.+\.<ext>`, allowed format, no duplicates, full `TC x Model` coverage, advisory unmatched report) |
| **Layer 3: Pair Generation** | `3 - Round Robin Pair Generator/{matchup,pair_generator,generate_matchups}.py` | Defines `Matchup` dataclass; computes deterministic `nC2` pairs crossed with prompts |
| **Layer 4: Prep Scheduler** | `4 - Generation Prep Scheduler/{asset_indexer,providers,scheduler}.py` | Indexes `TEST CASES/` using registry `match: {all, none}` rules; dispatches `BYOMGenerator` (implemented) or `BYOAGenerator` (stub) |
| **Cache Storage Layer** | `Cache Storage Layer/{cache,metrics_extractor}.py` | Extracts raw geometry/texture/topology/symmetry metrics once per `(prompt_id, model_id)` and copies GLBs to `cache/<TC>/<M>/` |
| **Layer 5A: Subjective** | `5A - Subjective Pipeline/{build_viewer_data,preview.html,render_views,vlm_judge,hybrid,aggregate}.py` | Deterministic A/B side randomization, WebGL blind viewer, Playwright screenshotter, stdlib HTTP VLM judge, human-override resolver, Bradley-Terry MM ELO fitter |
| **Layer 5B: Objective** | `5B - Objective Pipeline/score.py` | Scale-free metric ratios, rank normalization `[1, 100]`, 4-dimension scoring, non-compensatory geometric mean composite |
| **Layer 6: Fusion** | `6 - Fusion Layer/{settings,constraints,mcda,fuse}.py` | Deep-merged `settings.json`, hard constraints (reject/penalty), Pareto flags, 5 MCDA algorithms (`SAW`, `TOPSIS`, `PROMETHEE`, `VIKOR`, `ELECTRE`), sensitivity sweep |
| **Layer 7: Leaderboard** | `7 - Leaderboard/build_leaderboard.py` | Renders self-contained `leaderboard.html` from fused scores, objective scores, and registry metadata |
| **Setup Studio UI** | `frontend/index.html` | 6-step wizard (Welcome → Registry → Input → Pairs → Vote → Results) with live backend sync, in-browser ZIP extraction, Three.js thumbnails, and SVG charts |
| **Static Demo** | `docs/index.html`, `docs/viewer.html`, `docs/data/`, `docs/models/` | Pre-computed GitHub Pages deployment (all 5 test cases on leaderboard, TC001 compressed GLBs in viewer) |

---

## 7. Data Flow

1. **Registry & Seeding:** On startup, `main.ensure_registry()` copies `benchmark/catalog.json` into `1 - Registry Layer/{models,prompts}.json` if missing, snapshots `runs/example/` if absent, and seeds `runs/session/votes.json`.
2. **Input & Validation:** In BYOM mode, uploaded meshes arrive via `POST /api/upload` (base64 JSON) and are saved canonically to `TEST CASES/<TC> GLB/<TC>_<ModelName>.<ext>`. `byom_validator.validate_byom()` verifies naming, format, duplicates, and matrix completeness.
3. **Matchup Enrichment:** `generate_matchups()` emits `n(n-1)/2 × k` `Matchup` objects → `scheduler.schedule()` attaches `glb_a`/`glb_b` → `cache.process()` extracts and caches `metrics.json`, `metadata.json`, and `model.glb` → `enriched_matchups.json` is written.
4. **Objective Scoring:** `score.run()` reads `Cache Storage Layer/cache/*/*/metrics.json` → writes `5B - Objective Pipeline/objective_scores.json`.
5. **Subjective Voting:** `build_viewer_data.build()` reads `enriched_matchups.json`, deterministically side-swaps A/B via SHA-256 (`side_swapped`), and writes `viewer_data.json`. `preview.html` renders the two cached GLBs and POSTs `{matchup_id, ballots, voter}` to `/api/vote`. `main.record_vote()` de-randomizes A/B via `viewer_data.json` and upserts into `runs/session/votes.json`.
6. **Fusion & Leaderboard:** `POST /api/refresh` executes `hybrid.py` (→ `final_votes.json`) → `aggregate.py` (→ `elos.json`) → `score.py` (→ `objective_scores.json`) → `fuse.py` (→ `fused_scores.json`) → `build_leaderboard.py` (→ `leaderboard.html`). `GET /api/results` aggregates these files for Setup Studio.

---

## 8. API and Persistence Architecture

- **HTTP Server:** `ViewerHandler(SimpleHTTPRequestHandler)` on `ThreadingHTTPServer` (`main.py:922-1073`, `1154`).
- **Endpoints:**
  - `GET`: `/api/catalog`, `/api/registry`, `/api/validate`, `/api/pairs`, `/api/results`, `/api/settings` (+ static files from repo root).
  - `POST`: `/api/vote`, `/api/refresh`, `/api/schedule`, `/api/registry`, `/api/upload`, `/api/settings`, `/api/load-example`, `/api/reset-benchmark`.
- **Authentication / Authorization:** None (designed for local/single-operator use, though `Dockerfile` exposes `0.0.0.0:8000`).
- **Database:** None; state is persisted as JSON documents on disk with run archiving (`runs/archive_<ts>/`, `runs/current.json`, `runs/session/votes.json`).

---

## 9. Existing Features (Verified in Code)

- Demo mode (`benchmark/catalog.json` fixed IDs M1–M7, cache reuse across subsets) and BYOM mode (custom model names with name-stable IDs, drag-and-drop files or in-browser `.zip` extraction).
- Automatic run forking and archiving (`runs/archive_<ts>/`) when switching model sets, plus one-click `POST /api/load-example` restore.
- Strict Layer 2 validation gate (`byom_validator.py`) with advisory unregistered-file handling.
- Lazy per-`(TC, model)` metric extraction and caching (`Cache Storage Layer/cache.py`).
- Deterministic A/B side-swapping for blind bias control (`build_viewer_data.py:54-62`).
- Three.js blind side-by-side 3D viewer (`textured`, `shaded`, `wireframe` modes) with prompt & reference images.
- VLM-as-a-Judge CLI supporting native Gemini and OpenAI-compatible endpoints (`vlm_judge.py`) + Playwright headless screenshotter (`render_views.py`) + Hybrid human-override resolver (`hybrid.py`).
- Bradley-Terry MM ELO aggregation with anchor regularization (`aggregate.py`).
- 4-dimension objective rubric + geometric mean composite (`score.py`).
- Configurable Fusion layer: hard constraints, Pareto dominance flags, 5 MCDA algorithms (`SAW`, `TOPSIS`, `PROMETHEE`, `VIKOR`, `ELECTRE`), and weight sensitivity sweep (`fuse.py`, `mcda.py`, `constraints.py`, `settings.py`).
- Interactive Setup Studio with live podium, axis-switchable leaderboard, radar/scatter/dimension/pairwise-matrix SVG charts, and CSV/JSON export (`frontend/index.html`).
- Self-contained static GitHub Pages demo (`docs/`).

---

## 10. Incomplete Features & Known Gaps

| Feature | Status | Evidence |
| :--- | :--- | :--- |
| **BYOA (Bring Your Own API)** | Intentional stub ("open socket") | `4 - Generation Prep Scheduler/providers.py:70-115` raises `BYOAGenerationNotConfigured`. Wizard collects endpoints/prompts, but backend does not call external 3D generation APIs. |
| **Judge Registry Integration** | Partially wired / cosmetic | `1 - Registry Layer/judge.json` is saved (`main.py:886`) and read back (`main.py:394`), but `vlm_judge.py:85-88` ignores `judge.json` (`provider`, `maxTokens`, `endpoint`) and reads only `.env`. No UI endpoint triggers `render_views.py` / `vlm_judge.py`. |
| **Multi-Judge Identity & Audit Trail** | Single hardcoded voter | `5A - Subjective Pipeline/preview.html:476` hardcodes `voter: 'human'`; multiple concurrent human reviewers overwrite each other's ballots with no append-only audit log (`task.md:65-86`). |
| **Objective Weights Config Sync** | Disconnected | `6 - Fusion Layer/settings.py:53-55` exposes `objective_weights`, but `5B - Objective Pipeline/score.py:55` hardcodes `WEIGHTS` and never reads `settings.py`. |
| **Split-Zip Bootstrapping** | Partially wired | `tools/pack_testcases.py:194-215` generates `TC00x.partNN.zip`, while `main.py:229-240` only checks single `TC00x.zip` / `TC00x GLB.zip` (currently masked because loose GLBs ship in `TEST CASES/`). |
| **PDF / Google Sheets Export** | Claimed in README, not implemented | `README.md:249` claims Google Sheets/PDF export; `frontend/index.html:1731-1738` exports CSV and JSON only. |

---

## 11. Findings Register (Security, Quality, Concurrency, Performance)

### Critical

- **[F-01 · Critical · Security] Repository-Root Static File Exposure (Secret Leakage of `.env` & Source Code)**
  - **Affected:** `main.py:922-930`, `main.py:1153`, `Dockerfile:33-38`
  - **Evidence (Observed):** `ViewerHandler` subclasses `SimpleHTTPRequestHandler` with `directory=ROOT` and passes every non-`/api/*` GET request straight to `super().do_GET()`.
  - **Impact (Inferred):** Any client able to reach port `8000` (especially in Docker/cloud deployments binding `0.0.0.0`) can fetch `GET /.env` (exposing `VLM_API_KEY`), `/.git/*`, `runs/session/*`, `ksquare/*`, and all Python source files.
  - **Recommendation:** Enforce a strict static-serving allowlist/denylist in `ViewerHandler` (block dotfiles/dotdirs such as `.env*`, `.git`, Python scripts, and internal directories; allow only required web assets and `TEST CASES/` / `Cache Storage Layer/cache/` / `benchmark_assets/` / `frontend/` / `5A` / `7` UI files).

### High

- **[F-02 · High · Security] Stored XSS via Unescaped Model Metadata in Generated HTML & SVG/DOM Templates**
  - **Affected:** `7 - Leaderboard/build_leaderboard.py:99-100,112,116,129`; `frontend/index.html:1594,1648,1671,1727`; `5A - Subjective Pipeline/preview.html:369-371`; `docs/viewer.html:369-371`
  - **Evidence (Observed):** `build_leaderboard.py` interpolates `m['name']`, `m['vendor']`, and `m['credits']` directly into HTML via f-strings without `html.escape()`. `frontend/index.html` defines `escapeHtml()` (line 369) and uses it in some renderers, but omits it in `drawPodium`, `drawBar`, `drawRadar`, and `drawPairwise`. `preview.html` injects reference image URLs directly into `innerHTML`.
  - **Impact (Inferred):** Malicious or special-character model names/vendors (e.g., `<img src=x onerror=...>`, `&`, `"`) corrupt HTML/SVG layout or execute arbitrary JavaScript in the leaderboard and wizard pages.

- **[F-03 · High · Security] Incomplete Upload Sanitization & Unbounded Request Body Memory Allocation**
  - **Affected:** `main.py:895-919`, `main.py:949-951`, `main.py:1052-1061`
  - **Evidence (Observed):**
    1. `save_upload()` only checks `"/" in name or "\\" in name`; it does not reject `..`, control characters, or Windows-reserved characters (`: * ? " < > |`), nor does it verify resolved `realpath` containment. It also hardcodes `"replaced": False` (`main.py:919`) even when overwriting an existing mesh.
    2. `ViewerHandler._body()` reads `int(self.headers.get("Content-Length", 0))` bytes into RAM with zero upper bound and no error handling for invalid base64 (`binascii.Error` bubbles up as HTTP 500).
  - **Impact (Inferred):** Crafted uploads can cause filesystem errors on Windows, misreport overwrites, or trigger OOM denial-of-service via huge `Content-Length` headers.

- **[F-04 · High · Concurrency / Data Integrity] Unlocked Non-Atomic File Read-Modify-Write & Temp-File Collisions Under `ThreadingHTTPServer`**
  - **Affected:** `main.py:161-178, 587-589, 767-774, 863-887, 1154`; `6 - Fusion Layer/settings.py:76-80`; `Cache Storage Layer/metrics_extractor.py:108-116`
  - **Evidence (Observed):** `main.py:1154` serves concurrent requests via `ThreadingHTTPServer`, yet `record_vote()`, `save_registry()`, `_fork_run()`, `restore_example()`, and `settings.save()` read and overwrite JSON files directly without locking or atomic `os.replace()`. In `metrics_extractor.py:108`, the temporary PLY bridge filename uses only `os.getpid()` (`_l5_{os.getpid()}.ply`), so concurrent extraction threads inside one process overwrite and delete each other's temp file.
  - **Impact (Inferred):** Simultaneous votes or pipeline calls can corrupt JSON files (`votes.json`, `models.json`, `settings.json`) or crash `pymeshlab` extraction with `FileNotFoundError`.

- **[F-05 · High · Correctness / UX Bug] Wizard `Continue` Button Remains Stuck Disabled on BYOM Registry, BYOA Input, and Vote Steps**
  - **Affected:** `frontend/index.html:909-917, 1118, 1399-1406`
  - **Evidence (Observed):**
    1. `byomRegistry()` (`909-911`) updates `state.reg.models` on input without calling `refreshAdvanceGate()`, leaving `Continue` disabled after typing model names until another re-render occurs.
    2. `byoaModelRow()` (`1118`) updates prompt input without calling `refreshAdvanceGate()`.
    3. `runAndVote()` (`1402`) sets `state.scheduled = true; save();` after `api.schedule()` succeeds, but never calls `refreshAdvanceGate()`, leaving `Continue` permanently disabled on the Vote step even after scheduling succeeds!
  - **Impact (Observed/Inferred):** Users following the normal BYOM or Demo flow get blocked at the Vote step (or BYOM Registry step) because the `Continue` gate never re-evaluates.

- **[F-06 · High · Host Portability / Architecture] Eager Top-Level Heavy Geometry Imports Block `--viewer-only` and Server Startup**
  - **Affected:** `main.py:58`, `Cache Storage Layer/cache.py:29-30`
  - **Evidence (Observed):** Running `python main.py --viewer-only` fails immediately with `ModuleNotFoundError: No module named 'trimesh'` when `trimesh`/`pymeshlab` are absent, because `main.py:58` imports `cache` at module load time even though `--viewer-only` does not invoke mesh extraction.
  - **Impact (Observed):** Prevents running the UI server, browsing pre-computed results, or unit-testing `main.py` helpers in lightweight environments without `pymeshlab`/`trimesh`.

- **[F-07 · High · Reliability / Cross-Platform] Unclosed File Handles and Missing `encoding="utf-8"`**
  - **Affected:** `5A - Subjective Pipeline/build_viewer_data.py:68,76`; `5A - Subjective Pipeline/hybrid.py:90,94`; `6 - Fusion Layer/fuse.py:114,115,197`; `7 - Leaderboard/build_leaderboard.py:64,74,77,263`; `main.py` (all `open()` calls)
  - **Evidence (Observed):** Multiple scripts use bare `json.load(open(...))` and `json.dump(..., open(..., "w"))` without `with` statements, and omit `encoding="utf-8"` when reading/writing UTF-8 symbols (`★`, `☆`, `◎`, `✓`, `’`).
  - **Impact (Inferred):** Risk of leaked descriptors, truncated writes on Windows, and `UnicodeEncodeError`/`UnicodeDecodeError` on Windows systems not running in UTF-8 mode.

### Medium

- **[F-08 · Medium · API / Error Handling] HTML Error Responses on JSON API Endpoints, Exception Leakage, and Missing Input Validation**
  - **Affected:** `main.py:136-180, 949-973, 1071-1072`
  - **Evidence (Observed):**
    1. `ViewerHandler._respond()` uses `self.send_error()`, returning HTML error pages instead of structured JSON `{"ok": false, "error": ...}` for `/api/*` calls.
    2. Unexpected 500 exceptions send raw `str(e)` to the HTTP client while `log_message()` is suppressed (`pass`), leaving zero server-side error diagnostics.
    3. `record_vote()` does not validate `payload["ballots"]` keys or values (`A`, `B`, `tie`), nor that `payload` is a JSON object.
    4. `settings.save()` does not validate `mcda_method`, weight bounds (`0..1`), or numeric types before persisting to `settings.json`.

- **[F-09 · Medium · Security / Privacy] Plaintext `apiKey` Stored in Browser `localStorage`**
  - **Affected:** `frontend/index.html:595-596, 881`
  - **Evidence (Observed):** `save()` serializes `state.reg.models` directly into `localStorage['setupstudio:v3']`, including any user-entered BYOA `apiKey` field.

- **[F-10 · Medium · State Management] Persisted `pareto_filter` Setting Ignored on Wizard Boot**
  - **Affected:** `frontend/index.html:539-543, 1513-1514`
  - **Evidence (Observed):** `boot()` reads `st.fusion.mcda_method` and `st.fusion.subjective_weight`, but does not store `st.fusion.pareto_filter`; the `<select id="setPareto">` always renders with `"off"` selected.

- **[F-11 · Medium · Maintainability / Modularity] Oversized Monolithic Files (`main.py` & `frontend/index.html`) and Fragile `sys.path` Manipulation**
  - **Affected:** `main.py` (1,212 lines), `frontend/index.html` (1,804 lines), `byom_validator.py:42-44`, `scheduler.py:29-31`, `cache.py:37-39`
  - **Evidence (Observed):** `main.py` mixes CLI argument parsing, pipeline orchestration, run lifecycle/archiving, catalog/registry management, upload validation, and HTTP request routing in one file. Layer directories have spaces and numeric prefixes (`1 - Registry Layer`, etc.), requiring repeated `sys.path.insert` boilerplate.

- **[F-12 · Medium · Code Quality / Duplication] Duplicate Dependencies, Duplicate `.gitignore` Rules, and Dead Code**
  - **Affected:**
    - `requirements.txt:8-12` and `16-29`: `Pillow>=10.0` declared twice.
    - `.gitignore:101` and `105`: `4 - Generation Prep Scheduler/manifest.json` listed twice.
    - `4 - Generation Prep Scheduler/scheduler.py:74-75`: `_lookup()` is unused dead code.
    - `5B - Objective Pipeline/score.py:143-144`: `_name_from_metadata()` is a no-op returning `None`.
    - `main.py:202,532,669`: redundant inline `import re` (already imported at line 34), `hashlib`, `subprocess`.
    - `frontend/index.html:621-623`: unused local variables `locked`, `cls`, `done` in `renderNav()`.
    - `frontend/index.html:1641-1654`: `drawBar()` is dead code (never invoked).
    - `5A - Subjective Pipeline/preview.html:43` & `docs/viewer.html:43`: dead `#sync.active` CSS rule.
    - `run_pipeline.py`: legacy L3→L5 runner superseded by `main.py --no-viewer`.

- **[F-13 · Medium · Documentation Drift] Contradictory / Stale Documentation**
  - **Affected:** `README.md:5, 198-205, 239-249`; `run.md:48`; `task.md:10-35`; `7 - Leaderboard/build_leaderboard.py:253`; `frontend/index.html:282, 384`
  - **Evidence (Observed):**
    - `README.md` still has placeholder `YOUR-USERNAME`/`YOUR-REPO`, lists wrong voting parameters ("Visual Appeal, Surface Quality, Proportions, Detail Level, Style Accuracy" instead of the real 5 axes), claims Babylon.js and Google Sheets/PDF export (unimplemented), and uses mixed layer numbering (`5/6A/6B/7` vs folder names `5A/5B/6/7`).
    - `run.md:48` falsely states votes go to `5A - Subjective Pipeline/votes.json` append-only with no dedup (actually `runs/session/votes.json` with upsert).
    - `task.md:10-35` still lists Task #1 (wizard step gating & stale leaderboard check) as unbuilt even though it is already implemented in `frontend/index.html:654-696, 1435-1445`.
    - `build_leaderboard.py:253` error alert references non-existent URL `/Layer 6A...`.

### Low

- **[F-14 · Low · Performance] Inefficient Base64 Conversion in Browser Upload & Redundant Disk Reads on Vote**
  - **Affected:** `frontend/index.html:1193-1196`, `main.py:102-108`, `5A - Subjective Pipeline/preview.html:325`
  - **Evidence (Observed):** `pushUpload` concatenates binary bytes character-by-character in a JS loop before `btoa()`; `_display_sides()` re-reads `viewer_data.json` on every vote; `preview.html` renders both WebGL scenes continuously at 60fps even while idle.

- **[F-15 · Low · Data Export] Unescaped CSV Export in Setup Studio**
  - **Affected:** `frontend/index.html:1734-1736`
  - **Evidence (Observed):** Model names containing commas, quotes, or leading spreadsheet formula chars (`=`, `+`, `-`, `@`) are joined directly with `','`.

- **[F-16 · Low · Testing Coverage] Narrow Automated Test Suite & Tautological Test**
  - **Affected:** `tests/test_pipeline.py:127-134`
  - **Evidence (Observed):** Only 16 tests exist across one file; `test_vote_maps_to_displayed_side` asserts `disp_a == ("M2" if swap else "M1")` on a variable it just assigned to that exact expression, without calling `main.record_vote()`. Zero tests cover `byom_validator`, `pair_generator`, `asset_indexer`, `hybrid`, `vlm_judge`, `constraints.evaluate`, `fuse`, `build_leaderboard`, or `main.py` API/security boundaries.

### Informational

- **[F-17 · Informational · Assets] Unreferenced Root Screenshot**
  - **Affected:** `Screenshot 2026-07-21 at 12.18.07 PM.png`
  - **Evidence (Observed):** Present at repository root and not referenced in any code or markdown file (excluded from Docker image via `.dockerignore:17`). Preserved pending user decision.

---

## 12. Security Concerns Summary

1. **Secret & Source Exposure (F-01):** Static server exposes `.env` and repo root.
2. **HTML/SVG XSS (F-02):** Unescaped model metadata rendered into `leaderboard.html` and frontend DOM.
3. **Upload Path & DoS (F-03):** Weak filename check and unbounded POST body size.
4. **Browser Secret Persistence (F-09):** BYOA `apiKey` persisted to `localStorage`.
5. **No Auth / Rate Limiting:** Acceptable for local single-user execution; must be fronted by auth/reverse proxy before public deployment.

---

## 13. Performance Concerns Summary

- **Mesh Extraction (`Cache Storage Layer/metrics_extractor.py`):** CPU/memory-heavy (`trimesh` + `pymeshlab` PLY export + `cKDTree` over 4,000 vertices) runs synchronously inside `POST /api/schedule`, mitigated by per-`(TC, model)` caching (`n × k` extractions instead of `nC2 × k`).
- **Browser Upload (`frontend/index.html:1194`):** Character-by-character string concatenation on multi-MB GLB buffers degrades UX and memory.
- **Subprocess Refresh (`main.py:665-675`):** Spawns 5 sequential Python interpreters on `POST /api/refresh` (~seconds latency, acceptable at current scale).
- **WebGL Loop (`preview.html:325`):** Continuous 60fps `requestAnimationFrame` loop even when idle.

---

## 14. Testing Coverage and Gaps

- **Executed Baseline:**
  - `python tests/test_pipeline.py` → **16/16 passed** (exit code `0`)
  - `python "2 - Input Layer/byom_validator.py"` → **ALL CHECKS PASSED** (exit code `0`, 5 TC × 7 models)
- **Not Runnable in Current Host Env:** `metrics_extractor.py` and `cache.py` extraction tests (`trimesh` and `pymeshlab` not installed locally), `render_views.py` (`playwright` not installed).
- **Missing Coverage:** Input validation, pair/matchup generation, asset indexing, hybrid vote reconciliation, VLM response parsing, hard constraint evaluation, fusion scoring/blending, HTML escaping, and HTTP server security/API contracts.

---

## 15. Documentation Gaps

- Missing dedicated `docs/ARCHITECTURE.md`, `docs/DESIGN_DECISIONS.md`, `docs/DEVELOPMENT_LOG.md`, `docs/ROADMAP.md`, `docs/API.md`, and Mermaid source (`docs/architecture.mmd` / `docs/architecture.svg`).
- `README.md` contains outdated placeholder links, inaccurate voting parameter names, and unimplemented export claims.
- `run.md` and `task.md` contain stale statements contradicting recent code changes.

---

## 16. Technical Debt

1. Layer numbering inconsistency in comments/docstrings (`Layer 3 registry` vs folder `1 - Registry Layer`; `Layer 6A/6B/7` vs folders `5A/5B/6/7`).
2. Duplicated chart rendering code between `frontend/index.html` and `docs/index.html`, and duplicated viewer HTML between `5A - Subjective Pipeline/preview.html` and `docs/viewer.html` (acceptable trade-off for zero-build static Pages export, but increases sync burden).
3. Monolithic `main.py` (1,212 lines) and `frontend/index.html` (1,804 lines).
4. Ad-hoc `sys.path` mutations across scripts due to spaces/numbers in folder names.

---

## 17. Recommended Improvements (Prioritized)

### Priority 1 — Immediate Safe Fixes (Low Risk, High Impact — Proceeding Now)
1. **Harden `ViewerHandler` static file access** (block `.env*`, `.git`, `*.py`, `ksquare/`, `runs/`, etc.) and add request body size limit + structured JSON API error responses + server-side error logging (**F-01, F-03, F-08**).
2. **Add thread-safe locking & atomic JSON writes** in `main.py` and `settings.py`, plus thread-safe unique temp PLY paths (`tempfile.mkstemp`) in `metrics_extractor.py` (**F-04**).
3. **Fix XSS & CSV escaping** in `build_leaderboard.py`, `frontend/index.html`, and `preview.html` (**F-02, F-15**).
4. **Fix broken wizard gates & state bugs** in `frontend/index.html` (`refreshAdvanceGate()` in `byomRegistry`, `byoaModelRow`, `runAndVote`; sync `pareto_filter` on boot; strip `apiKey` from `localStorage`; optimize chunked base64 upload; remove dead code) (**F-05, F-09, F-10, F-12, F-14**).
5. **Lazy-import `cache` in `main.py`** so `--viewer-only` and API routes work without `trimesh`/`pymeshlab` installed (**F-06**).
6. **Close all file handles cleanly with `with open(..., encoding="utf-8")`** across layers (**F-07**).
7. **Validate inputs on `/api/vote`, `/api/upload`, and `/api/settings`** (**F-03, F-08**).
8. **Clean up duplicate config/dead code** (`requirements.txt`, `.gitignore`, `scheduler.py`, `score.py`, `main.py` inline imports) (**F-12**).
9. **Expand automated test suite** to cover all pure-Python pipeline layers, security boundaries, and API helpers (**F-16**).
10. **Deliver complete, verified technical documentation & Mermaid/SVG architecture diagrams** (**F-13, F-15**).

### Priority 2 — Architectural / Feature Enhancements (Require User Decision Before Breaking Changes)
1. **Decompose `main.py`** into internal modules (e.g., `engine/` package) or keep as single file until layer directories are renamed.
2. **Rename space-prefixed layer folders** (`1 - Registry Layer` → `src/registry`, etc.) — *breaking change* affecting URLs, `.gitignore`, `Dockerfile`, and CLI docs; requires explicit approval.
3. **Wire `judge.json` + VLM execution endpoint + multi-judge identity (`ballot_log.jsonl`)** (`task.md` items #2 and #3).
4. **Implement `BYOAGenerator.resolve()`** for live API-based 3D generation.
