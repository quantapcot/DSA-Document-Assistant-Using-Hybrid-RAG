# STATE 6.6.4A — HYBRID RAG FOUNDATION IMPLEMENTATION REPORT

**Ngày lập:** `2026-12-12` (UTC+7)  
**Nhánh làm việc:** `feat/state-6-support` *(chưa commit — chờ Project Owner review)*  
**Trạng thái State 6.6.4A:** **`VERIFIED`** *(gated foundation offline + real PostgreSQL + real staging E5/BGE; runtime default giữ feature flag OFF)*  
**Trạng thái State 6.6.4B:** **`BLOCKED`** *(chờ Project Owner phê duyệt học thuật & bản quyền cho System DSA Knowledge Base `system_dsa_v1`)*  
**Trạng thái State 6.6.4 tổng thể:** **`PARTIAL`**

---

## 1. Kiến trúc Triển khai (Phases 11–15)

### File tạo mới
- `backend/app/tutor/rag_adapter.py`:
  - `TrustedSystemScope`: cố định phạm vi server-owned `(corpus_id="system_dsa_v1", workspace_id="system_dsa_knowledge")`, từ chối tuyệt đối `corpus_id`/`workspace_id` rỗng hoặc workspace cá nhân (`session_*`, `user_*`). Client **không** thể truyền `corpus_id` hay `workspace_id`.
  - `TutorQueryBuilder`: tạo truy vấn tìm kiếm tất định (deterministic) từ `problem.title`, `problem.topics` (kèm ánh xạ khái niệm song ngữ Việt/Anh) và `user_question`; **không** đưa raw `source_code` vào truy vấn mặc định và **không** gọi LLM để viết lại truy vấn.
  - `EvidencePacker`: đóng gói bằng chứng theo ngân sách `TUTOR_MAX_ADMISSION_TOKENS = 3800` (dùng chung `estimate_tutor_admission_tokens` từ `quota.py`, không tính trùng safety margin), khử trùng lặp theo `chunk_id` + hash văn bản, lọc chunk thiếu metadata hoặc chứa mẫu prompt injection, **không** âm thầm cắt `source_code` và **không** tự hạ `completion_budget`.
  - `CitationValidator`: tái sử dụng `cited_labels`, `has_invalid_citations`, `citations_for_labels` từ `backend/app/generation/citations.py` trên toàn bộ trường văn bản (`summary`, `sections`, `diagnostics`, `complexity.reasoning`, `next_steps`); tách bạch rõ `citation_label_valid`, `citation_present` (completeness) và `semantic_faithfulness="not_verified_offline"`.
  - `HybridRAGAdapter`: nhận `RetrievalEngine` qua Dependency Injection (tái sử dụng engine từ app lifecycle, không nạp lại E5/BGE theo từng request), `feature_enabled: bool = False` theo mặc định.

### File cập nhật có kiểm soát
- `backend/app/tutor/prompt_builder.py`: bổ sung template cho `TutorMode.DSA_KNOWLEDGE` và tham số tùy chọn `evidence_block` (`<UNTRUSTED_DSA_KNOWLEDGE_EVIDENCE>`).
- `backend/app/tutor/schemas.py`: giữ `LLMTutorSection.source_basis` là `AllowedProvenance663` (cấm LLM tự gán `rag_grounded`/`judge_confirmed`), mở rộng server-owned `TutorSection.source_basis` (`ServerProvenance`) và `TutorAssistResponse.generation_mode` (`Literal["llm", "abstained"]`).
- `backend/app/tutor/validator.py`: chạy `CitationValidator` khi có `packed_evidences`; chỉ server mới cấp `citations` và nhãn `rag_grounded` sau khi xác minh nhãn trích dẫn hợp lệ; giữ nguyên anti-spoiler và cấm giả mạo execution/verdict.
- `backend/app/tutor/service.py`: nhận `rag_adapter: HybridRAGAdapter | None = None`; **mặc định runtime `rag_active=False`**, giữ nguyên 100% hành vi State 6.6.3 (`8/9` modes enabled, `dsa_knowledge` trả `422 tutor_mode_not_available`, `include_rag_knowledge=true` trả `422 rag_integration_unavailable`, `submission_id` non-null trả `422 judge_integration_unavailable`, `study_session_token` non-null trả `422 study_session_not_supported`). Khi bật trong cấu hình test cô lập:
  - Required RAG (`dsa_knowledge`): tự động `generation_mode="abstained"` (`0` LLM calls) khi corpus rỗng hoặc vượt ngân sách 3.800 tokens; fail-closed `503 tutor_retrieval_unavailable` / `504 tutor_timeout` khi retrieval lỗi hoặc hết hạn.
  - Optional RAG (`context_qa`, `algorithm_explanation`, `optimization_suggestions`, `progressive_hints`): fallback có kiểm soát sang static analysis (`citations=[]`, không có `rag_grounded`).

---

## 2. Giới hạn & Ràng buộc Bảo toàn
- `0` live LLM API calls.
- `0` thay đổi tới Frontend, State 4 artifacts hoặc database migrations.
- `dsa_knowledge` tiếp tục **disabled** trong runtime mặc định cho tới State 6.6.4B.


---

## Addendum (`2026-12-12` — `C45` Evidence Sufficiency & `C46` Manifest Fail-Closed Guard)
- **C45 (Evidence Sufficiency):** `EvidencePacker` bổ sung lọc ngưỡng relevance (`min_reranker_score = 0.1`, từ chối `score <= 0.0`) và `HybridRAGAdapter` phân biệt rõ `ABSTAINED_NO_EVIDENCE` (corpus có chunk nhưng không đủ liên quan) với `ABSTAINED_BUDGET_EXCEEDED` (có chunk liên quan nhưng vượt trần `3,800` tokens). Optional RAG fallback sạch sang phân tích tĩnh (`citations=[]`, không gán `rag_grounded`).
- **C46 (Runtime Feature Gate):** Bổ sung `validate_approved_system_manifest(manifest_path, expected_scope=...)` fail-closed: từ chối mọi manifest chưa `APPROVED`, `runtime_activation_allowed != true`, sai scope, thiếu file, hoặc sai `content_sha256`. Xác minh `data/corpus/system_dsa_v1/manifest.json` hiện tại bị chặn hoàn toàn nếu thử kích hoạt runtime.
