"""Approved State 2 contracts through the real client/RAG/API paths, mocked SDK."""
import sys
from pathlib import Path
from types import SimpleNamespace, MappingProxyType
from unittest.mock import MagicMock, Mock

import pytest
from fastapi.testclient import TestClient
from pydantic import ValidationError

from app.core.config import Settings
from app.generation import llm_client
from app.main import app
from app.schemas.contracts import QuizRequest

PASSAGE = "BFS uses a queue to visit graph vertices layer by layer from the start vertex."


@pytest.fixture
def length_sdk(monkeypatch):
    sdk = MagicMock()
    sdk.return_value.__enter__.return_value.chat.completions.create.return_value = SimpleNamespace(
        choices=[SimpleNamespace(finish_reason="length", message=SimpleNamespace(content="UNVERIFIED_PARTIAL [1]"))],
        usage=SimpleNamespace(prompt_tokens=100, completion_tokens=20, total_tokens=120),
    )
    monkeypatch.setitem(sys.modules, "openai", SimpleNamespace(OpenAI=sdk))
    monkeypatch.setattr(llm_client, "settings", Settings(
        _env_file=None, GROQ_API_KEY="mock-key", GROQ_REQUESTS_PER_MINUTE=60, GROQ_TOKENS_PER_MINUTE=8000,
    ))
    return sdk


@pytest.mark.parametrize("response_format,expected", [
    (None, "truncated_text"), ({"type": "text"}, "truncated_text"),
    ({"type": "json_object"}, "truncated_json"),
    ({"type": "json_schema", "json_schema": {"name": "test", "schema": {"type": "object"}}}, "truncated_json"),
    (MappingProxyType({"type": "json_object"}), "truncated_json"),
])
def test_length_error_follows_response_format_contract(length_sdk, response_format, expected):
    with pytest.raises(llm_client.LLMError) as error:
        llm_client.generate_answer("system", "user", response_format=response_format, raise_errors=True)
    assert error.value.code == expected
    assert length_sdk.return_value.__enter__.return_value.chat.completions.create.call_count == 1


@pytest.mark.parametrize("response_format", [False, [], "json", {}, {"type": None}, {"type": []},
                                             {"type": {}}, {"type": 42}, {"type": "unsupported"}])
def test_bad_response_format_type_is_invalid_output_without_sdk_call(length_sdk, response_format):
    with pytest.raises(llm_client.LLMError) as error:
        llm_client.generate_answer("system", "user", response_format=response_format, raise_errors=True)
    assert error.value.code == "invalid_output"
    length_sdk.assert_not_called()


def test_json_schema_model_fallback_retains_json_error(length_sdk, monkeypatch):
    monkeypatch.setattr(llm_client.settings, "GROQ_MODEL", "another-model")
    with pytest.raises(llm_client.LLMError) as error:
        llm_client.generate_answer("system", "user", response_format={"type": "json_schema"}, raise_errors=True)
    assert error.value.code == "truncated_json"
    call = length_sdk.return_value.__enter__.return_value.chat.completions.create
    assert call.call_args.kwargs["response_format"] == {"type": "json_object"}


def test_text_length_api_returns_actual_grounded_extraction_and_frontend_notice(length_sdk, monkeypatch):
    evidence = {"chunk_id": "bfs-1", "filename": "bfs.pdf", "page": 7, "text": PASSAGE, "score": .9,
                "workspace_id": "alice", "corpus_id": "user-uploads"}
    retrieve = Mock(return_value=[evidence])
    monkeypatch.setattr(app.state, "retrieval_engine", SimpleNamespace(retrieve=retrieve), raising=False)
    response = TestClient(app).post("/api/chat", json={"query": "BFS", "workspace_id": "alice"})
    assert response.status_code == 200
    result = response.json()
    assert result["generation_error"] == "truncated_text" and result["generation_mode"] == "extractive"
    assert result["answer"] == f"**[1]** {PASSAGE}"
    assert "UNVERIFIED_PARTIAL" not in result["answer"]
    assert [(source["label"], source["filename"], source["page"], source["snippet"])
            for source in result["citations"]] == [(1, "bfs.pdf", 7, PASSAGE)]
    assert retrieve.call_args.kwargs["workspace_id"] == "alice"
    monkeypatch.syspath_prepend(str(Path(__file__).resolve().parents[2] / "frontend"))
    import api_client
    assert api_client.generation_error_message(result["generation_error"]) == (
        "Văn bản LLM bị cắt trước khi hoàn tất; đang hiển thị trích đoạn có nguồn."
    )


@pytest.mark.parametrize("topic", ["Tree, BST & AVL", "Tree；BST & AVL", "Cây, BST và AVL", "BFS, graph",
                                 "Array & Linked List", "Stack & Queue", "Searching & Sorting",
                                 "Time & Space Complexity", "Divide and Conquer"])
def test_related_quiz_topic_group_is_accepted(topic):
    assert QuizRequest(topic=topic).topic


@pytest.mark.parametrize("topic", ["Tree, Graph, Sorting", "Tree and Graph and Sorting", "sort; graph",
                                 "Tree, unknown concept", "Tree,,BST", "Tree;", ",BST"])
def test_mixed_unknown_or_empty_quiz_group_is_rejected(topic):
    with pytest.raises(ValidationError, match="chỉ nhận một chủ đề"):
        QuizRequest(topic=topic)


def test_quiz_raw_group_reaches_retrieval_but_mixed_group_does_not(monkeypatch):
    retrieve = Mock(return_value=[])
    monkeypatch.setattr(app.state, "retrieval_engine", SimpleNamespace(retrieve=retrieve), raising=False)
    client = TestClient(app)
    accepted = client.post(
        "/api/quiz",
        json={"topic": "Tree, BST & AVL", "workspace_id": "alice", "quiz_generation_mode": "document_grounded"},
    )
    assert accepted.status_code == 200 and accepted.json()["generation_mode"] == "abstained"
    assert retrieve.call_count == 2  # Input valid, but this mock has no evidence.
    retrieve.reset_mock()
    rejected = client.post("/api/quiz", json={"topic": "Tree, Graph, Sorting", "workspace_id": "alice"})
    assert rejected.status_code == 422
    retrieve.assert_not_called()
