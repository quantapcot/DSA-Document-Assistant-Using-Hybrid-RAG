# STATE 3 — MA TRẬN NGHIỆM THU (ACCEPTANCE MATRIX)

**Ngày lập:** 2026-12-03 (Asia/Saigon)  
**Nhánh làm việc:** `feat/state-3-rag-optimization`  
**Trạng thái tổng thể State 3:** **`PENDING_LIVE_AND_HUMAN_QA`** *(Không tuyên bố State 3 đã nghiệm thu khi chưa có bằng chứng Live A/B và chữ ký QA Lead.)*

| # | Hạng mục & Mục tiêu (Section 10) | Kết quả Offline / Đã đo | Kết quả Live | Trạng thái |
|---|---|---|---|---|
| 1 | Embedding truncation rate `<= 10%` | **`0.00%`** (`token_aware_112_20_minilm` vs `41.96%` baseline) | N/A (offline) | **`PASS_OFFLINE`** |
| 2 | `nDCG@5 >= 0.70` (pool=30 matched) | **`0.7039`** (A4 `pool=30` baseline đã đo) | N/A (retrieval) | **`PASS_BASELINE`** |
| 3 | Complete evidence coverage `>= 70%` | `55.0%` (`K=5`) -> `80.0%` (`K=15`); context budget `2,048` đạt `Completeness 0.933` | `PENDING_LIVE` | **`PENDING_FULL_REINDEX_EVAL`** |
| 4 | Original negative controls `8/8` | `8/8` (unit + Fix C verified live đợt State 2) | Bảo toàn `8/8` | **`PASS`** |
| 5 | Original HTTP edge cases `9/9` | `9/9` (verified live đợt State 2 + tests) | Bảo toàn `9/9` | **`PASS`** |
| 6 | Paraphrase cases mục tiêu `3/3` | `ROB_PARA_01` semantic filter PASS offline (`test_s32`) | `PENDING_LIVE` (`2/3` trước S3.2) | **`PENDING_LIVE`** |
| 7 | Citation range validity `100%` | `100%` (regression tests + `has_invalid_citations`) | `100%` (State 2) | **`PASS`** |
| 8 | Study Topics Precision `>= 85%` & Recall `>= 75%` | Recall **`98.0%`** (`49/50`), DSA Precision **`100%`** (`65/65` trên Qdrant `19,756` pts) | N/A (`0` LLM) | **`PASS_OFFLINE / PENDING_HUMAN_QA`** |
| 9 | TOC-only concepts bị gắn nhãn `supported = 0` | **`0`** (unit test + Qdrant `19,756` pts) | N/A (`0` LLM) | **`PASS`** |
| 10 | Default Study Topics LLM calls `= 0` | **`0`** (`llm_calls=0`) | N/A (`0` LLM) | **`PASS`** |
| 11 | Quiz tokens / verified question giảm `>= 30%` | Giảm **`>= 50%`** context prompt tokens (offline controlled) | `PENDING_LIVE` (chờ Groq TPD) | **`PENDING_LIVE`** |
| 12 | Quiz clean completion `>= 6/8` (`5/5`), `>= 32/40` verified | Mock & solver tests PASS (`77/77`) | `PENDING_LIVE` (chờ Groq TPD) | **`PENDING_LIVE`** |
| 13 | Windows reliability `10/10` | **`10/10` lượt PASS** (`20 passed`/lượt) | N/A | **`PASS`** |
| 14 | Full regression `0` unresolved failures | **`535 passed, 0 failed`**, `16/16` runner tests, `pip check` sạch | N/A | **`PASS`** |
