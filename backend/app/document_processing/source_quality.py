"""State 6.8.5: Non-destructive Academic Source-Quality Defect & Conflict Registry.

Phân tách rõ:
- `source_content_defect`: Lỗi học thuật có sẵn trong tài liệu nguồn (ví dụ `RM_03.T21`
  đánh đồng FIFO Queue với Stack LIFO hoặc Priority Queue).
- `extraction_error`, `retrieval_error`, `generation_error`: các lớp lỗi khác của pipeline.

Nguyên tắc bất biến:
1. KHÔNG bao giờ tự động sửa nguyên văn tài liệu người dùng hay nguồn gốc.
2. Lưu đầy đủ provenance (`passage_sha256`, `chunk_id`, `filename`, `page`) để truy vết.
3. Heuristic/registry chỉ phát hiện các mẫu lỗi đã được xác nhận hoặc mâu thuẫn rõ ràng;
   KHÔNG tuyên bố có thể xác minh tính chính xác học thuật của mọi tài liệu.
"""

from __future__ import annotations

from dataclasses import asdict, dataclass
from hashlib import sha256
import re
from typing import Any, Mapping, Sequence


ADVISORY_LIMITATION_NOTE = (
    "Cảnh báo chất lượng nguồn dựa trên tập quy tắc xác định và registry lỗi nguồn đã biết; "
    "cơ chế này không thay thế thẩm định học thuật toàn diện cho mọi tài liệu."
)


@dataclass(frozen=True)
class SourceDefectWarning:
    defect_id: str
    defect_category: str  # "source_content_defect"
    severity: str         # "confirmed_defect" | "conflict_warning"
    reason: str
    chunk_id: str | None
    filename: str | None
    page: int | None
    passage_sha256: str
    advisory_only: bool = True

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


@dataclass(frozen=True)
class SourceQualityAssessment:
    warnings: tuple[SourceDefectWarning, ...]
    defective_chunk_ids: frozenset[str]
    safe_passages: tuple[Mapping[str, Any], ...]
    conflict_detected: bool
    advisory_notice: str = ADVISORY_LIMITATION_NOTE


# Negation / meta-pedagogical refutation guard (C58): do NOT flag passages that quote a wrong
# statement in order to explain why it is false (e.g. "Unlike a Stack, a FIFO Queue is NOT LIFO"
# or "Sai lầm phổ biến: Dijkstra hoạt động đúng với cạnh trọng số âm").
_NEGATION_OR_CORRECTION_RE = re.compile(
    r"\b(?:not|never|no\s+longer|false|incorrect|wrong|invalid|misconception|myth|fallacy|"
    r"unlike|contrary\s+to|instead\s+of|cannot|can't|does\s+not|doesn't|fails?\s+(?:on|with|for)|"
    r"do\s+not\s+confuse|common\s+mistake|"
    r"không\s+phải|không\s+đúng|không\s+thể|không\s+hoạt\s+động|sai\s+lầm|hiểu\s+lầm|"
    r"nhầm\s+lẫn|tránh\s+nhầm|trái\s+với|khác\s+với|ngược\s+lại|sai\s+khi)\b",
    re.IGNORECASE,
)
_SENTENCE_SPLIT_SQ = re.compile(r"(?<=[.!?])\s+|\n+")

# Confirmed academic source-defect patterns (never mutates original text)
_QUEUE_LIFO_CONFLATION_RE = re.compile(
    r"\b(?:fifo\s+queue|hàng đợi\s+fifo|standard\s+queue|hàng đợi\s+thông thường)\b[^.!?\n]{0,90}"
    r"\b(?:is\s+a\s+lifo|uses?\s+lifo|hoạt động\s+theo\s+lifo|là\s+ngăn xếp\s+lifo|"
    r"same\s+as\s+(?:a\s+)?stack|giống\s+hệt\s+ngăn xếp|"
    r"always\s+dequeues?\s+by\s+priority|luôn\s+lấy\s+phần tử\s+theo\s+độ\s+ưu\s+tiên)\b",
    re.IGNORECASE,
)

_DIJKSTRA_NEGATIVE_CLAIM_RE = re.compile(
    r"\bdijkstra(?:'?s)?\b[^.!?\n]{0,80}"
    r"\b(?:works?\s+(?:correctly\s+)?(?:with|on|for)\s+negative\s+(?:edge\s+)?weights?|"
    r"hoạt động\s+đúng\s+với\s+(?:cạnh\s+)?trọng số\s+âm)\b",
    re.IGNORECASE,
)

# Optional registry of verified defective passage hashes (SHA-256 of normalized text).
# Populated ONLY from independently verified adjudications; never fabricated.
KNOWN_DEFECTIVE_PASSAGE_HASHES: dict[str, tuple[str, str]] = {}


def _matches_affirmative_defect(text: str, pattern: re.Pattern[str]) -> bool:
    """Match pattern only in sentences that affirmatively assert the defective claim (C58)."""
    for sent in _SENTENCE_SPLIT_SQ.split(text):
        sent = sent.strip()
        if not sent:
            continue
        if pattern.search(sent) and not _NEGATION_OR_CORRECTION_RE.search(sent):
            return True
    return False


def passage_fingerprint(text: str) -> str:
    norm = " ".join((text or "").split()).casefold()
    return sha256(norm.encode("utf-8")).hexdigest()


def inspect_passage_source_quality(
    passage: Mapping[str, Any],
    *,
    known_hashes: Mapping[str, tuple[str, str]] | None = None,
) -> list[SourceDefectWarning]:
    """Inspect a single passage non-destructively and return any confirmed source-defect warnings."""
    text = str(passage.get("text") or "")
    if not text.strip():
        return []
    p_hash = passage_fingerprint(text)
    chunk_id = str(passage["chunk_id"]) if passage.get("chunk_id") is not None else None
    filename = str(passage["filename"]) if passage.get("filename") is not None else None
    raw_page = passage.get("page")
    page = int(raw_page) if isinstance(raw_page, int) and not isinstance(raw_page, bool) else None

    warnings: list[SourceDefectWarning] = []
    registry = known_hashes if known_hashes is not None else KNOWN_DEFECTIVE_PASSAGE_HASHES

    if p_hash in registry:
        defect_id, reason = registry[p_hash]
        warnings.append(
            SourceDefectWarning(
                defect_id=defect_id,
                defect_category="source_content_defect",
                severity="confirmed_defect",
                reason=reason,
                chunk_id=chunk_id,
                filename=filename,
                page=page,
                passage_sha256=p_hash,
            )
        )

    if _matches_affirmative_defect(text, _QUEUE_LIFO_CONFLATION_RE):
        warnings.append(
            SourceDefectWarning(
                defect_id="SRC_DEFECT_RM03_T21_QUEUE_CONFLATION",
                defect_category="source_content_defect",
                severity="confirmed_defect",
                reason=(
                    "Đoạn nguồn có dấu hiệu đánh đồng FIFO Queue với Stack (LIFO) hoặc Priority Queue "
                    "(lỗi học thuật nguồn tương tự RM_03.T21); không dùng làm bằng chứng khẳng định."
                ),
                chunk_id=chunk_id,
                filename=filename,
                page=page,
                passage_sha256=p_hash,
            )
        )

    if _matches_affirmative_defect(text, _DIJKSTRA_NEGATIVE_CLAIM_RE):
        warnings.append(
            SourceDefectWarning(
                defect_id="SRC_DEFECT_DIJKSTRA_NEGATIVE_WEIGHT",
                defect_category="source_content_defect",
                severity="confirmed_defect",
                reason=(
                    "Đoạn nguồn khẳng định Dijkstra chuẩn hoạt động đúng với cạnh trọng số âm; "
                    "không dùng làm bằng chứng khẳng định."
                ),
                chunk_id=chunk_id,
                filename=filename,
                page=page,
                passage_sha256=p_hash,
            )
        )

    return warnings


def assess_passages_source_quality(
    passages: Sequence[Mapping[str, Any]],
    *,
    known_hashes: Mapping[str, tuple[str, str]] | None = None,
) -> SourceQualityAssessment:
    """Assess passages without mutating source text; exclude ONLY confirmed_defect passages from safe_passages (C57/C58)."""
    all_warnings: list[SourceDefectWarning] = []
    defective_ids: set[str] = set()
    safe: list[Mapping[str, Any]] = []

    for idx, p in enumerate(passages):
        w_list = inspect_passage_source_quality(p, known_hashes=known_hashes)
        if w_list:
            all_warnings.extend(w_list)
        if any(w.severity == "confirmed_defect" for w in w_list):
            cid = str(p.get("chunk_id") or f"idx:{idx}")
            defective_ids.add(cid)
        else:
            safe.append(p)

    return SourceQualityAssessment(
        warnings=tuple(all_warnings),
        defective_chunk_ids=frozenset(defective_ids),
        safe_passages=tuple(safe),
        conflict_detected=bool(all_warnings),
    )
