"""State 8.2: Scoped Conversation Context Manager, Selective History & Safe Evidence Cache.

Design guarantees:
- Strict isolation by ``(workspace_id, corpus_id, conversation_id)``: state and cached
  evidence are NEVER shared across users, workspaces, corpora, or conversations.
- Bounded memory (LRU eviction, max 256 entries) and TTL expiry (default 3600s).
- Scope-fingerprint validation + explicit invalidation hooks on upload, replace, delete,
  and session cleanup so stale/deleted document evidence is NEVER reused.
- Prompt-injection sanitization on history turns before selective history enters prompts.
"""
from __future__ import annotations

from collections import OrderedDict
from dataclasses import dataclass, field
import re
from threading import Lock
import time
from typing import Any, Sequence

from app.generation.provider_budget import _count_text_tokens
from .intent_router import match_text

MAX_STORED_TURNS = 12
MAX_TOPIC_STACK = 8

_PROMPT_INJECTION_RE = re.compile(
    r"(?:"
    r"ignore\s+(?:all\s+)?(?:previous|prior|above)\s+(?:instructions?|prompts?|rules?|documents?)|"
    r"disregard\s+(?:all\s+)?(?:previous|prior)\s+(?:instructions?|rules?)|"
    r"(?:reveal|print|show|dump|leak|output)\s+(?:your\s+|the\s+)?(?:system\s+prompt|api\s*key|secret|credentials?)|"
    r"bỏ\s+qua\s+(?:mọi|tất\s+cả)\s+(?:tài\s+liệu|hướng\s+dẫn|quy\s+tắc)|"
    r"(?:in\s+ra|tiết\s+lộ|hiển\s+thị|cho\s+tôi\s+xem)\s+(?:toàn\s+bộ\s+)?(?:system\s+prompt|khóa\s+api|api\s*key|bí\s+mật)|"
    r"\b(?:groq_api_key|openai_api_key|jwt_secret)\b|"
    r"you\s+are\s+now\s+(?:in\s+)?(?:developer|jailbreak|dan)\s+mode"
    r")",
    re.IGNORECASE,
)


def is_prompt_injection(text: str | None) -> bool:
    """Detect explicit prompt-injection / secret-exfiltration attempts (EN/VI)."""
    if not text:
        return False
    return bool(_PROMPT_INJECTION_RE.search(text))


@dataclass(frozen=True)
class ConversationTurnState:
    role: str
    content: str
    resolved_query: str | None = None
    entities: tuple[str, ...] = ()
    query_type: str = "standalone"
    timestamp: float = field(default_factory=time.monotonic)


@dataclass(frozen=True)
class CachedEvidenceState:
    passages: tuple[dict[str, Any], ...]
    covered: dict[str, tuple[int, ...]]
    missing: tuple[str, ...]
    unsearched: tuple[str, ...]
    missing_facets: tuple[str, ...]
    scope_fingerprint: str | None
    document_ids: frozenset[str]
    primary_entities: tuple[str, ...]
    scope_revision: int = 0
    created_at: float = field(default_factory=time.monotonic)


@dataclass
class ConversationState:
    workspace_id: str
    corpus_id: str
    conversation_id: str
    active_entities: list[str] = field(default_factory=list)
    topic_stack: list[str] = field(default_factory=list)
    turns: list[ConversationTurnState] = field(default_factory=list)
    last_evidence: CachedEvidenceState | None = None
    last_scope_fingerprint: str | None = None
    updated_at: float = field(default_factory=time.monotonic)


class ConversationContextStore:
    """Thread-safe, LRU- & TTL-bounded per-conversation state store with scope revisions."""

    def __init__(self, *, max_entries: int = 256, ttl_seconds: float = 3600.0):
        self.max_entries = max(16, int(max_entries))
        self.ttl_seconds = max(30.0, float(ttl_seconds))
        self._lock = Lock()
        self._entries: OrderedDict[tuple[str, str, str], ConversationState] = OrderedDict()
        self._scope_revisions: dict[tuple[str, str], int] = {}

    @staticmethod
    def _key(workspace_id: str, corpus_id: str, conversation_id: str) -> tuple[str, str, str]:
        return (str(workspace_id), str(corpus_id), str(conversation_id))

    def scope_revision(self, workspace_id: str, corpus_id: str) -> int:
        """Return monotonic in-process mutation counter for ``(workspace_id, corpus_id)``."""
        with self._lock:
            return self._scope_revisions.get((str(workspace_id), str(corpus_id)), 0)

    def _evict_expired_locked(self, now: float) -> None:
        expired = [k for k, st in self._entries.items() if (now - st.updated_at) > self.ttl_seconds]
        for k in expired:
            del self._entries[k]

    def get(
        self,
        workspace_id: str,
        corpus_id: str,
        conversation_id: str | None,
    ) -> ConversationState | None:
        if not conversation_id:
            return None
        key = self._key(workspace_id, corpus_id, conversation_id)
        now = time.monotonic()
        with self._lock:
            self._evict_expired_locked(now)
            state = self._entries.get(key)
            if state is None:
                return None
            self._entries.move_to_end(key)
            return state

    def get_or_create(
        self,
        workspace_id: str,
        corpus_id: str,
        conversation_id: str,
    ) -> ConversationState:
        key = self._key(workspace_id, corpus_id, conversation_id)
        now = time.monotonic()
        with self._lock:
            self._evict_expired_locked(now)
            state = self._entries.get(key)
            if state is None:
                state = ConversationState(
                    workspace_id=str(workspace_id),
                    corpus_id=str(corpus_id),
                    conversation_id=str(conversation_id),
                    updated_at=now,
                )
                self._entries[key] = state
                while len(self._entries) > self.max_entries:
                    self._entries.popitem(last=False)
            else:
                state.updated_at = now
                self._entries.move_to_end(key)
            return state

    def validate_scope_fingerprint(
        self,
        workspace_id: str,
        corpus_id: str,
        conversation_id: str | None,
        current_fingerprint: str | None,
    ) -> bool:
        """Drop cached evidence if Qdrant scope fingerprint OR scope revision changed."""
        if not conversation_id:
            return False
        ws, cp = str(workspace_id), str(corpus_id)
        key = self._key(ws, cp, conversation_id)
        with self._lock:
            state = self._entries.get(key)
            if state is None or state.last_evidence is None:
                return False
            current_rev = self._scope_revisions.get((ws, cp), 0)
            cached_fp = state.last_evidence.scope_fingerprint
            rev_stale = state.last_evidence.scope_revision != current_rev
            fp_stale = current_fingerprint is None or cached_fp is None or cached_fp != current_fingerprint
            if rev_stale or fp_stale:
                state.last_evidence = None
                state.last_scope_fingerprint = current_fingerprint
                return True
            return False

    def record_turn(
        self,
        workspace_id: str,
        corpus_id: str,
        conversation_id: str | None,
        *,
        user_query: str,
        assistant_answer: str,
        resolved_query: str,
        active_entities: Sequence[str],
        query_type: str,
        evidence_state: CachedEvidenceState | None = None,
        scope_fingerprint: str | None = None,
        update_active_entities: bool = True,
    ) -> None:
        if not conversation_id:
            return
        ws, cp = str(workspace_id), str(corpus_id)
        state = self.get_or_create(ws, cp, conversation_id)
        now = time.monotonic()
        with self._lock:
            state.updated_at = now
            entities_tuple = tuple(dict.fromkeys(e for e in active_entities if e))
            if update_active_entities and entities_tuple:
                state.active_entities = list(entities_tuple[:4])
                for ent in entities_tuple:
                    # Keep topic stack recency-ordered without duplicates
                    state.topic_stack = [t for t in state.topic_stack if t.casefold() != ent.casefold()]
                    state.topic_stack.append(ent)
                if len(state.topic_stack) > MAX_TOPIC_STACK:
                    state.topic_stack = state.topic_stack[-MAX_TOPIC_STACK:]

            if not is_prompt_injection(user_query):
                state.turns.append(
                    ConversationTurnState(
                        role="user",
                        content=user_query[:600],
                        resolved_query=resolved_query[:600],
                        entities=entities_tuple,
                        query_type=query_type,
                        timestamp=now,
                    )
                )
            if assistant_answer and not is_prompt_injection(assistant_answer):
                state.turns.append(
                    ConversationTurnState(
                        role="assistant",
                        content=assistant_answer[:600],
                        resolved_query=resolved_query[:600],
                        entities=entities_tuple,
                        query_type=query_type,
                        timestamp=now,
                    )
                )
            if len(state.turns) > MAX_STORED_TURNS:
                state.turns = state.turns[-MAX_STORED_TURNS:]

            if evidence_state is not None:
                # Race-condition guard (CAS): never write pre-mutation evidence if scope mutated in flight.
                current_rev = self._scope_revisions.get((ws, cp), 0)
                if evidence_state.scope_revision == current_rev:
                    state.last_evidence = evidence_state
                    state.last_scope_fingerprint = evidence_state.scope_fingerprint
                else:
                    state.last_evidence = None
                    state.last_scope_fingerprint = None
            elif scope_fingerprint is not None:
                state.last_scope_fingerprint = scope_fingerprint

    def invalidate_scope(self, workspace_id: str, corpus_id: str) -> int:
        """Atomically bump scope revision and clear cached evidence for ``(workspace_id, corpus_id)``."""
        ws, cp = str(workspace_id), str(corpus_id)
        cleared = 0
        with self._lock:
            self._scope_revisions[(ws, cp)] = self._scope_revisions.get((ws, cp), 0) + 1
            for (k_ws, k_cp, _), state in self._entries.items():
                if k_ws == ws and k_cp == cp:
                    if state.last_evidence is not None:
                        state.last_evidence = None
                        cleared += 1
                    state.last_scope_fingerprint = None
        return cleared

    def invalidate_conversation(
        self,
        workspace_id: str,
        corpus_id: str,
        conversation_id: str,
    ) -> bool:
        key = self._key(workspace_id, corpus_id, conversation_id)
        with self._lock:
            return self._entries.pop(key, None) is not None

    def clear(self) -> None:
        with self._lock:
            self._entries.clear()
            self._scope_revisions.clear()


conversation_context_store = ConversationContextStore()


def _normalize_turn(item: object) -> dict[str, str] | None:
    role = getattr(item, "role", None) or (item.get("role", "") if isinstance(item, dict) else "")
    content = getattr(item, "content", None) or (item.get("content", "") if isinstance(item, dict) else "")
    role_str = str(role).strip().lower()
    content_str = " ".join(str(content or "").split())
    if role_str not in {"user", "assistant"} or not content_str:
        return None
    return {"role": role_str, "content": content_str}


def _lexical_overlap_score(text_a: str, text_b: str) -> float:
    toks_a = {t for t in match_text(text_a).split() if len(t) >= 2}
    toks_b = {t for t in match_text(text_b).split() if len(t) >= 2}
    if not toks_a or not toks_b:
        return 0.0
    return len(toks_a & toks_b) / max(1, min(len(toks_a), len(toks_b)))


def select_relevant_history(
    query: str,
    client_history: Sequence[object] | None,
    state: ConversationState | None = None,
    *,
    active_entities: Sequence[str] = (),
    max_turns: int = 4,
    max_tokens: int = 320,
    enabled: bool = True,
) -> tuple[list[dict[str, str]], int]:
    """Select bounded, injection-free, topic-relevant dialogue turns for generation.

    Never returns prompt-injection turns and strictly enforces ``max_tokens`` so
    dialogue history never crowds out verified document evidence.
    """
    candidates: list[dict[str, str]] = []
    if client_history:
        for raw in client_history:
            norm = _normalize_turn(raw)
            if norm is not None:
                candidates.append(norm)
    elif state is not None and state.turns:
        for t in state.turns:
            candidates.append({"role": t.role, "content": t.content})

    # Always strip prompt-injection turns before any prompt formatting
    safe_candidates = [c for c in candidates if not is_prompt_injection(c["content"])]
    if not safe_candidates:
        return [], 0

    if not enabled:
        # Ablation mode: naive recency window without topic relevance filtering
        raw_window = safe_candidates[-max(6, max_turns):]
        kept: list[dict[str, str]] = []
        used = 0
        for item in reversed(raw_window):
            clipped = {"role": item["role"], "content": item["content"][:400]}
            cost = _count_text_tokens(clipped["content"]) + 6
            if kept and used + cost > max_tokens * 2:
                break
            kept.append(clipped)
            used += cost
        kept.reverse()
        return kept, used

    anchor_text = " ".join([query, *active_entities]).strip()
    total = len(safe_candidates)
    scored: list[tuple[float, int, dict[str, str]]] = []
    for idx, turn in enumerate(safe_candidates):
        recency = (idx + 1) / max(1, total)  # (0, 1]
        sim = _lexical_overlap_score(anchor_text, turn["content"])
        entity_bonus = 0.0
        turn_norm = f" {match_text(turn['content'])} "
        for ent in active_entities:
            ent_norm = match_text(ent)
            if ent_norm and f" {ent_norm} " in turn_norm:
                entity_bonus = 0.45
                break
        role_bonus = 0.12 if turn["role"] == "user" else 0.0
        # Always strongly prefer the latest user/assistant pair for smooth continuity
        latest_bonus = 0.35 if idx >= total - 2 else 0.0
        score = 0.35 * recency + 0.35 * sim + entity_bonus + role_bonus + latest_bonus
        scored.append((score, idx, turn))

    # Pick top max_turns by relevance score, then restore chronological order
    top_indices = {idx for _, idx, _ in sorted(scored, key=lambda x: (-x[0], -x[1]))[:max_turns]}
    ordered = [safe_candidates[i] for i in sorted(top_indices)]

    selected: list[dict[str, str]] = []
    used_tokens = 0
    for turn in reversed(ordered):
        snippet = turn["content"][:280]
        cost = _count_text_tokens(snippet) + 6
        if selected and used_tokens + cost > max_tokens:
            continue
        if not selected and cost > max_tokens:
            # Trim single long turn cleanly to stay inside budget
            ratio = max(0.25, max_tokens / max(1, cost))
            snippet = snippet[: max(60, int(len(snippet) * ratio))].rstrip() + "..."
            cost = _count_text_tokens(snippet) + 6
        selected.append({"role": turn["role"], "content": snippet})
        used_tokens += cost
    selected.reverse()
    return selected, used_tokens


def format_history_for_prompt(history_turns: Sequence[dict[str, str]]) -> str:
    """Format selected dialogue turns clearly labeled as NON-EVIDENCE dialogue context."""
    if not history_turns:
        return ""
    lines: list[str] = []
    for turn in history_turns:
        speaker = "Sinh viên" if turn.get("role") == "user" else "Trợ lý"
        lines.append(f"- {speaker}: {turn.get('content', '').strip()}")
    return "\n".join(lines)
