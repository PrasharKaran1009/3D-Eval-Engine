# HTTP API Reference — 3D Model Evaluation Engine

The local HTTP server (`main.py::ViewerHandler`, served via `ThreadingHTTPServer` on `http://127.0.0.1:8000` by default) exposes a JSON REST API for the Setup Studio wizard (`frontend/index.html`), Blind Pair Viewer (`5A - Subjective Pipeline/preview.html`), and Standalone Leaderboard (`7 - Leaderboard/leaderboard.html`).

---

## General Conventions

- **Base URL:** `http://<HOST>:<PORT>` (default `http://127.0.0.1:8000`)
- **Content-Type:** `application/json; charset=utf-8` for all `/api/*` responses.
- **Caching:** All `/api/*`, `.html`, `.json`, and `/` responses include `Cache-Control: no-cache, no-store, must-revalidate`.
- **Authentication:** None (local single-operator trust model). Deploy behind an authenticating reverse proxy if exposed beyond localhost.
- **Body Size Limits:**
  - `POST /api/upload`: `100 MB` (`MAX_UPLOAD_BODY_BYTES`)
  - All other `POST /api/*` endpoints: `1 MB` (`MAX_JSON_BODY_BYTES`)

### Standard Error Response Format

All `/api/*` errors return JSON:

```json
{
  "ok": false,
  "error": "human-readable error message"
}
```

| HTTP Status | Meaning |
| :---: | :--- |
| `200` | Request succeeded |
| `400` | Invalid JSON body, missing/invalid parameters, validation failure, or failed Layer 2 gate |
| `403` | Static path blocked by allowlist (e.g. `.env`, `.git`, `.py`, `runs/`, `ksquare/`) |
| `404` | Unknown `/api/*` route or missing static asset |
| `413` | Request body exceeded size limit |
| `500` | Unexpected server error (returns generic `"internal server error"`; full traceback logged server-side) |

---

## GET Endpoints

### `GET /api/catalog`
Returns the frozen benchmark demo catalog (`benchmark/catalog.json`) and which test cases are available on disk (loose `.glb` folders or zipped archives).

**Response (`200`):**
```json
{
  "models": [
    { "id": "M1", "name": "Trellis 2", "vendor": "Microsoft", "credits": "78", "format": "glb", "match": { "all": ["trellis"] } }
  ],
  "test_cases": [
    { "id": "TC001", "subject": "Mecha Dragon", "description": "...", "reference_images": ["benchmark_assets/TC001/TC001_ref_row4.png"] }
  ],
  "available": ["TC001", "TC002", "TC003", "TC004", "TC005"]
}
```

---

### `GET /api/registry`
Returns the active working registry (`1 - Registry Layer/models.json`, `prompts.json`, `judge.json`), majority model source (`BYOM` | `BYOA`), and active wizard mode (`demo` | `byom`).

**Response (`200`):**
```json
{
  "path": "BYOM",
  "mode": "demo",
  "models": [ ... ],
  "benchmark": [
    { "id": "TC001", "subject": "Mecha Dragon", "description": "...", "reference_images": [...] }
  ],
  "judge": { "type": "hybrid", "provider": "GPT-5.5", "maxTokens": 1024 }
}
```

---

### `GET /api/validate`
Runs Layer 2 BYOM pre-flight validation (`2 - Input Layer/byom_validator.py::validate_byom()`) against `TEST CASES/`.

**Response (`200`):**
```json
{
  "ok": true,
  "root": ".../TEST CASES",
  "checks": [
    { "name": "Naming Convention OK  (TC<nnn>_<ModelName>.<fmt>)", "ok": true, "details": [] },
    { "name": "Supported Format", "ok": true, "details": [] },
    { "name": "No Duplicates", "ok": true, "details": [] },
    { "name": "Unregistered files (ignored — not part of this run)", "ok": true, "details": [], "advisory": true },
    { "name": "All Test Cases Present  (5 TC x 7 models)", "ok": true, "details": [] }
  ]
}
```

---

### `GET /api/pairs`
Returns the deterministic round-robin ($nC_2$) pair list for the active registry.

**Response (`200`):**
```json
{
  "ok": true,
  "n": 7,
  "total": 21,
  "pairs": [
    { "a": "M1", "b": "M2", "a_name": "Trellis 2", "b_name": "Tripo 3D-2.5" }
  ]
}
```

---

### `GET /api/results`
Aggregates `fused_scores.json`, `elos.json`, `objective_scores.json`, `models.json`, and `benchmark_assets/generation_log.json` for Setup Studio's Results dashboard. If score files do not exist yet (e.g. post-fork before voting), returns `pending: true` with empty arrays.

**Response (`200`):**
```json
{
  "models": [ ... ],
  "fused": [
    { "rank": 1, "model": "M6", "name": "Hunyuan 3D Pro", "fused": 1614.6, "sub": 1511.4, "obj": 63.7, "worst": 1407.0 }
  ],
  "param_elo": { "M6": { "prompt_alignment": 1407.0, "texture_material": 1524.0, "form_proportion": 1597.0, "mesh_integrity": 1499.0, "overall": 1602.0 } },
  "dims": { "M6": { "integrity": 48.9, "texturing": 85.6, "symmetry": 80.2, "efficiency": 15.9 } },
  "params": ["prompt_alignment", "texture_material", "form_proportion", "mesh_integrity", "overall"],
  "gen_seconds": { "M6": 215.2 },
  "weights": { "subjective": 0.6, "objective": 0.4 },
  "pairwise": { "overall": { "wins": { "M6": { "M1": 4.0 } } } }
}
```

---

### `GET /api/settings`
Returns the effective Layer 6 fusion settings (`6 - Fusion Layer/settings.py::load()`), deep-merged over defaults.

**Response (`200`):**
```json
{
  "fusion": { "subjective_weight": 0.6, "mcda_method": "SAW", "pareto_filter": false, "vikor_v": 0.5, "electre_veto": 0.35 },
  "parameter_weights": { "prompt_alignment": 0.3, "texture_material": 0.2, "form_proportion": 0.2, "mesh_integrity": 0.15, "overall": 0.15 },
  "hard_constraints": { "reject_non_manifold": false, "non_manifold_ratio_max": 0.05, "watertight_penalty": 0.85, "min_faces": 100 },
  "objective_weights": { "integrity": 0.5, "texturing": 0.35, "symmetry": 0.15, "efficiency": 0.0 }
}
```

---

## POST Endpoints

### `POST /api/registry`
Persists the wizard's model roster, benchmark test cases, and judge configuration to `1 - Registry Layer/`.

- In `mode: "demo"`, entries are copied verbatim from `benchmark/catalog.json` (preserving fixed IDs and cache alignment).
- In `mode: "byom"`, IDs are stable by model name; changing the model set triggers an automatic run fork (`runs/archive_<ts>/` + clean session votes + cache wipe).

**Request Body:**
```json
{
  "mode": "demo",
  "path": "BYOM",
  "models": [{ "name": "Trellis 2" }, { "name": "Tripo 3D-2.5" }],
  "benchmark": [{ "id": "TC001", "subject": "Mecha Dragon" }],
  "judge": { "type": "human", "provider": "GPT-5.5", "maxTokens": 1024 }
}
```

**Response (`200`):**
```json
{
  "ok": true,
  "mode": "demo",
  "path": "BYOM",
  "forked": false,
  "models": [{ "id": "M1", "name": "Trellis 2" }, { "id": "M2", "name": "Tripo 3D-2.5" }],
  "test_cases": ["TC001"]
}
```

---

### `POST /api/upload`
Stores one base64-encoded 3D mesh atomically at `TEST CASES/<TC> GLB/<TC>_<model_name>.<ext>`.

**Request Body:**
```json
{
  "tc": "TC001",
  "model_name": "MyModel",
  "ext": "glb",
  "content_b64": "<base64 bytes>"
}
```

**Validation Rules:**
- `tc` must match `^TC\d{3}$`.
- `model_name` must be 1–120 chars with no `..`, path separators, control chars, or Windows-invalid filename chars (`<>:"/\|?*`).
- `ext` must be one of `glb`, `gltf`, `obj`, `fbx`.
- `content_b64` must be valid, non-empty base64.

**Response (`200`):**
```json
{
  "ok": true,
  "path": "TEST CASES/TC001 GLB/TC001_MyModel.glb",
  "bytes": 1048576,
  "replaced": false
}
```

---

### `POST /api/schedule`
Unpacks any zipped selected test cases, executes Layers `2 → 3 → 4 → Cache → 5B`, and rebuilds `5A - Subjective Pipeline/viewer_data.json`.

**Request Body (all fields optional):**
```json
{
  "limit": null,
  "force": false,
  "validate": true
}
```

**Response (`200`):**
```json
{
  "ok": true,
  "matchups": 105,
  "ready": 105,
  "viewer_entries": 105,
  "packs": { "extracted": [], "present": ["TC001"], "missing": [] }
}
```

---

### `POST /api/vote`
Records or replaces (upserts) a blind pairwise ballot in `runs/session/votes.json`, de-randomizing displayed sides `A`/`B` back to real model IDs via `viewer_data.json`.

**Request Body:**
```json
{
  "matchup_id": 0,
  "voter": "human",
  "ballots": {
    "prompt_alignment": "A",
    "texture_material": "B",
    "form_proportion": "tie",
    "mesh_integrity": "A",
    "overall": "A"
  }
}
```

**Validation Rules:**
- `ballots` must be a non-empty object using only axes in `{prompt_alignment, texture_material, form_proportion, mesh_integrity, overall}` and values in `{A, B, tie}`.
- `voter` must be a non-empty string (max 120 chars; defaults to `"anon"`).

**Response (`200`):**
```json
{
  "ok": true,
  "total_votes": 105,
  "replaced": true
}
```

---

### `POST /api/refresh`
Recomputes scores from `runs/session/votes.json` by running `hybrid.py` → `aggregate.py` → `score.py` → `fuse.py` → `build_leaderboard.py`. If the session has 0 votes, returns `pending: true` without running Bradley-Terry on an empty matrix.

**Response (`200`):**
```json
{ "ok": true, "votes": 105 }
```
*(or `{ "ok": true, "pending": true, "votes": 0, "detail": "no ballots in this session yet — vote first" }`)*

---

### `POST /api/settings`
Merges a partial settings patch into `6 - Fusion Layer/settings.json`, validates all ranges/methods, and persists atomically.

**Request Body (partial patch):**
```json
{
  "fusion": {
    "mcda_method": "TOPSIS",
    "subjective_weight": 0.65,
    "pareto_filter": true
  }
}
```

**Response (`200`):** Full validated settings object (same schema as `GET /api/settings`).

---

### `POST /api/load-example`
Restores the frozen 105-ballot showcase from `runs/example/` into the live working files (writing ballots to `runs/session/votes.json` without touching committed `5A - Subjective Pipeline/votes.json`) and rebuilds `viewer_data.json`.

**Response (`200`):**
```json
{ "ok": true, "restored": "example", "mode": "demo" }
```

---

### `POST /api/reset-benchmark`
Restores `1 - Registry Layer/models.json` and `prompts.json` to the full 7×5 `benchmark/catalog.json` roster without wiping votes, scores, or the Layer 5 mesh cache.

**Response (`200`):**
```json
{ "ok": true, "mode": "demo", "models": 7, "test_cases": 5 }
```

---

## Static Asset Access Policy

Static `GET` requests are restricted to an explicit allowlist (`main.py::_is_allowed_static_path`):

- **Allowed:** `/`, `/index.html`, `/frontend/*`, `/5A - Subjective Pipeline/{preview.html,viewer_data.json,renders/*}`, `/7 - Leaderboard/leaderboard.html`, `/Cache Storage Layer/cache/*`, `/TEST CASES/*`, `/benchmark_assets/*`, `/docs/*`.
- **Blocked (`403`):** Any dotfile/dotdir (`.env*`, `.git`, `.gemini`), Python files (`.py`, `.pyc`), private key extensions (`.key`, `.pem`), traversal (`..`), and internal directories (`runs/`, `ksquare/`, `tests/`, `tools/`, `archive/`).
