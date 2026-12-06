"""Persistent, atomic, resume-safe budget ledger dedicated to State 4.

Approved hard limits (Project Owner directive):
- Total cumulative tokens: 650,000 (including 40,000 controlled reserve, locked unless explicitly approved)
  * Task 1-3: 0
  * Task 4 (Chat + RAGChecker): 320,000
  * Task 5 (Quiz A/B): 250,000
  * Task 6 (Study Topics): 0
  * Task 6 (Legacy Roadmap): 40,000
  * Controlled reserve: 40,000 (requires documented reason + explicit approval)
  * Task 7: 0
- Total cumulative provider calls: 320
- Daily UTC provider tokens: 80,000 (or stricter provider limit if lower)
- Maximum concurrent live workers: 1
- Zero automatic budget extension; State 2 and State 3 ledgers remain strictly untouched.
"""
from __future__ import annotations

import json
import os
import threading
import uuid
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

DEFAULT_TASK_CAPS: dict[str, int] = {
    "task1_3": 0,
    "task4": 320_000,
    "task5": 250_000,
    "task6_study_topics": 0,
    "task6_roadmap": 40_000,
    "reserve": 40_000,
    "task7": 0,
}


class BudgetCapError(RuntimeError):
    """Raised when a live provider request would violate any approved State 4 budget limit."""


class State4BudgetLedger:
    def __init__(
        self,
        ledger_path: Path,
        *,
        max_total_tokens: int = 650_000,
        max_total_calls: int = 320,
        daily_utc_token_cap: int = 80_000,
        provider_daily_token_cap: int | None = None,
        task_caps: dict[str, int] | None = None,
        max_concurrent_workers: int = 1,
    ) -> None:
        self.path = Path(ledger_path)
        self.path.parent.mkdir(parents=True, exist_ok=True)
        self._lock = threading.Lock()
        self.max_total_tokens = max_total_tokens
        self.max_total_calls = max_total_calls
        self.effective_daily_cap = (
            min(daily_utc_token_cap, provider_daily_token_cap)
            if provider_daily_token_cap is not None
            else daily_utc_token_cap
        )
        self.task_caps = dict(task_caps or DEFAULT_TASK_CAPS)
        self.max_concurrent_workers = max_concurrent_workers
        if not self.path.exists():
            self._write_state(self._initial_state())
        else:
            state = self._read_state()
            # Never auto-extend stored caps upwards; apply stricter of persisted or passed
            state["effective_daily_cap"] = min(
                int(state.get("effective_daily_cap", self.effective_daily_cap)),
                self.effective_daily_cap,
            )
            self._write_state(state)

    def _initial_state(self) -> dict[str, Any]:
        return {
            "ledger_version": "state4_v1",
            "max_total_tokens": self.max_total_tokens,
            "max_total_calls": self.max_total_calls,
            "effective_daily_cap": self.effective_daily_cap,
            "max_concurrent_workers": self.max_concurrent_workers,
            "task_caps": self.task_caps,
            "reserve_approved": False,
            "reserve_approval_reason": None,
            "committed_tokens": 0,
            "committed_calls": 0,
            "task_committed_tokens": {k: 0 for k in self.task_caps},
            "daily_committed_tokens": {},
            "completed_case_ids": [],
            "inflight": {},
            "halted_reason": None,
            "events": [],
        }

    def _read_state(self) -> dict[str, Any]:
        return json.loads(self.path.read_text(encoding="utf-8"))

    def _write_state(self, state: dict[str, Any]) -> None:
        tmp = self.path.with_suffix(f".tmp.{os.getpid()}.{uuid.uuid4().hex[:8]}")
        tmp.write_text(json.dumps(state, ensure_ascii=False, indent=2), encoding="utf-8")
        os.replace(tmp, self.path)

    @staticmethod
    def _utc_day(now_utc: datetime | None = None) -> str:
        dt = now_utc or datetime.now(timezone.utc)
        return dt.strftime("%Y-%m-%d")

    def approve_reserve(self, *, reason: str, approver: str) -> None:
        """Unlock the 40,000-token controlled reserve ONLY with explicit documented approval."""
        if not reason.strip() or not approver.strip():
            raise ValueError("Reserve unlock requires both non-empty reason and explicit approver.")
        with self._lock:
            state = self._read_state()
            state["reserve_approved"] = True
            state["reserve_approval_reason"] = f"[{approver}] {reason.strip()}"
            self._write_state(state)

    def is_case_done(self, case_id: str) -> bool:
        with self._lock:
            return case_id in set(self._read_state().get("completed_case_ids", []))

    def mark_case_done(self, case_id: str) -> None:
        with self._lock:
            state = self._read_state()
            done = state.setdefault("completed_case_ids", [])
            if case_id not in done:
                done.append(case_id)
                self._write_state(state)

    def reserve(
        self,
        *,
        task_bucket: str,
        stage: str,
        estimated_tokens: int,
        case_id: str | None = None,
        now_utc: datetime | None = None,
    ) -> str:
        """Conservatively reserve calls & tokens before making a live provider request."""
        if estimated_tokens <= 0:
            raise ValueError("estimated_tokens must be positive.")
        with self._lock:
            state = self._read_state()
            if task_bucket not in state["task_caps"]:
                raise ValueError(f"Unknown task_bucket: {task_bucket}")
            if case_id and case_id in state["completed_case_ids"]:
                raise BudgetCapError(f"duplicate_completed_case:{case_id}")
            if len(state["inflight"]) >= int(state["max_concurrent_workers"]):
                raise BudgetCapError("max_concurrent_workers_exceeded")

            inflight_calls = len(state["inflight"])
            inflight_tokens = sum(int(v["reserved_tokens"]) for v in state["inflight"].values())
            inflight_task_tokens = sum(
                int(v["reserved_tokens"]) for v in state["inflight"].values() if v["task_bucket"] == task_bucket
            )

            # 1. Total call cap
            if state["committed_calls"] + inflight_calls + 1 > state["max_total_calls"]:
                state["halted_reason"] = "call_cap"
                self._write_state(state)
                raise BudgetCapError("call_cap")

            # 2. Total token cap (respecting reserve lock: 610k without explicit reserve approval)
            reserve_cap = int(state["task_caps"].get("reserve", 0))
            allowed_total = (
                int(state["max_total_tokens"])
                if state["reserve_approved"]
                else int(state["max_total_tokens"]) - reserve_cap
            )
            if state["committed_tokens"] + inflight_tokens + estimated_tokens > allowed_total:
                reason = "reserve_approval_required" if (not state["reserve_approved"] and state["committed_tokens"] + inflight_tokens + estimated_tokens <= state["max_total_tokens"]) else "total_token_cap"
                state["halted_reason"] = reason
                self._write_state(state)
                raise BudgetCapError(reason)

            # 3. Task-level cap (reserve requires explicit approval)
            if task_bucket == "reserve" and not state["reserve_approved"]:
                state["halted_reason"] = "reserve_approval_required"
                self._write_state(state)
                raise BudgetCapError("reserve_approval_required")

            task_cap = int(state["task_caps"][task_bucket])
            task_used = int(state["task_committed_tokens"].get(task_bucket, 0))
            if task_used + inflight_task_tokens + estimated_tokens > task_cap:
                state["halted_reason"] = f"task_cap:{task_bucket}"
                self._write_state(state)
                raise BudgetCapError(f"task_cap:{task_bucket}")

            # 4. Daily UTC cap (stricter of 80k or provider limit)
            day = self._utc_day(now_utc)
            day_used = int(state["daily_committed_tokens"].get(day, 0))
            inflight_day_tokens = sum(
                int(v["reserved_tokens"]) for v in state["inflight"].values() if v["utc_day"] == day
            )
            if day_used + inflight_day_tokens + estimated_tokens > int(state["effective_daily_cap"]):
                state["halted_reason"] = f"daily_utc_cap:{day}"
                self._write_state(state)
                raise BudgetCapError(f"daily_utc_cap:{day}")

            res_id = uuid.uuid4().hex[:12]
            state["inflight"][res_id] = {
                "task_bucket": task_bucket,
                "stage": stage,
                "case_id": case_id,
                "reserved_tokens": estimated_tokens,
                "utc_day": day,
                "started_utc": (now_utc or datetime.now(timezone.utc)).isoformat(),
            }
            self._write_state(state)
            return res_id

    def commit(
        self,
        reservation_id: str,
        *,
        actual_tokens: int | None,
        http_status: int | None = 200,
        error: str | None = None,
    ) -> dict[str, Any]:
        """Reconcile a reservation with actual provider usage (or conservative fallback if unavailable)."""
        with self._lock:
            state = self._read_state()
            if reservation_id not in state["inflight"]:
                raise KeyError(f"Unknown reservation_id: {reservation_id}")
            entry = state["inflight"].pop(reservation_id)
            reserved = int(entry["reserved_tokens"])
            if actual_tokens is not None and actual_tokens >= 0:
                charged = int(actual_tokens)
                usage_source = "actual"
            else:
                charged = reserved
                usage_source = "conservative_reserved_fallback"

            bucket = entry["task_bucket"]
            day = entry["utc_day"]
            state["committed_calls"] = int(state["committed_calls"]) + 1
            state["committed_tokens"] = int(state["committed_tokens"]) + charged
            state["task_committed_tokens"][bucket] = int(state["task_committed_tokens"].get(bucket, 0)) + charged
            state["daily_committed_tokens"][day] = int(state["daily_committed_tokens"].get(day, 0)) + charged
            event = {
                "reservation_id": reservation_id,
                "timestamp_utc": datetime.now(timezone.utc).isoformat(),
                "task_bucket": bucket,
                "stage": entry["stage"],
                "case_id": entry["case_id"],
                "reserved_tokens": reserved,
                "charged_tokens": charged,
                "usage_source": usage_source,
                "http_status": http_status,
                "error": error,
            }
            state["events"].append(event)
            self._write_state(state)
            return event

    def snapshot(self, *, now_utc: datetime | None = None) -> dict[str, Any]:
        with self._lock:
            state = self._read_state()
            day = self._utc_day(now_utc)
            return {
                "max_total_tokens": state["max_total_tokens"],
                "committed_tokens": state["committed_tokens"],
                "remaining_total_tokens": state["max_total_tokens"] - state["committed_tokens"],
                "max_total_calls": state["max_total_calls"],
                "committed_calls": state["committed_calls"],
                "remaining_calls": state["max_total_calls"] - state["committed_calls"],
                "effective_daily_cap": state["effective_daily_cap"],
                "today_utc": day,
                "today_committed_tokens": state["daily_committed_tokens"].get(day, 0),
                "reserve_approved": state["reserve_approved"],
                "task_committed_tokens": dict(state["task_committed_tokens"]),
                "completed_cases_count": len(state["completed_case_ids"]),
                "halted_reason": state["halted_reason"],
            }
