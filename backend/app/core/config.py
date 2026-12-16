"""Application settings — đọc từ backend/.env qua pydantic-settings."""
from __future__ import annotations

from pathlib import Path
from pydantic import Field, SecretStr
from pydantic_settings import BaseSettings, SettingsConfigDict

_BACKEND_DIR = Path(__file__).resolve().parents[2]


class Settings(BaseSettings):
    APP_NAME: str = "DSA Study Assistant AI Agent"
    ENV: str = "development"
    HOST: str = "0.0.0.0"
    PORT: int = 8000

    # ── Vector DB & Practice Execution ───────────────────────────────────────
    # Note: QDRANT_MODE / QDRANT_URL are read directly from os.environ by retrieval/config.py.
    PRACTICE_API_DATABASE_URL: SecretStr | None = None
    PRACTICE_EXECUTION_ENABLED: bool = False
    PRACTICE_EXECUTION_API_DATABASE_URL: SecretStr | None = None
    PRACTICE_EXECUTION_WORKER_ROLE: str = ""

    GROQ_API_KEY: SecretStr | None = None
    GROQ_API_KEY_CHAT: SecretStr | None = None
    GROQ_API_KEY_QUIZ: SecretStr | None = None
    GROQ_API_KEY_ROADMAP: SecretStr | None = None
    GROQ_API_KEY_TUTOR: SecretStr | None = None
    GROQ_BASE_URL: str = "https://api.groq.com/openai/v1"
    GROQ_MODEL: str = "openai/gpt-oss-120b"
    # Set these to verified account/model limits. A positive GROQ_TOKENS_PER_MINUTE is
    # mandatory for live calls (fail-closed) unless GROQ_ALLOW_UNCONFIGURED_QUOTA=true
    # is explicitly opted in for local dev/mock tests; disable bypass for live acceptance.
    GROQ_REQUESTS_PER_MINUTE: int = Field(0, ge=0)
    GROQ_TOKENS_PER_MINUTE: int = Field(0, ge=0)
    GROQ_REQUESTS_PER_DAY: int = Field(0, ge=0)
    GROQ_TOKENS_PER_DAY: int = Field(0, ge=0)
    GROQ_ALLOW_UNCONFIGURED_QUOTA: bool = False
    LLM_CHAT_TIMEOUT: float = Field(30, gt=0, le=300)
    LLM_QUIZ_GENERATION_TIMEOUT: float = Field(90, gt=0, le=300)
    LLM_QUIZ_VERIFICATION_TIMEOUT: float = Field(40, gt=0, le=300)
    LLM_REVISION_TIMEOUT: float = Field(45, gt=0, le=300)
    LLM_TUTOR_TIMEOUT: float = Field(45, gt=0, le=300)
    CHAT_REQUEST_TIMEOUT: float = Field(90, gt=0, le=900)
    QUIZ_REQUEST_TIMEOUT: float = Field(240, gt=0, le=900)
    REVISION_REQUEST_TIMEOUT: float = Field(240, gt=0, le=900)
    TUTOR_REQUEST_TIMEOUT: float = Field(90, gt=0, le=900)
    TUTOR_RATE_LIMIT_PER_MINUTE: int = Field(10, ge=1, le=120)
    TUTOR_RATE_LIMIT_PER_DAY: int = Field(60, ge=1, le=1000)
    TUTOR_MAX_ADMISSION_TOKENS: int = Field(3800, ge=512, le=8000)
    TUTOR_MAX_COMPLETION_TOKENS: int = Field(1500, ge=128, le=4000)
    TUTOR_RAG_ENABLED: bool = False
    TUTOR_SYSTEM_MANIFEST_PATH: Path = _BACKEND_DIR.parent / "data" / "corpus" / "system_dsa_v1" / "manifest.json"
    ROADMAP_MAX_TOPICS: int = Field(20, ge=1, le=60)
    ROADMAP_SOURCE_BUDGET: int = Field(14000, ge=1000, le=48000)
    SESSION_TTL_SECONDS: int = Field(8 * 3600, gt=0)
    SESSION_CLEANUP_SECONDS: int = Field(300, gt=0)
    SESSION_RUNTIME_DIR: Path = _BACKEND_DIR.parent / "data" / "runtime"
    EXPORT_DEBUG_CHUNKS: bool = False
    CHUNKING_STRATEGY: str = "recursive"  # "recursive" | "token_aware"
    CHUNK_MAX_TOKENS: int = Field(112, ge=32, le=512)
    CHUNK_OVERLAP_TOKENS: int = Field(20, ge=0, le=128)

    # ── State 8.1 OCR (Scanned PDF, Embedded Images & Standalone PNG/JPG) ───
    OCR_ENABLED: bool = True
    OCR_LANGUAGES: str = "vi,en"
    OCR_DEVICE: str = "auto"  # "auto" | "cpu" | "cuda"
    OCR_DPI: int = Field(150, ge=72, le=400)
    OCR_MIN_PAGE_TEXT_CHARS: int = Field(30, ge=0, le=500)
    OCR_EXTRACT_EMBEDDED_IMAGES: bool = True
    OCR_MIN_IMAGE_WIDTH: int = Field(120, ge=16)
    OCR_MIN_IMAGE_HEIGHT: int = Field(50, ge=16)
    OCR_MAX_IMAGE_SIDE: int = Field(1400, ge=400, le=4000)
    OCR_MAX_IMAGE_PIXELS: int = Field(25_000_000, ge=1_000_000, le=100_000_000)
    OCR_MIN_CONFIDENCE: float = Field(0.25, ge=0.0, le=1.0)
    OCR_LOW_CONFIDENCE_THRESHOLD: float = Field(0.50, ge=0.0, le=1.0)
    OCR_MAX_PAGES: int = Field(100, ge=1, le=200)
    OCR_MAX_IMAGES: int = Field(200, ge=1, le=500)
    # Soft per-document wall-clock deadline checked between OCR page/image calls
    # (does not forcibly preempt an in-flight EasyOCR call).
    OCR_TIMEOUT_SECONDS: float = Field(300.0, gt=0.0, le=600.0)
    OCR_MODEL_DIR: Path | None = None

    @property
    def upload_dir(self) -> Path:
        return Path(self.SESSION_RUNTIME_DIR) / "uploads"

    def request_timeout(self, task: str) -> float:
        return getattr(self, f"{task.upper()}_REQUEST_TIMEOUT")

    # State 8.2: Conversational RAG (Hybrid Contextual Resolution & Adaptive Retrieval)
    CONVERSATIONAL_REWRITING_ENABLED: bool = True
    CONVERSATIONAL_LLM_REWRITE_ENABLED: bool = True
    CONVERSATIONAL_EVIDENCE_REUSE_ENABLED: bool = True
    CONVERSATIONAL_CONTEXT_SELECTION_ENABLED: bool = True
    CHAT_HISTORY_MAX_TOKENS: int = Field(default=320, ge=64, le=1200)
    CONVERSATIONAL_STATE_TTL_SECONDS: float = Field(default=3600.0, ge=60.0, le=86400.0)

    # State 8.4: Topic-based Quiz Optimization (default: topic_based; preserves document_grounded)
    QUIZ_DEFAULT_GENERATION_MODE: str = "topic_based"  # "topic_based" | "document_grounded"
    QUIZ_ENABLE_E5_DEDUP: bool = True

    model_config = SettingsConfigDict(
        env_file=(_BACKEND_DIR.parent / ".env", _BACKEND_DIR / ".env", ".env"),
        env_file_encoding="utf-8",
        extra="ignore",
    )


settings = Settings()
