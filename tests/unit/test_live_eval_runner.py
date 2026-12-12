"""Unit & integrity tests for State 7 Authoritative Live Evaluation Runner (0 live LLM calls)."""
from __future__ import annotations

import json
import sys
from pathlib import Path
from types import SimpleNamespace

import pytest
from pydantic import SecretStr

REPO_ROOT = Path(__file__).resolve().parents[2]
if str(REPO_ROOT / "scripts") not in sys.path:
    sys.path.insert(0, str(REPO_ROOT / "scripts"))

import run_live_eval_waves as runner  # noqa: E402


def test_authoritative_datasets_exact_counts_wave4_and_fail_closed(tmp_path: Path):
    w1 = runner.load_authoritative_wave_items("wave1_chat")
    w2 = runner.load_authoritative_wave_items("wave2_quiz")
    w3 = runner.load_authoritative_wave_items("wave3_roadmap")
    w4 = runner.load_authoritative_wave_items("wave4_tutor_non_judge")

    assert len(w1) == 20
    assert w1[0]["item_id"] == "HO4-01"
    assert w1[-1]["item_id"] == "HO4-20"
    assert len(w2) == 10  # 8 core topics + 2 transferred probes
    assert len(w3) == 2   # RM_02 -> Tree, RM_03 -> Graph
    assert {r["item_id"]: r["topic"] for r in w3} == {"RM_02": "Tree", "RM_03": "Graph"}

    # Wave 4 Non-Judge Tutor covers all 9/9 enabled modes with submission_id strictly None
    assert len(w4) == 12
    modes_covered = {item["mode"] for item in w4}
    assert modes_covered == {
        "explain_code",
        "context_qa",
        "debug_assistance",
        "code_review",
        "progressive_hints",
        "algorithm_explanation",
        "complexity_analysis",
        "optimization_suggestions",
        "dsa_knowledge",
    }
    assert all(item["submission_id"] is None for item in w4)

    # Missing authoritative dataset MUST fail-closed (no synthetic fallback!)
    with pytest.raises(FileNotFoundError):
        runner.load_authoritative_wave_items("wave1_chat", ho20_path=tmp_path / "missing.jsonl")
    with pytest.raises(FileNotFoundError):
        runner.load_authoritative_wave_items("wave2_quiz", manifest_path=tmp_path / "missing.json")


def test_live_mode_blocked_without_explicit_approval(tmp_path: Path, monkeypatch):
    monkeypatch.delenv("LIVE_EVAL_APPROVED", raising=False)
    with pytest.raises(runner.LiveApprovalRequiredError):
        runner.run_waves(waves=["wave3_roadmap"], output_dir=tmp_path, dry_run=False)
    # Partial flags must still fail closed
    with pytest.raises(runner.LiveApprovalRequiredError):
        runner.run_waves(
            waves=["wave3_roadmap"],
            output_dir=tmp_path,
            dry_run=False,
            approve_live_budget=True,
            approval_token="PO-TOKEN",
        )


def test_real_provider_usage_accounting_retries_and_unknown_usage(monkeypatch):
    """Verify StudyMetrics + generate_answer accurately track multi-stage calls, retries, and unreported usage."""
    import app.core.config as cfg_mod
    import app.generation.llm_client as llm_client
    from app.core.telemetry import StudyMetrics, study_metrics

    monkeypatch.setattr(cfg_mod.settings, "GROQ_API_KEY", SecretStr("fake-offline-test-key"))
    monkeypatch.setattr(cfg_mod.settings, "GROQ_TOKENS_PER_MINUTE", 500_000)
    monkeypatch.setattr(cfg_mod.settings, "GROQ_REQUESTS_PER_MINUTE", 500)
    monkeypatch.setattr(cfg_mod.settings, "GROQ_REQUESTS_PER_DAY", 5000)
    monkeypatch.setattr(cfg_mod.settings, "GROQ_TOKENS_PER_DAY", 5_000_000)
    monkeypatch.setattr(llm_client, "_RETRY_DELAYS", (0, 0))

    # 1. Stage 1 fails once with rate_limit then succeeds with reported usage; Stage 2 succeeds with reported usage
    call_seq = {"n": 0}

    def _fake_call_groq_with_retry(messages, **kwargs):
        call_seq["n"] += 1
        if call_seq["n"] == 1:
            err = RuntimeError("rate_limit_exceeded per minute")
            err.status_code = 429
            raise err
        usage = {"prompt_tokens": 410, "completion_tokens": 90, "total_tokens": 500}
        llm_client._last_call_reported_usage.set(usage)
        return "verified response"

    monkeypatch.setattr(llm_client, "_call_groq", _fake_call_groq_with_retry)

    metrics = StudyMetrics(audit_enabled=True, request_id="test_retry_acc")
    tok = study_metrics.set(metrics)
    try:
        out1 = llm_client.generate_answer("sys", "user stage 1", max_tokens=200, task="chat", stage="stage_1")
        out2 = llm_client.generate_answer("sys", "user stage 2", max_tokens=200, task="chat", stage="stage_2")
    finally:
        study_metrics.reset(tok)

    assert out1 == "verified response" and out2 == "verified response"
    acc = runner.aggregate_metrics_usage(metrics, is_live=True)
    # 3 total provider attempts (stage1 attempt1 failed + stage1 retry + stage2), 1 retry!
    assert acc["provider_attempts"] == 3
    assert acc["retry_attempts"] == 1
    assert acc["live_llm_calls"] == 3
    assert acc["reported_prompt_tokens"] == 820
    assert acc["reported_completion_tokens"] == 180
    assert acc["reported_total_tokens"] == 1000
    assert acc["reserved_total_tokens"] > 0
    assert acc["usage_status"] == "partial"  # attempt 1 errored before usage, attempts 2 & 3 reported

    # 2. Provider omits response.usage -> MUST report None / "unknown" (NEVER fabricate reservation * 0.7!)
    def _fake_call_groq_no_usage(messages, **kwargs):
        llm_client._last_call_reported_usage.set(None)
        return "response without usage metadata"

    monkeypatch.setattr(llm_client, "_call_groq", _fake_call_groq_no_usage)
    metrics_u = StudyMetrics(audit_enabled=True, request_id="test_unknown_usage")
    tok2 = study_metrics.set(metrics_u)
    try:
        llm_client.generate_answer("sys", "user", max_tokens=200, task="chat", stage="chat")
    finally:
        study_metrics.reset(tok2)

    acc_u = runner.aggregate_metrics_usage(metrics_u, is_live=True)
    assert acc_u["provider_attempts"] == 1
    assert acc_u["reported_prompt_tokens"] is None
    assert acc_u["reported_completion_tokens"] is None
    assert acc_u["reported_total_tokens"] is None
    assert acc_u["usage_status"] == "unknown"
    assert acc_u["unreported_usage_calls"] == 1


def test_per_provider_call_budget_guard_stops_mid_multi_stage_case(tmp_path: Path, monkeypatch):
    """Verify EvalCallBudgetGuard enforces budget BEFORE each inner stage call in a multi-stage case."""
    import app.core.config as cfg_mod
    import app.generation.llm_client as llm_client
    from app.core.telemetry import StudyMetrics, study_metrics

    monkeypatch.setattr(cfg_mod.settings, "GROQ_API_KEY", SecretStr("fake-offline-test-key"))
    monkeypatch.setattr(cfg_mod.settings, "GROQ_TOKENS_PER_MINUTE", 500_000)
    monkeypatch.setattr(cfg_mod.settings, "GROQ_REQUESTS_PER_MINUTE", 500)
    monkeypatch.setattr(cfg_mod.settings, "GROQ_REQUESTS_PER_DAY", 5000)
    monkeypatch.setattr(cfg_mod.settings, "GROQ_TOKENS_PER_DAY", 5_000_000)

    executed_calls = {"count": 0}

    def _fake_call(messages, **kwargs):
        executed_calls["count"] += 1
        llm_client._last_call_reported_usage.set({"prompt_tokens": 300, "completion_tokens": 100, "total_tokens": 400})
        return "ok"

    monkeypatch.setattr(llm_client, "_call_groq", _fake_call)

    def _multi_stage_executor(item: dict, guard: runner.EvalCallBudgetGuard) -> dict:
        metrics = StudyMetrics(audit_enabled=True, request_id=f"eval_{item['item_id']}")
        mt = study_metrics.set(metrics)
        gt = llm_client.eval_provider_budget_guard.set(guard.before_provider_call)
        try:
            # Simulates a 3-stage Quiz/Roadmap case
            for stage_idx in range(1, 4):
                llm_client.generate_answer("sys", f"stage {stage_idx}", max_tokens=200, task="chat", stage=f"s{stage_idx}")
        finally:
            llm_client.eval_provider_budget_guard.reset(gt)
            study_metrics.reset(mt)
        acc = runner.aggregate_metrics_usage(metrics, is_live=True)
        return {**acc, "generation_mode": "llm", "generation_error": None, "raw_output": {"stages": 3}}

    # Budget allows only 2 provider calls -> stage 3 MUST be blocked mid-case!
    summary = runner.run_waves(
        waves=["wave3_roadmap"],
        output_dir=tmp_path,
        dry_run=True,
        max_calls=2,
        max_tokens=100_000,
        executor=_multi_stage_executor,
    )
    assert executed_calls["count"] == 2  # Stage 3 never hit provider!
    assert summary["quota_stopped"] is True
    assert "max_calls_exceeded" in (summary["stop_reason"] or "")
    assert summary["total_completed"] == 0  # Incomplete case NOT falsely marked completed!
    assert summary["api_attempts"] == 2


def test_dry_run_full_32_cases_quota_stop_resume_untruncated_and_fingerprint(tmp_path: Path):
    seen: list[str] = []
    long_answer = "A" * 1200  # Verifies NO 400-char truncation!

    def _counting_mock(item: dict, guard: runner.EvalCallBudgetGuard) -> dict:
        guard.before_provider_call(2000, item["wave"])
        seen.append(item["item_id"])
        return {
            "provider_attempts": 1,
            "retry_attempts": 0,
            "reserved_prompt_tokens": 1500,
            "reserved_completion_tokens": 500,
            "reserved_total_tokens": 2000,
            "reported_prompt_tokens": None,
            "reported_completion_tokens": None,
            "reported_total_tokens": None,
            "usage_status": "mocked_not_live",
            "unreported_usage_calls": 0,
            "generation_mode": "dry_run_mock",
            "generation_error": None,
            "live_llm_calls": 0,
            "raw_output": {"answer": long_answer, "citations": [{"label": 1, "filename": "kb01.md"}]},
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
    assert r1["cumulative_reserved_tokens"] == 10_000
    assert r1["cumulative_reported_tokens"] == 0  # Mock never fabricates reported tokens!
    assert r1["live_llm_calls"] == 0

    # Resume with higher budget -> continues from item 6, preserves counters & prior review rows
    r2 = runner.run_waves(
        waves=["wave1_chat", "wave2_quiz", "wave3_roadmap"],
        output_dir=tmp_path,
        dry_run=True,
        max_calls=40,
        max_tokens=200_000,
        executor=_counting_mock,
    )
    assert r2["quota_stopped"] is False
    assert r2["newly_processed"] == 27
    assert r2["total_completed"] == 32
    assert r2["api_attempts"] == 32
    assert r2["cumulative_reserved_tokens"] == 64_000
    assert len(seen) == 32 and len(set(seen)) == 32

    export = json.loads((tmp_path / "human_review_export_dry_run.json").read_text(encoding="utf-8"))
    assert export["total_items"] == 32
    assert all(i["human_verdict"] == "MOCKED_NOT_LIVE" for i in export["items"])
    # Verify complete un-truncated output preserved (1200 chars, NOT sliced to 400!)
    assert len(export["items"][0]["raw_output"]["answer"]) == 1200

    # Fingerprint mismatch on resume MUST be rejected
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


def test_two_consecutive_provider_unavailable_stops_wave(tmp_path: Path):
    def _unavailable_exec(item: dict, _guard: runner.EvalCallBudgetGuard) -> dict:
        return {
            "provider_attempts": 3,
            "retry_attempts": 2,
            "reserved_total_tokens": 3000,
            "reported_total_tokens": None,
            "usage_status": "unknown",
            "unreported_usage_calls": 3,
            "generation_mode": "unavailable",
            "generation_error": "provider_unavailable",
            "provider_errors": ["provider_unavailable"],
            "live_llm_calls": 0,
            "raw_output": {},
        }

    res = runner.run_waves(
        waves=["wave1_chat"],
        output_dir=tmp_path,
        dry_run=True,
        max_calls=50,
        max_tokens=200_000,
        executor=_unavailable_exec,
    )
    assert res["quota_stopped"] is True
    assert res["stop_reason"] == "two_consecutive_provider_unavailable"
    assert res["newly_processed"] == 2


def test_production_pipeline_parity_wave1_chat(monkeypatch):
    """Verify ProductionParityRuntimeExecutor calls production retrieve_for_study + build_chat_response."""
    import app.generation.rag_engine as rag_engine
    import app.orchestration.request_flow as req_flow
    from app.schemas.contracts import Citation, RAGResponse

    called = {"retrieve_for_study": 0, "build_chat_response": 0}

    async def _fake_retrieve_for_study(body, request):
        called["retrieve_for_study"] += 1
        plan = SimpleNamespace(query=body.query, intent="qa")
        coverage = SimpleNamespace(passages=[{"chunk_id": "c1", "text": "AVL height is O(log n)."}], reason="sufficient")
        return plan, coverage

    def _fake_build_chat(query, passages, intent, *, coverage=None):
        called["build_chat_response"] += 1
        return RAGResponse(
            query=query,
            answer="B" * 650,
            citations=[Citation(label=1, filename="kb08_trees.md", page=None, section="AVL", snippet="O(log n)")],
            confidence_score=0.9,
            is_safe=True,
            generation_mode="llm",
            generation_error=None,
        )

    monkeypatch.setattr(req_flow, "retrieve_for_study", _fake_retrieve_for_study)
    monkeypatch.setattr(rag_engine, "build_chat_response", _fake_build_chat)

    executor = runner.ProductionParityRuntimeExecutor(retrieval_engine=SimpleNamespace())
    result = executor.execute({"wave": "wave1_chat", "item_id": "HO4-01", "query": "Explain AVL balance factor"})

    assert called["retrieve_for_study"] == 1
    assert called["build_chat_response"] == 1
    assert result["pipeline_parity_mode"] == "production_retrieve_for_study+build_chat_response"
    assert len(result["raw_output"]["answer"]) == 650
    assert result["raw_output"]["citations"][0]["filename"] == "kb08_trees.md"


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


def test_crash_between_review_export_and_checkpoint_and_integrity_guard(tmp_path: Path, monkeypatch):
    """Verify per-case review persistence, crash between review & checkpoint, and fail-closed integrity."""
    real_atomic = runner._atomic_write_json
    writes = {"review": 0, "ckpt": 0}

    def _crash_on_first_ckpt(path: Path, payload: dict):
        if path.name.startswith("human_review_export_"):
            writes["review"] += 1
            return real_atomic(path, payload)
        if path.name.startswith("checkpoint_"):
            writes["ckpt"] += 1
            if writes["ckpt"] == 1:
                raise OSError("Simulated power loss between review export and checkpoint write")
            return real_atomic(path, payload)
        return real_atomic(path, payload)

    monkeypatch.setattr(runner, "_atomic_write_json", _crash_on_first_ckpt)

    def _ok_exec(item: dict, guard: runner.EvalCallBudgetGuard) -> dict:
        guard.before_provider_call(1000, item["wave"])
        return {
            "provider_attempts": 1,
            "retry_attempts": 0,
            "reserved_total_tokens": 1000,
            "reported_total_tokens": None,
            "usage_status": "mocked_not_live",
            "unreported_usage_calls": 0,
            "generation_mode": "dry_run_mock",
            "generation_error": None,
            "live_llm_calls": 0,
            "raw_output": {"item": item["item_id"], "full": True},
        }

    with pytest.raises(OSError, match="Simulated power loss"):
        runner.run_waves(waves=["wave3_roadmap"], output_dir=tmp_path, dry_run=True, max_calls=10, executor=_ok_exec)

    # Review export for item 1 was already durably persisted BEFORE checkpoint write failed!
    assert writes["review"] == 1
    review_data = json.loads((tmp_path / "human_review_export_dry_run.json").read_text(encoding="utf-8"))
    assert review_data["total_items"] == 1
    assert review_data["items"][0]["raw_output"]["full"] is True

    # Restore normal writes -> resume completes cleanly
    monkeypatch.setattr(runner, "_atomic_write_json", real_atomic)
    res = runner.run_waves(waves=["wave3_roadmap"], output_dir=tmp_path, dry_run=True, max_calls=10, executor=_ok_exec)
    assert res["total_completed"] == 2

    # Tamper review export to drop a completed item -> MUST fail closed with CheckpointIntegrityError
    review_path = tmp_path / "human_review_export_dry_run.json"
    tampered = json.loads(review_path.read_text(encoding="utf-8"))
    tampered["items"] = []
    review_path.write_text(json.dumps(tampered), encoding="utf-8")
    with pytest.raises(runner.CheckpointIntegrityError):
        runner.run_waves(waves=["wave3_roadmap"], output_dir=tmp_path, dry_run=True, max_calls=10, executor=_ok_exec)


def test_mid_case_budget_error_and_exception_preserve_spent_accounting_across_resume(tmp_path: Path):
    """Verify BudgetError and unhandled mid-case exceptions persist spent calls/tokens for resume."""
    from app.generation.provider_budget import BudgetError

    def _budget_error_after_two_calls(item: dict, guard: runner.EvalCallBudgetGuard) -> dict:
        guard.before_provider_call(3000, "stage_1")
        guard.before_provider_call(3000, "stage_2")
        # Stage 3 hits BudgetError directly escaping executor
        raise BudgetError("quota_exceeded")

    r1 = runner.run_waves(
        waves=["wave3_roadmap"],
        output_dir=tmp_path,
        dry_run=True,
        max_calls=10,
        max_tokens=100_000,
        executor=_budget_error_after_two_calls,
    )
    assert r1["quota_stopped"] is True
    assert r1["total_completed"] == 0
    assert r1["api_attempts"] == 2
    assert r1["cumulative_reserved_tokens"] == 6000

    # Resume with max_calls=3 -> 2 calls already spent, so only 1 call left before budget stops!
    def _one_call_ok(item: dict, guard: runner.EvalCallBudgetGuard) -> dict:
        guard.before_provider_call(1000, "stage_1")
        return {
            "provider_attempts": 1,
            "retry_attempts": 0,
            "reserved_total_tokens": 1000,
            "reported_total_tokens": None,
            "usage_status": "mocked_not_live",
            "unreported_usage_calls": 0,
            "generation_mode": "dry_run_mock",
            "generation_error": None,
            "live_llm_calls": 0,
            "raw_output": {"ok": True},
        }

    r2 = runner.run_waves(
        waves=["wave3_roadmap"],
        output_dir=tmp_path,
        dry_run=True,
        max_calls=3,
        max_tokens=100_000,
        executor=_one_call_ok,
    )
    assert r2["api_attempts"] == 3  # 2 prior + 1 new
    assert r2["total_completed"] == 1
    assert r2["quota_stopped"] is True

    # Unhandled exception mid-case must ALSO persist spent calls before re-raising!
    tmp2 = tmp_path / "unhandled"

    def _crash_after_one_call(item: dict, guard: runner.EvalCallBudgetGuard) -> dict:
        guard.before_provider_call(2500, "stage_1")
        raise RuntimeError("boom_mid_case")

    with pytest.raises(RuntimeError, match="boom_mid_case"):
        runner.run_waves(waves=["wave3_roadmap"], output_dir=tmp2, dry_run=True, max_calls=10, executor=_crash_after_one_call)
    ckpt2 = json.loads((tmp2 / "checkpoint_dry_run.json").read_text(encoding="utf-8"))
    assert ckpt2["api_attempts"] == 1
    assert ckpt2["cumulative_reserved_tokens"] == 2500


def test_candidate_identity_fails_closed_and_preflight_reports_sanitized_config(tmp_path: Path, monkeypatch):
    # Missing Ground Truth manifest MUST fail closed
    with pytest.raises(runner.CandidateIdentityError):
        runner.compute_candidate_fingerprint(ground_truth_manifest_path=tmp_path / "missing_gt.json")

    # Git rev-parse failure MUST fail closed (never "unknown")
    monkeypatch.setattr(runner.subprocess, "check_output", lambda *a, **k: (_ for _ in ()).throw(OSError("no git")))
    with pytest.raises(runner.CandidateIdentityError):
        runner.compute_candidate_fingerprint()
    monkeypatch.undo()

    preflight = runner.collect_preflight_status()
    assert preflight["live_llm_calls"] == 0
    assert preflight["candidate_identity_verified"] is True
    assert preflight["fingerprint"]["ground_truth_version"] == "state7_v2"
    assert preflight["fingerprint"]["system_kb_version"] == "1.1.0"
    assert preflight["fingerprint"]["corpus_collection"] == "dsa_chunks_v2_e5"
    assert preflight["wave4_evaluation_scope"] == "service_level_non_judge_not_full_http_api"
    assert "groq_api_key_configured" in preflight["effective_groq_quota_config"]


def test_tutor_provider_path_obeys_budget_guard_and_reports_usage(monkeypatch):
    """Verify Tutor (GroqTutorGateway -> llm_client.generate_answer) obeys EvalCallBudgetGuard & usage accounting."""
    from uuid import UUID
    import app.core.config as cfg_mod
    import app.generation.llm_client as llm_client
    from app.core.telemetry import StudyMetrics, study_metrics
    from app.practice.schemas import ProblemDetail, ProblemTopic, PublicTestcase, StarterCode
    from app.tutor.llm_gateway import GroqTutorGateway
    from app.tutor.schemas import TutorAssistRequest, TutorMode
    from app.tutor.service import TutorService

    monkeypatch.setattr(cfg_mod.settings, "GROQ_API_KEY", SecretStr("fake-offline-test-key"))
    monkeypatch.setattr(cfg_mod.settings, "GROQ_TOKENS_PER_MINUTE", 500_000)
    monkeypatch.setattr(cfg_mod.settings, "GROQ_REQUESTS_PER_MINUTE", 500)
    monkeypatch.setattr(cfg_mod.settings, "GROQ_REQUESTS_PER_DAY", 5000)
    monkeypatch.setattr(cfg_mod.settings, "GROQ_TOKENS_PER_DAY", 5_000_000)

    def _fake_tutor_groq(messages, **kwargs):
        llm_client._last_call_reported_usage.set({"prompt_tokens": 520, "completion_tokens": 180, "total_tokens": 700})
        return json.dumps(
            {
                "summary": "Hàm giải thích ngắn gọn.",
                "sections": [{"title": "Phân tích", "content_md": "Chi tiết.", "source_basis": "ai_inferred"}],
                "diagnostics": [],
                "complexity": None,
                "next_steps": ["Kiểm tra biên."],
            },
            ensure_ascii=False,
        )

    monkeypatch.setattr(llm_client, "_call_groq", _fake_tutor_groq)

    prob_id = UUID("11111111-1111-4111-8111-111111111111")
    ver_id = UUID("22222222-2222-4222-8222-222222222222")
    prob = ProblemDetail(
        id=prob_id, version_id=ver_id, version=1, slug="two-sum", title="Two Sum", difficulty="easy",
        description_md="Find two indices.", input_md="n", output_md="i j", constraints_md="n<=1e5",
        cpu_limit_ms=1000, memory_limit_kib=262144, topics=[ProblemTopic(slug="hashing", label="Hashing")],
        examples=[PublicTestcase(position=1, stdin="2 3\n1 2\n", expected_stdout="0 1\n", explanation_md=None)],
        languages=[StarterCode(language="cpp17", source_code="int main(){return 0;}")],
    )

    class _Cat:
        def get_problem_by_id_and_version(self, pid, vid):
            return prob

    class _Allow:
        def check(self, uid):
            return None

    svc = TutorService(catalog=_Cat(), rate_limiter=_Allow(), llm_provider=GroqTutorGateway(), rag_adapter=None)
    req = TutorAssistRequest(
        problem_id=prob_id, problem_version_id=ver_id, language="cpp17",
        source_code="int main(){return 0;}", mode=TutorMode.EXPLAIN_CODE, hint_level=1,
        user_question="Explain", submission_id=None, include_rag_knowledge=False,
    )

    # 1. Allowed under budget guard -> exact usage reported
    guard_ok = runner.EvalCallBudgetGuard(max_calls=1, max_tokens=10_000)
    m_ok = StudyMetrics(audit_enabled=True, request_id="tutor_ok")
    mt, gt = study_metrics.set(m_ok), llm_client.eval_provider_budget_guard.set(guard_ok.before_provider_call)
    try:
        resp = svc.assist(user_id=UUID("33333333-3333-4333-8333-333333333333"), request=req, request_id="tutor_ok")
    finally:
        llm_client.eval_provider_budget_guard.reset(gt)
        study_metrics.reset(mt)
    assert resp.judge_context_status == "not_provided"
    acc = runner.aggregate_metrics_usage(m_ok, is_live=True)
    assert acc["provider_attempts"] == 1
    assert acc["reported_prompt_tokens"] == 520
    assert acc["reported_completion_tokens"] == 180
    assert acc["reported_total_tokens"] == 700
    assert acc["usage_status"] == "reported"

    # 2. Blocked when budget guard has 0 calls remaining -> fails with 429 quota_exceeded BEFORE calling provider!
    from starlette.exceptions import HTTPException

    guard_zero = runner.EvalCallBudgetGuard(max_calls=0, max_tokens=10_000)
    m_blk = StudyMetrics(audit_enabled=True, request_id="tutor_blk")
    mt2, gt2 = study_metrics.set(m_blk), llm_client.eval_provider_budget_guard.set(guard_zero.before_provider_call)
    try:
        with pytest.raises(HTTPException) as exc_info:
            svc.assist(user_id=UUID("33333333-3333-4333-8333-333333333333"), request=req, request_id="tutor_blk")
    finally:
        llm_client.eval_provider_budget_guard.reset(gt2)
        study_metrics.reset(mt2)
    assert exc_info.value.status_code == 429
    assert guard_zero.tripped is True
    assert m_blk.provider_calls == 0


def test_full_orchestration_paths_chat_quiz_roadmap_tutor_with_provider_only_mock(monkeypatch):
    """Exercise REAL resolve_scope + request_flow orchestration for all 4 waves (mocking ONLY _call_groq)."""
    import app.core.config as cfg_mod
    import app.generation.llm_client as llm_client
    from app.retrieval.config import RetrievalConfig

    monkeypatch.setattr(cfg_mod.settings, "ENV", "test")
    monkeypatch.setattr(cfg_mod.settings, "GROQ_API_KEY", SecretStr("fake-offline-test-key"))
    monkeypatch.setattr(cfg_mod.settings, "GROQ_TOKENS_PER_MINUTE", 500_000)
    monkeypatch.setattr(cfg_mod.settings, "GROQ_REQUESTS_PER_MINUTE", 500)
    monkeypatch.setattr(cfg_mod.settings, "GROQ_REQUESTS_PER_DAY", 5000)
    monkeypatch.setattr(cfg_mod.settings, "GROQ_TOKENS_PER_DAY", 5_000_000)
    monkeypatch.setattr(cfg_mod.settings, "TUTOR_RAG_ENABLED", False)

    sample_chunks = [
        {
            "chunk_id": "avl_c1",
            "text": "AVL Tree is a self-balancing Binary Search Tree maintaining balance factor in {-1, 0, 1}. Search, insert, and delete take O(log n) worst-case time.",
            "filename": "avl_notes.pdf",
            "page": 12,
            "section": "AVL Tree",
            "score": 0.92,
            "corpus_id": "user-uploads",
            "workspace_id": "default-workspace",
        },
        {
            "chunk_id": "bst_c2",
            "text": "Binary Search Tree (BST) stores keys with left < root < right. BST is the prerequisite for AVL Tree and supports average O(log n) search.",
            "filename": "avl_notes.pdf",
            "page": 8,
            "section": "Binary Search Tree",
            "score": 0.89,
            "corpus_id": "user-uploads",
            "workspace_id": "default-workspace",
        },
    ]

    closed_flag = {"closed": False}

    class _FakeQdrantClient:
        def collection_exists(self, name: str) -> bool:
            return True

        def scroll(self, collection_name: str, **kwargs):
            pts = [SimpleNamespace(id=c["chunk_id"], payload=dict(c)) for c in sample_chunks]
            return pts, None

        def close(self) -> None:
            closed_flag["closed"] = True

    class _FakeRetrievalEngine:
        def __init__(self) -> None:
            self.config = RetrievalConfig()
            self.client = _FakeQdrantClient()

        def retrieve(self, *, query: str, method: str = "hybrid_rerank", top_k: int = 5, **kwargs):
            return [dict(c) for c in sample_chunks[:top_k]]

    def _fake_provider(messages, **kwargs):
        llm_client._last_call_reported_usage.set({"prompt_tokens": 250, "completion_tokens": 100, "total_tokens": 350})
        sys_txt = messages[0]["content"]
        # Return valid JSON for JSON-schema / JSON-object stages, or grounded text for Chat
        rf = kwargs.get("response_format") or {}
        rf_type = rf.get("type") if isinstance(rf, dict) else None
        if rf_type in {"json_schema", "json_object"}:
            if "Tutor" in sys_txt or "sections" in json.dumps(rf):
                return json.dumps(
                    {
                        "summary": "Hàm sử dụng bảng băm để đạt O(n).",
                        "sections": [{"title": "Phân tích", "content_md": "Chi tiết.", "source_basis": "ai_inferred"}],
                        "diagnostics": [],
                        "complexity": None,
                        "next_steps": ["Kiểm tra trường hợp biên."],
                    },
                    ensure_ascii=False,
                )
            if "questions" in json.dumps(rf) or "quiz" in sys_txt.lower() or "trắc nghiệm" in sys_txt.lower():
                return json.dumps(
                    {
                        "questions": [
                            {
                                "question": "Độ phức tạp tìm kiếm trường hợp xấu nhất trên cây AVL là bao nhiêu?",
                                "options": ["O(1)", "O(log n)", "O(n)", "O(n^2)"],
                                "correct_index": 1,
                                "explanation": "Cây AVL duy trì hệ số cân bằng trong {-1, 0, 1} nên chiều cao là O(log n).",
                                "sources": [1],
                            }
                        ]
                    },
                    ensure_ascii=False,
                )
            return json.dumps(
                {
                    "summary": "Lộ trình ôn tập Tree từ BST đến AVL.",
                    "items": [
                        {
                            "id": "bst",
                            "title": "Binary Search Tree",
                            "objective": "Hiểu cấu trúc BST.",
                            "key_knowledge": ["left < root < right"],
                            "sources": [2],
                            "support_quote": "Binary Search Tree (BST) stores keys with left < root < right.",
                            "prerequisites": [],
                        }
                    ],
                },
                ensure_ascii=False,
            )
        return "Cây AVL duy trì hệ số cân bằng trong {-1, 0, 1} nên tìm kiếm đạt O(log n) [1]."

    monkeypatch.setattr(llm_client, "_call_groq", _fake_provider)

    executor = runner.ProductionParityRuntimeExecutor(retrieval_engine=_FakeRetrievalEngine())
    try:
        # 1. Wave 1 Chat (runs REAL resolve_scope -> retrieve_for_study -> build_chat_response!)
        chat_res = executor.execute(
            {"wave": "wave1_chat", "item_id": "HO4-01", "query": "Explain AVL tree balance factor and complexity"},
            budget_guard=runner.EvalCallBudgetGuard(max_calls=10, max_tokens=50_000),
        )
        assert chat_res["pipeline_parity_mode"] == "production_retrieve_for_study+build_chat_response"
        assert chat_res["provider_attempts"] >= 1
        assert chat_res["reported_total_tokens"] == 350 * chat_res["provider_attempts"]
        assert "O(log n)" in chat_res["raw_output"]["answer"]

        # 2. Wave 2 Quiz (runs REAL resolve_scope -> retrieve_for_quiz -> resolve_quiz_concepts -> generate_quiz!)
        quiz_res = executor.execute(
            {"wave": "wave2_quiz", "item_id": "QZ_02", "topic": "AVL Tree", "num_questions": 1},
            budget_guard=runner.EvalCallBudgetGuard(max_calls=10, max_tokens=50_000),
        )
        assert quiz_res["pipeline_parity_mode"] == "production_retrieve_for_quiz+resolve_quiz_concepts+generate_quiz"
        assert "questions" in quiz_res["raw_output"]

        # 3. Wave 3 Roadmap (runs REAL resolve_scope -> inventory_for_roadmap -> generate_roadmap!)
        rm_res = executor.execute(
            {"wave": "wave3_roadmap", "item_id": "RM_02", "topic": "Tree"},
            budget_guard=runner.EvalCallBudgetGuard(max_calls=10, max_tokens=50_000),
        )
        assert rm_res["pipeline_parity_mode"] == "production_inventory_for_roadmap+generate_roadmap"
        assert "items" in rm_res["raw_output"]

        # 4. Wave 4 Non-Judge Tutor (runs REAL TutorService.assist -> GroqTutorGateway -> llm_client!)
        tut_res = executor.execute(
            {
                "wave": "wave4_tutor_non_judge",
                "item_id": "TUT_01_EXPLAIN_CPP",
                "mode": "explain_code",
                "language": "cpp17",
                "hint_level": 1,
                "include_rag_knowledge": False,
                "source_code": "int main() { return 0; }\n",
                "user_question": "Giải thích hàm main.",
            },
            budget_guard=runner.EvalCallBudgetGuard(max_calls=10, max_tokens=50_000),
        )
        assert tut_res["pipeline_parity_mode"] == "service_level_tutor_assist_non_judge"
        assert tut_res["provider_attempts"] == 1
        assert tut_res["reported_total_tokens"] == 350
        assert tut_res["raw_output"]["judge_context_status"] == "not_provided"
    finally:
        executor.close()

    assert closed_flag["closed"] is True


