"""Exercise the PR #23 warmup alongside the State 6 application lifespan."""
from concurrent.futures import ThreadPoolExecutor
import sys
from threading import Barrier, Event
from types import SimpleNamespace
from unittest.mock import Mock

from fastapi.testclient import TestClient
import pytest

from app import main
from app.retrieval import embeddings, reranker
from app.retrieval.config import RetrievalConfig


def test_backend_is_ready_while_models_warm_up(monkeypatch, api_settings):
    config = RetrievalConfig(
        embedding_model="test-embedding", embedding_device="cpu",
        reranker_model="test-reranker", reranker_device="cpu", reranker_max_length=256,
    )
    client = SimpleNamespace(get_collections=Mock(return_value=[]), close=Mock())
    monkeypatch.setattr(main, "RetrievalEngine", lambda **_: SimpleNamespace(config=config, client=client))
    monkeypatch.setattr(main, "load_retrieval_config", lambda: config)
    monkeypatch.setitem(main.app.state._state, "auth_settings", api_settings)
    monkeypatch.setitem(main.app.state._state, "study_sessions", SimpleNamespace(cleanup=Mock()))
    monkeypatch.setitem(main.app.state._state, "retrieval_engine", None)
    monkeypatch.setitem(main.app.state._state, "retrieval_config", None)

    started, release, completed = Event(), Event(), Event()

    def load_embedding(*args):
        started.set()
        assert release.wait(timeout=5)

    def load_reranker(*args):
        completed.set()

    embed = Mock(side_effect=load_embedding)
    rerank = Mock(side_effect=load_reranker)
    monkeypatch.setattr(embeddings, "_get_model", embed)
    monkeypatch.setattr(reranker, "_get_model", rerank)

    with TestClient(main.app) as api:
        try:
            assert started.wait(timeout=5)
            assert api.get("/ready").status_code == 200
            assert api.get("/api/auth/me").status_code == 401
            assert not completed.is_set()
        finally:
            release.set()
        assert completed.wait(timeout=5)
        embed.assert_called_once_with("test-embedding", "cpu")
        rerank.assert_called_once_with("test-reranker", "cpu", 256)
    client.close.assert_called_once()
    assert main.app.state.auth_service is None


@pytest.mark.parametrize(
    ("loader", "constructor", "args"),
    [
        (embeddings._get_model, "SentenceTransformer", ("test-embedding", "cpu")),
        (reranker._get_model, "CrossEncoder", ("test-reranker", "cpu", 256)),
    ],
)
def test_concurrent_model_lookup_constructs_once(monkeypatch, loader, constructor, args):
    requests = Barrier(3, timeout=5)
    entered, duplicate, release = Event(), Event(), Event()

    def load(*args, **kwargs):
        if entered.is_set():
            duplicate.set()
        entered.set()
        assert release.wait(timeout=5)
        return object()

    factory = Mock(side_effect=load)
    monkeypatch.setitem(sys.modules, "sentence_transformers", SimpleNamespace(**{constructor: factory}))

    def request():
        requests.wait()
        return loader(*args)

    loader.cache_clear()
    try:
        with ThreadPoolExecutor(max_workers=2) as pool:
            first, second = [pool.submit(request) for _ in range(2)]
            try:
                requests.wait()
                assert entered.wait(timeout=5)
                assert not duplicate.wait(timeout=0.2)
            finally:
                release.set()
            assert first.result(timeout=5) is second.result(timeout=5)
        factory.assert_called_once()
    finally:
        loader.cache_clear()
