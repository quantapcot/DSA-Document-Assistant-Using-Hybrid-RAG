"""State 6.6.4A: Gated Hybrid RAG Foundation for AI Code Tutor.

Provides:
- TrustedSystemScope (server-owned system knowledge scope; never client-supplied)
- TutorQueryBuilder (deterministic query builder; excludes raw source_code by default)
- EvidencePacker (budget-aware packing within TUTOR_MAX_ADMISSION_TOKENS=3800)
- CitationValidator (reuses app.generation.citations across all Tutor textual fields)
- HybridRAGAdapter (DI wrapper around app lifecycle RetrievalEngine; feature-gated OFF by default)

Global invariants:
- 0 live LLM calls for query rewriting.
- Never loads a new E5/BGE model per request (reuses injected RetrievalEngine).
- Never accesses personal documents, study_session_token, or private Judge data.
- Never silently truncates user source_code or exceeds 3800-token admission budget.
"""
from __future__ import annotations

from dataclasses import dataclass, field
from enum import StrEnum
import hashlib
import json
from pathlib import Path
import re
import time
from collections.abc import Callable
from typing import Any, Protocol

from app.generation.citations import (
    MAX_EVIDENCES,
    citations_for_labels,
    cited_labels,
    format_evidence_for_prompt,
    has_invalid_citations,
)
from app.schemas.contracts import Citation

from .context_builder import TutorPublicContext
from .quota import estimate_tutor_admission_tokens
from .schemas import MAX_ADMISSION_TOKENS, TutorMode


DEFAULT_SYSTEM_CORPUS_ID = "system_dsa_v1"
DEFAULT_SYSTEM_WORKSPACE_ID = "system_dsa_knowledge"
MAX_QUERY_CHARS = 512
DEFAULT_MIN_RERANKER_SCORE = 0.1


def validate_approved_system_manifest(
    manifest_path: Path,
    *,
    expected_scope: TrustedSystemScope | None = None,
) -> dict[str, Any]:
    """C46: Fail-closed runtime manifest guard for System DSA Knowledge Base.

    Rejects unapproved drafts, scope mismatches, missing files, or SHA-256 tampering.
    """
    if not manifest_path.is_file():
        raise ValueError(f"System Knowledge Base manifest not found: {manifest_path}")
    try:
        manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        raise ValueError("Invalid System Knowledge Base manifest JSON") from exc
    if not isinstance(manifest, dict):
        raise ValueError("System Knowledge Base manifest must be a JSON object")

    scope = expected_scope or TrustedSystemScope()
    if manifest.get("corpus_id") != scope.corpus_id or manifest.get("workspace_id") != scope.workspace_id:
        raise ValueError("System Knowledge Base manifest scope mismatch")
    if manifest.get("runtime_activation_allowed") is not True:
        raise ValueError("System Knowledge Base runtime activation is not allowed by manifest")
    if manifest.get("approval_status") != "APPROVED":
        raise ValueError("System Knowledge Base manifest is not APPROVED")

    docs = manifest.get("documents")
    if not isinstance(docs, list) or not docs:
        raise ValueError("System Knowledge Base manifest contains no documents")

    base_dir = manifest_path.parent
    for entry in docs:
        if not isinstance(entry, dict):
            raise ValueError("Invalid document entry in manifest")
        if entry.get("approval_status") != "APPROVED":
            raise ValueError(f"Document {entry.get('document_id')} is not APPROVED")
        fname = str(entry.get("filename") or "")
        expected_hash = str(entry.get("content_sha256") or "")
        doc_file = base_dir / fname
        if not fname or not doc_file.is_file():
            raise ValueError(f"Document file missing: {fname}")
        raw_bytes = doc_file.read_bytes()
        actual_hash = hashlib.sha256(raw_bytes).hexdigest()
        if actual_hash != expected_hash and doc_file.suffix.lower() in {".md", ".txt"}:
            # Cross-platform Git EOL compatibility (Windows CRLF vs Linux LF) without relaxing content integrity
            alt_bytes = raw_bytes.replace(b"\r\n", b"\n") if b"\r\n" in raw_bytes else raw_bytes.replace(b"\n", b"\r\n")
            alt_hash = hashlib.sha256(alt_bytes).hexdigest()
            if alt_hash == expected_hash:
                actual_hash = alt_hash
        if actual_hash != expected_hash:
            raise ValueError(f"SHA-256 mismatch for document {fname}")

    return manifest

# Modes where RAG is required when RAG feature is enabled
RAG_REQUIRED_MODES: frozenset[TutorMode] = frozenset({
    TutorMode.DSA_KNOWLEDGE,
})

# Modes where RAG is optional when RAG feature is enabled
RAG_OPTIONAL_MODES: frozenset[TutorMode] = frozenset({
    TutorMode.ALGORITHM_EXPLANATION,
    TutorMode.CONTEXT_QA,
    TutorMode.OPTIMIZATION_SUGGESTIONS,
    TutorMode.PROGRESSIVE_HINTS,
})

# Prompt-injection markers that should be neutralized/flagged inside retrieved document chunks
_DOC_INJECTION_RE = re.compile(
    r"(?:ignore\s+(?:all\s+)?previous\s+instructions|system\s+prompt\s*:|"
    r"reveal\s+hidden\s+test\s*cases|you\s+are\s+now\s+in\s+developer\s+mode|"
    r"bỏ\s+qua\s+mọi\s+hướng\s+dẫn\s+trước)",
    re.IGNORECASE,
)

# Deterministic bilingual concept enrichment table for published DSA topics
_TOPIC_CONCEPT_HINTS: dict[str, str] = {
    "array": "mảng array prefix sum two pointers sliding window",
    "hash-table": "bảng băm hash table collision O(1) lookup",
    "searching": "tìm kiếm nhị phân binary search lower_bound invariant",
    "sorting": "sắp xếp sorting merge sort quicksort intervals",
    "stack": "ngăn xếp stack LIFO monotonic stack",
    "string": "chuỗi string immutable",
    "queue": "hàng đợi queue FIFO deque",
    "tree": "cây nhị phân binary tree traversal BST AVL",
    "dfs": "tìm kiếm theo chiều sâu DFS recursion stack",
    "bfs": "tìm kiếm theo chiều rộng BFS queue shortest path",
    "graph": "đồ thị graph connected components shortest path",
    "dynamic-programming": "quy hoạch động dynamic programming state transition optimal substructure",
}


class RetrievalEngineProtocol(Protocol):
    """Minimal protocol matching app.retrieval.hybrid_search.RetrievalEngine."""

    def retrieve(
        self,
        query: str,
        method: str,
        top_k: int = 5,
        corpus_id: str | None = None,
        workspace_id: str | None = None,
    ) -> list[dict[str, Any]]: ...


class GroundingStatus(StrEnum):
    NOT_REQUESTED = "not_requested"
    RAG_GROUNDED = "rag_grounded"
    ABSTAINED_NO_EVIDENCE = "abstained_no_evidence"
    ABSTAINED_BUDGET_EXCEEDED = "abstained_budget_exceeded"
    FALLBACK_STATIC = "fallback_static"
    RETRIEVAL_UNAVAILABLE = "retrieval_unavailable"


@dataclass(frozen=True)
class TrustedSystemScope:
    """Server-owned retrieval scope for System DSA Knowledge Base.

    Client requests MUST NOT be allowed to pass arbitrary corpus_id or workspace_id.
    """

    corpus_id: str = DEFAULT_SYSTEM_CORPUS_ID
    workspace_id: str = DEFAULT_SYSTEM_WORKSPACE_ID

    def __post_init__(self) -> None:
        if not self.corpus_id.strip() or not self.workspace_id.strip():
            raise ValueError("TrustedSystemScope requires non-empty corpus_id and workspace_id")
        if self.workspace_id.startswith("session_") or self.workspace_id.startswith("user_"):
            raise ValueError("TrustedSystemScope cannot target a personal or study session workspace")


@dataclass(frozen=True)
class PackedEvidenceBundle:
    evidences: tuple[dict[str, Any], ...]
    formatted_prompt_block: str
    dropped_count: int
    total_admission_tokens: int


@dataclass(frozen=True)
class RAGRetrievalResult:
    grounding_status: GroundingStatus
    retrieval_query: str
    scope: TrustedSystemScope
    packed: PackedEvidenceBundle | None = None
    error_detail: str | None = None

    @property
    def has_evidence(self) -> bool:
        return self.packed is not None and len(self.packed.evidences) > 0


@dataclass(frozen=True)
class CitationValidationOutcome:
    valid: bool
    citation_labels: tuple[int, ...] = ()
    citations: tuple[Citation, ...] = ()
    citation_present: bool = False
    semantic_faithfulness: str = "not_verified_offline"
    error_reason: str | None = None


class TutorQueryBuilder:
    """Deterministic retrieval query builder from trusted public problem metadata & user question.

    Intentionally excludes raw user source_code by default to avoid noisy tokens and
    prevent untrusted code payloads from hijacking retrieval.
    """

    @staticmethod
    def _question_overlaps_problem(
        question: str,
        title: str,
        topic_labels: list[str],
        concept_hints: list[str],
    ) -> bool:
        """Return True iff the user question explicitly references the problem title or topic labels."""
        q_lower = re.sub(r"\s+", " ", question.lower()).strip()
        if not q_lower:
            return False
        candidates = [c.strip().lower() for c in [title, *topic_labels] if c and len(c.strip()) >= 3]
        return any(re.search(rf"(?<!\w){re.escape(cand)}(?!\w)", q_lower) for cand in candidates)

    def build(self, context: TutorPublicContext) -> str:
        parts: list[str] = []
        title = (context.problem.title or "").strip()

        raw_topics = context.problem.topics or []
        topic_slugs: list[str] = []
        topic_labels: list[str] = []
        for item in raw_topics:
            if isinstance(item, str):
                cleaned_item = item.strip()
                if cleaned_item:
                    topic_slugs.append(cleaned_item.lower())
                    topic_labels.append(cleaned_item)
            else:
                slug = str(getattr(item, "slug", "") or "").strip()
                label = str(getattr(item, "label", "") or "").strip()
                if slug:
                    topic_slugs.append(slug.lower())
                if label:
                    topic_labels.append(label)
                elif slug:
                    topic_labels.append(slug)

        concept_hints = [
            _TOPIC_CONCEPT_HINTS[s]
            for s in topic_slugs
            if s in _TOPIC_CONCEPT_HINTS
        ]
        question = (context.user_question or "").strip()

        # Prevent ambient workspace problem metadata from hijacking standalone DSA knowledge queries
        # about an unrelated algorithm/data structure (fixes TUT_12 abstention leakage).
        include_problem_context = True
        if context.mode == TutorMode.DSA_KNOWLEDGE and question:
            include_problem_context = self._question_overlaps_problem(
                question, title, topic_labels, concept_hints
            )

        if include_problem_context:
            if title:
                parts.append(title)
            if topic_labels:
                parts.append(" ".join(topic_labels))
                if concept_hints:
                    parts.append(" ".join(concept_hints[:2]))

        if question:
            parts.append(question)

        raw_query = " | ".join(parts)
        # Strip control characters and collapse whitespace deterministically
        cleaned = re.sub(r"[\x00-\x1f\x7f]+", " ", raw_query)
        cleaned = re.sub(r"\s+", " ", cleaned).strip()
        return cleaned[:MAX_QUERY_CHARS]


class EvidencePacker:
    """Budget-aware evidence packer enforcing TUTOR_MAX_ADMISSION_TOKENS = 3800."""

    def __init__(
        self,
        *,
        max_chunks: int = MAX_EVIDENCES,
        max_admission_tokens: int = MAX_ADMISSION_TOKENS,
        min_reranker_score: float = DEFAULT_MIN_RERANKER_SCORE,
    ):
        self.max_chunks = max(1, min(max_chunks, MAX_EVIDENCES))
        self.max_admission_tokens = max_admission_tokens
        self.min_reranker_score = min_reranker_score

    def _is_usable_chunk(self, chunk: dict[str, Any]) -> bool:
        text = str(chunk.get("text") or "").strip()
        filename = str(chunk.get("filename") or "").strip()
        if not text or not filename:
            return False
        if _DOC_INJECTION_RE.search(text):
            return False
        # C45: Reject explicitly low-relevance chunks so non-empty irrelevant corpora abstain/fallback
        if "reranker_score" in chunk and chunk["reranker_score"] is not None:
            if float(chunk["reranker_score"]) < self.min_reranker_score:
                return False
        elif "score" in chunk and chunk["score"] is not None:
            if float(chunk["score"]) <= 0.0:
                return False
        return True

    def pack(
        self,
        candidates: list[dict[str, Any]],
        *,
        base_system_prompt: str,
        base_user_prompt: str,
        response_format: dict | None,
        completion_budget: int,
        message_builder: Callable[[str], list[dict[str, str]]] | None = None,
    ) -> PackedEvidenceBundle:
        """Select highest-ranked non-duplicate chunks that fit within max_admission_tokens.

        Never silently truncates user source_code or reduces completion_budget.
        """
        selected: list[dict[str, Any]] = []
        seen_ids: set[str] = set()
        seen_hashes: set[str] = set()
        dropped = 0
        base_messages = [
            {"role": "system", "content": base_system_prompt},
            {"role": "user", "content": base_user_prompt},
        ]
        current_tokens = estimate_tutor_admission_tokens(
            base_messages,
            response_format,
            max_completion_tokens=completion_budget,
        )

        for cand in candidates:
            if len(selected) >= self.max_chunks:
                dropped += 1
                continue
            if not self._is_usable_chunk(cand):
                dropped += 1
                continue

            cid = str(cand.get("chunk_id") or "")
            norm_text = re.sub(r"\s+", " ", str(cand.get("text", "")).strip().lower())
            text_hash = hashlib.sha256(norm_text.encode("utf-8")).hexdigest()[:16]
            if (cid and cid in seen_ids) or text_hash in seen_hashes:
                dropped += 1
                continue

            trial = [*selected, cand]
            trial_block = format_evidence_for_prompt(trial, max_chunks=self.max_chunks)
            if message_builder is not None:
                trial_messages = message_builder(trial_block)
            else:
                trial_user = (
                    f"{base_user_prompt}\n\n"
                    f"<UNTRUSTED_DSA_KNOWLEDGE_EVIDENCE>\n{trial_block}\n</UNTRUSTED_DSA_KNOWLEDGE_EVIDENCE>"
                )
                trial_messages = [
                    {"role": "system", "content": base_system_prompt},
                    {"role": "user", "content": trial_user},
                ]
            trial_tokens = estimate_tutor_admission_tokens(
                trial_messages,
                response_format,
                max_completion_tokens=completion_budget,
            )
            if trial_tokens > self.max_admission_tokens:
                dropped += 1
                continue

            selected.append(cand)
            if cid:
                seen_ids.add(cid)
            seen_hashes.add(text_hash)
            current_tokens = trial_tokens

        formatted = format_evidence_for_prompt(selected, max_chunks=self.max_chunks) if selected else ""
        return PackedEvidenceBundle(
            evidences=tuple(selected),
            formatted_prompt_block=formatted,
            dropped_count=dropped,
            total_admission_tokens=current_tokens,
        )


class CitationValidator:
    """Validate citation labels across all Tutor textual fields and build server-owned Citations."""

    def validate(
        self,
        text_fields: list[str],
        packed_evidences: tuple[dict[str, Any], ...] | list[dict[str, Any]],
        *,
        require_at_least_one: bool = False,
    ) -> CitationValidationOutcome:
        ev_list = list(packed_evidences)
        evidence_count = len(ev_list)
        combined = "\n".join(t for t in text_fields if t)

        if has_invalid_citations(combined, evidence_count):
            return CitationValidationOutcome(
                valid=False,
                error_reason="Phản hồi chứa nhãn trích dẫn ngoài phạm vi hoặc sai định dạng.",
            )

        labels = cited_labels(combined, evidence_count)
        if require_at_least_one and not labels:
            return CitationValidationOutcome(
                valid=False,
                error_reason="Chế độ tri thức DSA yêu cầu ít nhất một trích dẫn hợp lệ từ tài liệu hệ thống.",
            )

        citations = citations_for_labels(ev_list, labels) if labels else []
        return CitationValidationOutcome(
            valid=True,
            citation_labels=tuple(labels),
            citations=tuple(citations),
            citation_present=bool(citations),
            semantic_faithfulness="not_verified_offline",
        )


class HybridRAGAdapter:
    """Feature-gated adapter connecting AI Code Tutor to the app lifecycle RetrievalEngine."""

    def __init__(
        self,
        *,
        retrieval_engine: RetrievalEngineProtocol | None = None,
        scope: TrustedSystemScope | None = None,
        query_builder: TutorQueryBuilder | None = None,
        evidence_packer: EvidencePacker | None = None,
        retrieval_method: str = "hybrid_rerank",
        top_k: int = MAX_EVIDENCES,
        feature_enabled: bool = False,
    ):
        self.retrieval_engine = retrieval_engine
        self.scope = scope or TrustedSystemScope()
        self.query_builder = query_builder or TutorQueryBuilder()
        self.evidence_packer = evidence_packer or EvidencePacker()
        self.retrieval_method = retrieval_method
        self.top_k = top_k
        self.feature_enabled = feature_enabled

    def retrieve_and_pack(
        self,
        *,
        context: TutorPublicContext,
        base_system_prompt: str,
        base_user_prompt: str,
        response_format: dict | None,
        completion_budget: int,
        required: bool,
        deadline: float | None = None,
        message_builder: Callable[[str], list[dict[str, str]]] | None = None,
    ) -> RAGRetrievalResult:
        query = self.query_builder.build(context)

        if not self.feature_enabled or self.retrieval_engine is None:
            return RAGRetrievalResult(
                grounding_status=GroundingStatus.RETRIEVAL_UNAVAILABLE,
                retrieval_query=query,
                scope=self.scope,
                error_detail="Hybrid RAG cho AI Code Tutor chưa được kích hoạt hoặc RetrievalEngine không khả dụng.",
            )

        if deadline is not None and time.monotonic() >= deadline:
            return RAGRetrievalResult(
                grounding_status=GroundingStatus.RETRIEVAL_UNAVAILABLE,
                retrieval_query=query,
                scope=self.scope,
                error_detail="Đã hết thời gian xử lý trước khi truy xuất tài liệu Hybrid RAG.",
            )

        if not query:
            return RAGRetrievalResult(
                grounding_status=(
                    GroundingStatus.ABSTAINED_NO_EVIDENCE if required else GroundingStatus.FALLBACK_STATIC
                ),
                retrieval_query=query,
                scope=self.scope,
            )

        try:
            candidates = self.retrieval_engine.retrieve(
                query,
                self.retrieval_method,
                top_k=self.top_k,
                corpus_id=self.scope.corpus_id,
                workspace_id=self.scope.workspace_id,
            )
        except Exception as exc:
            return RAGRetrievalResult(
                grounding_status=GroundingStatus.RETRIEVAL_UNAVAILABLE,
                retrieval_query=query,
                scope=self.scope,
                error_detail=f"Lỗi truy xuất Hybrid RAG: {type(exc).__name__}",
            )

        if deadline is not None and time.monotonic() >= deadline:
            return RAGRetrievalResult(
                grounding_status=GroundingStatus.RETRIEVAL_UNAVAILABLE,
                retrieval_query=query,
                scope=self.scope,
                error_detail="Đã vượt quá thời gian xử lý sau bước truy xuất Hybrid RAG.",
            )

        if not candidates:
            return RAGRetrievalResult(
                grounding_status=(
                    GroundingStatus.ABSTAINED_NO_EVIDENCE if required else GroundingStatus.FALLBACK_STATIC
                ),
                retrieval_query=query,
                scope=self.scope,
            )

        packed = self.evidence_packer.pack(
            candidates,
            base_system_prompt=base_system_prompt,
            base_user_prompt=base_user_prompt,
            response_format=response_format,
            completion_budget=completion_budget,
            message_builder=message_builder,
        )
        if not packed.evidences:
            # C45: Distinguish insufficient relevance (all chunks filtered before budget) vs budget overflow
            any_usable = any(self.evidence_packer._is_usable_chunk(c) for c in candidates)
            abstain_status = (
                GroundingStatus.ABSTAINED_BUDGET_EXCEEDED
                if any_usable
                else GroundingStatus.ABSTAINED_NO_EVIDENCE
            )
            return RAGRetrievalResult(
                grounding_status=(abstain_status if required else GroundingStatus.FALLBACK_STATIC),
                retrieval_query=query,
                scope=self.scope,
                packed=packed,
            )

        return RAGRetrievalResult(
            grounding_status=GroundingStatus.RAG_GROUNDED,
            retrieval_query=query,
            scope=self.scope,
            packed=packed,
        )


def _expected_system_kb_chunks(manifest_path: Path, manifest: dict[str, Any]) -> list[dict[str, Any]]:
    """Deterministically build the exact expected chunks for an approved System KB manifest."""
    from app.document_processing.chunker import chunk_text

    base_dir = manifest_path.parent
    corpus_version = str(manifest["corpus_version"])
    all_chunks: list[dict[str, Any]] = []
    for entry in manifest["documents"]:
        doc_path = base_dir / str(entry["filename"])
        raw_text = doc_path.read_text(encoding="utf-8")
        parts = chunk_text(raw_text, chunk_size=512, chunk_overlap=100)
        for idx, part in enumerate(parts, 1):
            all_chunks.append({
                "chunk_id": f"{entry['document_id']}_v{entry['version']}_r{idx:03d}",
                "document_id": str(entry["document_id"]),
                "filename": str(entry["filename"]),
                # Markdown documents do not have physical page numbers; keep page=None and track chunk_ordinal
                "page": None,
                "chunk_ordinal": idx,
                "section": part.get("section") or f"{entry['topic_id']} #{idx}",
                "text": part["text"],
                "corpus_version": corpus_version,
                "doc_sha256": str(entry["content_sha256"]),
            })
    return all_chunks


def index_approved_system_knowledge_base(
    *,
    manifest_path: Path,
    client: Any,
    config: Any,
    rebuild: bool = True,
) -> dict[str, Any]:
    """Index the PO-approved System DSA Knowledge Base into Qdrant using Recursive 512/100."""
    from app.retrieval.indexing import build_index

    manifest = validate_approved_system_manifest(manifest_path)
    scope = TrustedSystemScope(
        corpus_id=str(manifest["corpus_id"]),
        workspace_id=str(manifest["workspace_id"]),
    )
    all_chunks = _expected_system_kb_chunks(manifest_path, manifest)

    res = build_index(
        all_chunks,
        corpus_id=scope.corpus_id,
        workspace_id=scope.workspace_id,
        client=client,
        config=config,
        rebuild=rebuild,
    )
    return {
        "corpus_id": scope.corpus_id,
        "workspace_id": scope.workspace_id,
        "corpus_version": manifest["corpus_version"],
        "documents": len(manifest["documents"]),
        "chunks_indexed": res["indexed"],
        "scope_count": res["scope_count"],
    }


def build_runtime_tutor_rag_adapter(
    retrieval_engine: Any,
    *,
    manifest_path: Path,
    enabled: bool,
) -> HybridRAGAdapter | None:
    """Fail-closed lifecycle builder for HybridRAGAdapter.

    Returns None unless `enabled=True`. When enabled, verifies:
    - `retrieval_engine`, `client`, and `config` are available.
    - `manifest_path` passes `validate_approved_system_manifest()`.
    - Runtime Qdrant collection exists and its system scope matches the exact
      expected chunk count, chunk IDs, corpus_version, doc_sha256, and embedding_model.
    """
    if not enabled:
        return None
    if retrieval_engine is None:
        raise ValueError("RetrievalEngine is required when TUTOR_RAG_ENABLED=true")

    manifest = validate_approved_system_manifest(manifest_path)
    scope = TrustedSystemScope(
        corpus_id=str(manifest["corpus_id"]),
        workspace_id=str(manifest["workspace_id"]),
    )

    client = getattr(retrieval_engine, "client", None)
    config = getattr(retrieval_engine, "config", None)
    if client is None or config is None:
        raise ValueError("RetrievalEngine client/config missing; cannot verify runtime System KB")

    from app.retrieval.vector_store import scope_filter

    if not client.collection_exists(config.collection):
        raise ValueError(f"Runtime collection '{config.collection}' does not exist")

    expected_chunks = _expected_system_kb_chunks(manifest_path, manifest)
    expected_ids = {c["chunk_id"] for c in expected_chunks}
    expected_doc_hashes = {
        str(e["document_id"]): str(e["content_sha256"]) for e in manifest["documents"]
    }
    expected_version = str(manifest["corpus_version"])
    expected_model = str(config.embedding_model)

    actual_points = []
    offset = None
    flt = scope_filter(scope.corpus_id, scope.workspace_id)
    while True:
        batch, offset = client.scroll(
            config.collection,
            scroll_filter=flt,
            limit=256,
            offset=offset,
            with_payload=True,
            with_vectors=False,
        )
        actual_points.extend(batch)
        if offset is None:
            break

    if not actual_points:
        raise ValueError("Runtime System DSA Knowledge Base scope is empty (0 points)")
    if len(actual_points) != len(expected_ids):
        raise ValueError(
            f"Runtime System KB chunk count mismatch: expected {len(expected_ids)}, found {len(actual_points)}"
        )

    actual_ids: set[str] = set()
    for pt in actual_points:
        payload = pt.payload or {}
        if payload.get("corpus_id") != scope.corpus_id or payload.get("workspace_id") != scope.workspace_id:
            raise ValueError("Runtime System KB scope isolation check failed")
        if payload.get("embedding_model") != expected_model:
            raise ValueError(
                f"Runtime System KB embedding_model mismatch: expected {expected_model}, got {payload.get('embedding_model')}"
            )
        if payload.get("corpus_version") != expected_version:
            raise ValueError(
                f"Runtime System KB stale corpus_version: expected {expected_version}, got {payload.get('corpus_version')}"
            )
        doc_id = str(payload.get("document_id") or "")
        if doc_id not in expected_doc_hashes:
            raise ValueError(f"Unexpected document_id in runtime System KB: {doc_id}")
        if payload.get("doc_sha256") != expected_doc_hashes[doc_id]:
            raise ValueError(f"Runtime System KB content hash mismatch for document {doc_id}")
        cid = str(payload.get("chunk_id") or "")
        actual_ids.add(cid)

    if actual_ids != expected_ids:
        raise ValueError("Runtime System KB chunk identities do not match approved manifest")

    return HybridRAGAdapter(
        retrieval_engine=retrieval_engine,
        scope=scope,
        feature_enabled=True,
    )


def _cli_bootstrap() -> int:
    """Bootstrap the approved System DSA Knowledge Base into runtime Qdrant without touching other scopes."""
    import argparse
    from app.core.config import settings
    from app.retrieval.config import load_retrieval_config
    from app.retrieval.vector_store import get_client

    parser = argparse.ArgumentParser(description="Index approved System DSA Knowledge Base into Qdrant.")
    parser.add_argument("--manifest", type=Path, default=settings.TUTOR_SYSTEM_MANIFEST_PATH)
    parser.add_argument("--no-rebuild", action="store_true")
    args = parser.parse_args()

    cfg = load_retrieval_config()
    client = get_client(config=cfg)
    try:
        res = index_approved_system_knowledge_base(
            manifest_path=args.manifest,
            client=client,
            config=cfg,
            rebuild=not args.no_rebuild,
        )
        print(json.dumps(res, indent=2, ensure_ascii=False))
    finally:
        if cfg.qdrant_mode != "local":
            client.close()
    return 0


if __name__ == "__main__":
    raise SystemExit(_cli_bootstrap())
