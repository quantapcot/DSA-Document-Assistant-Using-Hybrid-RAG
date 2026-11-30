"""One provider call, <=128 completion tokens, <=15s, zero retries.

Only safe metadata is recorded. This is connectivity/quota discovery, not
functional acceptance of Chat/Quiz/Roadmap or the State 1 benchmark protocol.
"""
import json
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "backend"))
from app.core.config import settings
from app.generation.llm_client import classify_error


def main():
    result = {"max_provider_calls": 1, "max_completion_tokens": 128, "timeout_seconds": 15,
              "model": settings.GROQ_MODEL, "status": "BLOCKED", "sdk_call_attempts": 0, "provider_response_received": False}
    if not settings.GROQ_API_KEY or not settings.GROQ_API_KEY.get_secret_value().strip():
        result["reason"] = "not_configured"
        code = 77
    else:
        import openai
        try:
            with openai.OpenAI(api_key=settings.GROQ_API_KEY.get_secret_value(), base_url=settings.GROQ_BASE_URL,
                               timeout=15, max_retries=0) as client:
                result["sdk_call_attempts"] = 1
                extra = {"extra_body": {"reasoning_effort": "low"}} if settings.GROQ_MODEL.startswith("openai/gpt-oss-") else {}
                raw = client.chat.completions.with_raw_response.create(
                    model=settings.GROQ_MODEL, messages=[{"role": "user", "content": "Reply with OK only."}],
                    max_completion_tokens=128, temperature=0, **extra,
                )
                reply = raw.parse()
                result.update(status="PROVIDER_AVAILABLE", http_status=raw.status_code, provider_response_received=True,
                              rate_limit_headers={name: value for name, value in raw.headers.items()
                                                  if name.startswith("x-ratelimit-") or name == "retry-after"},
                              finish_reason=reply.choices[0].finish_reason,
                              usage={name: getattr(reply.usage, name, None) for name in
                                     ("prompt_tokens", "completion_tokens", "total_tokens")})
                code = 0
        except Exception as error:
            result.update(reason=classify_error(error), http_status=getattr(error, "status_code", None),
                          provider_response_received=getattr(error, "status_code", None) is not None)
            code = 1
    output = Path(sys.argv[1]) if len(sys.argv) > 1 else ROOT / "state2-handover/evidence/post_fix/live_smoke.json"
    output.write_text(json.dumps(result, indent=2), encoding="utf-8")
    print(json.dumps(result))
    return code


if __name__ == "__main__":
    raise SystemExit(main())
