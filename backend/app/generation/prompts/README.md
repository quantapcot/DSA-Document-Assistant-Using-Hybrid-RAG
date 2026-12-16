# Generation Prompts (`backend/app/generation/prompts/`)

- `dsa_prompts.py`: chứa `QA_SYSTEM_PROMPT`, `NO_EVIDENCE_MESSAGE`, `get_system_prompt()` và `build_user_prompt()` cho luồng Chat Hybrid RAG (tách biệt lịch sử hội thoại với bằng chứng trích dẫn `[1]..[k]`).
- Luồng **Quiz** (`topic_based` & `document_grounded`) và **Study Roadmap** sử dụng structured JSON Schema prompts trực tiếp trong `quiz_generator.py` và `revision_generator.py`.
