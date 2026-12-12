"""Central retrieval configuration and shared runtime config loader."""
from dataclasses import dataclass, replace
import logging
from pathlib import Path
import os

PROJECT_ROOT = Path(__file__).resolve().parents[3]
logger = logging.getLogger(__name__)


@dataclass(frozen=True)
class RetrievalConfig:
    embedding_model: str = "sentence-transformers/paraphrase-multilingual-MiniLM-L12-v2"
    reranker_model: str | None = None
    collection: str = "dsa_chunks_v1"
    qdrant_mode: str = "local"
    qdrant_path: str = str(PROJECT_ROOT / "data" / "runtime" / "qdrant_local")
    qdrant_url: str | None = None
    candidate_top_k: int = 20
    # C41: Explicit per-branch pre-RRF candidate depth (independent of rrf_k).
    # None preserves legacy behavior (pre_rrf_k = candidate_k); E5 profile sets 60.
    pre_rrf_top_k: int | None = None
    final_top_k: int = 5
    rrf_k: int = 60
    bm25_k1: float = 1.5
    bm25_b: float = 0.75
    accent_insensitive: bool = False
    batch_size: int = 32
    # Device selection: "cpu", "cuda", or "auto" (detect CUDA availability).
    embedding_device: str = "cpu"
    reranker_device: str = "cpu"
    # Reranker batch size (separate from embedding batch_size).
    reranker_batch_size: int = 32
    # Maximum token length for reranker input pairs; 0 = model default.
    reranker_max_length: int = 0
    # BM25 cache TTL in seconds. When indexing and retrieval run in separate
    # processes, in-process invalidation alone is insufficient. A TTL caps how
    # long a stale cache can persist. Set to 0 to disable caching entirely.
    bm25_cache_ttl: int = 300
    # Maximum number of BM25 scope caches kept in memory.
    bm25_cache_max_entries: int = 16

    @classmethod
    def from_yaml(cls, path):
        import yaml
        with open(path, encoding="utf-8") as f:
            data = yaml.safe_load(f) or {}
        if not isinstance(data, dict):
            raise ValueError("retrieval configuration must be a mapping")
        return cls(**data)

    @classmethod
    def from_env(cls):
        return cls(qdrant_mode=os.getenv("QDRANT_MODE", "local"), qdrant_path=os.getenv("QDRANT_PATH", cls.qdrant_path), qdrant_url=os.getenv("QDRANT_URL"))


def load_retrieval_config(*, config_dir: Path | None = None) -> RetrievalConfig:
    """Shared side-effect-free config loader used by Backend FastAPI and indexing CLI (C39).

    Precedence:
    1. RETRIEVAL_CONFIG_PATH env var (must exist if set)
    2. configs/retrieval.mvp.yaml
    3. configs/retrieval.example.yaml
    4. RetrievalConfig.from_env()
    Then applies QDRANT_MODE and QDRANT_URL environment overrides.
    """
    explicit = os.getenv("RETRIEVAL_CONFIG_PATH", "").strip()
    if explicit:
        path = Path(explicit).expanduser()
        if not path.is_file():
            raise FileNotFoundError(f"RETRIEVAL_CONFIG_PATH does not exist: {path}")
    else:
        resolved_dir = config_dir if config_dir is not None else (PROJECT_ROOT / "configs")
        path = next(
            (
                candidate
                for candidate in (
                    resolved_dir / "retrieval.mvp.yaml",
                    resolved_dir / "retrieval.example.yaml",
                )
                if candidate.is_file()
            ),
            None,
        )
    if path is None:
        logger.warning("Retrieval YAML not found; using environment/defaults")
        config = RetrievalConfig.from_env()
    else:
        logger.info("Loading retrieval config from: %s", path)
        config = RetrievalConfig.from_yaml(path)
    overrides: dict[str, str] = {}
    if os.getenv("QDRANT_MODE"):
        overrides["qdrant_mode"] = os.environ["QDRANT_MODE"]
    if os.getenv("QDRANT_URL"):
        overrides["qdrant_url"] = os.environ["QDRANT_URL"]
    if overrides:
        config = replace(config, **overrides)
    if config.qdrant_mode == "server" and not config.qdrant_url:
        raise ValueError("QDRANT_URL must be set when QDRANT_MODE=server")
    return config
