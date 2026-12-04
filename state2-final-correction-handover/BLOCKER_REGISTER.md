# State 2 Final Correction Blocker Register (B-01–B-04)

| ID | Owner | Mức độ | Trạng thái Round 3 | Kết quả chuẩn bị / Phần còn thiếu | Cần Owner/QA phê duyệt |
|---|---|---|---|---|---|
| **B-01** | Evaluation Owner / QA Lead | P0 | `READY_FOR_QA_EQUIVALENCE_REVIEW` | Đã tái tạo cô lập tại `D:\DSA-State2-QA-Round3\qdrant_eval_reconstructed\` (`19.756` points = `6.366` + `13.390`, `0` overlap, `model_check_exhaustive=PASSED`, 5/5 smoke parity `scope_clean=true`). Xem `EVALUATION_INDEX_RECOVERY.md`. | **CÓ** (QA duyệt tương đương trước live) |
| **B-02** | Project Owner | P0 | `BLOCKED` | Đã lập `LIVE_PREFLIGHT.md`. Còn thiếu `GROQ_API_KEY` cục bộ, hạn mức thực `RPM/TPM/RPD > 0` cho `openai/gpt-oss-120b` và ngân sách token kiểm thử. | **CÓ** |
| **B-03** | Evaluation Owner / QA Lead | P1 | `BLOCKED` | Đã lập đề xuất validator 2 chế độ (`historical_snapshot` / `downstream_checkout`) tại `EVALUATION_INTEGRITY_RESOLUTION.md`. Không tự sửa validator hay manifest; 5 lỗi Evaluation full-suite giữ nguyên (`503 passed, 5 failed`). | **CÓ** |
| **B-04** | QA Lead / Project Owner | P1 | `BLOCKED` | Đã lập `HUMAN_QA_REVIEW_SHEET.md` với rubric và bảng chấm case-level. Chờ hoàn tất live run sau khi đóng B-01 & B-02 để QA Lead thẩm định và ký Accepted SHA. | **CÓ** |
