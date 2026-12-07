# 3D Model Evaluation Engine

A local-first evaluation and benchmarking pipeline for 3D generative models. The engine combines **Subjective Evaluation** (blind A/B pairwise human and/or VLM voting aggregated with Bradley-Terry MLE) and **Objective Geometry Analysis** (automated topology, watertightness, UV, texture, and symmetry extraction), fusing both signals through a configurable **Multi-Criteria Decision Analysis (MCDA) Fusion Layer** into a ranked, multi-dimensional leaderboard.

---

## Problem Statement

Evaluating generative 3D models on visuals alone misses broken geometry (non-manifold edges, holes, distorted UVs), while automated mesh statistics alone miss aesthetic fidelity and prompt alignment. Furthermore, naive pairwise benchmarking wastes compute by regenerating or re-analyzing the same model across every pair. This engine solves both problems with an $O(n \cdot k)$ per-`(test_case, model)` cache and a transparent, configurable Subjective + Objective MCDA fusion pipeline.

---

## Key Features

- **Dual Execution Modes:**
  - **Benchmark Demo Mode:** Select any subset of the 7 bundled models (`M1`–`M7`) and 5 test cases (`TC001`–`TC005`) from `benchmark/catalog.json` with fixed model IDs that reuse the mesh cache across runs.
  - **BYOM (Bring Your Own Models):** Register custom models with name-stable IDs, drag-and-drop `.glb`/`.gltf`/`.obj`/`.fbx` meshes or `.zip` archives directly in Setup Studio, and validate inputs through a strict Layer 2 pre-flight gate.
  - **BYOA (Bring Your Own API) Extension Socket:** Registered `source: "BYOA"` models dispatch cleanly to `4 - Generation Prep Scheduler/providers.py::BYOAGenerator` (a documented stub ready to be wired to external 3D generation APIs with zero scheduler changes).
- **Blind Bias-Controlled Pairwise Viewer:** Three.js WebGL side-by-side viewer (`Textured`, `Shaded`, `Wireframe`) with deterministic SHA-256 A/B side swapping and prompt + reference image display.
- **Subjective + VLM/Hybrid Pipeline:** Supports human voting, optional VLM-as-a-Judge CLI (`vlm_judge.py` supporting native Gemini and OpenAI-compatible endpoints via `.env`), human-override resolution (`hybrid.py`), and Bradley-Terry MM ELO fitting (`aggregate.py`) across 5 axes (`prompt_alignment`, `texture_material`, `form_proportion`, `mesh_integrity`, `overall`).
- **Deterministic Objective Scoring:** Extracts raw geometry metrics once per `(test_case, model)` via `trimesh`, `pymeshlab`, `scipy`, and `Pillow`, normalizing into 4 rubric dimensions (`integrity`, `texturing`, `symmetry`, and report-only `efficiency`) aggregated via a non-compensatory weighted geometric mean.
- **Configurable MCDA Fusion:** Hard constraints (degenerate mesh rejection, watertightness penalty), optional Pareto dominance flagging, five selectable MCDA algorithms (`SAW`, `TOPSIS`, `PROMETHEE`, `VIKOR`, `ELECTRE`), and a 5-point weight sensitivity sweep.
- **Interactive Setup Studio & Static Showcase:** Live 6-step Setup Studio (`frontend/index.html`) with SVG charts (podium, category-switchable leaderboard, radar, speed-vs-quality scatter, objective dimensions, pairwise win matrix) and CSV/JSON export, plus a zero-backend static demo (`docs/`) ready for GitHub Pages.
- **Safe Session Isolation:** Live votes write to gitignored `runs/session/votes.json` while keeping the committed 105-ballot demo (`runs/example/` and `5A - Subjective Pipeline/votes.json`) untouched and restorable with one click.

---

## Architecture Overview

![3D Model Evaluation Engine Architecture](./docs/architecture.svg)

*Diagram source: [`docs/architecture.mmd`](./docs/architecture.mmd) · Detailed walkthrough: [`docs/ARCHITECTURE.md`](./docs/ARCHITECTURE.md)*

The system runs as a single-process Python `ThreadingHTTPServer` (`main.py`) serving zero-build HTML/Three.js UIs alongside a JSON REST API that drives a 7-layer file-backed pipeline:

1. **Registry & Input Gate (Layers 1–2):** Seeds working registry JSONs from `benchmark/catalog.json` (or accepts wizard edits via `POST /api/registry` and uploads via `POST /api/upload`), then enforces strict naming, format, duplicate, and coverage checks via `byom_validator.py`.
2. **Pair Generation, Scheduling & Caching (Layers 3–4 + Cache):** Generates $\binom{n}{2} \times k$ matchups, resolves local GLBs through `providers.py`, and extracts raw geometry/texture/topology metrics once per `(TC, model)` into `Cache Storage Layer/cache/`.
3. **Dual Evaluation Cores (Layers 5A & 5B):** Layer 5A builds side-randomized blind matchups for `preview.html` (and optional VLM CLI), reconciles ballots (`hybrid.py`), and fits Bradley-Terry ELOs (`aggregate.py`). Layer 5B scores cached metrics into 0–100 objective rubrics (`score.py`).
4. **MCDA Fusion & Leaderboard (Layers 6–7):** Applies hard constraints, optional Pareto flagging, and the selected MCDA method (`fuse.py`), outputting `fused_scores.json`, `leaderboard.html`, and live `/api/results` data for Setup Studio.

---

## Technology Stack

- **Backend & Pipeline:** Python 3.9+ (tested on Python 3.11.9), stdlib `http.server.ThreadingHTTPServer`, `urllib`, `zipfile`, `subprocess`
- **3D Analysis:** `trimesh >= 4.0`, `pymeshlab >= 2022.2`, `numpy >= 1.24`, `scipy >= 1.10`, `Pillow >= 10.0`
- **Optional Headless VLM Rendering:** `playwright >= 1.40` (Chromium)
- **Frontend:** Zero-build HTML5 / CSS3 / ES Modules, `three@0.160.0` (via unpkg import map), inline SVG charts
- **Storage:** Local filesystem JSON + GLB cache (no external database)
- **Packaging / Deploy:** Docker (`python:3.11-slim`) or static GitHub Pages (`docs/`)

---

## Repository Structure

```text
3D-Eval-Engine/
├── main.py                           # CLI driver, pipeline orchestrator & HTTP API server
├── run_pipeline.py                   # Standalone L3->L4->L5 CLI script
├── index.html                        # Redirect to frontend/index.html
├── requirements.txt                  # Python dependencies
├── Dockerfile / .dockerignore        # Containerized deployment
├── .env.example                      # Optional VLM Judge configuration template
├── benchmark/catalog.json            # Frozen 7x5 demo benchmark catalog
├── benchmark_assets/                 # Reference images & generation_log.json
├── 1 - Registry Layer/               # Working models.json, prompts.json, judge.json (gitignored)
├── 2 - Input Layer/                  # byom_validator.py (strict pre-flight gate)
├── 3 - Round Robin Pair Generator/   # matchup.py, pair_generator.py, generate_matchups.py
├── 4 - Generation Prep Scheduler/    # asset_indexer.py, providers.py, scheduler.py
├── Cache Storage Layer/              # cache.py, metrics_extractor.py, cache/ (gitignored)
├── 5A - Subjective Pipeline/         # build_viewer_data.py, preview.html, render_views.py,
│                                     # vlm_judge.py, hybrid.py, aggregate.py, votes.json
├── 5B - Objective Pipeline/          # score.py (objective rubric scoring)
├── 6 - Fusion Layer/                 # settings.py, constraints.py, mcda.py, fuse.py
├── 7 - Leaderboard/                  # build_leaderboard.py -> leaderboard.html
├── frontend/index.html               # Setup Studio 6-step SPA
├── docs/                             # Engineering docs + static GitHub Pages demo
├── runs/example/                     # Restorable 105-ballot frozen example run
├── TEST CASES/TC001..TC005 GLB/      # 35 texture-compressed benchmark GLB meshes
├── tests/                            # Automated unit & integration tests
└── tools/pack_testcases.py           # Offline texture-only GLB compression utility
```

---

## Getting Started

### Prerequisites

- **Python 3.9+** (3.11 recommended)
- Install Python dependencies:
  ```bash
  pip install -r requirements.txt
  ```
  > **Note:** `trimesh`, `pymeshlab`, and `Pillow` are required to run mesh metric extraction (Cache Layer / Layer 5B). Running `python main.py --viewer-only` against existing cached results/example runs works even without `trimesh`/`pymeshlab`.
- **Optional (VLM/Hybrid CLI):**
  ```bash
  pip install playwright
  playwright install chromium
  ```

### Environment Configuration

Copy `.env.example` to `.env` (gitignored) only if using the optional VLM judge (`5A - Subjective Pipeline/vlm_judge.py`):

```dotenv
VLM_BASE_URL=https://openrouter.ai/api/v1
VLM_MODEL=google/gemini-2.0-flash-exp:free
VLM_API_KEY=sk-your-key-here
```

Server host/port can also be configured via environment variables (`HOST`, `PORT`, default `127.0.0.1:8000`).

### Run Locally

```bash
python main.py
```

This seeds the working registry if needed, validates inputs (Layer 2), generates matchups (Layer 3), extracts and caches mesh metrics (Layer 4 + Cache), computes objective scores (Layer 5B), and launches the local server.

| UI | URL |
| :--- | :--- |
| **Setup Studio (Entry Wizard)** | `http://127.0.0.1:8000/` |
| **Blind Pair Viewer** | `http://127.0.0.1:8000/5A - Subjective Pipeline/preview.html` |
| **Standalone Leaderboard** | `http://127.0.0.1:8000/7 - Leaderboard/leaderboard.html` |

### Common CLI Commands

| Command | Description |
| :--- | :--- |
| `python main.py` | Validate, run pipeline, and launch web server |
| `python main.py --no-viewer` | Run pipeline only (headless) |
| `python main.py --viewer-only` | Serve UIs & API using existing cache/state |
| `python main.py --force` | Ignore cache and re-extract mesh metrics |
| `python main.py --limit 5` | Run only the first 5 matchups (smoke test) |
| `python main.py --skip-validation` | Bypass the Layer 2 input validation gate |
| `python "2 - Input Layer/byom_validator.py"` | Run BYOM input validation standalone (`--json` supported) |

### Manual Score Refresh

Clicking **↻ REFRESH** on the leaderboard (or **Apply & re-fuse** in Setup Studio) executes `POST /api/refresh`, which runs:

```bash
python "5A - Subjective Pipeline/hybrid.py" --votes "runs/session/votes.json" --out "5A - Subjective Pipeline/final_votes.json"
python "5A - Subjective Pipeline/aggregate.py"
python "5B - Objective Pipeline/score.py"
python "6 - Fusion Layer/fuse.py"
python "7 - Leaderboard/build_leaderboard.py"
```

---

## Testing

Run the automated test suite with `pytest` or standalone Python:

```bash
python -m pytest tests/ -v
# or without pytest:
python tests/test_pipeline.py
```

---

## Deployment

### Docker (Full Interactive App)

```bash
docker build -t 3d-eval .
docker run -p 8000:8000 3d-eval
```

The `Dockerfile` installs required OpenGL/GLib system libraries for `pymeshlab`, pre-bakes the mesh cache during build (`RUN python3 main.py --no-viewer`), and starts `python3 main.py --viewer-only --no-open` on `0.0.0.0:8000`.

### GitHub Pages (Zero-Backend Static Demo)

The [`docs/`](./docs) folder contains a self-contained static export (`docs/index.html` for the 5-case leaderboard + charts, and `docs/viewer.html` for the 21-matchup *Mecha Dragon* blind 3D voter). Enable **Settings → Pages → Source: `main` branch, `/docs` folder** to publish it with no backend required.

---

## Documentation

| Document | Contents |
| :--- | :--- |
| [`docs/ARCHITECTURE.md`](./docs/ARCHITECTURE.md) | Verified system architecture, execution flows, module boundaries, run lifecycle |
| [`docs/API.md`](./docs/API.md) | Complete HTTP REST API reference, payloads, status codes, and error format |
| [`docs/PROJECT_AUDIT.md`](./docs/PROJECT_AUDIT.md) | Initial codebase audit with severity-classified findings and evidence |
| [`docs/DESIGN_DECISIONS.md`](./docs/DESIGN_DECISIONS.md) | Key architectural decisions and trade-offs (ADRs) |
| [`docs/DEVELOPMENT_LOG.md`](./docs/DEVELOPMENT_LOG.md) | Refactoring, security hardening, and fix changelog |
| [`docs/ROADMAP.md`](./docs/ROADMAP.md) | Remaining work, priorities, and future improvements |
| [`docs/FINAL_ENGINEERING_REPORT.md`](./docs/FINAL_ENGINEERING_REPORT.md) | Post-refactoring engineering review and verification results |

---

## Known Limitations

- **BYOA Generation:** `4 - Generation Prep Scheduler/providers.py::BYOAGenerator` is an intentionally unimplemented extension stub; live API-driven 3D generation requires implementing `BYOAGenerator.resolve()`.
- **VLM Judge UI Wiring:** `vlm_judge.py` and `render_views.py` currently run via CLI using `.env` credentials; `1 - Registry Layer/judge.json` is not yet wired to trigger VLM judging from the web UI.
- **Single-Judge Default Identity:** `preview.html` submits votes under `voter: "human"` without authentication or multi-user session identity.
- **Local Single-Operator Security Model:** The local HTTP server has no built-in authentication; deploy behind an authenticating reverse proxy if exposed beyond localhost.
