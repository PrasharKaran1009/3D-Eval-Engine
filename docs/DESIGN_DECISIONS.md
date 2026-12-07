# Architecture & Engineering Design Decisions (ADRs)

This document records the core technical decisions observed in the codebase and introduced during engineering hardening, along with their rationale and trade-offs.

---

## ADR-001: Per-`(Test Case, Model)` Caching (`O(n·k)` vs `O(n²·k)`)
- **Context:** Round-robin pairwise evaluation generates $\binom{n}{2} \times k$ matchups (e.g., $21 \times 5 = 105$). Extracting 3D geometry metrics (`trimesh` + `pymeshlab` + `scipy` KD-tree) or calling future 3D generation APIs per matchup would repeat identical work $n-1$ times per model.
- **Decision:** Key the cache strictly by `Cache Storage Layer/cache/{prompt_id}/{model_id}/` containing `model.glb`, `metrics.json`, and `metadata.json`.
- **Consequences:** Extraction work scales linearly with $n \cdot k$ (35 meshes instead of 105 pairs). Cache invalidation is handled cleanly via `--force` or automatic wipe on BYOM model-set fork.

---

## ADR-002: Deterministic SHA-256 Blind A/B Side Randomization
- **Context:** Layer 3 emits pairs in canonical order (`M1` vs `M2`), which would place lower-ID models consistently on Panel A and introduce systematic left/right judge bias.
- **Decision:** `5A - Subjective Pipeline/build_viewer_data.py::side_swapped()` hashes `SWAP_SEED|matchup_id|model_a|model_b` with SHA-256 to flip Panel A/B deterministically, recording the displayed mapping (`_a_model`, `_b_model`) in `viewer_data.json` while omitting model names. `main.record_vote()` de-randomizes submitted ballots server-side using `viewer_data.json`.
- **Consequences:** Position bias is neutralized across matchups while remaining reproducible across restarts and process reloads.

---

## ADR-003: Committed Read-Only Demo vs. Gitignored Live Session State
- **Context:** Visitors exploring the Setup Studio wizard or voting in `preview.html` previously risked mutating committed `5A - Subjective Pipeline/votes.json` and `1 - Registry Layer/models.json`, dirtying git status and corrupting the bundled 105-ballot showcase.
- **Decision:** Keep `benchmark/catalog.json`, `runs/example/`, and `5A - Subjective Pipeline/votes.json` immutable at runtime. Route all live votes to gitignored `runs/session/votes.json` and treat `1 - Registry Layer/*.json` as generated working state reseeded from `catalog.json` when absent.
- **Consequences:** The demo is always restorable via `POST /api/load-example`, and normal UI interaction leaves `git status` clean.

---

## ADR-004: Non-Compensatory Objective Composite (Geometric Mean) + Selectable MCDA Fusion
- **Context:** A generative 3D mesh with severe topological defects (holes, non-manifold edges, shattered components) can still look acceptable in a single textured screenshot. An arithmetic average would allow a high texture score to mask broken geometry.
- **Decision:** Layer 5B (`score.py`) rank-normalizes metrics to `[1.0, 100.0]` (floor `1.0` prevents $\log(0)$) and aggregates dimensions via a weighted geometric mean (`integrity: 0.50`, `texturing: 0.35`, `symmetry: 0.15`, `efficiency: 0.0` report-only). Layer 6 (`fuse.py`) exposes hard constraints, optional Pareto flags, five MCDA methods (`SAW`, `TOPSIS`, `PROMETHEE`, `VIKOR`, `ELECTRE`), and a 5-point sensitivity sweep.
- **Consequences:** Catastrophic geometry failures drag down the objective composite, and fusion weight sensitivity is transparent rather than hidden behind a single hardcoded formula.

---

## ADR-005: Preserving Space-Prefixed Layer Directories for Backward Compatibility
- **Context:** Directories such as `1 - Registry Layer/`, `5A - Subjective Pipeline/`, `7 - Leaderboard/`, and `Cache Storage Layer/` use spaces and numeric prefixes, requiring `sys.path.insert()` in Python modules.
- **Decision:** Preserve the existing top-level directory layout rather than renaming folders unilaterally during audit hardening.
- **Rationale:** Changing directory names breaks HTTP routes (`/5A - Subjective Pipeline/preview.html`, `/7 - Leaderboard/leaderboard.html`, `/Cache Storage Layer/cache/...`), `.gitignore` rules, `Dockerfile`, CLI scripts, and user bookmarks. Any package restructuring should be an explicitly approved, dedicated migration.

---

## ADR-006: Strict Static File Allowlist in `ViewerHandler`
- **Context:** `ViewerHandler` subclasses Python's `SimpleHTTPRequestHandler` rooted at the repository directory, which previously allowed arbitrary reads of `/.env` (containing `VLM_API_KEY`), `/.git/*`, `runs/`, and Python source files.
- **Decision:** Enforce `_is_allowed_static_path()` before delegating to `SimpleHTTPRequestHandler.do_GET()`, permitting only explicit UI/asset paths and denying dotfiles, `.py`/`.key`/`.pem` files, traversal sequences, and internal directories with HTTP `403`.
- **Consequences:** Eliminates secret and source-code disclosure over HTTP without breaking any UI, mesh, reference image, or static demo route.

---

## ADR-007: Lazy-Loading Geometry Extraction Dependencies (`cache.py`)
- **Context:** `main.py` previously imported `cache` (which imports `trimesh` and `pymeshlab`) unconditionally at module load time, preventing `main.py --viewer-only` and unit tests from running in environments without native 3D libraries installed.
- **Decision:** Load `cache` lazily via `_get_cache_module()` inside `run_pipeline()`, raising an actionable `RuntimeError` only when extraction is actually executed.
- **Consequences:** Decouples UI serving, voting, fusion, and test execution from native geometry binary availability.

---

## ADR-008: Thread-Safe Atomic JSON Persistence & Unique Temp PLY Bridge
- **Context:** `main.py` uses `ThreadingHTTPServer`, allowing concurrent HTTP requests to read/modify/write shared JSON files (`votes.json`, `models.json`, `settings.json`, `current.json`) and invoke `metrics_extractor._pymeshlab_metrics()` simultaneously.
- **Decision:** Guard state mutations with `threading.RLock`, write JSON via temp-file + `os.replace()` (`_write_json_atomic` / `settings.save`), and generate per-call temporary `.ply` files with `tempfile.mkstemp()`.
- **Consequences:** Eliminates concurrent write corruption and temp-file race crashes at the current single-process deployment scale without adding an external database.
