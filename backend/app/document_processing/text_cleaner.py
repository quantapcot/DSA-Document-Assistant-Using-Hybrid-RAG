"""B1: document text cleaning — làm sạch văn bản trích xuất từ PDF/DOCX với audit statistics.

State 6.8.5 Corpus Hygiene:
- Loại bỏ repeated headers/footers, page-number noise, Studeersnel/StuDocu/website boilerplate,
  TOC dotted-leader lines, và dòng trùng lặp liên tiếp do extraction.
- Bảo toàn code blocks (fenced & indented), pseudocode, biểu thức toán học/Big-O,
  dấu tiếng Việt (NFC), điều kiện tiên quyết, và dòng chứa từ khóa như Goal/Tips/Summary
  nếu có nội dung học thuật thực sự.
"""

from __future__ import annotations

from collections import Counter
from dataclasses import asdict, dataclass
import re
import unicodedata
from typing import TYPE_CHECKING, Sequence

if TYPE_CHECKING:
    from .document_parser import PageText


# ---------------------------------------------------------------------------
# Audit statistics
# ---------------------------------------------------------------------------

@dataclass
class CleaningAuditStats:
    """Deterministic audit record explaining what was removed during corpus hygiene."""

    pages_total: int = 0
    empty_pages_skipped: int = 0
    repeated_headers_footers_removed: int = 0
    page_number_lines_removed: int = 0
    boilerplate_lines_removed: int = 0
    toc_lines_removed: int = 0
    duplicate_lines_removed: int = 0
    code_blocks_preserved: int = 0
    chars_before: int = 0
    chars_after: int = 0

    def to_dict(self) -> dict[str, int]:
        return asdict(self)

    def merge(self, other: "CleaningAuditStats") -> None:
        self.pages_total += other.pages_total
        self.empty_pages_skipped += other.empty_pages_skipped
        self.repeated_headers_footers_removed += other.repeated_headers_footers_removed
        self.page_number_lines_removed += other.page_number_lines_removed
        self.boilerplate_lines_removed += other.boilerplate_lines_removed
        self.toc_lines_removed += other.toc_lines_removed
        self.duplicate_lines_removed += other.duplicate_lines_removed
        self.code_blocks_preserved += other.code_blocks_preserved
        self.chars_before += other.chars_before
        self.chars_after += other.chars_after


# ---------------------------------------------------------------------------
# Các pattern cần loại bỏ
# ---------------------------------------------------------------------------

_PAGE_NUMBER_LINE_PATTERNS: tuple[re.Pattern[str], ...] = (
    re.compile(r"^(?:Trang|Page)\s*\d+(?:\s*(?:of|/)\s*\d+)?\s*$", re.IGNORECASE),
    re.compile(r"^[-–—]\s*\d+\s*[-–—]$"),
    re.compile(r"^(?:Chương|Chapter)\s*\d+\s*$", re.IGNORECASE),
    re.compile(r"^\d{1,4}\s*$"),
)

# Legacy alias preserved for evaluation/corpus/shared_preprocessor.py compatibility
_HEADER_FOOTER_PATTERNS: list[re.Pattern[str]] = [
    re.compile(r"(?m)^(Trang|Page)\s*\d+(\s*(of|/)\s*\d+)?\s*$", re.IGNORECASE),
    re.compile(r"(?m)^-\s*\d+\s*-$"),
    re.compile(r"(?m)^(Chương|Chapter)\s*\d+\s*$", re.IGNORECASE),
    re.compile(r"(?m)^©.{0,120}$"),
    re.compile(r"(?m)^\d+\s*$"),
]

_BOILERPLATE_LINE_PATTERNS: tuple[re.Pattern[str], ...] = (
    re.compile(r"^©.{0,120}$"),
    re.compile(r"\blOMoARcPSD\|\d+\b", re.IGNORECASE),
    re.compile(r"\b(?:studeersnel|studocu|course\s*hero|scribd)\b", re.IGNORECASE),
    re.compile(r"^\s*downloaded\s+by\b.{0,160}$", re.IGNORECASE),
    re.compile(r"\bnot\s+sponsored\s+or\s+endorsed\s+by\s+any\s+college\b", re.IGNORECASE),
    re.compile(r"^\s*(?:https?://)?(?:www\.)?(?:studeersnel|studocu|coursehero)\.\S+\s*$", re.IGNORECASE),
    re.compile(r"^\s*all\s+rights\s+reserved\.?\s*$", re.IGNORECASE),
    re.compile(r"^\s*error!\s*bookmark\s+not\s+defined\.?\s*$", re.IGNORECASE),
)

_TOC_LEADER_LINE_RE = re.compile(
    r"(?:\.{4,}\s*\d+\s*$|^\s*(?:table of contents|contents|mục lục)\s*$)",
    re.IGNORECASE,
)

# Ký tự Unicode thay thế / bullet fonts lạ → chuẩn hóa
_UNICODE_BULLET_RE = re.compile(r"[\uf0b7\uf0a7\u2022\u25cf\u25aa\u2013\u2014]")
# Ký tự điều khiển (giữ \n \t) và soft hyphen
_CTRL_CHARS_RE = re.compile(r"[\x00-\x08\x0b\x0c\x0e-\x1f\x7f\u00ad]")
# Hyphenation cuối dòng: "struc-\nture" → "structure" (không nối nếu ký tự sau là số/toán tử)
_HYPHEN_BREAK_RE = re.compile(r"([A-Za-zÀ-ỹ])-\n([A-Za-zÀ-ỹ])")
# Whitespace ngang thừa (space + tab), không xóa newline
_HSPACE_RE = re.compile(r"[ \t]+")
# 3+ newlines liên tiếp → 2 newlines (giữ ranh giới đoạn)
_MULTI_NL_RE = re.compile(r"\n{3,}")

# Code block guards: fenced ```...``` hoặc dòng thụt lề >=4 spaces / tab
_CODE_FENCE_RE = re.compile(r"```.*?```", re.DOTALL)
_CODE_LINE_HINT_RE = re.compile(
    r"^(?: {4,}|\t).+|"
    r"^\s*(?:def |class |for |while |if |elif |else:|return |import |from |#include|int |void |struct |template\s*<|using namespace)"
)


def _norm_header_key(line: str) -> str:
    return re.sub(r"\s+", " ", line.strip()).casefold()


def detect_repeated_headers_footers(
    pages: Sequence["PageText"],
    *,
    min_pages: int = 3,
    min_ratio: float = 0.4,
) -> set[str]:
    """Identify repeated running header/footer lines across pages (top 2 / bottom 2 lines)."""
    if len(pages) < min_pages:
        return set()
    counts: Counter[str] = Counter()
    for page in pages:
        lines = [ln.strip() for ln in (page.raw_text or "").splitlines() if ln.strip()]
        # A running header/footer only exists on pages with distinct body content (>= 3 lines)
        if len(lines) < 3:
            continue
        edge_lines = (lines[0], lines[-1])
        seen_on_page: set[str] = set()
        for ln in edge_lines:
            if len(ln) > 90 or _CODE_LINE_HINT_RE.match(ln):
                continue
            key = _norm_header_key(ln)
            if key and key not in seen_on_page:
                seen_on_page.add(key)
                counts[key] += 1
    threshold = max(min_pages, int(len(pages) * min_ratio))
    return {key for key, cnt in counts.items() if cnt >= threshold}


def _clean_prose_segment(
    segment: str,
    stats: CleaningAuditStats,
    repeated_lines: set[str] | None = None,
) -> str:
    # 1. Nối từ bị hyphen xuống dòng (tránh làm hỏng code)
    text = _HYPHEN_BREAK_RE.sub(r"\1\2", segment)
    # 2. Chuẩn hóa bullet lạ
    text = _UNICODE_BULLET_RE.sub("-", text)

    cleaned_lines: list[str] = []
    prev_nonempty_key: str | None = None

    for raw_line in text.splitlines():
        # Giữ nguyên dòng code/pseudocode thụt lề (indentation >= 4 spaces hoặc tab)
        if raw_line.startswith(("    ", "\t")):
            stats.code_blocks_preserved += 1
            cleaned_lines.append(raw_line.rstrip())
            prev_nonempty_key = None
            continue

        stripped = raw_line.strip()
        if not stripped:
            cleaned_lines.append("")
            continue

        norm_key = _norm_header_key(stripped)

        if repeated_lines and norm_key in repeated_lines:
            stats.repeated_headers_footers_removed += 1
            continue

        if any(pat.match(stripped) for pat in _PAGE_NUMBER_LINE_PATTERNS):
            stats.page_number_lines_removed += 1
            continue

        if any(pat.search(stripped) for pat in _BOILERPLATE_LINE_PATTERNS):
            stats.boilerplate_lines_removed += 1
            continue

        if _TOC_LEADER_LINE_RE.search(stripped):
            stats.toc_lines_removed += 1
            continue

        collapsed = _HSPACE_RE.sub(" ", stripped)
        dedup_key = collapsed.casefold()
        if prev_nonempty_key is not None and dedup_key == prev_nonempty_key:
            stats.duplicate_lines_removed += 1
            continue

        prev_nonempty_key = dedup_key
        cleaned_lines.append(collapsed)

    return "\n".join(cleaned_lines)


# ---------------------------------------------------------------------------
# Public API
# ---------------------------------------------------------------------------

def clean_text_with_audit(
    raw_text: str,
    language: str = "unknown",
    *,
    repeated_lines: set[str] | None = None,
) -> tuple[str, CleaningAuditStats]:
    """Làm sạch văn bản thô từ PDF/DOCX đồng thời trả về thống kê kiểm toán."""
    stats = CleaningAuditStats(pages_total=1, chars_before=len(raw_text or ""))
    if not raw_text or not raw_text.strip():
        stats.empty_pages_skipped = 1
        return "", stats

    # Bước 1: Chuẩn hóa Unicode NFC (quan trọng cho tiếng Việt tổ hợp dấu)
    text = unicodedata.normalize("NFC", raw_text)
    # Bước 2: Xóa ký tự điều khiển và soft hyphen
    text = _CTRL_CHARS_RE.sub("", text)

    # Bảo vệ fenced code blocks (```...```) nguyên vẹn trước khi làm sạch prose
    placeholders: dict[str, str] = {}

    def _stash_code(match: re.Match[str]) -> str:
        token = f"__CODE_BLOCK_{len(placeholders)}__"
        placeholders[token] = match.group(0)
        stats.code_blocks_preserved += 1
        return token

    protected = _CODE_FENCE_RE.sub(_stash_code, text)
    cleaned = _clean_prose_segment(protected, stats, repeated_lines=repeated_lines)

    for token, block in placeholders.items():
        cleaned = cleaned.replace(token, block)

    cleaned = _MULTI_NL_RE.sub("\n\n", cleaned).strip()
    stats.chars_after = len(cleaned)
    if not cleaned:
        stats.empty_pages_skipped = 1
    return cleaned, stats


def clean_text(raw_text: str, language: str = "unknown") -> str:
    """Làm sạch văn bản thô từ PDF/DOCX (giữ nguyên chữ ký tương thích ngược)."""
    cleaned, _ = clean_text_with_audit(raw_text, language=language)
    return cleaned


def clean_pages_with_audit(pages: Sequence["PageText"]) -> tuple[list["PageText"], CleaningAuditStats]:
    """Làm sạch toàn bộ các trang có nhận diện header/footer lặp lại giữa các trang."""
    from .document_parser import PageText as _PageText

    repeated = detect_repeated_headers_footers(pages)
    total_stats = CleaningAuditStats()
    cleaned_pages: list[_PageText] = []
    for page in pages:
        cleaned_str, p_stats = clean_text_with_audit(
            page.raw_text,
            repeated_lines=repeated,
        )
        total_stats.merge(p_stats)
        if cleaned_str:
            cleaned_pages.append(
                _PageText(
                    page=page.page,
                    raw_text=cleaned_str,
                    file_type=page.file_type,
                    extraction_source=getattr(page, "extraction_source", "native"),
                    ocr_used=bool(getattr(page, "ocr_used", False)),
                    ocr_avg_confidence=getattr(page, "ocr_avg_confidence", None),
                    ocr_low_confidence=bool(getattr(page, "ocr_low_confidence", False)),
                    ocr_backend=getattr(page, "ocr_backend", None),
                    ocr_notes=tuple(getattr(page, "ocr_notes", ()) or ()),
                )
            )
    return cleaned_pages, total_stats


def is_valid_chunk_text(text: str, min_words: int = 20) -> bool:
    """
    Kiểm tra xem text có đáng được index không.

    - Phải có ít nhất `min_words` từ.
    - Không được là toàn số / ký tự đặc biệt.
    - Không rỗng sau khi strip.
    - Không phải đoạn chỉ chứa TOC / boilerplate.
    """
    if not text or not text.strip():
        return False
    stripped = text.strip()
    if any(pat.search(stripped) for pat in _BOILERPLATE_LINE_PATTERNS):
        # Nếu toàn bộ chunk chỉ là boilerplate (không có dòng học thuật sạch nào) → loại
        non_bp = [
            ln for ln in stripped.splitlines()
            if ln.strip() and not any(pat.search(ln) for pat in _BOILERPLATE_LINE_PATTERNS)
        ]
        if not non_bp:
            return False
    words = stripped.split()
    if len(words) < min_words:
        return False
    # Nếu >80% token là số/ký tự không phải chữ → nhiễu
    non_alpha = sum(1 for w in words if not re.search(r"[a-zA-ZÀ-ỹ]", w))
    if non_alpha / len(words) > 0.8:
        return False
    return True
