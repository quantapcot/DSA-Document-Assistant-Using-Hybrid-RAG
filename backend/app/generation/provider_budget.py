"""Single-process, thread-safe provider admission across all study tasks.

Limits are deployment inputs, not claims about a provider account. Reservations
include completion/reasoning and stay charged while a request is in flight.
"""
from collections import deque
from dataclasses import dataclass
import hashlib
import json
from threading import Lock
import time


class BudgetError(Exception):
    def __init__(self, code):
        self.code = code
        super().__init__(code)


def estimate_tokens(messages, response_format=None):
    # Conservative UTF-8 byte bound for byte-level tokenizers, plus framing.
    # This is a reservation estimate; only provider usage is an actual count.
    return 64 + sum(len(message["content"].encode("utf-8")) + 16 for message in messages) + (
        len(json.dumps(response_format, ensure_ascii=False).encode("utf-8")) if response_format else 0
    )


@dataclass
class Reservation:
    timestamp: float
    tokens: int
    finished: bool = False


class ProviderBudget:
    def __init__(self, *, clock=time.monotonic, sleep=time.sleep):
        self.clock, self.sleep = clock, sleep
        self.lock = Lock()
        self.buckets = {}

    def acquire(self, identity, tokens, *, rpm=0, tpm=0, rpd=0, deadline=None):
        if tpm and tokens > tpm:
            raise BudgetError("rate_limit")
        if not (rpm or tpm or rpd):
            return None
        key = hashlib.sha256(identity.encode()).digest()
        while True:
            with self.lock:
                now = self.clock()
                minute, day = self.buckets.setdefault(key, (deque(), deque()))
                # A slow SDK call must not disappear from the active budget.
                active = [entry for entry in minute if not entry.finished or now - entry.timestamp < 60]
                minute.clear()
                minute.extend(active)
                while day and now - day[0] >= 86400:
                    day.popleft()
                if rpd and len(day) >= rpd:
                    raise BudgetError("quota_exceeded")
                if (not rpm or len(minute) < rpm) and (not tpm or sum(e.tokens for e in minute) + tokens <= tpm):
                    if deadline is not None and now >= deadline:
                        raise BudgetError("timeout")
                    reservation = Reservation(now, tokens)
                    minute.append(reservation)
                    day.append(now)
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


provider_budget = ProviderBudget()
