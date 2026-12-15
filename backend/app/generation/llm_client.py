"""Provider calls with bounded retries and credential-safe logging."""
import logging
import json
import time
from collections.abc import Mapping
from email.utils import parsedate_to_datetime
from contextvars import ContextVar

from app.core.config import settings
from app.core.telemetry import study_metrics
from .provider_budget import BudgetError, estimate_tokens, provider_budget

logger = logging.getLogger(__name__)
_RETRY_DELAYS = (1, 2)
TASK_CREDENTIAL_GROUPS: dict[str, tuple[str, str]] = {
    "chat": ("CHAT", "GROQ_API_KEY_CHAT"),
    "quiz_generation": ("QUIZ", "GROQ_API_KEY_QUIZ"),
    "quiz_verification": ("QUIZ", "GROQ_API_KEY_QUIZ"),
    "revision": ("ROADMAP", "GROQ_API_KEY_ROADMAP"),
    "tutor": ("TUTOR", "GROQ_API_KEY_TUTOR"),
}


def _extract_secret(value) -> str | None:
    if value is None:
        return None
    raw = value.get_secret_value() if hasattr(value, "get_secret_value") else str(value)
    stripped = raw.strip()
    return stripped or None


def resolve_groq_credential(task: str) -> tuple[str | None, str, str]:
    """Select fixed task-specific Groq API key, falling back ONLY if unset to legacy GROQ_API_KEY.

    Returns ``(api_key_or_none, credential_group_label, credential_source)``.
    Never performs cross-key fallback on provider errors and never logs raw secrets.
    """
    group, attr_name = TASK_CREDENTIAL_GROUPS.get(task, ("LEGACY", ""))
    if attr_name:
        dedicated = _extract_secret(getattr(settings, attr_name, None))
        if dedicated:
            return dedicated, group, "dedicated"
    legacy = _extract_secret(getattr(settings, "GROQ_API_KEY", None))
    if legacy:
        return legacy, "LEGACY", "legacy"
    return None, group, "unconfigured"


def groq_credential_status() -> dict[str, dict[str, object]]:
    """Return safe, secret-free configuration status for the four task credential groups."""
    legacy_ok = _extract_secret(getattr(settings, "GROQ_API_KEY", None)) is not None
    status: dict[str, dict[str, object]] = {}
    for group, attr_name in (
        ("CHAT", "GROQ_API_KEY_CHAT"),
        ("QUIZ", "GROQ_API_KEY_QUIZ"),
        ("ROADMAP", "GROQ_API_KEY_ROADMAP"),
        ("TUTOR", "GROQ_API_KEY_TUTOR"),
    ):
        dedicated_ok = _extract_secret(getattr(settings, attr_name, None)) is not None
        status[group] = {
            "configured": dedicated_ok or legacy_ok,
            "source": "dedicated" if dedicated_ok else ("legacy" if legacy_ok else "unconfigured"),
            "env_var": attr_name,
        }
    return status
request_deadline: ContextVar[float | None] = ContextVar("llm_request_deadline", default=None)
quiz_provider_calls: ContextVar[int | None] = ContextVar("quiz_provider_calls", default=None)
provider_stage: ContextVar[str] = ContextVar("provider_stage", default="chat")
provider_reservation: ContextVar[object] = ContextVar("provider_reservation", default=None)
# Optional pre-call cumulative budget guard used by State 7 evaluation runner (None in production).
eval_provider_budget_guard: ContextVar[object] = ContextVar("eval_provider_budget_guard", default=None)
# Internal per-call reported usage slot for the active provider attempt.
_last_call_reported_usage: ContextVar[dict[str, int] | None] = ContextVar("_last_call_reported_usage", default=None)
STUDY_OUTPUT_LIMIT = 8000
ERROR_MESSAGES = {
    "timeout": "Groq đã vượt thời gian xử lý cho phép.",
    "quota_exceeded": "Groq đã hết hạn mức. Hãy thử lại khi hạn mức được làm mới.",
    "rate_limit": "Groq đang giới hạn tần suất. Hãy thử lại sau.",
    "authentication": "Groq từ chối xác thực. Hãy kiểm tra cấu hình.",
    "not_configured": "Chưa cấu hình GROQ_API_KEY.",
    "invalid_json": "Groq trả về dữ liệu JSON không hợp lệ.",
    "truncated_json": "Phản hồi Groq bị cắt trước khi hoàn tất.",
    "truncated_text": "Văn bản Groq bị cắt trước khi hoàn tất.",
    "invalid_output": "Đầu ra Groq không vượt qua kiểm tra nội dung.",
    "provider": "Không nhận được kết quả từ nhà cung cấp LLM.",
}


class LLMError(Exception):
    def __init__(self, code):
        self.code = code
        super().__init__(ERROR_MESSAGES[code])


def _response_format_contract(response_format):
    if response_format is None:
        return None, "text"
    if not isinstance(response_format, Mapping):
        raise LLMError("invalid_output")
    format_type = response_format.get("type")
    if not isinstance(format_type, str) or format_type not in {"text", "json_object", "json_schema"}:
        raise LLMError("invalid_output")
    result = dict(response_format)
    try:
        json.dumps(result)
    except (TypeError, ValueError):
        raise LLMError("invalid_output") from None
    return result, format_type


def _call_groq(messages, *, model, api_key, temperature, max_tokens, timeout, response_format=None):
    import openai

    options = {"extra_body": {"reasoning_effort": "low"}} if model.startswith("openai/gpt-oss-") else {}
    response_format, format_type = _response_format_contract(response_format)
    if response_format is not None:
        if format_type == "json_schema" and model not in {"openai/gpt-oss-120b", "openai/gpt-oss-20b"}:
            response_format = {"type": "json_object"}
        options["response_format"] = response_format
    with openai.OpenAI(api_key=api_key, timeout=timeout, max_retries=0,
                       base_url=settings.GROQ_BASE_URL) as client:
        response = client.chat.completions.create(
            model=model, messages=messages, temperature=temperature, max_completion_tokens=max_tokens, **options,
        )
        choice = response.choices[0]
        stage = provider_stage.get()
        usage = getattr(response, "usage", None)
        counts = {name: value for name in ("prompt_tokens", "completion_tokens", "total_tokens")
                  if type(value := getattr(usage, name, None)) is int and value >= 0}
        _last_call_reported_usage.set(dict(counts) if counts else None)
        provider_budget.finish(provider_reservation.get(), counts.get("total_tokens"))
        if (metrics := study_metrics.get()) is not None:
            totals = metrics.token_usage.setdefault(stage, {})
            for name, value in counts.items():
                totals[name] = totals.get(name, 0) + value
        logger.info("groq stage=%s finish_reason=%s usage=%s", stage,
                    getattr(choice, "finish_reason", None), counts)
        if getattr(choice, "finish_reason", None) == "length":
            raise LLMError("truncated_json" if format_type in {"json_object", "json_schema"} else "truncated_text")
        return choice.message.content or ""


def _safe_provider_error_summary(error) -> tuple[str, int | None, str | None]:
    """Extract sanitized provider error metadata (never logging API keys, prompts, or raw bodies)."""
    import re as _re

    error_type = type(error).__name__
    raw_status = getattr(error, "status_code", None)
    http_status = raw_status if type(raw_status) is int and 100 <= raw_status <= 599 else None
    provider_code = None
    body = getattr(error, "body", None)
    if isinstance(body, Mapping):
        err_obj = body.get("error") if isinstance(body.get("error"), Mapping) else body
        for field in ("code", "type"):
            val = err_obj.get(field)
            if isinstance(val, str) and val.strip():
                cleaned = val.strip()
                if _re.fullmatch(r"[A-Za-z0-9_.\-]{1,64}", cleaned):
                    provider_code = cleaned
                    break
    return error_type, http_status, provider_code


def classify_error(error):
    if isinstance(error, LLMError):
        return error.code
    code = getattr(error, "status_code", None) or getattr(error, "code", None)
    if callable(code):
        code = code()
    name = getattr(code, "name", None)
    if code in (401, 403) or name in {"UNAUTHENTICATED", "PERMISSION_DENIED"}:
        return "authentication"
    if code == 402:
        return "quota_exceeded"
    if code in (500, 502, 503) or type(error).__name__ in {"APIConnectionError", "ConnectError", "RemoteProtocolError"}:
        return "provider_unavailable"
    if code == 429 or name == "RESOURCE_EXHAUSTED":
        # Use provider error codes and quota descriptions for classification only.
        body = f"{getattr(error, 'body', '')} {getattr(error, 'details', '')} {error}".casefold()
        permanent = ("insufficient_quota", "billing_hard_limit", "budget_exceeded",
                     "daily_limit", "daily quota", "daily budget", "per day", "perday", "per_day",
                     "daily", "credits exhausted", "insufficient credits")
        temporary = ("per minute", "per second", "per_minute", "per_second", "perminute",
                     "persecond", "rate_limit_exceeded", "rate limit")
        if any(term in body for term in permanent):
            return "quota_exceeded"
        if any(term in body for term in temporary):
            return "rate_limit"
        return "quota_exceeded" if "quota_exceeded" in body or "quota exceeded" in body else "rate_limit"
    if (code in (408, 504) or name == "DEADLINE_EXCEEDED" or isinstance(error, TimeoutError)
            or type(error).__name__ in {"APITimeoutError", "DeadlineExceeded", "ReadTimeout", "ConnectTimeout"}):
        return "timeout"
    return "provider"


def _remaining(deadline):
    return max(0.0, deadline - time.monotonic()) if deadline is not None else float("inf")


def _parse_duration_seconds(raw: str | None) -> float:
    """Parse Groq duration strings like '12s', '1m5s', '500ms', or float seconds."""
    if not raw:
        return 0.0
    text = str(raw).strip().lower()
    try:
        return max(0.0, float(text))
    except ValueError:
        pass
    import re as _re
    total = 0.0
    for val, unit in _re.findall(r"(\d+(?:\.\d+)?)(ms|s|m|h)", text):
        num = float(val)
        if unit == "ms":
            total += num / 1000.0
        elif unit == "s":
            total += num
        elif unit == "m":
            total += num * 60.0
        elif unit == "h":
            total += num * 3600.0
    return total


def _retry_after(error):
    response = getattr(error, "response", None)
    if response is None:
        return 0.0
    headers = getattr(response, "headers", None) or {}
    try:
        if "retry-after" in headers:
            return max(0.0, float(headers.get("retry-after", 0)))
    except (TypeError, ValueError):
        try:
            return max(0.0, parsedate_to_datetime(headers["retry-after"]).timestamp() - time.time())
        except (TypeError, ValueError, KeyError, OverflowError):
            pass
    for hdr in ("x-ratelimit-reset-tokens", "x-ratelimit-reset-requests"):
        if hdr in headers:
            parsed = _parse_duration_seconds(headers.get(hdr))
            if parsed > 0.0:
                return parsed
    return 0.0


def generate_answer(system_prompt, user_prompt, *, temperature=0.3, max_tokens=1024,
                    task="chat", raise_errors=False, response_format=None, stage=None):
    """Generate text, returning an empty string when extraction is needed."""
    api_key, credential_group, credential_source = resolve_groq_credential(task)
    payload = [{"role": "system", "content": system_prompt}, {"role": "user", "content": user_prompt}]
    if not api_key:
        if raise_errors:
            raise LLMError("not_configured")
        return ""
    try:
        response_format, _ = _response_format_contract(response_format)
    except LLMError:
        if raise_errors:
            raise
        return ""
    if settings.GROQ_TOKENS_PER_MINUTE <= 0 and not settings.GROQ_ALLOW_UNCONFIGURED_QUOTA:
        logger.warning("LLM call blocked task=%s group=%s reason=tpm_quota_unconfigured", task, credential_group)
        if raise_errors:
            raise LLMError("not_configured")
        return ""
    deadline = request_deadline.get()
    timeout = getattr(settings, f"LLM_{task.upper()}_TIMEOUT")
    failure = "timeout"
    last_error_meta: tuple[str | None, int | None, str | None] = (None, None, None)
    metrics = study_metrics.get()
    # Shared provider/model admission scope so multiple task keys never multiply organization quota.
    budget_scope = f"{settings.GROQ_BASE_URL}|{settings.GROQ_MODEL}"
    for attempt in range(len(_RETRY_DELAYS) + 1):
        remaining = _remaining(deadline)
        if remaining <= 0:
            failure = "timeout"
            break
        try:
            estimated_prompt = estimate_tokens(payload, response_format)
            if (budget_guard := eval_provider_budget_guard.get()) is not None:
                budget_guard(estimated_prompt + max_tokens, stage or task)
            admission_started = time.monotonic()
            reservation = provider_budget.acquire(
                budget_scope,
                estimated_prompt + max_tokens,
                rpm=settings.GROQ_REQUESTS_PER_MINUTE, tpm=settings.GROQ_TOKENS_PER_MINUTE,
                rpd=settings.GROQ_REQUESTS_PER_DAY, tpd=settings.GROQ_TOKENS_PER_DAY,
                deadline=deadline,
            )
        except BudgetError as error:
            failure = error.code
            if metrics is not None and metrics.audit_enabled:
                metrics.provider_call_records.append({
                    "stage": stage or task,
                    "task": task,
                    "credential_group": credential_group,
                    "credential_source": credential_source,
                    "attempt": attempt + 1,
                    "is_retry": attempt > 0,
                    "reserved_prompt_tokens": estimated_prompt if "estimated_prompt" in locals() else None,
                    "reserved_completion_tokens": max_tokens,
                    "reported_prompt_tokens": None,
                    "reported_completion_tokens": None,
                    "reported_total_tokens": None,
                    "usage_reported": False,
                    "status": failure,
                    "elapsed_ms": 0.0,
                })
            break
        if metrics is not None:
            totals = metrics.token_usage.setdefault(stage or task, {})
            for name, count in (("reserved_prompt_tokens", estimated_prompt), ("reserved_completion_tokens", max_tokens)):
                totals[name] = totals.get(name, 0) + count
        logger.info("groq admission stage=%s group=%s reserved_prompt=%d reserved_completion=%d wait_ms=%.1f",
                    stage or task, credential_group, estimated_prompt, max_tokens,
                    (time.monotonic() - admission_started) * 1000)
        remaining = _remaining(deadline)
        if remaining <= 0:
            provider_budget.finish(reservation)
            failure = "timeout"
            break
        try:
            if task in {"quiz_generation", "quiz_verification"} and (calls := quiz_provider_calls.get()) is not None:
                quiz_provider_calls.set(calls + 1)
            if metrics is not None:
                metrics.provider_calls += 1
                metrics.provider_retries += int(attempt > 0)
                if attempt == 0:
                    metrics.logical_llm_calls += 1
            started = time.monotonic()
            stage_token = provider_stage.set(stage or task)
            reservation_token = provider_reservation.set(reservation)
            usage_token = _last_call_reported_usage.set(None)
            call_status = "ok"
            call_http_status: int | None = None
            call_provider_code: str | None = None
            try:
                result = _call_groq(
                    payload, model=settings.GROQ_MODEL,
                    api_key=api_key, temperature=temperature, max_tokens=max_tokens,
                    timeout=min(timeout, remaining), response_format=response_format,
                ).strip()
            except Exception as call_err:
                call_status = classify_error(call_err)
                _, call_http_status, call_provider_code = _safe_provider_error_summary(call_err)
                raise
            finally:
                reported_usage = _last_call_reported_usage.get()
                provider_budget.finish(reservation)
                provider_reservation.reset(reservation_token)
                provider_stage.reset(stage_token)
                _last_call_reported_usage.reset(usage_token)
                elapsed = (time.monotonic() - started) * 1000
                if metrics is not None:
                    metrics.llm_ms[task] = metrics.llm_ms.get(task, 0.0) + elapsed
                    if metrics.audit_enabled:
                        r_prompt = reported_usage.get("prompt_tokens") if reported_usage else None
                        r_comp = reported_usage.get("completion_tokens") if reported_usage else None
                        r_total = reported_usage.get("total_tokens") if reported_usage else (
                            (r_prompt + r_comp) if (r_prompt is not None and r_comp is not None) else None
                        )
                        rec = {
                            "stage": stage or task,
                            "task": task,
                            "credential_group": credential_group,
                            "credential_source": credential_source,
                            "attempt": attempt + 1,
                            "is_retry": attempt > 0,
                            "reserved_prompt_tokens": estimated_prompt,
                            "reserved_completion_tokens": max_tokens,
                            "reported_prompt_tokens": r_prompt,
                            "reported_completion_tokens": r_comp,
                            "reported_total_tokens": r_total,
                            "usage_reported": reported_usage is not None and bool(reported_usage),
                            "status": call_status,
                            "elapsed_ms": round(elapsed, 2),
                        }
                        if call_http_status is not None:
                            rec["http_status"] = call_http_status
                        if call_provider_code is not None:
                            rec["provider_code"] = call_provider_code
                        metrics.provider_call_records.append(rec)
                logger.info("groq task=%s group=%s attempt=%d elapsed_ms=%.1f",
                            task, credential_group, attempt + 1, elapsed)
            if _remaining(deadline) <= 0:
                raise LLMError("timeout")
            return result
        except Exception as error:
            failure = classify_error(error)
            last_error_meta = _safe_provider_error_summary(error)
            if attempt == len(_RETRY_DELAYS) or failure not in {"rate_limit", "timeout", "provider_unavailable"}:
                break
            delay = max(_RETRY_DELAYS[attempt], _retry_after(error))
            if delay > 5:
                break
            if _remaining(deadline) <= delay:
                failure = "timeout"
                break
            logger.info("Retrying LLM task=%s group=%s reason=%s", task, credential_group, failure)
            time.sleep(delay)
    err_type, err_status, err_code = last_error_meta
    logger.warning(
        "LLM task failed task=%s group=%s reason=%s error_type=%s http_status=%s provider_code=%s",
        task, credential_group, failure, err_type, err_status, err_code,
    )
    if raise_errors:
        raise LLMError("provider" if failure == "provider_unavailable" else failure)
    return ""
