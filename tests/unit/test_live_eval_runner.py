"""Unit tests for C68 Authoritative Live Evaluation Runner (0 live LLM calls)."""
from __future__ import annotations

import json
import sys
from pathlib import Path

import pytest

REPO_ROOT = Path(__file__).resolve().parents[2]
if str(REPO_ROOT / "scripts") not in sys.path:
    sys.path.insert(0, str(REPO_ROOT / "scripts"))

import run_live_eval_waves as runner  # noqa: E402


def test_authoritative_datasets_exact_counts_and_fail_closed(tmp_path: Path):
    w1 = runner.load_authoritative_wave_items("wave1_chat")
    w2 = runner.load_authoritative_wave_items("wave2_quiz")
    w3 = runner.load_authoritative_wave_items("wave3_roadmap")

    assert len(w1) == 20
    assert w1[0]["item_id"] == "HO4-01"
    assert w1[-1]["item_id"] == "HO4-20"
    assert len(w2) == 10  # 8 topics + 2 transferred probes
    assert len(w3) == 2   # RM_02, RM_03

    # Missing authoritative dataset MUST fail-closed (no synthetic fallback!)
    with pytest.raises(FileNotFoundError):
        runner.load_authoritative_wave_items("wave1_chat", ho20_path=tmp_path / "missing.jsonl")
    with pytest.raises(FileNotFoundError):
        runner.load_authoritative_wave_items("wave2_quiz", manifest_path=tmp_path / "missing.json")


def test_live_mode_blocked_without_explicit_approval(tmp_path: Path, monkeypatch):
    monkeypatch.delenv("LIVE_EVAL_APPROVED", raising=False)
    with pytest.raises(runner.LiveApprovalRequiredError):
        runner.run_waves(waves=["wave3_roadmap"], output_dir=tmp_path, dry_run=False)


def test_dry_run_full_32_cases_quota_stop_resume_and_non_destructive_export(tmp_path: Path):
    # 1. Quota-stopped partial run (max_calls=5)
    seen: list[str] = []

    def _counting_mock(item: dict) -> dict:
        seen.append(item["item_id"])
        return {
            "provider_attempts": 1,
            "retry_attempts": 0,
            "prompt_tokens": 1500,
            "completion_tokens": 500,
            "output_preview": f"mock:{item['item_id']}",
            "generation_mode": "dry_run_mock",
            "live_llm_calls": 0,
        }

    r1 = runner.run_waves(
        waves=["wave1_chat", "wave2_quiz", "wave3_roadmap"],
        output_dir=tmp_path,
        dry_run=True,
        max_calls=5,
        max_tokens=200_000,
        executor=_counting_mock,
    )
    assert r1["quota_stopped"] is True
    assert r1["newly_processed"] == 5
    assert r1["api_attempts"] == 5
    assert r1["cumulative_actual_tokens"] == 10_000
    assert r1["live_llm_calls"] == 0

    # 2. Resume with higher budget -> continues from item 6, preserves counters & prior review rows!
    r2 = runner.run_waves(
        waves=["wave1_chat", "wave2_quiz", "wave3_roadmap"],
        output_dir=tmp_path,
        dry_run=True,
        max_calls=40,
        max_tokens=200_000,
        executor=_counting_mock,
    )
    assert r2["quota_stopped"] is False
    assert r2["newly_processed"] == 27  # 32 total - 5 already completed
    assert r2["total_completed"] == 32
    assert r2["api_attempts"] == 32     # Persistent cumulative counter (5 + 27)!
    assert r2["cumulative_actual_tokens"] == 64_000
    assert len(seen) == 32
    assert len(set(seen)) == 32         # ZERO duplicate executions!

    # Review export preserves all 32 items and marks them MOCKED_NOT_LIVE (never live PASS)
    export = json.loads((tmp_path / "human_review_export_dry_run.json").read_text(encoding="utf-8"))
    assert export["total_items"] == 32
    assert all(i["human_verdict"] == "MOCKED_NOT_LIVE" for i in export["items"])

    # 3. Fingerprint mismatch on resume MUST be rejected!
    ckpt_path = tmp_path / "checkpoint_dry_run.json"
    ckpt = json.loads(ckpt_path.read_text(encoding="utf-8"))
    ckpt["fingerprint"]["git_head"] = "tampered-head-sha"
    ckpt_path.write_text(json.dumps(ckpt), encoding="utf-8")

    with pytest.raises(runner.FingerprintMismatchError):
        runner.run_waves(
            waves=["wave1_chat"],
            output_dir=tmp_path,
            dry_run=True,
            max_calls=40,
            max_tokens=200_000,
            executor=_counting_mock,
        )


def test_c70_e2e_backend_runner_hard_blocks_live_groq_even_with_env_key(monkeypatch):
    import run_preintegration_backend as e2e_backend
    import app.api.routes.chat as chat_route
    import app.api.routes.learning as learning_route
    import app.api.routes.quiz as quiz_route
    import app.api.routes.revision as revision_route
    import app.generation.llm_client as llm_client
    import app.core.config as cfg_mod

    orig = (
        llm_client._call_groq,
        cfg_mod.settings.GROQ_API_KEY,
        chat_route.build_chat_response,
        quiz_route.generate_quiz,
        learning_route.generate_quiz,
        revision_route.generate_roadmap,
    )
    try:
        monkeypatch.setenv("GROQ_API_KEY", "gsk_simulated_local_env_key")
        cfg_mod.settings.GROQ_API_KEY = "gsk_simulated_local_env_key"
        e2e_backend._install_mocked_llm()
        assert cfg_mod.settings.GROQ_API_KEY == ""
        with pytest.raises(RuntimeError, match="strictly blocked"):
            llm_client._call_groq("prompt")
    finally:
        (
            llm_client._call_groq,
            cfg_mod.settings.GROQ_API_KEY,
            chat_route.build_chat_response,
            quiz_route.generate_quiz,
            learning_route.generate_quiz,
            revision_route.generate_roadmap,
        ) = orig
