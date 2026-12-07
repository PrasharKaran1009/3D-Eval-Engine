"""
Expanded unit & integration tests for security boundaries, API contracts,
validation, hybrid resolution, fusion helpers, and XSS protection.

Run:  python -m pytest tests/ -v
"""

from __future__ import annotations

import base64
import json
import os
import sys
import threading
import urllib.error
import urllib.request
from functools import partial
from http.server import ThreadingHTTPServer

import pytest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if ROOT not in sys.path:
    sys.path.insert(0, ROOT)
for _layer in (
    "2 - Input Layer",
    "3 - Round Robin Pair Generator",
    "4 - Generation Prep Scheduler",
    "5A - Subjective Pipeline",
    "5B - Objective Pipeline",
    "6 - Fusion Layer",
    "7 - Leaderboard",
):
    _p = os.path.join(ROOT, _layer)
    if _p not in sys.path:
        sys.path.insert(0, _p)


# --------------------------------------------------------------------------- #
#  1. Static file allowlist & secret protection (main.py)                      #
# --------------------------------------------------------------------------- #
@pytest.mark.parametrize(
    "path",
    [
        "/",
        "/index.html",
        "/frontend/index.html",
        "/frontend/index.html?t=123",
        "/5A - Subjective Pipeline/preview.html",
        "/5A%20-%20Subjective%20Pipeline/viewer_data.json",
        "/5A - Subjective Pipeline/renders/0/A_textured.png",
        "/7 - Leaderboard/leaderboard.html",
        "/Cache Storage Layer/cache/TC001/M1/model.glb",
        "/TEST CASES/TC001 GLB/TC001_Trellis 2.glb",
        "/benchmark_assets/TC001/TC001_ref_row4.png",
        "/docs/index.html",
        "/docs/data/results.json",
    ],
)
def test_static_allowlist_permits_valid_assets(path):
    import main

    assert main._is_allowed_static_path(path) is True


@pytest.mark.parametrize(
    "path",
    [
        "/.env",
        "/.env.example",
        "/.git/config",
        "/.gitignore",
        "/main.py",
        "/Cache Storage Layer/cache.py",
        "/Cache Storage Layer/metrics_extractor.py",
        "/5A - Subjective Pipeline/vlm_judge.py",
        "/5A - Subjective Pipeline/votes.json",
        "/7 - Leaderboard/build_leaderboard.py",
        "/runs/session/votes.json",
        "/ksquare/KSQUARE.md",
        "/tests/test_pipeline.py",
        "/frontend/../.env",
        "/frontend/%2e%2e/.env",
        "/frontend/secret.key",
        "/frontend/cert.pem",
        "/frontend/bad\x00.html",
    ],
)
def test_static_allowlist_blocks_secrets_and_source(path):
    import main

    assert main._is_allowed_static_path(path) is False


# --------------------------------------------------------------------------- #
#  2. Upload validation & atomic writes (main.save_upload)                     #
# --------------------------------------------------------------------------- #
def test_save_upload_atomic_and_replaced_flag(tmp_path, monkeypatch):
    import main

    monkeypatch.setattr(main, "TESTCASES_DIR", str(tmp_path))
    res1 = main.save_upload("tc001", "My Model", "glb", b"glTF1234")
    assert res1["ok"] is True
    assert res1["replaced"] is False
    assert res1["bytes"] == 8

    res2 = main.save_upload("TC001", "My Model", ".GLB", b"glTF567890")
    assert res2["ok"] is True
    assert res2["replaced"] is True
    assert res2["bytes"] == 10
    saved = tmp_path / "TC001 GLB" / "TC001_My Model.glb"
    assert saved.read_bytes() == b"glTF567890"


@pytest.mark.parametrize(
    "tc,name,ext,blob",
    [
        ("BAD", "ModelA", "glb", b"x"),
        ("TC001", "../escape", "glb", b"x"),
        ("TC001", "bad/name", "glb", b"x"),
        ("TC001", "bad\\name", "glb", b"x"),
        ("TC001", "bad:name", "glb", b"x"),
        ("TC001", "ModelA", "exe", b"x"),
        ("TC001", "ModelA", "glb", b""),
    ],
)
def test_save_upload_rejects_unsafe_inputs(tmp_path, monkeypatch, tc, name, ext, blob):
    import main

    monkeypatch.setattr(main, "TESTCASES_DIR", str(tmp_path))
    with pytest.raises(ValueError):
        main.save_upload(tc, name, ext, blob)


# --------------------------------------------------------------------------- #
#  3. Vote de-randomization, upsert, and schema validation (main.record_vote)  #
# --------------------------------------------------------------------------- #
def test_record_vote_derandomizes_and_upserts(tmp_path, monkeypatch):
    import main

    viewer_data = tmp_path / "viewer_data.json"
    viewer_data.write_text(
        json.dumps(
            {
                "matchups": [
                    {
                        "matchup_id": 7,
                        "prompt_id": "TC001",
                        "_a_model": "M5",
                        "_b_model": "M2",
                    }
                ]
            }
        ),
        encoding="utf-8",
    )
    session_dir = tmp_path / "session"
    session_votes = session_dir / "votes.json"
    example_dir = tmp_path / "example_empty"

    monkeypatch.setattr(main, "VIEWER_DATA_PATH", str(viewer_data))
    monkeypatch.setattr(main, "SESSION_DIR", str(session_dir))
    monkeypatch.setattr(main, "SESSION_VOTES_PATH", str(session_votes))
    monkeypatch.setattr(main, "EXAMPLE_DIR", str(example_dir))
    monkeypatch.setattr(main, "VOTES_PATH", str(tmp_path / "no_committed_votes.json"))

    r1 = main.record_vote(
        {"matchup_id": 7, "voter": "human", "ballots": {"overall": "A"}}
    )
    assert r1 == {"ok": True, "total_votes": 1, "replaced": False}

    # Same (matchup_id, voter) replaces instead of appending
    r2 = main.record_vote(
        {"matchup_id": 7, "voter": "human", "ballots": {"overall": "B"}}
    )
    assert r2 == {"ok": True, "total_votes": 1, "replaced": True}

    # Distinct voter adds a second ballot
    r3 = main.record_vote(
        {"matchup_id": 7, "voter": "vlm:gemini", "ballots": {"overall": "tie"}}
    )
    assert r3 == {"ok": True, "total_votes": 2, "replaced": False}

    saved = json.loads(session_votes.read_text(encoding="utf-8"))
    assert saved[0]["model_a"] == "M5" and saved[0]["model_b"] == "M2"
    assert saved[0]["ballots"] == {"overall": "B"}


@pytest.mark.parametrize(
    "bad_payload",
    [
        "not-a-dict",
        {"voter": "human", "ballots": {"overall": "A"}},
        {"matchup_id": 0, "ballots": {}},
        {"matchup_id": 0, "ballots": {"bogus_axis": "A"}},
        {"matchup_id": 0, "ballots": {"overall": "C"}},
        {"matchup_id": 0, "voter": "   ", "ballots": {"overall": "A"}},
    ],
)
def test_record_vote_rejects_invalid_payloads(bad_payload):
    import main

    with pytest.raises(ValueError):
        main.record_vote(bad_payload)


# --------------------------------------------------------------------------- #
#  4. Live HTTP Server integration test (security + JSON API contracts)        #
# --------------------------------------------------------------------------- #
def test_http_server_security_and_api_contracts():
    import main

    handler = partial(main.ViewerHandler, directory=ROOT)
    server = ThreadingHTTPServer(("127.0.0.1", 0), handler)
    port = server.server_address[1]
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()

    def request(method: str, path: str, body: bytes | None = None):
        url = f"http://127.0.0.1:{port}{path}"
        headers = {"Content-Type": "application/json"} if body is not None else {}
        req = urllib.request.Request(url, data=body, method=method, headers=headers)
        try:
            with urllib.request.urlopen(req, timeout=5) as resp:
                return resp.status, resp.headers.get("Content-Type", ""), resp.read()
        except urllib.error.HTTPError as err:
            return err.code, err.headers.get("Content-Type", ""), err.read()

    try:
        # Security: blocked secrets & source files return 403 JSON
        status, ctype, raw = request("GET", "/.env")
        assert status == 403
        assert "application/json" in ctype
        assert json.loads(raw)["ok"] is False

        status, _, _ = request("GET", "/main.py")
        assert status == 403

        # Unknown API route -> 404 JSON
        status, ctype, raw = request("GET", "/api/does-not-exist")
        assert status == 404
        assert "application/json" in ctype
        assert json.loads(raw)["ok"] is False

        # Live read endpoints
        status, _, raw = request("GET", "/api/catalog")
        assert status == 200
        cat = json.loads(raw)
        assert len(cat["models"]) == 7
        assert len(cat["test_cases"]) == 5

        status, _, raw = request("GET", "/api/validate")
        assert status == 200
        assert json.loads(raw)["ok"] is True

        # Validation errors return 400 JSON
        status, ctype, raw = request("POST", "/api/vote", b"{not valid json")
        assert status == 400
        assert "application/json" in ctype
        assert json.loads(raw)["ok"] is False

        status, _, raw = request(
            "POST",
            "/api/upload",
            json.dumps(
                {
                    "tc": "TC001",
                    "model_name": "../evil",
                    "ext": "glb",
                    "content_b64": base64.b64encode(b"abc").decode(),
                }
            ).encode(),
        )
        assert status == 400
        assert json.loads(raw)["ok"] is False

        status, _, raw = request(
            "POST",
            "/api/settings",
            json.dumps({"fusion": {"mcda_method": "INVALID"}}).encode(),
        )
        assert status == 400
        assert json.loads(raw)["ok"] is False
    finally:
        server.shutdown()
        server.server_close()


# --------------------------------------------------------------------------- #
#  5. Layer-level tests (Settings, L2, L3, L4, 5A Hybrid/VLM, L6, L7 XSS)     #
# --------------------------------------------------------------------------- #
def test_settings_validation_and_atomic_save(tmp_path):
    import settings

    p = str(tmp_path / "settings.json")
    saved = settings.save(
        {"fusion": {"mcda_method": "topsis", "subjective_weight": 0.75, "pareto_filter": True}},
        path=p,
    )
    assert saved["fusion"]["mcda_method"] == "TOPSIS"
    assert saved["fusion"]["subjective_weight"] == 0.75
    assert saved["fusion"]["pareto_filter"] is True
    assert settings.load(path=p)["fusion"]["mcda_method"] == "TOPSIS"

    with pytest.raises(ValueError):
        settings.save({"fusion": {"subjective_weight": 1.5}}, path=p)
    with pytest.raises(ValueError):
        settings.save({"fusion": {"mcda_method": "UNKNOWN"}}, path=p)


def test_pair_generator_and_asset_indexer():
    import asset_indexer
    import pair_generator

    pairs = pair_generator.generate_pairs(["M1", "M2", "M3", "M4"])
    assert len(pairs) == pair_generator.expected_pair_count(4) == 6
    with pytest.raises(ValueError):
        pair_generator.generate_pairs(["M1"])

    rules = {
        "M4": {"all": ["rodin"], "none": ["2.5"]},
        "M5": {"all": ["rodin", "2.5"]},
    }
    assert asset_indexer.match_model("TC001_Hyper 3D Rodin 2.glb", rules) == "M4"
    assert asset_indexer.match_model("TC001_Hyper Rodin 2.5.glb", rules) == "M5"
    assert asset_indexer.match_model("TC001_Unrelated.glb", rules) is None
    assert asset_indexer.tc_id_from_folder("TC003 GLB") == "TC003"
    assert asset_indexer.tc_id_from_folder("notes") is None


def test_hybrid_resolution_rules():
    import hybrid

    records = [
        {"matchup_id": 0, "prompt_id": "TC001", "model_a": "M1", "model_b": "M2",
         "voter": "vlm:gemini", "ballots": {"overall": "A"}, "ts": "2026-01-01T00:00:00Z"},
        {"matchup_id": 0, "prompt_id": "TC001", "model_a": "M1", "model_b": "M2",
         "voter": "human", "ballots": {"overall": "B"}, "ts": "2026-01-01T00:05:00Z"},
        {"matchup_id": 1, "prompt_id": "TC001", "model_a": "M1", "model_b": "M3",
         "voter": "vlm:gemini", "ballots": {"overall": "A"}, "ts": "2026-01-01T00:00:00Z"},
        {"matchup_id": 2, "prompt_id": "TC001", "model_a": "M2", "model_b": "M3",
         "voter": "human", "ballots": {"overall": "tie"}, "ts": "2026-01-01T00:01:00Z"},
    ]
    final, summary = hybrid.resolve(records)
    assert summary == {"total": 3, "human_override": 1, "human_only": 1, "vlm_only": 1}
    by_id = {r["matchup_id"]: r for r in final}
    assert by_id[0]["decided_by"] == "human-override" and by_id[0]["ballots"]["overall"] == "B"
    assert by_id[1]["decided_by"] == "vlm"
    assert by_id[2]["decided_by"] == "human"


def test_vlm_judge_parsing_and_provider_detection():
    import vlm_judge

    assert vlm_judge.is_native_gemini("https://generativelanguage.googleapis.com/v1beta") is True
    assert vlm_judge.is_native_gemini("https://generativelanguage.googleapis.com/v1beta/openai") is False
    assert vlm_judge.is_native_gemini("https://openrouter.ai/api/v1") is False

    fenced = '```json\n{"prompt_alignment":"A","texture_material":"B","form_proportion":"tie","mesh_integrity":"A","overall":"A"}\n```'
    ballot = vlm_judge.parse_ballot(fenced)
    assert ballot["overall"] == "A" and ballot["form_proportion"] == "tie"

    with pytest.raises(ValueError):
        vlm_judge.parse_ballot('{"overall": "A"}')


def test_fuse_helpers_and_leaderboard_xss_escaping(tmp_path, monkeypatch):
    import build_leaderboard
    import fuse

    z = fuse.zscores({"M1": 10.0, "M2": 10.0})
    assert z == {"M1": 0.0, "M2": 0.0}

    fused_p = tmp_path / "fused_scores.json"
    obj_p = tmp_path / "objective_scores.json"
    reg_p = tmp_path / "models.json"

    fused_p.write_text(
        json.dumps(
            {
                "leaderboard": [
                    {"rank": 1, "model": "M1", "fused_score": 1450.0},
                ]
            }
        ),
        encoding="utf-8",
    )
    obj_p.write_text(
        json.dumps(
            {
                "by_test_case": {
                    "TC001": {
                        "M1": {"dimensions": {"integrity": 80.0, "texturing": 90.0}}
                    }
                }
            }
        ),
        encoding="utf-8",
    )
    reg_p.write_text(
        json.dumps(
            {
                "models": [
                    {
                        "id": "M1",
                        "name": '<script>alert("xss")</script>',
                        "metadata": {"vendor": "<b>Evil</b>", "credits": "10<"},
                    }
                ]
            }
        ),
        encoding="utf-8",
    )

    monkeypatch.setattr(build_leaderboard, "FUSED", str(fused_p))
    monkeypatch.setattr(build_leaderboard, "OBJ", str(obj_p))
    monkeypatch.setattr(build_leaderboard, "REGISTRY", str(reg_p))

    rendered = build_leaderboard.build()
    assert '<script>alert("xss")</script>' not in rendered
    assert "&lt;script&gt;alert(&quot;xss&quot;)&lt;/script&gt;" in rendered
    assert "&lt;B&gt;EVIL&lt;/B&gt;" in rendered
    assert "10&lt;" in rendered


def test_byom_validator_passes_bundled_repo():
    import byom_validator

    report = byom_validator.validate_byom()
    assert report["ok"] is True
