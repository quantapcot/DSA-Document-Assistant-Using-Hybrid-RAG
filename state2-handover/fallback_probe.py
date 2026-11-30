"""Record a deterministic public-fixture API fallback; never call live Groq."""
import json
from pathlib import Path
import sys
from types import SimpleNamespace
from unittest.mock import MagicMock, Mock, patch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "backend"))
from fastapi.testclient import TestClient
from app.core.config import Settings
from app.generation import llm_client
from app.main import app

passage = "BFS uses a queue to visit graph vertices layer by layer from the start vertex."
sdk = MagicMock()
sdk.return_value.__enter__.return_value.chat.completions.create.return_value = SimpleNamespace(
    choices=[SimpleNamespace(finish_reason="length", message=SimpleNamespace(content="UNVERIFIED_PARTIAL [1]"))],
    usage=SimpleNamespace(prompt_tokens=100, completion_tokens=20, total_tokens=120),
)
engine = SimpleNamespace(retrieve=Mock(return_value=[{
    "chunk_id": "bfs-1", "filename": "bfs.pdf", "page": 7, "text": passage, "score": .9,
    "workspace_id": "alice", "corpus_id": "user-uploads",
}]))
with patch.dict(sys.modules, {"openai": SimpleNamespace(OpenAI=sdk)}), patch.object(
    llm_client, "settings", Settings(_env_file=None, GROQ_API_KEY="mock-key")
), patch.object(app.state, "retrieval_engine", engine, create=True):
    response = TestClient(app).post("/api/chat", json={"query": "BFS", "workspace_id": "alice"})
    data = response.json()
assert response.status_code == 200 and data["generation_mode"] == "extractive"
assert data["generation_error"] == "truncated_text" and data["answer"] == f"**[1]** {passage}"
assert data["citations"][0]["label"] == 1 and data["citations"][0]["page"] == 7
result = {"mode": "mocked_sdk_public_fixture_not_live", "http_status": response.status_code,
          "sdk_calls": sdk.return_value.__enter__.return_value.chat.completions.create.call_count,
          "unchecked_partial_discarded": "UNVERIFIED_PARTIAL" not in data["answer"], "response": data}
(ROOT / "state2-handover/evidence/followup/fallback_response.json").write_text(
    json.dumps(result, ensure_ascii=False, indent=2), encoding="utf-8")
print(json.dumps({"mode": data["generation_mode"], "error": data["generation_error"], "citations": len(data["citations"])}))
