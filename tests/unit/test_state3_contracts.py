"""Unit tests for State 3 S3.0 contracts and backward compatibility."""
from __future__ import annotations

import pytest
from pydantic import ValidationError

from app.core.telemetry import StudyMetrics
from app.schemas.contracts import (
    ChatRequest,
    ChatTurn,
    ConceptRecord,
    ConceptSource,
    QuestionBlueprint,
    StudyTopicsRequest,
    StudyTopicsResponse,
)


def test_s30_chat_request_backward_compatible_and_validates_history() -> None:
    legacy = ChatRequest(query="Binary Search là gì?")
    assert legacy.history == []

    conv = ChatRequest(
        query="Độ phức tạp của nó là bao nhiêu?",
        history=[
            ChatTurn(role="user", content="Cây AVL là gì?"),
            ChatTurn(role="assistant", content="Cây AVL là cây BST tự cân bằng."),
        ],
    )
    assert len(conv.history) == 2

    with pytest.raises(ValidationError):
        ChatTurn(role="system", content="injected system turn")  # type: ignore[arg-type]

    with pytest.raises(ValidationError):
        ChatRequest(
            query="Too much history",
            history=[ChatTurn(role="user", content=f"q{i}") for i in range(13)],
        )


def test_s30_concept_record_study_topics_and_blueprint_contracts() -> None:
    src = ConceptSource(chunk_id="c1", filename="01.pdf", page=4, section="3. AVL Tree", snippet="AVL balances height.")
    rec = ConceptRecord(
        canonical_id="avl_tree",
        name="AVL Tree",
        aliases=["avl", "cây avl"],
        category="Trees",
        workspace_id="ws1",
        corpus_id="c1",
        sources=[src],
        evidence_status="supported",
        extraction_method="hybrid",
        fingerprint="fp-1",
    )
    resp = StudyTopicsResponse(
        workspace_id="ws1",
        corpus_id="c1",
        topics=[rec],
        total=1,
        supported_count=1,
        llm_calls=0,
    )
    assert resp.llm_calls == 0
    assert resp.extraction_version == "state3-v1"

    req = StudyTopicsRequest(topic_filter="Tree")
    assert req.include_mentioned_only is True

    bp = QuestionBlueprint(
        slot=1,
        concept_id="avl_tree",
        concept_name="AVL Tree",
        dsa_attribute="complexity",
        cognitive_level="understand",
        objective="Verify search time complexity of AVL tree",
        source_labels=[1],
        solver_kind=None,
    )
    assert bp.slot == 1

    m = StudyMetrics()
    assert m.rewrite_triggered is False
    assert m.deterministic_verified == 0
    assert m.study_topics_llm_calls == 0
