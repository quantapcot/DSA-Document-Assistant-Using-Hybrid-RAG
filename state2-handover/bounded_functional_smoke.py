"""Run the existing smoke with six-call/12k-token/180s outer limits.

TPM 8000 was observed in live_smoke_external.json; no .env is modified.
These smoke assertions are not independent QA acceptance.
"""
import json
from pathlib import Path
import sys
import time
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / "backend"), str(ROOT / "tests")]
from app.core.config import settings
from app.core.telemetry import StudyMetrics, study_metrics
from app.generation import llm_client
from app.generation.llm_client import LLMError
from app.generation.provider_budget import estimate_tokens
import smoke_groq


def main():
    metrics = StudyMetrics()
    call_count = 0
    original = llm_client._call_groq
    def bounded(messages, **kwargs):
        nonlocal call_count
        used = sum(usage.get("total_tokens", 0) for usage in metrics.token_usage.values())
        reserved = estimate_tokens(messages, kwargs.get("response_format")) + kwargs["max_tokens"]
        if call_count >= 6 or used + reserved > 12000:
            raise LLMError("quota_exceeded")
        call_count += 1
        return original(messages, **kwargs)
    deadline = llm_client.request_deadline.set(time.monotonic() + 180)
    metric_token = study_metrics.set(metrics)
    try:
        with patch.object(settings, "GROQ_TOKENS_PER_MINUTE", 8000), patch.object(llm_client, "_RETRY_DELAYS", ()), patch.object(llm_client, "_call_groq", bounded):
            code = smoke_groq.main()
    finally:
        llm_client.request_deadline.reset(deadline)
        study_metrics.reset(metric_token)
    result = {"smoke_exit_code": code, "max_provider_calls": 6, "token_ceiling": 12000,
              "calls": call_count, "token_usage": metrics.token_usage,
              "qa_decision": "NOT_ASSIGNED"}
    (ROOT / "state2-handover/evidence/post_fix/functional_smoke.json").write_text(json.dumps(result, indent=2), encoding="utf-8")
    print(json.dumps(result))
    return code


if __name__ == "__main__":
    raise SystemExit(main())
