"""Automated tests for State 6.8.1 Runtime RAG Alignment (Phase 12).

Covers config precedence, E5 query/passage prefixes, model/collection compatibility,
mixed-model & missing-metadata rejection, scope-preserving reindexing, cross-workspace
isolation, BM25 cache invalidation, upload/indexing config consistency, readiness,
and isolated rollback rehearsal. Strictly 0 live LLM calls.
"""
from __future__ import annotations

from pathlib import Path
from unittest.mock import MagicMock

from fastapi.testclient import TestClient
import pytest
from qdrant_client import QdrantClient, models

from app import main
from app.retrieval.config import RetrievalConfig
from app.retrieval.embeddings import _format_for_model
from app.retrieval.hybrid_search import RetrievalEngine
from app.retrieval.indexing import build_index
from app.retrieval.vector_store import DENSE_VECTOR_NAME, check_model, check_model_exhaustive

PROJECT_ROOT = Path(__file__).resolve().parents[2]
MVP_YAML = PROJECT_ROOT / "configs" / "retrieval.mvp.yaml"
EXAMPLE_YAML = PROJECT_ROOT / "configs" / "retrieval.example.yaml"
LEGACY_YAML = PROJECT_ROOT / "configs" / "retrieval.legacy-minilm.yaml"


def _fake_embedder(dim: int = 4):
    def _embed(texts: list[str]) -> list[list[float]]:
        out = []
        for idx, text in enumerate(texts):
            # Deterministic normalized non-zero vector
            v = [0.0] * dim
            v[idx % dim] = 0.8
            v[(idx + 1) % dim] = 0.6
            out.append(v)
        return out
    return _embed


def test_aligned_yaml_configs_use_e5_small_and_v2_collection():
    mvp = RetrievalConfig.from_yaml(MVP_YAML)
    example = RetrievalConfig.from_yaml(EXAMPLE_YAML)
    legacy = RetrievalConfig.from_yaml(LEGACY_YAML)

    assert mvp.embedding_model == "intfloat/multilingual-e5-small"
    assert mvp.collection == "dsa_chunks_v2_e5"
    assert mvp.candidate_top_k == 20
    assert mvp.final_top_k == 5
    assert mvp.rrf_k == 60
    assert mvp.reranker_model == "BAAI/bge-reranker-v2-m3"
    assert mvp.reranker_max_length == 256
    assert mvp.bm25_k1 == 1.5 and mvp.bm25_b == 0.75

    # Example YAML must also pair E5 with dsa_chunks_v2_e5 (never E5 + dsa_chunks_v1)
    assert example.embedding_model == "intfloat/multilingual-e5-small"
    assert example.collection == "dsa_chunks_v2_e5"
    assert example.candidate_top_k == 20

    # Legacy rollback YAML pairs MiniLM strictly with dsa_chunks_v1
    assert legacy.embedding_model == "sentence-transformers/paraphrase-multilingual-MiniLM-L12-v2"
    assert legacy.collection == "dsa_chunks_v1"


def test_load_retrieval_config_precedence_and_env_overrides(monkeypatch):
    monkeypatch.delenv("RETRIEVAL_CONFIG_PATH", raising=False)
    monkeypatch.delenv("QDRANT_MODE", raising=False)
    monkeypatch.delenv("QDRANT_URL", raising=False)
    cfg = main.load_retrieval_config()
    assert cfg.embedding_model == "intfloat/multilingual-e5-small"
    assert cfg.collection == "dsa_chunks_v2_e5"

    # Explicit RETRIEVAL_CONFIG_PATH overrides default MVP YAML (used for rollback)
    monkeypatch.setenv("RETRIEVAL_CONFIG_PATH", str(LEGACY_YAML))
    rollback_cfg = main.load_retrieval_config()
    assert rollback_cfg.collection == "dsa_chunks_v1"
    assert "MiniLM" in rollback_cfg.embedding_model

    # QDRANT_MODE=server + QDRANT_URL overrides YAML mode
    monkeypatch.setenv("QDRANT_MODE", "server")
    monkeypatch.setenv("QDRANT_URL", "http://qdrant:6333")
    srv_cfg = main.load_retrieval_config()
    assert srv_cfg.qdrant_mode == "server" and srv_cfg.qdrant_url == "http://qdrant:6333"


def test_e5_query_and_passage_prefixes_applied_exactly_once():
    model = "intfloat/multilingual-e5-small"
    assert _format_for_model(["Cây AVL là gì?"], model, is_query=True) == ["query: Cây AVL là gì?"]
    assert _format_for_model(["query: Cây AVL là gì?"], model, is_query=True) == ["query: Cây AVL là gì?"]
    assert _format_for_model(["Định nghĩa Heap"], model, is_query=False) == ["passage: Định nghĩa Heap"]
    assert _format_for_model(["passage: Định nghĩa Heap"], model, is_query=False) == ["passage: Định nghĩa Heap"]


def test_scope_preserving_reindex_integrity_isolation_and_mixed_model_rejection():
    client = QdrantClient(":memory:")
    e5_cfg = RetrievalConfig(
        embedding_model="intfloat/multilingual-e5-small",
        collection="dsa_chunks_v2_e5",
        qdrant_mode="memory",
        candidate_top_k=20,
        final_top_k=5,
        reranker_model=None,
    )
    chunks_a = [
        {"chunk_id": "a1", "document_id": "docA", "filename": "tree.pdf", "page": 3, "section": "AVL", "text": "Cây AVL có độ cao O(log n)."},
        {"chunk_id": "a2", "document_id": "docA", "filename": "tree.pdf", "page": 4, "section": "BST", "text": "Cây tìm kiếm nhị phân có thể suy biến O(n)."},
    ]
    chunks_b = [
        {"chunk_id": "b1", "document_id": "docB", "filename": "private.pdf", "page": 1, "section": "Private", "text": "PRIVATE_SCOPE_SECRET_TOKEN_777"},
    ]

    res_a = build_index(chunks_a, corpus_id="c1", workspace_id="ws_a", client=client, config=e5_cfg, embedder=_fake_embedder(4), dimension=4)
    res_b = build_index(chunks_b, corpus_id="c1", workspace_id="ws_b", client=client, config=e5_cfg, embedder=_fake_embedder(4), dimension=4)
    assert res_a == {"indexed": 2, "failed": 0, "scope_count": 2}
    assert res_b == {"indexed": 1, "failed": 0, "scope_count": 1}

    # Exhaustive model identity check passes on non-empty E5 collection
    check_model_exhaustive(client, e5_cfg)

    # Cross-workspace isolation & BM25 invalidation
    engine = RetrievalEngine(client=client, config=e5_cfg, query_embedder=lambda q: [0.8, 0.6, 0.0, 0.0])
    hits_a = engine.retrieve("PRIVATE_SCOPE_SECRET_TOKEN_777", "hybrid_rrf", top_k=5, corpus_id="c1", workspace_id="ws_a")
    assert all(h["workspace_id"] == "ws_a" and "PRIVATE_SCOPE_SECRET_TOKEN_777" not in h["text"] for h in hits_a)
    hits_b = engine.retrieve("PRIVATE_SCOPE_SECRET_TOKEN_777", "bm25", top_k=5, corpus_id="c1", workspace_id="ws_b")
    assert len(hits_b) == 1 and hits_b[0]["chunk_id"] == "b1"

    # Mixed-model rejection: attempting to read E5 collection with MiniLM config MUST raise ValueError
    minilm_wrong_col = RetrievalConfig(
        embedding_model="sentence-transformers/paraphrase-multilingual-MiniLM-L12-v2",
        collection="dsa_chunks_v2_e5",
        qdrant_mode="memory",
    )
    with pytest.raises(ValueError, match="Embedding model mismatch"):
        check_model(client, minilm_wrong_col)
    with pytest.raises(ValueError, match="uses model"):
        check_model_exhaustive(client, minilm_wrong_col)

    # Missing embedding_model metadata rejection
    client.upsert(
        "dsa_chunks_v2_e5",
        points=[models.PointStruct(id="00000000-0000-0000-0000-000000000099", vector={DENSE_VECTOR_NAME: [1.0, 0.0, 0.0, 0.0]}, payload={"chunk_id": "bad", "text": "x"})],
        wait=True,
    )
    with pytest.raises(ValueError, match="no embedding_model metadata"):
        check_model_exhaustive(client, e5_cfg)
    client.close()


def test_rollback_rehearsal_preserves_both_minilm_v1_and_e5_v2_collections():
    client = QdrantClient(":memory:")
    legacy_cfg = RetrievalConfig(
        embedding_model="sentence-transformers/paraphrase-multilingual-MiniLM-L12-v2",
        collection="dsa_chunks_v1",
        qdrant_mode="memory",
        reranker_model=None,
    )
    e5_cfg = RetrievalConfig(
        embedding_model="intfloat/multilingual-e5-small",
        collection="dsa_chunks_v2_e5",
        qdrant_mode="memory",
        reranker_model=None,
    )
    sample = [{"chunk_id": "c1", "document_id": "d1", "filename": "dsa.pdf", "page": 1, "section": "Intro", "text": "Cấu trúc dữ liệu ngăn xếp LIFO."}]
    build_index(sample, corpus_id="c", workspace_id="w", client=client, config=legacy_cfg, embedder=_fake_embedder(4), dimension=4)
    build_index(sample, corpus_id="c", workspace_id="w", client=client, config=e5_cfg, embedder=_fake_embedder(4), dimension=4)

    # Forward (E5 v2) retrieval works
    e5_engine = RetrievalEngine(client=client, config=e5_cfg, query_embedder=lambda q: [0.8, 0.6, 0.0, 0.0])
    assert len(e5_engine.retrieve("ngăn xếp", "hybrid_rrf", top_k=3, corpus_id="c", workspace_id="w")) == 1

    # Rollback (MiniLM v1) retrieval still works with legacy collection intact
    legacy_engine = RetrievalEngine(client=client, config=legacy_cfg, query_embedder=lambda q: [0.8, 0.6, 0.0, 0.0])
    assert len(legacy_engine.retrieve("ngăn xếp", "hybrid_rrf", top_k=3, corpus_id="c", workspace_id="w")) == 1
    assert client.collection_exists("dsa_chunks_v1") and client.collection_exists("dsa_chunks_v2_e5")
    client.close()


def test_ready_endpoint_reports_active_collection_and_embedding_model():
    mock_client = MagicMock()
    mock_client.get_collections.return_value = MagicMock(collections=[])
    cfg = RetrievalConfig.from_yaml(MVP_YAML)
    fake_engine = MagicMock(client=mock_client, config=cfg)

    prev_engine = getattr(main.app.state, "retrieval_engine", None)
    prev_auth = getattr(main.app.state, "auth_service", None)
    main.app.state.retrieval_engine = fake_engine
    main.app.state.auth_service = None
    try:
        client = TestClient(main.app)
        resp = client.get("/ready")
        assert resp.status_code == 200
        body = resp.json()
        assert body["status"] == "ready"
        assert body["collection"] == "dsa_chunks_v2_e5"
        assert body["embedding_model"] == "intfloat/multilingual-e5-small"
    finally:
        main.app.state.retrieval_engine = prev_engine
        main.app.state.auth_service = prev_auth


def test_shared_config_loader_used_by_backend_and_cli_without_main_import(monkeypatch):
    """C39: Backend and indexing CLI share app.retrieval.config.load_retrieval_config."""
    from app.retrieval.config import load_retrieval_config

    indexing_src = (PROJECT_ROOT / "backend" / "app" / "retrieval" / "indexing.py").read_text(encoding="utf-8")
    assert "from app.main import" not in indexing_src
    assert "from .config import load_retrieval_config" in indexing_src

    monkeypatch.delenv("RETRIEVAL_CONFIG_PATH", raising=False)
    monkeypatch.delenv("QDRANT_MODE", raising=False)
    monkeypatch.delenv("QDRANT_URL", raising=False)
    cfg_shared = load_retrieval_config()
    cfg_main = main.load_retrieval_config()
    assert cfg_shared == cfg_main
    assert cfg_shared.embedding_model == "intfloat/multilingual-e5-small"
    assert cfg_shared.collection == "dsa_chunks_v2_e5"

