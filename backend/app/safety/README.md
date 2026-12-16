# Safety Scaffold (Historical Evaluation Preservation)

Thư mục `backend/app/safety/` (bao gồm `guardrail.py` và `policies.py`) được **giữ nguyên để bảo toàn khả năng tái lập thực nghiệm lịch sử State 3/4** (cụ thể `evaluation/stage04/generation_eval.py` kiểm tra kích thước file `guardrail.py` như một architecture audit check).

**Đây không phải guardrail runtime hiện hành.** Cơ chế an toàn thực tế của hệ thống Final nằm tại:
- `backend/app/generation/abstention.py` (ngưỡng từ chối trả lời khi thiếu bằng chứng),
- `backend/app/orchestration/conversation_context.py` (`is_prompt_injection`),
- `backend/app/generation/prompts/dsa_prompts.py` và các bộ kiểm duyệt structured output trong `generation/`.
