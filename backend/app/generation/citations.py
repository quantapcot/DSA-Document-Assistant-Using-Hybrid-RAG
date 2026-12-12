"""C2: citations — đóng gói evidence thành Citation object và snippet cho prompt."""
from __future__ import annotations
import re

from app.schemas.contracts import Citation


SNIPPET_MAX_CHARS = 250
MAX_EVIDENCES = 5
_CITATION = re.compile(r"(?<![A-Za-z0-9_\)])\[([1-9][0-9]{0,8})\](?!\s*\()")
_NUMERIC_BRACKET = re.compile(r"(?<![A-Za-z0-9_\)])\[(\s*-?\d+(?:\s*[,;\-–]\s*-?\d+)*\s*)\](?!\s*\()")
_CODE_SPAN = re.compile(r"```[\s\S]*?```|`[^`\n]+`")
_ARRAY_INDEX = re.compile(r"\b[A-Za-z_]\w*(?:\[[^\]\n]+\])+")


def _strip_code(text: str) -> str:
    return _ARRAY_INDEX.sub(" ", _CODE_SPAN.sub(" ", text))


def cited_labels(answer: str, evidence_count: int) -> list[int]:
    prose = _strip_code(answer)
    return list(dict.fromkeys(
        label for match in _CITATION.finditer(prose)
        if (label := int(match[1])) <= evidence_count
    ))


def has_invalid_citations(answer: str, evidence_count: int) -> bool:
    """Return True if prose contains out-of-range or malformed numeric citation labels."""
    prose = _strip_code(answer)
    for match in _NUMERIC_BRACKET.finditer(prose):
        inner = match[1].strip()
        if not inner.isdigit():
            return True
        label = int(inner)
        if label < 1 or label > evidence_count:
            return True
    return False


def filter_actual_citations(answer: str, evidences: list[dict]) -> list[Citation]:
    return citations_for_labels(evidences, cited_labels(answer, len(evidences)))


def citations_for_labels(evidences: list[dict], labels: list[int]) -> list[Citation]:
    citations = evidences_to_citations(evidences)
    return [
        citations[label - 1].model_copy(update={"label": label})
        for label in dict.fromkeys(labels) if 1 <= label <= len(citations)
    ]


def evidences_to_citations(evidences: list[dict]) -> list[Citation]:
    """Chuyển danh sách evidence chunks thành Citation objects chuẩn hợp đồng."""
    citations: list[Citation] = []
    for ev in evidences:
        raw_text = ev.get("text", "").strip()
        snippet = raw_text[:SNIPPET_MAX_CHARS]
        if len(raw_text) > SNIPPET_MAX_CHARS:
            snippet += "..."
        citations.append(
            Citation(
                filename=ev.get("filename", "unknown.pdf"),
                page=ev.get("page"),
                section=ev.get("section") or "Nội dung tài liệu DSA",
                snippet=snippet,
            )
        )
    return citations


def format_evidence_for_prompt(evidences: list[dict], max_chunks: int = MAX_EVIDENCES) -> str:
    """Định dạng danh sách evidence thành khối văn bản để inject vào System Prompt.

    Mỗi đoạn được đánh số và gán nguồn gốc rõ ràng (file, trang, mục)
    để LLM có thể tham chiếu khi sinh câu trả lời.
    """
    lines: list[str] = []
    for i, ev in enumerate(evidences[:max_chunks], 1):
        sec = ev.get("section") or "Nội dung"
        page = ev.get("page")
        page_part = f" — Trang {page}" if page is not None else ""
        ref = f"[{i}] {ev.get('filename', 'N/A')}{page_part} — {sec}"
        lines.append(f"{ref}\n{ev.get('text', '').strip()}")
    return "\n\n---\n\n".join(lines)


def validate_sparse_citations(answer: str, evidence_count: int, citations: list[Citation]) -> bool:
    """C51: Verify sparse citation label identities match the exact labels cited in `answer`."""
    if has_invalid_citations(answer, evidence_count):
        return False
    expected = set(cited_labels(answer, evidence_count))
    actual = {c.label for c in citations}
    return bool(expected) and actual == expected
