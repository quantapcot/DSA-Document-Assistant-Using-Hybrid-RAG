"""State 6.8.8: Offline Tests for C60 (TPD Runtime Gateway Integration),
C61 (Multi-Workspace Orphan Cleanup Integrity), and P1-03 (Opt-in Audit Observability).

Strictly 0 live LLM calls. Never persists personal content by default.
"""
from __future__ import annotations

import json
from types import SimpleNamespace

import pytest

from app.api.routes.documents import _record_orphan_file, retry_orphan_cleanup
from app.core.telemetry import StudyMetrics, export_audit_bundle, study_metrics
from app.generation import llm_client, quiz_generator, revision_generator
from app.generation.provider_budget import ProviderBudget
from app.tutor.llm_gateway import GroqTutorGateway


def test_c60_runtime_tpd_shared_across_chat_and_tutor_gateway(monkeypatch):
    """C60: GROQ_TOKENS_PER_DAY is enforced through llm_client.generate_answer and GroqTutorGateway."""
    budget = ProviderBudget(clock=lambda: 100.0, sleep=lambda _d: None)
    monkeypatch.setattr(llm_client, "provider_budget", budget)
    monkeypatch.setattr(llm_client.settings, "GROQ_API_KEY", SimpleNamespace(get_secret_value=lambda: "gsk_c60_test"))
    monkeypatch.setattr(llm_client.settings, "GROQ_TOKENS_PER_MINUTE", 10000)
    monkeypatch.setattr(llm_client.settings, "GROQ_TOKENS_PER_DAY", 1800)
    monkeypatch.setattr(llm_client.settings, "GROQ_REQUESTS_PER_MINUTE", 0)
    monkeypatch.setattr(llm_client.settings, "GROQ_REQUESTS_PER_DAY", 0)

    def fake_call_groq(messages, *, model, api_key, temperature, max_tokens, timeout, response_format=None):
        budget.finish(llm_client.provider_reservation.get(), 1200)
        return "ok"

    monkeypatch.setattr(llm_client, "_call_groq", fake_call_groq)

    # First call (Chat) consumes 1200 actual tokens out of 1800 TPD
    assert llm_client.generate_answer("sys", "usr", max_tokens=512, task="chat", raise_errors=True) == "ok"

    # Second call (Tutor gateway sharing the same ProviderBudget) requests > remaining 600 TPD -> quota_exceeded!
    gw = GroqTutorGateway()
    with pytest.raises(llm_client.LLMError) as exc:
        gw.generate("sys", "usr", response_format={"type": "json_object"}, max_tokens=700)
    assert exc.value.code == "quota_exceeded"


def test_c61_orphan_cleanup_preserves_other_workspaces_active_files_and_corrupt_registry(tmp_path):
    runtime = tmp_path / "runtime"
    ws_a_root = tmp_path / "ws_a"
    ws_b_root = tmp_path / "ws_b"
    ws_a_root.mkdir()
    ws_b_root.mkdir()

    file_a_orphan = ws_a_root / "rev1.pdf"
    file_a_active = ws_a_root / "rev2.pdf"
    file_b_orphan = ws_b_root / "revb.pdf"
    file_a_orphan.write_bytes(b"%PDF-1.4 A1")
    file_a_active.write_bytes(b"%PDF-1.4 A2")
    file_b_orphan.write_bytes(b"%PDF-1.4 B1")

    _record_orphan_file(runtime, file_a_orphan, workspace_id="ws_a", corpus_id="user", document_id="d1", revision="rev1")
    _record_orphan_file(runtime, file_a_active, workspace_id="ws_a", corpus_id="user", document_id="d1", revision="rev2")
    _record_orphan_file(runtime, file_b_orphan, workspace_id="ws_b", corpus_id="user", document_id="d2", revision="revb")

    # Retry cleanup for ws_a with file_a_active protected -> removes ONLY file_a_orphan, preserves ws_b record & active file!
    res_a = retry_orphan_cleanup(
        runtime,
        ws_a_root,
        workspace_id="ws_a",
        corpus_id="user",
        active_paths={file_a_active},
    )
    assert res_a["removed"] == ["rev1.pdf"]
    assert not file_a_orphan.exists()
    assert file_a_active.exists()
    assert file_b_orphan.exists()
    assert "revb.pdf" in res_a["preserved_other_scope"]

    # Now retry cleanup for ws_b -> removes file_b_orphan and deletes registry cleanly
    res_b = retry_orphan_cleanup(runtime, ws_b_root, workspace_id="ws_b", corpus_id="user")
    assert res_b["removed"] == ["revb.pdf"]
    assert not file_b_orphan.exists()
    assert not (runtime / "pending_cleanup.json").exists()

    # Corrupt registry must NOT be silently overwritten or wiped by retry_orphan_cleanup
    reg = runtime / "pending_cleanup.json"
    reg.write_text("{corrupt json", encoding="utf-8")
    res_corrupt = retry_orphan_cleanup(runtime, ws_a_root)
    assert res_corrupt["removed"] == []
    assert reg.read_text(encoding="utf-8") == "{corrupt json"


def test_p1_03_opt_in_audit_observability_for_quiz_and_roadmap(monkeypatch):
    evs = [
        {
            "chunk_id": "c1",
            "document_id": "doc1",
            "filename": "stack.pdf",
            "page": 3,
            "section": "Stack",
            "text": "Ngăn xếp Stack hoạt động theo nguyên lý LIFO với hai thao tác cơ bản push và pop trong O(1).",
            "score": 0.9,
        }
    ]

    # 1. Default (audit_enabled=False): 0 traces persisted
    m_off = StudyMetrics(audit_enabled=False, request_id="req-off")
    tok = study_metrics.set(m_off)
    try:
        quiz_generator._candidates({"questions": [{"slot": 1, "question": "", "options": ["a"], "correct_index": 0, "explanation": "", "sources": [1]}]}, [1], source_count=1)
    finally:
        study_metrics.reset(tok)
    assert m_off.verification_traces == []

    # 2. Opt-in (audit_enabled=True): captures candidate rejection + deterministic template + roadmap draft/review traces
    m_on = StudyMetrics(audit_enabled=True, request_id="req-audit-01")
    tok2 = study_metrics.set(m_on)
    try:
        # Quiz candidate rejection trace
        quiz_generator._candidates(
            {
                "questions": [
                    {
                        "slot": 1,
                        "question": "Câu hỏi trích dẫn vượt nguồn?",
                        "options": ["O(1)", "O(log n)", "O(n)", "O(n^2)"],
                        "correct_index": 0,
                        "explanation": "Giải thích.",
                        "sources": [9],
                    }
                ]
            },
            [1],
            source_count=1,
        )

        # Roadmap draft + review traces
        def fake_study_json(topic, evidence, instructions, *, stage, **kwargs):
            if stage == "roadmap.draft":
                assigned = json.loads(instructions.split("Assigned topics: ", 1)[1].rstrip("."))
                return {
                    "items": [
                        {
                            "topic_id": assigned[0]["id"],
                            "objective": "Hiểu cơ chế LIFO của ngăn xếp.",
                            "key_knowledge": ["Stack hỗ trợ push và pop trong O(1)."],
                            "sources": assigned[0]["sources"],
                            "support_quote": "Ngăn xếp Stack hoạt động theo nguyên lý LIFO với hai thao tác cơ bản",
                        }
                    ]
                }
            claims = json.loads(instructions.split("Steps to audit: ", 1)[1].rstrip("."))
            return {"items": [{"topic_id": c["topic_id"], "on_topic": True, "supported": True} for c in claims]}

        monkeypatch.setattr(revision_generator, "generate_study_json", fake_study_json)
        rm = revision_generator.generate_roadmap("Stack", evs, has_documents=True)
        assert len(rm.items) == 1
    finally:
        study_metrics.reset(tok2)

    bundle = export_audit_bundle(m_on)
    assert bundle["request_id"] == "req-audit-01"
    stages = [t["stage"] for t in bundle["verification_traces"]]
    assert "quiz.candidate" in stages
    assert "roadmap.draft" in stages
    assert "roadmap.review" in stages
    assert any(t["stage"] == "quiz.candidate" and t["reason"] == "invalid_citations" for t in bundle["verification_traces"])
    assert any(t["stage"] == "roadmap.review" and t["status"] == "approved" for t in bundle["verification_traces"])
