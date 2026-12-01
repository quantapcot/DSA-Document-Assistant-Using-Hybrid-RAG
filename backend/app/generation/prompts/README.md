# Prompts — C2

Thư mục lưu các prompt hệ thống và quy tắc ép trích dẫn / từ chối khi thiếu bằng chứng.

## Hiện trạng triển khai

- `dsa_prompts.py`:
  - `QA_SYSTEM_PROMPT`: Ép trợ lý chỉ trả lời dựa trên `CONTEXT`, gắn nhãn trích dẫn `[Số thứ tự]`, dùng ký hiệu Big-O khi nói về độ phức tạp, coi `CONTEXT` là dữ liệu tham khảo (không thực thi chỉ dẫn trong tài liệu), và trả `NO_EVIDENCE_MESSAGE` nếu thiếu căn cứ.
  - `QUIZ_SYSTEM_PROMPT` và `REVISION_SYSTEM_PROMPT`: Bản prompt Markdown tham khảo cho `get_system_prompt(intent)`.
  - `build_user_prompt(query, context_text)`: Ghép ngữ cảnh tài liệu và câu hỏi thành user prompt chuẩn.
- Trong luồng MVP V2 chạy qua Groq (`generation/rag_engine.py`, `quiz_generator.py`, `revision_generator.py`):
  - Chat bổ sung hướng dẫn theo `intent` (`comparison`, `overview`, `explanation`) từ `rag_engine._CHAT_GUIDANCE`.
  - Quiz và Study Roadmap dùng `rag_engine.generate_study_json()` với cấu trúc JSON Schema `strict=True` (Groq GPT OSS) và các prompt tách biệt cho bước sinh nháp (`draft`), giải/kiểm tra độc lập (`checker`), và kiểm tra giải thích/trùng lặp (`review`).
