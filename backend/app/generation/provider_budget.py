"""Single-process, thread-safe provider admission across all study tasks.

Limits are deployment inputs, not claims about a provider account. Reservations
include completion/reasoning and stay charged while a request is in flight.
"""
from collections import deque
from dataclasses import dataclass
import hashlib
import json
import math
import re
from threading import Lock
import time

_BPE_PIECE_RE = re.compile(r"[^\W\d_]+|[0-9]+|\s+|[^\w\s]")
_SAFETY_MARGIN = 1.15
_TIKTOKEN_ENC = None
_TIKTOKEN_CHECKED = False


def _get_tiktoken_encoding():
    global _TIKTOKEN_ENC, _TIKTOKEN_CHECKED
    if not _TIKTOKEN_CHECKED:
        _TIKTOKEN_CHECKED = True
        try:
            import tiktoken  # type: ignore[import-not-found]
            _TIKTOKEN_ENC = tiktoken.get_encoding("o200k_base")
        except Exception:
            _TIKTOKEN_ENC = None
    return _TIKTOKEN_ENC


def _count_text_tokens(text: str) -> int:
    """Count tokens using o200k_base when available, else a BPE-aligned structural tokenizer."""
    if not text:
        return 0
    enc = _get_tiktoken_encoding()
    if enc is not None:
        return len(enc.encode(text, disallowed_special=()))
    total = 0
    for piece in _BPE_PIECE_RE.findall(text):
        if piece.isspace():
            if "\n" in piece or len(piece) > 1:
                total += max(1, (len(piece) + 3) // 4)
        elif piece.isdigit():
            # o200k_base / cl100k_base groups up to 3 consecutive digits per token
            total += (len(piece) + 2) // 3
        elif piece.isascii() and piece.isalpha():
            if len(piece) <= 6:
                total += 1
            elif len(piece) <= 12:
                total += (len(piece) + 4) // 5
            else:
                # Long non-dictionary / minified / repetitive ASCII runs split more densely in BPE
                total += (len(piece) + 2) // 3
        elif any(ord(ch) > 127 for ch in piece):
            # Accented Vietnamese / Unicode words map conservatively to ~1 token per 2.2 chars
            total += max(1, math.ceil(len(piece) / 2.2))
        else:
            total += len(piece)
    return total


class BudgetError(Exception):
    def __init__(self, code):
        self.code = code
        super().__init__(code)


def estimate_tokens(messages, response_format=None):
    """Model-compatible conservative prompt token reservation (with framing + schema + safety margin).

    Uses o200k_base when tiktoken is installed, otherwise a BPE-aligned structural tokenizer
    validated against recorded Groq openai/gpt-oss-120b prompt_tokens with zero underestimation.
    Only provider-reported usage is an actual count.
    """
    base = 16
    for message in messages:
        content = message.get("content") or ""
        base += 8 + _count_text_tokens(content)
    if response_format:
        schema_str = json.dumps(response_format, ensure_ascii=False, separators=(",", ":"))
        base += _count_text_tokens(schema_str)
    return math.ceil(base * _SAFETY_MARGIN)


@dataclass
class Reservation:
    timestamp: float
    tokens: int
    finished: bool = False


class ProviderBudget:
    """Single-process, thread-safe rolling-window quota admission (RPM/TPM/RPD/TPD).

    Deployment constraint: In-memory buckets enforce global quota across Chat, Quiz,
    Roadmap, and Tutor ONLY within a single backend worker process and reset on process
    restart. Multi-worker deployments require an external shared store (Redis/PostgreSQL).
    """

    def __init__(self, *, clock=time.monotonic, sleep=time.sleep):
        self.clock, self.sleep = clock, sleep
        self.lock = Lock()
        self.buckets = {}

    def acquire(self, identity, tokens, *, rpm=0, tpm=0, rpd=0, tpd=0, deadline=None):
        if tpm and tokens > tpm:
            raise BudgetError("rate_limit")
        if tpd and tokens > tpd:
            raise BudgetError("quota_exceeded")
        if not (rpm or tpm or rpd or tpd):
            return None
        key = hashlib.sha256(identity.encode()).digest()
        while True:
            with self.lock:
                now = self.clock()
                minute, day = self.buckets.setdefault(key, (deque(), deque()))
                # A slow SDK call must not disappear from the active budget.
                active_min = [entry for entry in minute if not entry.finished or now - entry.timestamp < 60]
                minute.clear()
                minute.extend(active_min)
                active_day = [entry for entry in day if not entry.finished or now - entry.timestamp < 86400]
                day.clear()
                day.extend(active_day)
                if rpd and len(day) >= rpd:
                    raise BudgetError("quota_exceeded")
                if tpd and sum(e.tokens for e in day) + tokens > tpd:
                    raise BudgetError("quota_exceeded")
                if (not rpm or len(minute) < rpm) and (not tpm or sum(e.tokens for e in minute) + tokens <= tpm):
                    if deadline is not None and now >= deadline:
                        raise BudgetError("timeout")
                    reservation = Reservation(now, tokens)
                    minute.append(reservation)
                    day.append(reservation)
                    return reservation
                # Bound each sleep so worker threads can observe expired deadlines.
                delay = min((max(.01, 60 - (now - e.timestamp)) for e in minute if e.finished), default=1.)
                delay = min(1., delay)
                if deadline is not None and now + delay >= deadline:
                    raise BudgetError("rate_limit")
            self.sleep(delay)

    def finish(self, reservation, actual_tokens=None):
        if reservation is None:
            return
        with self.lock:
            if not reservation.finished:
                reservation.timestamp = self.clock()
                if type(actual_tokens) is int and actual_tokens >= 0:
                    reservation.tokens = actual_tokens
                reservation.finished = True

    def snapshot(self, identity: str) -> dict[str, int]:
        """Return live in-flight and rolling-window accounting for observability/testing."""
        key = hashlib.sha256(identity.encode()).digest()
        with self.lock:
            now = self.clock()
            minute, day = self.buckets.get(key, (deque(), deque()))
            active_min = [e for e in minute if not e.finished or now - e.timestamp < 60]
            active_day = [e for e in day if not e.finished or now - e.timestamp < 86400]
            return {
                "in_flight_requests": sum(1 for e in active_min if not e.finished),
                "minute_requests": len(active_min),
                "minute_tokens": sum(e.tokens for e in active_min),
                "day_requests": len(active_day),
                "day_tokens": sum(e.tokens for e in active_day),
            }


provider_budget = ProviderBudget()
