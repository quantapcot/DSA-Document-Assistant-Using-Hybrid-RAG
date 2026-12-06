# STATE 3 — TÀI LIỆU ĐÓNG BĂNG & BÀN GIAO (SUSPENSION HANDOVER)

**Ngày cập nhật:** 2026-12-06 (Asia/Saigon)
**Trạng thái chính thức State 3:** **`CLOSED WITH KNOWN LIMITATIONS — PENDING STATE 4 RE-EVALUATION`**
**Kết luận kỹ thuật theo tiêu chí ban đầu (bảo lưu trung thực):** **`NO-GO`** *(Không hồi tố, không tuyên bố nghiệm thu vô điều kiện, không merge `main`.)*
**Trạng thái State 4:** **`ON HOLD — CHƯA KHỞI ĐỘNG (CHỜ PHÊ DUYỆT CHÍNH THỨC)`**
**Không gian làm việc:** `D:\DSA-State2-Review` (`D:\DSA-State2-Review\.venv\Scripts\python.exe`)
**Nhánh State 3:** `feat/state-3-rag-optimization` (mã nguồn bảo toàn tại `58ee069e35382efc26edaf1f773bad3ba2990bb6`)
**Nhánh State 2 (đã đóng phạm vi):** `fix/state-2-live-resolution` @ `23f96bea87c89ba6358a6efd32849e44ef9046d6` (`CLOSED WITH KNOWN LIMITATIONS — PENDING STATE 4 RE-EVALUATION`)
**Nhánh `main` (bảo toàn nguyên vẹn):** `ee1cb58f8ff75ae0342a391d791b51001881e8f7`

---

## 1. Quyết Định Quản Trị Của Project Owner

- Đóng băng **State 3** theo đúng cơ chế đã áp dụng với **State 2**.
- Tạm dừng đồng thời **State 2**, **State 3** và **State 4** (không tạo nhánh State 4, không mở rộng thử nghiệm/đánh giá State 4) để tiến hành độc lập **State 5 — Frontend & Integration** trên nhánh `feat/state-5-frontend` tách trực tiếp từ checkpoint đóng băng của State 3.
- Bảo toàn nguyên vẹn cấu trúc **8 State chính** của dự án, không tạo substate.
- Cam kết trong đợt đóng băng này: **`0` yêu cầu Groq live bổ sung**, **`0` thay đổi mã nguồn Backend/Frontend** (commit đóng băng chỉ chứa tài liệu).

---

## 2. Các Hạng Mục Đã Hoàn Tất & Đã Xác Minh Tại Checkpoint Đóng Băng (`b744f48`)

1. **Core RAG Optimization & Cấu hình `E5-small`:**
   - Cấu hình ưu tiên: `recursive_512_100`, `intfloat/multilingual-e5-small` (`dim=384`, `max_seq_length=512`, prefix `"query: "`/`"passage: "` tích hợp sẵn trong `embeddings.py`), BM25 + Dense + RRF (`k=60`), `BAAI/bge-reranker-v2-m3` (`candidate_top_k=20`, `reranker_max_length=256`), Context budget `2,048` (`max_passages=10`).
   - Kết quả đo thực tế trên 54 tài liệu / 40 câu hỏi: Embedding truncation **`0.00%`** (`0/6,366` vs `43.20%` MiniLM), `Complete Evidence@15 = 75.00%`, `Span nDCG@5 = 0.6525` (> MiniLM `0.6422`), CPU `p50 = 6,040.5 ms` (`-41.5%`), `p95 = 6,837.6 ms` (`-54.4%`).
   - Chỉ mục E5 cô lập (`.local-qa/state3/qdrant_e5_small_recursive_512/`, `6,366` points, `54` docs) đã xác minh `check_model` và chặn trộn vector MiniLM/E5; chỉ mục MiniLM (`19,756` points) giữ nguyên để rollback.
2. **Conversational Chat:**
   - Giải quyết đồng quy chiếu song ngữ (`query_rewriter.py`), cô lập lịch sử khỏi bằng chứng tài liệu, tăng cường giữ ngữ nghĩa cross-encoder (`score>=0.70`) cho câu hỏi mô tả dài, quy tắc suy luận điều kiện tiền đề thuật toán tổng quát (`rag_engine.py`).
   - Kết quả Live Track 1 đã xác minh: **`9/9` HTTP edge cases PASS**, **`11/11` negative controls ABSTAINED** (`8/8` ca gốc `0` tokens + `HO-10/11/12`), **`100%` (`33/33`) citation range validity**, **`3/3` paraphrases grounded** (`ROB_PARA_01/03 llm`, `ROB_PARA_02` đúng `O(n log n)`), `16/16 llm` Chat Budget `1024` vs `2048`, `6/6` True LLM Entailment RAGChecker (`ragchecker_llm_entailment`, tách bạch hoàn toàn với `heuristic_lexical_proxy`).
3. **Shared Concept Inventory & Study Topics:**
   - Endpoint `POST /api/study-topics` với **`0` LLM call mặc định**, phân loại bằng chứng riêng từng khái niệm trên 54 tài liệu (`65` khái niệm: `59 supported`, `6 mentioned_only`, `0` TOC-only `supported`, `Kruskal=0` hits), băm nội dung fingerprint và gắn cache invalidation tại `upload.py`, `documents.py`, `study_sessions.py`.
4. **Hybrid Deterministic + LLM Quiz:**
   - Kiến trúc lai (`quiz_solvers.py` + `quiz_generator.py` + `quiz_blueprint.py`): template Python thuần có căn cứ nguồn + xác minh solver độc lập (`0` `exec`/`eval`), loại bỏ overhead 8 trường `ProblemSpec` khỏi strict `json_schema` gửi Groq, bỏ cắt cứng ở `_check_answers` và nới `max_chars=820` ở `_review_explanations`.
   - Đã kiểm chứng kích hoạt thực tế `7/20` (`35%`) câu hỏi tất định trên bằng chứng E5 thật của 4 chủ đề đối chứng (`BST=2`, `AVL=1`, `Quick Sort=2`, `Merge Sort=2`).
5. **Kiểm thử hồi quy & Độ ổn định:**
   - **`562/562` pytest PASS**, **`16/16`** live-runner safety tests PASS, **`10/10`** Windows reliability PASS, `pip check` & `git diff --check` sạch.

---

## 3. Các Hạng Mục Còn Mở / Chưa Đạt (Bảo Lưu Nguyên Trạng Để Tái Khởi Động Sau)

1. **Hybrid Quiz Live Pilot (CHƯA CHẠY — bị chặn bởi trần ngày 2):** Cần chạy `s3_targeted_live_pilot.py` (`Binary Search Tree` & `Quick Sort` so với baseline State 2 hoàn chỉnh `QUIZ-S2-01` & `QUIZ-S2-03`) khi mở khung ngày mới để xác nhận giảm `>= 30%` token provider thực tế (phiên bản cũ trước bản sửa Hybrid đã FAIL với `+8.71%` và `det=0`, được giữ làm bằng chứng lịch sử).
2. **`MT-HO06` Live Revalidation (CHƯA CHẠY):** Đã sửa quy tắc suy luận điều kiện tiền đề offline, chờ 1 lượt xác minh live.
3. **Full 8-Topic Matched Quiz A/B (CHƯA CHẠY):** Chỉ chạy sau khi Pilot đạt `>= 30%` (yêu cầu phê duyệt bổ sung hợp nhất `+70,000` tokens / `+35` calls).
4. **Human QA thực sự (CHƯA KÝ DUYỆT — `0/4` tệp CSV đã chấm):** QA Lead cần chấm tay `STUDY_TOPICS_HUMAN_QA_SHEET.csv` (65 dòng), `STUDY_TOPICS_MISSED_CONCEPT_CANDIDATES.csv` (17 dòng), `STATE_3_LIVE_CHAT_HUMAN_QA.csv` (33 dòng), `STATE_3_LIVE_QUIZ_HUMAN_QA.csv` (16 dòng).
5. **Phê duyệt Retrieval Trade-off (CHƯA KÝ DUYỆT):** Owner & QA cần quyết định chính thức đối với `Graded nDCG@5 = 0.6780` (vs `0.70`) và `Packed-2048 Complete Evidence = 65.00%` (vs `70%`).

---

## 4. Trạng Thái Sổ Ngân Sách & Quyết Định Đóng Phạm Vi State 3 (Cập nhật 2026-12-06)

- **Đường dẫn cục bộ:** `.local-qa/state3/state3_live_budget_ledger.json` (bảo toàn nguyên vẹn, không reset).
- **Đã tiêu thụ lũy kế cuối cùng:** **`198,997 / 240,000` tokens** (`74,376` Ngày 1 + `98,407` Ngày 2 + `26,214` Pilot Ngày 3 `2026-12-06`) | **`161 / 165` provider calls** | **`0` lỗi HTTP `429`**.
- **Còn lại không sử dụng thêm:** `41,003` tokens và `4` provider calls (không mở thêm vòng live State 3).
- **Human QA đã xác nhận ngày 2026-12-06:** `151` dòng đánh giá (**`62 PASS`, `31 FAIL`, `58 PENDING`**; không tuyên bố đã đối chiếu tài liệu gốc PDF/DOCX).
- **Quyết định đóng phạm vi:** Project Owner chính thức đóng State 3 với trạng thái **`CLOSED WITH KNOWN LIMITATIONS — PENDING STATE 4 RE-EVALUATION`**, giữ nguyên kết luận kỹ thuật **`NO-GO`** và chuyển giao toàn bộ 06 nhóm tồn đọng sang **State 4** (xem [STATE_3_FINAL_REPORT.md](STATE_3_FINAL_REPORT.md) và [STATE_4_HANDOVER.md](STATE_4_HANDOVER.md)).
