"""Conditional conversational query rewriter (P01 Rewrite-Retrieve-Read adaptation).

- Standalone queries: zero rewrite overhead (adaptive None).
- Follow-up queries with anaphora/pronouns: rule-based coreference resolution over
  bounded recent turns first (0 LLM calls), with optional budgeted LLM fallback.
- Conversation history is ONLY used to disambiguate the retrieval query and is NEVER
  treated as trusted document evidence.
"""
from __future__ import annotations

from dataclasses import dataclass
import re
from typing import Sequence

from app.core.telemetry import study_metrics
from app.generation.llm_client import LLMError, generate_answer
from .intent_router import concept_targets, match_text

MAX_HISTORY_TURNS = 6

_FOLLOWUP_ANAPHORA = re.compile(
    r"\b(?:"
    r"no|chung|thuat toan do|cau truc do|phuong phap do|cach tren|cay do|do thi do|"
    r"cai do|cai nay|o tren|vua roi|con do phuc tap|con uu nhuoc diem|con cach cai dat|"
    r"it|its|they|them|their|that|this algorithm|this structure|that algorithm|"
    r"the above|what about its|how about its|why does it|how does it"
    r")\b",
    re.I,
)
_PRONOUN_REPLACE_VI = re.compile(
    r"\b(?:thuật toán đó|cấu trúc đó|phương pháp đó|cách trên|cây đó|đồ thị đó|nó|chúng)\b",
    re.I,
)
_PRONOUN_REPLACE_EN = re.compile(
    r"\b(?:this algorithm|that algorithm|this structure|that structure|its|it|they|them)\b",
    re.I,
)


@dataclass(frozen=True)
class RewriteResult:
    original_query: str
    retrieval_query: str
    triggered: bool
    mode: str  # "none" | "rule" | "llm"
    resolved_entities: tuple[str, ...] = ()


def _needs_resolution(query: str) -> bool:
    norm = match_text(query)
    targets = tuple(t for t in concept_targets(query) if t.name != "Complexity")
    # Topic switch or already self-contained query naming concrete DSA concepts
    if targets:
        return False
    if _FOLLOWUP_ANAPHORA.search(norm):
        return True
    # Very short follow-up (e.g. "Còn không gian?", "Time complexity?", "Ví dụ?")
    return len(norm.split()) <= 5


def _recent_concepts(history: Sequence[object]) -> tuple[str, ...]:
    """Extract the most recently discussed concrete DSA concepts from bounded recent turns."""
    bounded = list(history)[-MAX_HISTORY_TURNS:]
    for turn in reversed(bounded):
        content = getattr(turn, "content", None) or (turn.get("content", "") if isinstance(turn, dict) else "")
        if not content:
            continue
        targets = tuple(t.name for t in concept_targets(content) if t.name != "Complexity")
        if targets:
            return targets[:2]
    return ()


def resolve_conversational_query(
    query: str,
    history: Sequence[object] | None = None,
    *,
    allow_llm_fallback: bool = False,
) -> RewriteResult:
    """Resolve follow-up references into a standalone retrieval query without trusting history as evidence."""
    clean_query = " ".join(query.split())
    if not history or not _needs_resolution(clean_query):
        return RewriteResult(clean_query, clean_query, triggered=False, mode="none")

    entities = _recent_concepts(history)
    if entities:
        anchor = " và ".join(entities) if len(entities) > 1 else entities[0]
        if _PRONOUN_REPLACE_VI.search(clean_query):
            rewritten = _PRONOUN_REPLACE_VI.sub(anchor, clean_query, count=1)
        elif _PRONOUN_REPLACE_EN.search(clean_query):
            rewritten = _PRONOUN_REPLACE_EN.sub(anchor, clean_query, count=1)
        else:
            rewritten = f"{clean_query} ({anchor})"
        if metrics := study_metrics.get():
            metrics.rewrite_triggered = True
            metrics.rewrite_mode = "rule"
        return RewriteResult(clean_query, rewritten, triggered=True, mode="rule", resolved_entities=entities)

    if allow_llm_fallback:
        turns_text = "\n".join(
            f"{getattr(t, 'role', t.get('role', 'user') if isinstance(t, dict) else 'user')}: "
            f"{(getattr(t, 'content', None) or (t.get('content', '') if isinstance(t, dict) else ''))[:250]}"
            for t in list(history)[-4:]
        )
        try:
            rewritten = generate_answer(
                "Rewrite the follow-up DSA question into one concise standalone search query using the conversation history. "
                "Do not answer the question. Return ONLY the rewritten query.",
                f"History:\n{turns_text}\n\nFollow-up: {clean_query}",
                temperature=0.0,
                max_tokens=96,
                task="chat",
                raise_errors=True,
                stage="chat.rewrite",
            ).strip()
            if rewritten and len(rewritten) <= 300:
                if metrics := study_metrics.get():
                    metrics.rewrite_triggered = True
                    metrics.rewrite_mode = "llm"
                return RewriteResult(clean_query, rewritten, triggered=True, mode="llm")
        except LLMError:
            pass

    return RewriteResult(clean_query, clean_query, triggered=False, mode="none")
