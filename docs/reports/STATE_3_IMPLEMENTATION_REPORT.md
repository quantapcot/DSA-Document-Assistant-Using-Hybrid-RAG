# STATE 3 — BÁO CÁO TRIỂN KHAI (IMPLEMENTATION REPORT)

**Ngày lập:** 2026-12-03 (Asia/Saigon)  
**Nhánh làm việc:** `feat/state-3-rag-optimization`  
**Mốc Baseline kế thừa:** State 2 Frozen Checkpoint `13377120f7fe059acd267fc7e89d14d2c937c243` (Code SHA `55b0c046eabf66ab854d654e5f63e6ce2caba70e`)  
**Trạng thái nghiệm thu State 3:** **`IMPLEMENTED_AND_VERIFIED_OFFLINE — PENDING LIVE A/B & HUMAN QA SIGN-OFF`** *(Chưa merge `main`, chưa bắt đầu State 4.)*

---

## 1. Checklist triển khai theo thứ tự phụ thuộc (`S3.0` – `S3.6`)

| Giai đoạn | Commit Checkpoint | Nội dung triển khai | Trạng thái |
|---|---|---|---|
| **S3.0** | `5e49938` | Hợp đồng `ChatTurn`, `ChatRequest.history`, `ConceptSource`, `ConceptRecord`, `StudyTopicsRequest/Response`, `QuestionBlueprint`; mở rộng `StudyMetrics`; cập nhật mục tiêu định lượng trong `STATE_3_RAG_OPTIMIZATION.md` | **DONE** (`35/35` tests) |
| **S3.1** | `5b45ebe` | `chunk_text_token_aware()` (`<=112` MiniLM tokens), hướng dẫn chống nhiễu `NS(I)` kiểu RAGChecker Fig. 9 trong `rag_engine.py`, thực nghiệm ablation Core RAG cô lập | **DONE** (`18/18` tests, `0.00%` truncation) |
| **S3.2** | `bd7a135` | `query_rewriter.py` (conditional P01, 0-LLM cho câu standalone, rule-based coreference VI/EN, optional budgeted LLM), sửa lỗi A07 (`"đó thì"` != `"đồ thị"`), lọc bằng chứng ngữ nghĩa có điều kiện cho paraphrase (`ROB_PARA_01`) bảo toàn `8/8` negative controls | **DONE** (`42/42` tests) |
| **S3.3** | `d954935` | `concept_inventory.py` (trích xuất đa khái niệm VI/EN, `supported`/`mentioned_only`/`uncertain`, cấm TOC-only là `supported`, cache theo fingerprint + invalidation, `0` LLM calls mặc định), endpoint `POST /api/study-topics`, giữ tương thích ngược `/api/roadmap` & `/api/revision` | **DONE** (`19/19` tests, `0` LLM calls, `0` TOC-only) |
| **S3.4** | `c148b3e` (+ C++ fix) | Sửa Topic Gate A02 (chặn `Tree or Graph`, `Tree / Graph`, `Tree &`, bảo toàn `C++`), `quiz_blueprint.py` (0-LLM slot blueprint + compact stage-specific digest), `quiz_solvers.py` (5 deterministic pure-Python DSA solvers, 0 `exec`/`eval`), tích hợp vào `quiz_generator.py` giữ nguyên kiểm chứng độc lập | **DONE** (`77/77` tests, `>=50%` giảm token context) |
| **S3.5** | `c0b176d` | Adapter chẩn đoán offline `evaluation/diagnostics/ragchecker_adapter.py` (11 công thức RAGChecker Appendix B tách bạch rõ với custom project diagnostics và nhãn `entailment_backend`) | **DONE** (`2/2` tests) |
| **S3.6** | *(commit bàn giao)* | Full regression suite **`535 passed, 0 failed`**, `16/16` live-runner tests, `10/10` Windows reliability, `pip check` sạch, lập 5 báo cáo bàn giao State 3 | **DONE (Offline)** |

---

## 2. Danh sách tệp nguồn & test đã tạo / chỉnh sửa

- **Schemas & Telemetry:** `backend/app/schemas/contracts.py`, `backend/app/schemas/quiz_topics.py`, `backend/app/core/telemetry.py`
- **Core RAG & Prompting:** `backend/app/document_processing/chunker.py`, `backend/app/generation/rag_engine.py`
- **Conversational & Semantic Chat:** `backend/app/orchestration/query_rewriter.py` (mới), `backend/app/orchestration/intent_router.py`, `backend/app/orchestration/chat_retrieval.py`, `backend/app/orchestration/request_flow.py`
- **Shared Concept Inventory & Study Topics:** `backend/app/orchestration/concept_inventory.py` (mới), `backend/app/api/routes/study_topics.py` (mới), `backend/app/main.py`
- **Quiz Optimization:** `backend/app/generation/quiz_blueprint.py` (mới), `backend/app/generation/quiz_solvers.py` (mới), `backend/app/generation/quiz_generator.py`
- **Offline Diagnostics:** `evaluation/diagnostics/__init__.py` (mới), `evaluation/diagnostics/ragchecker_adapter.py` (mới)
- **Test Suites mới (15 tests):** `tests/unit/test_state3_contracts.py`, `tests/unit/test_state3_core_rag.py`, `tests/unit/test_state3_chat_conversational.py`, `tests/unit/test_state3_study_topics.py`, `tests/unit/test_state3_quiz_optimization.py`, `tests/unit/test_state3_ragchecker_adapter.py`

---

## 3. Lệnh tái lập kiểm thử & Kết quả

```powershell
$env:PYTHONDONTWRITEBYTECODE = "1"
.\.venv\Scripts\python.exe -m pip check
.\.venv\Scripts\python.exe -m pytest .local-qa\live\test_cumulative_budget.py .local-qa\live\test_independent_runner_audit.py -q
1..10 | ForEach-Object { .\.venv\Scripts\python.exe -m pytest tests/unit/test_llm_reliability.py -q }
.\.venv\Scripts\python.exe -m pytest tests -q --tb=short
```

- `pip check`: `No broken requirements found.` (`exit=0`)
- Live-runner & Cumulative Budget Tests: **`16 passed, 0 failed`**
- Windows Reliability (`test_llm_reliability.py`): **`10/10` lượt PASS (`20 passed`/lượt, `0` flaky)**
- Full Suite (`pytest tests`): **`535 passed, 0 failed`** (`520` test cũ + `15` test mới State 3, `0` regression)
