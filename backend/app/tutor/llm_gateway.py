"""LLM gateway wrapper reusing app.generation.llm_client and provider_budget."""
from __future__ import annotations

from typing import Protocol

from app.auth.errors import auth_error
from app.generation.llm_client import LLMError, generate_answer

from .schemas import MAX_COMPLETION_TOKENS


class TutorLLMProvider(Protocol):
    """Injectable provider protocol so unit/contract tests never make outbound network calls."""

    def generate(
        self,
        system_prompt: str,
        user_prompt: str,
        *,
        response_format: dict,
        max_tokens: int = MAX_COMPLETION_TOKENS,
        temperature: float = 0.2,
    ) -> str: ...


class GroqTutorGateway:
    """Production LLM gateway delegating directly to llm_client.generate_answer.

    Relies on llm_client's built-in fail-closed quota check and provider_budget
    admission so reservations are never double-charged.
    """

    def generate(
        self,
        system_prompt: str,
        user_prompt: str,
        *,
        response_format: dict,
        max_tokens: int = MAX_COMPLETION_TOKENS,
        temperature: float = 0.2,
    ) -> str:
        return generate_answer(
            system_prompt,
            user_prompt,
            temperature=temperature,
            max_tokens=max_tokens,
            task="tutor",
            raise_errors=True,
            response_format=response_format,
            stage="tutor",
        )


def map_llm_error(error: LLMError):
    """Translate internal LLMError codes into consistent Tutor ErrorResponse exceptions."""
    code = error.code
    if code == "timeout":
        return auth_error(504, "tutor_timeout", "AI Code Tutor đã vượt quá thời gian xử lý cho phép.")
    if code in {"rate_limit", "quota_exceeded"}:
        return auth_error(
            429,
            "tutor_quota_exceeded" if code == "quota_exceeded" else "tutor_rate_limited",
            "Hệ thống AI đang tạm hết hạn mức xử lý. Vui lòng thử lại sau.",
            headers={"Retry-After": "60"},
        )
    if code in {"truncated_json", "truncated_text", "invalid_json", "invalid_output"}:
        return auth_error(
            503,
            "tutor_invalid_output",
            "Phản hồi từ AI Code Tutor không hợp lệ hoặc bị cắt cụt. Vui lòng thử lại.",
        )
    if code == "not_configured":
        return auth_error(
            503,
            "llm_not_configured",
            "Dịch vụ AI Code Tutor hiện chưa được cấu hình.",
        )
    return auth_error(
        503,
        "tutor_unavailable",
        "Dịch vụ AI Code Tutor tạm thời không khả dụng. Vui lòng thử lại sau.",
    )
