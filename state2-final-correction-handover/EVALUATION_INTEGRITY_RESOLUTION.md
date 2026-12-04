# B-03 — Evaluation Integrity Resolution Proposal (Two-Mode Validator)

**Trạng thái hiện tại:** `BLOCKED` *(Đề xuất kỹ thuật chính thức; KHÔNG sửa validator, manifest hay research artifacts trong đợt này khi chưa có phê duyệt của Evaluation Owner và QA Lead)*

---

## 1. Phân loại đầy đủ 5 lỗi Evaluation Full-Suite (`469/5` → `503/5`)

| # | Node ID | Nguyên nhân đã xác minh |
|---|---|---|
| 1 | `tests/unit/test_consolidation.py::test_relocation_manifest_and_path_resolution` | 7 tệp lớn trong `relocation_manifest.json` chưa từng được commit vào Git; 5 tệp lệch raw SHA-256 do Windows CRLF (LF-normalized SHA-256 khớp 100%). |
| 2 | `tests/unit/test_stage05_visualizations.py::test_stage04_inputs_and_git_baseline_intact` | `evaluation/stage05/data_loader.py:224` gọi `git rev-parse main` (exit `128` khi thiếu local branch `main`); khóa cứng `branch == feat/final-readiness`, `main == b84f0945...`; 2 tệp `chunks.jsonl` lệch raw SHA-256 do CRLF (LF khớp 100%); 5 bản backup tại `data/runtime/eval_stage04_backups/` vắng mặt. |
| 3 | `tests/unit/test_stage05_visualizations.py::test_all_28_logical_figures_png_svg_and_manifests_valid` | Kế thừa lỗi #2 qua `verify_inputs_and_integrity(root)`. |
| 4 | `tests/unit/test_consolidation.py::test_exact_5_official_reports_and_readonly_validation` | Kế thừa lỗi #1 và #2. |
| 5 | `tests/unit/test_ac04_completion.py::test_ac04_validation_6_figures_zero_secrets_and_preserved_stage04_05` | Kế thừa lỗi #2 qua `verify_inputs_and_integrity(root)`. |

### Bảy tệp lớn vắng mặt (chưa từng được commit vào Git)
1. `evaluation/results/generation/controlled_agent/generated_answers.jsonl`
2. `evaluation/results/generation/controlled_agent/packed_contexts_budget.jsonl`
3. `evaluation/results/generation/controlled_agent/packed_contexts_main.jsonl`
4. `evaluation/results/performance/latency_raw.jsonl`
5. `evaluation/results/retrieval/retrieval_rankings.jsonl`
6. `evaluation/results/robustness/controlled/robustness_prepared.jsonl`
7. `evaluation/results/study_features/controlled/study_prepared.json`

### Bảy tệp lệch raw-byte hash do EOL (LF-normalized khớp 100%)
- 5 tệp relocation: `knowledge_unit_coverage.jsonl`, `answer_judgments.jsonl`, `context_budget_answers.jsonl`, `no_rag_baseline_answers.jsonl`, `candidate_pool_rankings.jsonl`.
- 2 tệp frozen chunks: `evaluation/artifacts/recursive_512_100/chunks.jsonl` (`e39811da...`), `evaluation/artifacts/structure_adaptive/chunks.jsonl` (`81c56827...`).

---

## 2. Đề xuất thiết kế Validator 2 chế độ (Chờ Evaluation Owner & QA phê duyệt)

### Chế độ 1: `historical_snapshot` (mặc định khi chạy tái lập đúng mốc Stage 05 gốc)
- Bảo toàn 100% hành vi kiểm định gốc tại `feat/final-readiness` / `b84f0945...`, đòi đủ 168/168 tệp relocation, 5 bản backup cục bộ và raw-byte SHA-256.

### Chế độ 2: `downstream_checkout` (áp dụng cho nhánh phát triển State 2+ kế tiếp)
1. **Kiểm tra phả hệ Git (Provenance thay cho khóa tên nhánh lỗi thời):**
   - Dùng `git merge-base --is-ancestor <stage04_sha> HEAD` thay vì yêu cầu `branch == "feat/final-readiness"`.
   - Fallback sang `origin/main` nếu local ref `main` chưa được tạo.
2. **Kiểm tra hash theo loại tệp (Raw-byte vs Normalized LF):**
   - Tệp nhị phân (`.png`, `.svg`, `.xlsx`, `.pdf`): giữ nguyên **raw-byte SHA-256** nghiêm ngặt.
   - Tệp văn bản (`.jsonl`, `.csv`, `.json`, `.md`): kiểm tra raw SHA-256 trước; nếu khác, kiểm tra `sha256(raw.replace(b"\r\n", b"\n"))` trong bộ nhớ **chỉ khi** tệp thực sự chứa CRLF và khớp chính xác manifest (ghi nhận `eol_normalized=True` trong báo cáo, không ghi đè tệp hay sửa manifest).
3. **Kiểm soát 7 tệp thiếu & 5 backup cục bộ:**
   - **Không miễn trừ âm thầm:** Evaluation owner trước tiên kiểm tra xem 7 tệp gốc và 5 backup còn trên máy tạo Stage 04 hay không để lưu trữ vào gói Evaluation chính thức.
   - Nếu không khôi phục được, chỉ chấp nhận danh sách miễn trừ có ký duyệt phiên bản của Evaluation Owner + QA Lead, và kiểm tra nghiêm ngặt `161/161` tệp có mặt (thiếu bất kỳ tệp nào ngoài danh sách duyệt lập tức FAIL).
4. **Negative Tamper Tests bắt buộc đi kèm PR validator:**
   - Sửa 1 ký tự nội dung trong `chunks.jsonl` hoặc `answer_judgments.jsonl` → validator PHẢI trả `FAIL` ở cả hai chế độ (chứng minh chuẩn hóa CRLF→LF không làm suy yếu phát hiện giả mạo).
   - Xóa 1 tệp nằm trong 161 tệp tracked → validator PHẢI trả `FAIL`.
   - Thay đổi 1 byte trong 1 tệp PNG/SVG → validator PHẢI trả `FAIL`.
