# System Architecture — 3D Model Evaluation Engine

This document describes the **verified, actual architecture** of the 3D Model Evaluation Engine as implemented in the repository.

---

## 1. Architectural Style

The system is a **Layered Pipeline Modular Monolith** with a **File-Backed Local Web Server**:

- **Zero external database or message broker:** All state (registries, validation reports, matchups, cached 3D meshes and metrics, ballots, ELO ratings, objective scores, and fused leaderboards) is stored as structured JSON and binary GLB files on the local filesystem.
- **Single-process HTTP server + CLI orchestrator (`main.py`):** Exposes a static file server and a read-through/write-through JSON API (`ThreadingHTTPServer`) for the Setup Studio wizard and Blind Pair Viewer.
- **Zero-build Vanilla Web Frontend:** `frontend/index.html` and `5A - Subjective Pipeline/preview.html` use native ES modules with an import map for `three@0.160.0` (loaded via `unpkg.com`), requiring no Node.js build step at runtime.
- **Dual Deployment Targets:**
  1. **Full Interactive App (Local / Docker):** Python server running all layers live.
  2. **Static Showcase Demo (`docs/` on GitHub Pages):** Pre-computed JSON outputs (`docs/data/`) and compressed GLBs (`docs/models/TC001/`) served with zero backend.

---

## 2. Application Startup & Lifecycle

When `python main.py` starts (`main.py:1173-1212`):

1. **CLI Argument Resolution:** Reads `--no-viewer`, `--viewer-only`, `--force`, `--limit`, `--port` (env `PORT`, default `8000`), `--host` (env `HOST`, default `127.0.0.1`), `--no-open`, and `--skip-validation`.
2. **Registry Seeding (`ensure_registry()`):** Checks `1 - Registry Layer/models.json` and `prompts.json`. Because working registry files are gitignored, any missing file is seeded verbatim from the frozen, committed `benchmark/catalog.json`.
3. **Optional Pipeline Run (unless `--viewer-only`):**
   - Calls `ensure_testcases()` to lazily extract any zipped test-case packs (`TEST CASES/<TC>.zip`) if loose folders are absent.
   - Calls `run_pipeline()` (Layers 2 → 3 → 4 → Cache → 5B).
4. **Server Launch (`launch_viewer()`, unless `--no-viewer`):**
   - Freezes `runs/example/` once (`ensure_example_snapshot()`) if ballots exist and no snapshot is present.
   - Seeds the gitignored live ballot log `runs/session/votes.json` from `runs/example/votes.json` (fallback: committed `5A - Subjective Pipeline/votes.json`). The committed `5A` demo file is never overwritten at runtime.
   - Initializes `runs/current.json` with a SHA-1 fingerprint of the active `(name, source)` model set and active mode (`demo` | `byom`).
   - Calls `build_viewer_data.build()` to generate `5A - Subjective Pipeline/viewer_data.json`.
   - Starts `ThreadingHTTPServer((host, port), ViewerHandler)` and optionally opens `http://<host>:<port>/frontend/index.html`.

---

## 3. Pipeline Layers & Module Responsibilities

```text
Layer 1: Registry        (1 - Registry Layer/ + benchmark/catalog.json)
   │
   ▼
Layer 2: Input Gate      (2 - Input Layer/byom_validator.py)
   │
   ▼
Layer 3: Pair Generator  (3 - Round Robin Pair Generator/)
   │
   ▼
Layer 4: Prep Scheduler  (4 - Generation Prep Scheduler/)
   │
   ▼
Cache Storage Layer      (Cache Storage Layer/cache.py + metrics_extractor.py)
   ├──────────────────────────────┐
   ▼                              ▼
Layer 5A: Subjective Pipeline   Layer 5B: Objective Pipeline
(5A - Subjective Pipeline/)     (5B - Objective Pipeline/score.py)
   └──────────────┬───────────────┘
                  ▼
Layer 6: Fusion Layer    (6 - Fusion Layer/settings.py, constraints.py, mcda.py, fuse.py)
                  │
                  ▼
Layer 7: Leaderboard     (7 - Leaderboard/build_leaderboard.py + frontend/index.html)
```

### Layer 1 — Registry (`1 - Registry Layer/` & `benchmark/catalog.json`)
- **Catalog (`benchmark/catalog.json`):** Immutable 7-model (`M1`–`M7`) × 5-test-case (`TC001`–`TC005`) reference benchmark with fixed model IDs, match rules, vendors, credits, prompts, and reference image paths.
- **Working Registry (`models.json`, `prompts.json`, `judge.json`):** Active run state written by `POST /api/registry`. In `demo` mode, IDs and match rules are copied verbatim from `catalog.json`. In `byom` mode, IDs are assigned stably by model name (`M1..Mn`) so reordering never re-attaches votes or cache to the wrong model.

### Layer 2 — Input Validation (`2 - Input Layer/byom_validator.py`)
- Strict pre-flight gate invoked before Layer 3.
- Reuses `asset_indexer.build_index()` as the single source of truth for matching.
- Enforces four blocking checks + one advisory check:
  1. Naming convention (`^TC\d{3}_.+\.[A-Za-z0-9]+$`)
  2. Supported file extension (from registered models' `format` field)
  3. No duplicate files claiming the same `(TC, model_id)` cell
  4. Advisory: unregistered files ignored (allows demo subsets without false failures)
  5. Complete coverage (`prompts × models`)

### Layer 3 — Round-Robin Pair Generator (`3 - Round Robin Pair Generator/`)
- `matchup.py`: Defines the `Matchup` dataclass—the core enrichment object flowing through Layers 3 → 4 → Cache (`matchup_id`, `prompt_id`, `pair_id`, `model_a/b`, `name_a/b`, `glb_a/b`, `status`, `metrics_a/b`, `cache_a/b`).
- `pair_generator.py`: Deterministic `itertools.combinations(ids, 2)` generating $n(n-1)/2$ unordered pairs.
- `generate_matchups.py`: Crosses pairs with `prompts.json` to emit all matchups (e.g., $21 \times 5 = 105$).

### Layer 4 — Generation Prep Scheduler (`4 - Generation Prep Scheduler/`)
- `asset_indexer.py`: Scans `TEST CASES/<TC> GLB/` and resolves filenames against each model's `match: {all, none}` keywords.
- `providers.py`: Strategy dispatch (`get_generator(source, manifest)`):
  - `BYOMGenerator` (implemented): Resolves uploaded/bundled local GLB paths from the asset index.
  - `BYOAGenerator` (documented stub): Raises `BYOAGenerationNotConfigured`—an intentional extension point for on-demand 3D API generation.
- `scheduler.py`: Enriches each `Matchup` in place with `glb_a`/`glb_b` and `status` (`ready` | `missing`).

### Cache Storage Layer (`Cache Storage Layer/`)
- `cache.py`: Keyed by `cache/{prompt_id}/{model_id}/`. Each unique `(prompt, model)` mesh is analyzed **once** ($n \times k$ extractions instead of $\binom{n}{2} \times k$), writing `model.glb`, `metrics.json`, and `metadata.json`.
- `metrics_extractor.py`: Extracts raw objective measurements using:
  - `trimesh` + `Pillow`: face/vertex counts, watertightness, winding consistency, Euler number, volume, surface area, bounding box aspect ratio, UV stretch CV, base-color texture resolution (`has_texture`, `texture_pixels`).
  - `pymeshlab` (via geometry-only temporary PLY export): non-manifold edges/vertices, boundary edges, connected components, holes, genus.
  - `scipy.spatial.cKDTree`: reflective symmetry score across X/Y/Z axes over 4,000 deterministically sampled vertices.

### Layer 5A — Subjective Pipeline (`5A - Subjective Pipeline/`)
- `build_viewer_data.py`: Reads `enriched_matchups.json`, applies deterministic SHA-256 A/B side randomization (`side_swapped`) to neutralize left/right position bias, attaches prompt descriptions, reference images, and any VLM first-pass ballots, and emits `viewer_data.json` (omitting model display names so the judge stays blind).
- `preview.html`: Interactive Three.js WebGL side-by-side viewer with `Textured`, `Shaded` (clay), and `Wireframe` modes, 5-axis voting ballot, `localStorage` position persistence, and `POST /api/vote`.
- `render_views.py` (optional CLI): Uses Playwright Chromium to screenshot `preview.html` panels in all 3 modes into `renders/<matchup_id>/{A,B}_{mode}.png`.
- `vlm_judge.py` (optional CLI): Stdlib `urllib` client auto-detecting native Gemini (`generativelanguage.googleapis.com`) vs OpenAI-compatible (`/chat/completions`) endpoints with retry backoff, producing `voter="vlm:<model>"` ballots.
- `hybrid.py`: Reconciles human and VLM ballots into `final_votes.json` using deterministic human override (`human-override` > `human` > `vlm`).
- `aggregate.py`: Fits per-`(test_case, parameter)` Bradley-Terry strengths via the Minorization-Maximization (MM) algorithm with a virtual anchor prior (`ANCHOR_GAMES = 1.0`), splits ties `0.5 / 0.5`, maps strengths onto a 1300-centered ELO scale, and outputs `elos.json` (including aggregated pairwise win matrices).

### Layer 5B — Objective Pipeline (`5B - Objective Pipeline/score.py`)
- Reads `Cache Storage Layer/cache/*/*/metrics.json`.
- Converts raw counts into face-count-normalized ratios, rank-normalizes every metric within each test case to `[1.0, 100.0]` (`scipy.stats.rankdata`), computes 4 dimensions (`integrity`, `texturing`, `symmetry`, `efficiency`), and aggregates them via a non-compensatory weighted geometric mean (`integrity: 0.50`, `texturing: 0.35`, `symmetry: 0.15`, `efficiency: 0.0` report-only) into `objective_scores.json`.

### Layer 6 — Fusion Layer (`6 - Fusion Layer/`)
- `settings.py`: Deep-merges `settings.json` over `DEFAULTS` (subjective/objective weight split `0.60/0.40`, MCDA method `SAW`, Pareto toggle, per-parameter subjective weights, hard-constraint thresholds).
- `constraints.py`: Evaluates raw cached meshes against hard constraints (`min_faces`, optional `reject_non_manifold`, `watertight_penalty`) and computes optional 2D Pareto dominance flags.
- `mcda.py`: Pure-Python implementations of `SAW`, `TOPSIS`, `PROMETHEE II`, `VIKOR`, and `ELECTRE`, normalized so higher scores are always better.
- `fuse.py`: Computes parameter-weighted subjective ELO blend, applies hard-constraint penalties to objective scores, executes the selected MCDA method, maps preference scores via z-normalization onto the 1300-centered ELO scale, forces rejected models to the bottom, runs a 5-point weight sensitivity sweep (`0.7` down to `0.3`), and writes `fused_scores.json`.

### Layer 7 — Leaderboard & Frontend (`7 - Leaderboard/`, `frontend/`)
- `build_leaderboard.py`: Generates a self-contained dark/gold `leaderboard.html` with a `↻ REFRESH` button calling `POST /api/refresh`.
- `frontend/index.html`: 6-step Setup Studio SPA (`Welcome → Registry → Input → Pairs → Vote → Results`) featuring live `/api/*` integration, offline fallback data, in-browser ZIP unpacking (`DecompressionStream`), Three.js upload thumbnails, embedded `preview.html` voting iframe, live fusion controls, and pure-SVG analytics charts (podium, category-switchable leaderboard, radar, speed-vs-quality scatter, objective dimensions, pairwise win heatmap).

---

## 4. Run Lifecycle & State Transitions

The application separates **committed immutable demo data** from **mutable user session state**:

| State Artifact | Path | Tracked in Git? | Lifecycle |
| :--- | :--- | :---: | :--- |
| Demo Catalog | `benchmark/catalog.json` | Yes (Read-Only) | Permanent source of truth for Demo mode |
| Frozen Example Snapshot | `runs/example/*` | Yes (Read-Only) | Restorable via `POST /api/load-example` |
| Committed Demo Ballots | `5A - Subjective Pipeline/votes.json` | Yes (Read-Only at runtime) | Seed fallback only; never mutated by server |
| Live Session Ballots | `runs/session/votes.json` | No (gitignored) | Seeded on first run; mutated by `POST /api/vote` |
| Active Run Pointer | `runs/current.json` | No (gitignored) | Stores `{fingerprint, mode, updated}` |
| Archived Runs | `runs/archive_<UTC>/` | No (gitignored) | Snapshot created automatically before forking |
| Working Registry | `1 - Registry Layer/*.json` | No (gitignored) | Seeded from catalog; rewritten by `/api/registry` |
| Mesh & Metric Cache | `Cache Storage Layer/cache/` | No (gitignored) | Reused in `demo → demo`; wiped on `byom` fork |

### Forking Policy (`main.py:747-827`)
- **`demo → demo`:** Never forks and never wipes the Layer 5 cache, because catalog IDs (`M1..M7`) are fixed and subset selections remain aligned with cached metrics and ballots.
- **`byom → demo` or `byom → new model set`:** Archives the current run to `runs/archive_<ts>/`, clears derived scores and `runs/session/votes.json`, wipes `Cache Storage Layer/cache/`, and restarts BYOM model IDs from `M1`.
- **`byom → same model set` (metadata edit):** Preserves IDs, cache, votes, and scores.

---

## 5. External Dependencies & Integrations

| Integration | Purpose | Transport | Required? |
| :--- | :--- | :--- | :--- |
| `unpkg.com` (`three@0.160.0`) | Browser WebGL 3D rendering | HTTPS ESM CDN | Required for browser 3D views (unless vendored) |
| VLM Provider (OpenRouter / Google AI Studio / OpenAI-compatible) | Automated visual judging (`vlm_judge.py`) | HTTPS JSON via `urllib` | Optional (VLM/Hybrid CLI only) |
| `@gltf-transform/cli` (`npx`) | Offline texture-only WebP compression (`tools/pack_testcases.py`) | Local Node CLI | Developer maintenance only |

---

## 6. Key Architectural Decisions (Summary)

1. **Per-`(TC, model)` caching (`O(n·k)` vs `O(n²·k)`):** Decouples expensive mesh analysis and future BYOA generation from the quadratic number of pairwise comparisons.
2. **Server-side blind de-randomization:** Deterministic SHA-256 side swapping in `build_viewer_data.py` paired with server-side `_display_sides()` lookup prevents position bias while keeping the client UI blind.
3. **Read-only committed demo + gitignored session log:** Guarantees visitors clicking through the wizard never dirty the git checkout or corrupt the bundled 105-ballot benchmark.
4. **Non-compensatory geometric mean in 5B + multi-method MCDA in Layer 6:** Prevents broken geometry from being masked by high-resolution textures, while making fusion value judgments explicit and inspectable via sensitivity sweeps.

*(See `docs/DESIGN_DECISIONS.md` for full ADRs and trade-off analysis.)*
