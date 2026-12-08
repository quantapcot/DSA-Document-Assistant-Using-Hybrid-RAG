"""Lazy, normalized sentence embeddings with configurable device."""
from functools import lru_cache
import logging
import threading
import numpy as np
from .config import RetrievalConfig

logger = logging.getLogger(__name__)
DEFAULT_MODEL = RetrievalConfig.embedding_model
_MODEL_LOAD_LOCK = threading.Lock()


def resolve_device(device: str) -> str:
    """Return a concrete PyTorch device string.

    Accepts ``"cpu"``, ``"cuda"`` or ``"auto"``.  When *auto* is chosen,
    CUDA is selected only if ``torch.cuda.is_available()`` returns True;
    otherwise it falls back to CPU with an informational log message.
    """
    if device in ("cpu", "cuda"):
        return device
    if device == "auto":
        try:
            import torch
            if torch.cuda.is_available():
                logger.info("Auto-detected CUDA device for embeddings")
                return "cuda"
        except ImportError:
            pass
        logger.info("CUDA unavailable; falling back to CPU for embeddings")
        return "cpu"
    raise ValueError(f"Unknown device '{device}'; choose cpu, cuda, or auto")


@lru_cache(maxsize=4)
def _load_cached_model(model_name: str, resolved_device: str):
    """Load and cache a SentenceTransformer keyed by effective (model_name, resolved_device)."""
    try:
        from sentence_transformers import SentenceTransformer
    except ImportError as exc:
        raise RuntimeError("Install sentence-transformers to use dense retrieval") from exc
    logger.info("Loading embedding model %s on %s", model_name, resolved_device)
    model = SentenceTransformer(model_name, device=resolved_device)
    try:
        actual_device = str(model.device)
    except Exception:
        actual_device = resolved_device
    logger.info(
        "Embedding model %s initialized successfully on actual device: %s",
        model_name, actual_device,
    )
    return model


def _get_model(model_name: str, device: str = "cpu"):
    """Thread-safe lookup that resolves effective device before the LRU cache."""
    resolved = resolve_device(device)
    with _MODEL_LOAD_LOCK:
        return _load_cached_model(model_name, resolved)


_get_model.cache_clear = _load_cached_model.cache_clear
_get_model.cache_info = _load_cached_model.cache_info


def embedding_dimension(model_name=DEFAULT_MODEL, *, device: str = "cpu"):
    model = _get_model(model_name, device)
    if hasattr(model, "get_embedding_dimension"):
        dim = model.get_embedding_dimension()
    else:
        dim = model.get_sentence_embedding_dimension()
    if not isinstance(dim, int) or dim <= 0:
        raise ValueError("Embedding model did not report a valid dimension")
    return dim


def _format_for_model(texts, model_name: str, *, is_query: bool) -> list[str]:
    """Apply required asymmetric prefixes for E5 models without altering MiniLM or other encoders."""
    if "e5" in str(model_name or "").lower():
        prefix = "query: " if is_query else "passage: "
        return [t if str(t).startswith(prefix) else f"{prefix}{t}" for t in texts]
    return list(texts)


def embed_texts(texts, model_name=DEFAULT_MODEL, batch_size=32, *, device: str = "cpu", is_query: bool = False):
    if not texts:
        return []
    model = _get_model(model_name, device)
    prepared = _format_for_model(texts, model_name, is_query=is_query)
    vectors = np.asarray(model.encode(prepared, batch_size=batch_size, show_progress_bar=False, normalize_embeddings=True), dtype=float)
    dim = embedding_dimension(model_name, device=device)
    if vectors.shape != (len(texts), dim) or not np.isfinite(vectors).all():
        raise ValueError("Embedding output shape or values are invalid")
    norms = np.linalg.norm(vectors, axis=1, keepdims=True)
    if np.any(norms == 0):
        raise ValueError("Embedding model returned a zero vector")
    return (vectors / norms).tolist()


def embed_query(query, model_name=DEFAULT_MODEL, *, device: str = "cpu"):
    if not query.strip():
        return []
    return embed_texts([query], model_name, device=device, is_query=True)[0]
