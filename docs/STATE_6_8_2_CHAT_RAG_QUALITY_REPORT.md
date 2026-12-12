# STATE 6.8.2 — CHAT RAG QUALITY IMPROVEMENT REPORT

**Ngày lập:** `2026-12-12` (UTC+7)  
**Nhánh làm việc:** `feat/state-6-support`  
**Trạng thái State 6.8.0:** **`COMPLETED`** (`docs/STATE_6_8_0_TECHNICAL_DEBT_BACKLOG.md`)  
**Trạng thái State 6.8.2 (Offline Packing, Citation Assembly & Hardening):** **`IMPLEMENTED / OFFLINE VERIFIED`**  
**Trạng thái Live Quality Gates (`G4-07` HO20 Correctness `>= 80%`, `G4-10` Faithfulness `>= 90%`):** **`NOT VERIFIED`** *(chờ ngân sách live evaluation riêng theo `docs/STATE_6_8_2_LIVE_EVALUATION_PLAN.md`; `0` live LLM calls trong đợt này)*

---

## 1. Tóm tắt Thay đổi & Kết quả

| Hạng mục | Trước State 6.8.2 | Sau State 6.8.2 | Bằng chứng |
|---|---|---|---|
| **P0-02 (`G4-06` Q40 Packed CER)** | `60.00%` (`24/40`, `max_tok=2048`, `max_p=10`, containment `0.80`) | **`75.00%`** (`30/40`, `max_tok=2560`, `max_p=15`, symmetric Jaccard `0.75`) | Vượt ngưỡng `>= 70.0%` (`+15.0 pp`, `0` thay đổi qrels/retrieval params) |
| **P0-03 (Citation Label Assembly)** | `format_evidence_for_prompt()` cắt ở `5` đoạn dù `build_chat_response` cắt `10` | `build_chat_response` truyền `evidences[:15]` với `max_chunks=len(evidence)` | `100%` label validity `[1]..[15]` trên fixtures (`test_state682_chat_quality.py`) |
| **P0-01 (Chat Prompt & Abstention)** | Đôi khi bỏ sót ý phụ hoặc từ chối toàn bộ khi có bằng chứng một phần | Prompt yêu cầu kiểm tra đủ từng ý & không từ chối toàn bộ khi có bằng chứng một phần | `test_p0_01_partial_coverage_avoids_false_abstention_and_empty_abstains` PASS |
| **Runtime Tutor Hardening** | Kiểm tra `count > 0`, Markdown gán `page=idx` | Kiểm tra đủ `152/152` `chunk_id`, `corpus_version`, `doc_sha256`, `embedding_model`; Markdown `page=None`; có CLI bootstrap `python -m app.tutor.rag_adapter` | `12/12` `test_rag_foundation.py` + `4/4` real PG16 PASS |

---

## 2. Phân biệt Structural Validity vs Semantic Faithfulness
- Toàn bộ bài kiểm thử offline sử dụng mocked `generate_answer` đã chứng minh **100% structural citation label validity** (`[1]..[k]` khớp `response.citations` và loại bỏ nhãn sai/vượt biên bằng controlled extractive fallback).
- **KHÔNG** tuyên bố đã đạt `G4-07 >= 80%` hay `G4-10 >= 90%` semantic faithfulness chỉ từ mock tests; hai cổng này giữ **`NOT VERIFIED`** chờ Targeted Live Evaluation (`docs/STATE_6_8_2_LIVE_EVALUATION_PLAN.md`).
