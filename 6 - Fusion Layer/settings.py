"""
Global Settings (updated.png · Registry Layer "Global Settings" panel)
======================================================================

One place for the value judgments the pipeline makes: fusion weights, the MCDA
method, hard-constraint thresholds, and the Pareto toggle. The diagram shows
these as user-configurable, so they live in a JSON file (settings.json) the
wizard can GET/PATCH — not as constants buried in fuse.py.

`load()` merges the on-disk file over DEFAULTS, so a partial settings.json (or
none at all) still yields a complete, valid config. That keeps older runs and a
fresh clone working without a migration step.
"""

from __future__ import annotations

import json
import os
import tempfile
import threading

HERE = os.path.dirname(os.path.abspath(__file__))
SETTINGS_PATH = os.path.join(HERE, "settings.json")
VALID_MCDA_METHODS = {"SAW", "TOPSIS", "PROMETHEE", "VIKOR", "ELECTRE"}

_SETTINGS_LOCK = threading.RLock()

# The neutral, documented baseline. Every field the fusion layer reads has a
# default here, so `load()` can never return a half-populated config.
DEFAULTS = {
    "fusion": {
        # subjective vs objective split; objective = 1 - subjective
        "subjective_weight": 0.60,
        # which aggregator turns the 2 criteria into one score
        "mcda_method": "SAW",          # SAW | TOPSIS | PROMETHEE | VIKOR | ELECTRE
        "pareto_filter": False,         # screen out dominated models before ranking
        "vikor_v": 0.5,                 # VIKOR strategy weight (0.5 = consensus)
        "electre_veto": 0.35,           # ELECTRE veto threshold on z-score gap
    },
    # weights INSIDE the subjective core (the 5 voted axes)
    "parameter_weights": {
        "prompt_alignment": 0.30,
        "texture_material": 0.20,
        "form_proportion": 0.20,
        "mesh_integrity": 0.15,
        "overall": 0.15,
    },
    # Step-1 hard constraints from the diagram. A model failing a REJECT rule is
    # ranked last (never silently dropped — a leaderboard must list everyone);
    # a PENALTY multiplies its objective score.
    "hard_constraints": {
        "reject_non_manifold": False,       # reject if non-manifold ratio > threshold
        "non_manifold_ratio_max": 0.05,
        "watertight_penalty": 0.85,          # x objective score if not watertight
        "min_faces": 100,                    # reject degenerate meshes below this
    },
    # objective-core dimension weights (mirror of 6B; surfaced for the wizard)
    "objective_weights": {
        "integrity": 0.50, "texturing": 0.35, "symmetry": 0.15, "efficiency": 0.0,
    },
}


def _merge(base: dict, over: dict) -> dict:
    out = dict(base)
    for k, v in (over or {}).items():
        out[k] = _merge(base[k], v) if isinstance(v, dict) and isinstance(base.get(k), dict) else v
    return out


def _as_float(value, field: str, lo: float | None = None, hi: float | None = None) -> float:
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        raise ValueError(f"{field} must be a number, got {value!r}")
    val = float(value)
    if lo is not None and val < lo:
        raise ValueError(f"{field} must be >= {lo}, got {val}")
    if hi is not None and val > hi:
        raise ValueError(f"{field} must be <= {hi}, got {val}")
    return val


def validate(cfg: dict) -> dict:
    """Validate and normalize a merged settings dictionary before persistence."""
    if not isinstance(cfg, dict):
        raise ValueError("settings payload must be a JSON object")

    fusion = cfg.get("fusion")
    if not isinstance(fusion, dict):
        raise ValueError("settings.fusion must be an object")
    method = str(fusion.get("mcda_method", "SAW")).strip().upper()
    if method not in VALID_MCDA_METHODS:
        raise ValueError(
            f"unknown mcda_method {method!r}; choose from {sorted(VALID_MCDA_METHODS)}"
        )
    fusion["mcda_method"] = method
    fusion["subjective_weight"] = _as_float(
        fusion.get("subjective_weight"), "fusion.subjective_weight", 0.0, 1.0
    )
    fusion["vikor_v"] = _as_float(fusion.get("vikor_v"), "fusion.vikor_v", 0.0, 1.0)
    fusion["electre_veto"] = _as_float(
        fusion.get("electre_veto"), "fusion.electre_veto", 0.0, 1.0
    )
    fusion["pareto_filter"] = bool(fusion.get("pareto_filter", False))

    hc = cfg.get("hard_constraints")
    if not isinstance(hc, dict):
        raise ValueError("settings.hard_constraints must be an object")
    hc["reject_non_manifold"] = bool(hc.get("reject_non_manifold", False))
    hc["non_manifold_ratio_max"] = _as_float(
        hc.get("non_manifold_ratio_max"), "hard_constraints.non_manifold_ratio_max", 0.0, 1.0
    )
    hc["watertight_penalty"] = _as_float(
        hc.get("watertight_penalty"), "hard_constraints.watertight_penalty", 0.01, 1.0
    )
    min_faces = hc.get("min_faces")
    if isinstance(min_faces, bool) or not isinstance(min_faces, (int, float)) or min_faces < 0:
        raise ValueError(f"hard_constraints.min_faces must be >= 0, got {min_faces!r}")
    hc["min_faces"] = int(min_faces)

    for section in ("parameter_weights", "objective_weights"):
        weights = cfg.get(section)
        if not isinstance(weights, dict):
            raise ValueError(f"settings.{section} must be an object")
        for k, v in list(weights.items()):
            weights[k] = _as_float(v, f"{section}.{k}", 0.0, 100.0)
        if sum(weights.values()) <= 0:
            raise ValueError(f"settings.{section} must have a positive sum")

    return cfg


def load(path: str = SETTINGS_PATH) -> dict:
    """Full settings = DEFAULTS deep-merged with settings.json (if present)."""
    with _SETTINGS_LOCK:
        if os.path.exists(path):
            with open(path, encoding="utf-8") as f:
                return _merge(DEFAULTS, json.load(f))
        return json.loads(json.dumps(DEFAULTS))   # deep copy


def save(patch: dict, path: str = SETTINGS_PATH) -> dict:
    """Merge a partial patch into the current settings, validate, and atomically persist."""
    if patch is not None and not isinstance(patch, dict):
        raise ValueError("settings patch must be a JSON object")
    with _SETTINGS_LOCK:
        current = load(path)
        merged = validate(_merge(current, patch or {}))
        parent = os.path.dirname(os.path.abspath(path))
        os.makedirs(parent, exist_ok=True)
        fd, tmp = tempfile.mkstemp(prefix=".settings_", suffix=".tmp", dir=parent)
        try:
            with os.fdopen(fd, "w", encoding="utf-8") as f:
                json.dump(merged, f, indent=2)
            os.replace(tmp, path)
        except Exception:
            if os.path.exists(tmp):
                os.remove(tmp)
            raise
        return merged


if __name__ == "__main__":
    print(json.dumps(load(), indent=2))
