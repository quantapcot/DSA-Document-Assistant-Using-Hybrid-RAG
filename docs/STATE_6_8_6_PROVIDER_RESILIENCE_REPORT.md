# STATE 6.8.6 — PROVIDER RESILIENCE, BUDGET & FOLLOW-UP `C57–C59` REPORT

**Ngày lập:** `2026-12-12` (UTC+7)  
**Trạng thái:** `VERIFIED (OFFLINE / MOCKED SCOPE)` — `0` live LLM calls  

---

## 1. Kiến trúc Global Provider Budget (`backend/app/generation/provider_budget.py`)
- **Single-process shared quota:** Một instance `provider_budget` duy nhất được chia sẻ bởi **Chat, Quiz, Roadmap và AI Code Tutor** (thông qua `llm_client.generate_answer` & `GroqTutorGateway`), không có bộ quota manager trùng lặp.
- **Rolling windows & TPD support:** Hỗ trợ đồng thời `rpm`, `tpm` (cửa sổ trượt 60s), `rpd` và **`tpd`** (cửa sổ trượt 24h) với `threading.Lock`, lưu in-flight reservations cho đến khi `finish()` được gọi trong `finally:` để không bao giờ rò rỉ reservation.
- **Reconciliation & Observability:** `finish(reservation, actual_tokens)` đối soát lại bằng `usage.total_tokens` thực tế; `snapshot(identity)` xuất `in_flight_requests`, `minute_requests`, `minute_tokens`, `day_requests`, `day_tokens`.
- **Ràng buộc triển khai (Deployment Constraint):** `ProviderBudget` là bộ đếm **in-process (single worker)** và reset khi khởi động lại tiến trình. Ở chế độ MVP 1 backend worker, cơ chế này đảm bảo thread-safe quota toàn cục; nếu mở rộng sang multi-worker cần store chia sẻ bên ngoài (Redis/PostgreSQL).

---

## 2. Chính sách Retry, Timeout & Cooperative Deadline (`backend/app/generation/llm_client.py`)
- **Không nhân đôi retry:** `openai.OpenAI(..., max_retries=0)` tắt hoàn toàn SDK retry; chỉ retry ở tầng ứng dụng tối đa `2` lần (`_RETRY_DELAYS = (1, 2)`).
- **Không retry `quota_exceeded`:** Chỉ retry với `{"rate_limit", "timeout", "provider_unavailable"}`; `quota_exceeded`, `authentication`, `not_configured`, `invalid_output` dừng ngay sau 1 lần gọi.
- **Header-driven pacing:** `_retry_after()` đọc `retry-after`, `x-ratelimit-reset-tokens`, `x-ratelimit-reset-requests` (`"12s"`, `"1m5s"`, `"500ms"`).
- **Cooperative deadline:** `request_deadline` ContextVar giới hạn cả `timeout=min(timeout, remaining)` truyền cho SDK lẫn bước sleep giữa các lần retry (lưu ý: đây là **cooperative deadline**, không phải hard OS thread kill).
- **Partial results:** Quiz (`quiz_generator.py`) và Roadmap (`revision_generator.py`) bảo toàn các câu hỏi/chủ đề đã vượt qua kiểm duyệt khi nhánh sau gặp lỗi/timeout.

---

## 3. Đóng Follow-up Corrections `C57–C59`
- **`C57` (Source Quality Runtime Integration):** Tích hợp `assess_passages_source_quality()` vào `rag_engine.build_chat_response`, `quiz_generator.generate_quiz`, và `revision_generator.generate_roadmap`. Chỉ lọc đoạn `severity == "confirmed_defect"`, remap citation labels `[1..N]` nhất quán, thêm cảnh báo nguồn hoặc abstain nếu không còn bằng chứng sạch.
- **`C58` (Negation & Meta-Pedagogical Refutation Guard):** Bổ sung `_NEGATION_OR_CORRECTION_RE` & `_matches_affirmative_defect()` trong `source_quality.py` để không gắn cờ nhầm các câu trích dẫn phát biểu sai nhằm bác bỏ/giải thích lỗi sai (`0` false positives trên cả tiếng Anh & tiếng Việt); không giả lập hash `RM_03.T21`.
- **`C59` (Document Deletion Recovery):** Trong `documents.py`, khi `path.unlink()` thất bại sau khi đã xóa Qdrant/caches, retry 1 lần sau `20ms`; nếu vẫn lỗi sẽ ghi vết vào `pending_cleanup.json` (`status = "deleted_with_pending_file_cleanup"`) và tự dọn qua `retry_orphan_cleanup()` (kiểm tra chặt `is_relative_to(allowed_root)`).
