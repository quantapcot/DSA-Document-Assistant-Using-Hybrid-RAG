# STATE 3 — DANH MỤC BẢO TOÀN ARTIFACT (SANITIZED ARTIFACT MANIFEST)

**Ngày lập:** 2026-12-04 (Asia/Saigon)
**Trạng thái:** **Sanitized — An toàn để công bố lên GitHub** *(không chứa API key, `.env`, session token, tài liệu riêng tư của người dùng, `.venv`, hay chỉ mục nhị phân lớn).*
**Vị trí lưu trữ cục bộ (gitignored):** `D:\DSA-State2-Review\.local-qa\`

---

## 1. Chính Sách Bảo Mật & Không Công Bố Lên GitHub

Tuyệt đối **KHÔNG** commit/push các nhóm tệp sau lên GitHub:
- Khóa API (`GROQ_API_KEY`, `HF_TOKEN`), tệp `.env` hoặc `backend/.env` chứa thông tin xác thực.
- Token phiên học (`Authorization: Bearer ...`), bản ghi hội thoại riêng tư.
- Tài liệu PDF/DOCX riêng tư của người dùng và thư mục tải lên runtime (`data/runtime/`).
- Môi trường ảo Python (`.venv/`).
- Dữ liệu QA cục bộ chưa duyệt và chỉ mục Qdrant nhị phân dung lượng lớn (`.local-qa/`).

---

## 2. Danh Mục Bằng Chứng Thực Nghiệm & Script State 3 (`.local-qa/state3/`)

| Đường dẫn tương đối | Dung lượng (bytes) | SHA-256 (16 ký tự đầu) | Mục đích & Trạng thái |
|---|---:|---|---|
| `.local-qa/state3/state3_live_budget_ledger.json` | `41,772` | `fe974b731ffd6faa` | Sổ ngân sách State 3 độc lập (`172,783/240,000` tok, `145/165` calls) |
| `.local-qa/state3/s3_live_ab_summary.json` | `3,733` | `18ac8453c21cc5f9` | Tổng hợp kết quả Live A/B Ngày 1 & Ngày 2 |
| `.local-qa/state3/state3_live_ab_results.jsonl` | `131,450` | `bfc4df3af3b547fb` | Toàn bộ trace chi tiết các ca Live A/B đã chạy |
| `.local-qa/state3/s3_full_40q_ablation_report.json` | `4,837` | `85bac6c951bcb93b` | Ablation 54 docs / 40Q (`recursive_512_100` vs `token_aware_112_20`) |
| `.local-qa/state3/s3_core_rag_embedding_and_accel_report.json` | `5,269` | `e86910812b7b6bf3` | Đối chiếu `multilingual-e5-small` vs `MiniLM` & tăng tốc CPU (`ml=256`, `pool=20`) |
| `.local-qa/state3/s3_quiz_efficiency_benchmark.json` | `3,597` | `fa6ffff5509907da` | Benchmark hiệu suất token Quiz offline 3 bước |
| `.local-qa/state3/s3_study_topics_deep_audit.json` | `5,205` | `7ae09d3362e68c58` | Kiểm toán sâu 65 khái niệm & quét 17 khái niệm phụ trên 54 docs |
| `.local-qa/state3/s3_ragchecker_validation.json` | `1,894` | `7a46a232ca131b40` | Xác thực công thức Appendix B `RAGChecker` (oracle vs proxy) |
| `.local-qa/state3/s3_preflight_verification.json` | `1,312` | `30fc719a0be6ebf4` | Xác minh chỉ mục E5 cô lập, chặn trộn vector & rollback MiniLM |
| `.local-qa/state3/s3_hybrid_templates_and_mtho06_check.json` | `2,363` | `7e918ea5abeb2c28` | Kiểm chứng độ phủ template tất định Hybrid Quiz trên 8 chủ đề E5 |
| `.local-qa/state3/s3_targeted_pilot_report.json` | `447` | `0ef162bf1e936d5e` | Ghi nhận cổng fail-closed `BLOCKED_DAILY_CAP` Ngày 2 |
| `.local-qa/state3/STATE_3_LIVE_AB_PROTOCOL.json` | `2,972` | `334bcc03d0544330` | Giao thức Live A/B hợp nhất State 3 |
| `.local-qa/state3/STUDY_TOPICS_HUMAN_QA_SHEET.csv` | `27,210` | `5efa813401893d8d` | Bảng chấm Human QA 65 khái niệm (`0/65` đã chấm) |
| `.local-qa/state3/STUDY_TOPICS_MISSED_CONCEPT_CANDIDATES.csv` | `959` | `d86fe24451576a16` | Bảng chấm Human QA 17 ứng viên khái niệm thiếu (`0/17` đã chấm) |
| `.local-qa/state3/STATE_3_LIVE_CHAT_HUMAN_QA.csv` | `17,524` | `461afde20f8bd551` | Bảng chấm Human QA 33 câu Chat Live (`0/33` đã chấm) |
| `.local-qa/state3/STATE_3_LIVE_QUIZ_HUMAN_QA.csv` | `1,312` | `6cf055b62201dfce` | Bảng chấm Human QA Quiz Live (`0/16` đã chấm) |
| `.local-qa/state3/heldout_eval_set.jsonl` | `4,265` | `6046c7a8c0be4851` | Tập held-out 12 câu State 3 gốc |
| `.local-qa/state3/s3_heldout_offline_results.json` | `6,004` | `aa02a172faabe545` | Kết quả offline tập held-out 12 câu (bảo lưu gốc) |
| `.local-qa/state3/state4_fresh_heldout_set.jsonl` | `1,960` | `4388ca3e433f5089` | 6 câu held-out hoàn toàn mới dành riêng cho State 4 |
| `.local-qa/state3/s3_targeted_live_pilot.py` | `9,874` | `694ab5a08db5b685` | Script chạy Targeted Live Pilot khi tái khởi động State 3 |
| `.local-qa/state3/s3_live_ab_runner.py` | `40,266` | `c34aed974c857a09` | Script Live A/B resumable với sổ ngân sách bền vững |

---

## 3. Chỉ Mục Vector Qdrant Cục Bộ (Không Đẩy Lên GitHub)

| Thư mục cục bộ | Số tệp | Dung lượng (bytes) | Mô tả & Cách khôi phục |
|---|---:|---:|---|
| `.local-qa/round3/qdrant_eval_reconstructed/` | `3` | `105,624,167` (~100.7 MB) | Chỉ mục MiniLM đóng băng (`19,756` points: `recursive_512` + `structure_adaptive`, rollback reference). Khôi phục từ `evaluation/artifacts/*/chunks.jsonl`. |
| `.local-qa/state3/qdrant_token_aware_112_20/` | `3` | `45,445,740` (~43.3 MB) | Chỉ mục thực nghiệm `token_aware_112_20` MiniLM (`9,763` points). Tái tạo bằng `.local-qa/state3/s3_full_corpus_eval.py`. |
| `.local-qa/state3/qdrant_e5_small_recursive_512/` | `3` | `29,594,224` (~28.2 MB) | Chỉ mục ưu tiên State 3 `intfloat/multilingual-e5-small` (`6,366` points, `54` docs). Tái tạo bằng `.local-qa/state3/s3_e5_vs_minilm_eval.py` (~3 phút trên CPU). |

---

## 4. Hướng Dẫn Khôi Phục Khi Tái Khởi Động State 3

1. Đảm bảo đang ở máy lưu trữ bản sao `.local-qa/` (hoặc giải nén bản sao lưu ngoại tuyến vào `D:\DSA-State2-Review\.local-qa\`) và đối chiếu SHA-256 theo bảng mục 2.
2. Nếu cần tái tạo chỉ mục E5 từ đầu từ `evaluation/artifacts/recursive_512_100/chunks.jsonl` (đã có sẵn trong Git):
   ```powershell
   D:\DSA-State2-Review\.venv\Scripts\python.exe .local-qa\state3\s3_e5_vs_minilm_eval.py
   ```
3. Để nối tiếp Targeted Live Pilot trên cùng sổ ngân sách State 3 (khi có khung ngày mới và hạn mức Groq):
   ```powershell
   D:\DSA-State2-Review\.venv\Scripts\python.exe .local-qa\state3\s3_targeted_live_pilot.py
   ```
