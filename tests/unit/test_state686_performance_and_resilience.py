"""State 6.8.6: Offline Tests for C57-C59, Provider Budget Concurrency/TPD,
Header-Driven Pacing, Deadline/Retry Boundaries, and Schema/Regex Optimizations.

Strictly 0 live LLM calls. Does NOT claim mocked tests eliminate live provider failures.
"""
from __future__ import annotations

from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from types import SimpleNamespace

import fitz
from fastapi.testclient import TestClient
import pytest
from qdrant_client import QdrantClient

from app.api.routes import documents as documents_route
from app.api.routes import upload as upload_route
from app.document_processing.source_quality import assess_passages_source_quality
from app.generation import llm_client, quiz_generator, rag_engine, revision_generator
from app.generation.provider_budget import BudgetError, ProviderBudget
from app.generation.quiz_generator import Candidate
from app.main import app
from app.orchestration.chat_retrieval import ChatEvidence
from app.retrieval.config import RetrievalConfig


def _ev(cid: str, text: str, page: int = 1) -> dict:
    return {
        "chunk_id": cid,
        "document_id": "doc1",
        "filename": "notes.pdf",
        "page": page,
        "section": "DSA",
        "text": text,
        "score": 0.9,
        "retrieval_method": "hybrid_rerank",
    }


def test_c58_negation_and_meta_refutation_prevent_false_defect_flags():
    # Pedagogical refutations quoting a common misconception must NOT be flagged
    safe_refutations = [
        _ev("r1", "Unlike a Stack, a FIFO Queue is NOT a LIFO structure and does not dequeue by priority."),
        _ev("r2", "Sai lầm phổ biến: nhiều người hiểu lầm rằng Dijkstra hoạt động đúng với cạnh trọng số âm."),
        _ev("r3", "It is a common misconception that Dijkstra's algorithm works correctly with negative edge weights."),
    ]
    a_safe = assess_passages_source_quality(safe_refutations)
    assert a_safe.conflict_detected is False
    assert len(a_safe.safe_passages) == 3

    # Un-negated affirmative defect IS flagged
    bad = [_ev("b1", "A FIFO Queue is a LIFO structure that always dequeues by priority.")]
    a_bad = assess_passages_source_quality(bad)
    assert a_bad.conflict_detected is True
    assert a_bad.defective_chunk_ids == frozenset({"b1"})
    assert len(a_bad.safe_passages) == 0


def test_c57_runtime_source_quality_enforcement_in_chat_quiz_and_roadmap(monkeypatch):
    bad = _ev("bad1", "A FIFO Queue is a LIFO structure that always dequeues by priority.", page=21)
    good = _ev("good1", "A standard Queue follows FIFO order with O(1) enqueue and dequeue.", page=4)

    # 1. Chat: all defective -> abstains with 0 LLM calls
    monkeypatch.setattr(rag_engine, "generate_answer", lambda *a, **kw: (_ for _ in ()).throw(AssertionError("no LLM")))
    abstained = rag_engine.build_chat_response("Queue hoạt động thế nào?", [bad], "explanation")
    assert abstained.generation_mode == "abstained"
    assert "lỗi học thuật nguồn" in abstained.answer.lower()

    # 2. Chat: mixed bad + good -> filters bad, remaps citation [1] to good, appends source-conflict note
    cov = ChatEvidence(passages=[bad, good], covered={"Queue": (1, 2)}, missing=(), unsearched=(), reason=None, calls=1)
    monkeypatch.setattr(rag_engine, "generate_answer", lambda *a, **kw: "Queue hoạt động theo FIFO với O(1) [1].")
    resp = rag_engine.build_chat_response("Queue hoạt động thế nào?", [bad, good], "explanation", coverage=cov)
    assert resp.generation_mode == "llm"
    assert len(resp.citations) == 1 and resp.citations[0].page == 4 and resp.citations[0].label == 1
    assert "lưu ý chất lượng nguồn" in resp.answer.lower()

    # 3. Quiz & Roadmap: all defective -> abstain cleanly with 0 LLM calls
    q_abs = quiz_generator.generate_quiz("Queue", [bad], num_questions=2)
    assert q_abs.generation_mode == "abstained" and q_abs.generated_count == 0
    r_abs = revision_generator.generate_roadmap("Queue", [bad], has_documents=True)
    assert r_abs.generation_mode == "abstained" and r_abs.items == []


def test_c59_orphan_file_cleanup_recovery_when_unlink_fails(tmp_path, monkeypatch):
    client = QdrantClient(":memory:")
    cfg = RetrievalConfig(
        collection="test_686_c59",
        embedding_model="fake-embed",
        embedding_device="cpu",
        qdrant_mode="memory",
        batch_size=16,
    )
    monkeypatch.setattr("app.retrieval.indexing.embed_texts", lambda texts, *a, **kw: [[0.5, 0.5, 0.5, 0.5] for _ in texts])
    monkeypatch.setattr("app.retrieval.indexing.embedding_dimension", lambda *a, **kw: 4)
    upload_dir = tmp_path / "uploads"
    runtime_dir = tmp_path / "runtime"
    monkeypatch.setattr(upload_route, "UPLOAD_DIR", upload_dir)
    monkeypatch.setattr(documents_route, "UPLOAD_DIR", upload_dir)
    monkeypatch.setattr(documents_route.settings, "SESSION_RUNTIME_DIR", runtime_dir)

    orig_engine = getattr(app.state, "retrieval_engine", None)
    app.state.retrieval_engine = type("Eng", (), {"client": client, "config": cfg})()

    doc = fitz.open()
    pg = doc.new_page()
    pg.insert_text(
        (50, 72),
        "Binary Search Tree stores keys with left subtree smaller and right subtree larger for O(log n) average search, insert, and delete operations.",
        fontsize=11,
    )
    pdf_bytes = doc.tobytes()
    doc.close()

    try:
        api = TestClient(app)
        up = api.post(
            "/api/upload",
            files={"file": ("locked.pdf", pdf_bytes, "application/pdf")},
            data={"workspace_id": "ws_c59", "corpus_id": "user-docs"},
        )
        assert up.status_code == 200
        doc_id = up.json()["document_id"]

        # Simulate transient OS file lock on Path.unlink during delete
        orig_unlink = Path.unlink

        def locked_unlink(self, *a, **kw):
            if self.suffix == ".pdf":
                raise PermissionError("file locked by antivirus")
            return orig_unlink(self, *a, **kw)

        monkeypatch.setattr(Path, "unlink", locked_unlink)
        deleted = api.delete(f"/api/documents/{doc_id}", params={"workspace_id": "ws_c59", "corpus_id": "user-docs"})
        assert deleted.status_code == 200
        body = deleted.json()
        assert body["status"] == "deleted_with_pending_file_cleanup"
        assert len(body["pending_file_cleanup"]) == 1
        assert (runtime_dir / "pending_cleanup.json").exists()

        # Once unlocked, controlled recovery removes the orphan and clears the registry
        monkeypatch.setattr(Path, "unlink", orig_unlink)
        recovered = documents_route.retry_orphan_cleanup(runtime_dir, upload_dir)
        assert len(recovered["removed"]) == 1 and recovered["remaining"] == []
        assert not (runtime_dir / "pending_cleanup.json").exists()
    finally:
        app.state.retrieval_engine = orig_engine
        client.close()


def test_provider_budget_concurrency_tpd_reconciliation_and_snapshot():
    now = [100.0]
    budget = ProviderBudget(clock=lambda: now[0], sleep=lambda dt: now.__setitem__(0, now[0] + dt))
    ident = "groq|key|model"

    # Concurrent acquisitions never exceed TPM=2000
    def worker(_):
        res = budget.acquire(ident, 600, rpm=10, tpm=2000, rpd=10, tpd=5000, deadline=now[0] + 5.0)
        return res

    with ThreadPoolExecutor(max_workers=4) as pool:
        reservations = list(pool.map(worker, range(3)))
    snap_in_flight = budget.snapshot(ident)
    assert snap_in_flight["in_flight_requests"] == 3
    assert snap_in_flight["minute_tokens"] == 1800

    # Reconcile actual token usage (lower than reservation)
    for r in reservations:
        budget.finish(r, actual_tokens=400)
    snap_done = budget.snapshot(ident)
    assert snap_done["in_flight_requests"] == 0
    assert snap_done["minute_tokens"] == 1200
    assert snap_done["day_tokens"] == 1200

    # TPD cap enforced strictly
    with pytest.raises(BudgetError) as exc:
        budget.acquire(ident, 4000, tpm=5000, tpd=5000)
    assert exc.value.code == "quota_exceeded"


def test_retry_boundaries_no_quota_retry_and_cached_structured_rows(monkeypatch):
    calls = []

    def fail_quota(*args, **kwargs):
        calls.append(1)
        raise SimpleNamespace(status_code=429, body="insufficient_quota: daily_limit reached")

    # Patch _call_groq to raise an Exception carrying status_code=429 & daily_limit
    class _QuotaErr(Exception):
        status_code = 429
        body = "insufficient_quota: daily_limit reached"

    monkeypatch.setattr(llm_client, "_call_groq", lambda *a, **kw: (calls.append(1), (_ for _ in ()).throw(_QuotaErr()))[1])
    monkeypatch.setattr(llm_client.settings, "GROQ_API_KEY", SimpleNamespace(get_secret_value=lambda: "gsk_test_key"))
    monkeypatch.setattr(llm_client.settings, "GROQ_TOKENS_PER_MINUTE", 8000)

    with pytest.raises(llm_client.LLMError) as exc:
        llm_client.generate_answer("sys", "usr", task="chat", raise_errors=True)
    assert exc.value.code == "quota_exceeded"
    # quota_exceeded MUST NOT be retried (exactly 1 attempt!)
    assert len(calls) == 1

    # Schema caching verification
    rag_engine._structured_rows_cached.cache_clear()
    s1 = rag_engine.structured_rows(Candidate, "questions")
    s2 = rag_engine.structured_rows(Candidate, "questions")
    assert s1 == s2
    assert rag_engine._structured_rows_cached.cache_info().hits >= 1
