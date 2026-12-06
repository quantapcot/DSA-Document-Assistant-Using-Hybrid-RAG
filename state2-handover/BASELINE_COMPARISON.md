# Đối chiếu năm failure trên baseline sạch

Theo yêu cầu follow-up, tạo worktree detached **từ chính HEAD hiện tại** `0a0eefa3a721fd0ca7b48f58d0644244f6a96bb5` tại `.venv/state2-baseline-clean`. Không checkout commit cũ ở workspace đang sửa, không reset, không stage hay xóa file. Baseline không chứa diff State 2; `git status --porcelain` rỗng sau test.

Cùng Python 3.13.13/pytest/dependencies, chạy toàn bộ `tests/` trên hai source trees, dùng basetemp riêng mới và JUnit XML. Không skip/xfail, không sửa test hoặc artifact Evaluation.

| Source | Total | Passed | Failed | Skipped/xfail |
|---|---:|---:|---:|---:|
| Clean HEAD baseline |337|332|5|0|
| State 2 sau phê duyệt |434|429|5|0|

JUnit xác nhận đúng cùng năm node ID; **0 failure mới, 0 baseline failure bị che hoặc bỏ**. Số test tăng do regression State 2, không phải thay dataset hoặc mẫu số acceptance.

| Test | Nguyên nhân thực tế trên cả hai trees | Phân loại |
|---|---|---|
| test_ac04_completion::test_ac04_validation_6_figures_zero_secrets_and_preserved_stage04_05 | AC-04 đủ 6 PNG/6 SVG, report/links/secret scan đúng; overall false vì stage04_stage05_integrity_ok=false, kế thừa input integrity bên dưới. | Có trước State 2 |
| test_consolidation::test_relocation_manifest_and_path_resolution | Chỉ kiểm được 161/168 files: 7 file không nằm trong HEAD; 5 byte-hash mismatch do CRLF. | Có trước State 2 |
| test_consolidation::test_exact_5_official_reports_and_readonly_validation | Đủ 10 PNG/10 SVG, 34 originals, parity và 5 reports/links; fail vì relocation và frozen integrity, không phải layout/report hoặc Backend. | Có trước State 2 |
| test_stage05_visualizations::test_stage04_inputs_and_git_baseline_intact | Validator khóa feat/final-readiness và main b84f094..., trong khi HEAD hiện tại0a0eefa...; 3 required Stage04 artifacts thiếu, stage04 count52/59, 2 frozen chunk hashes lệch CRLF, 5 local backups không có. | Có trước State 2 |
| test_stage05_visualizations::test_all_28_logical_figures_png_svg_and_manifests_valid | Đủ 28 PNG/28 SVG, groups/contracts, NO_RAG N/A, source references và report; input_integrity_ok=false là điều kiện làm overall false. | Có trước State 2 |

Phân tích byte chỉ đọc: cả 5 relocation mismatches và 2 chunk mismatches đều khớp manifest nếu **tính hash sau CRLF→LF trong bộ nhớ**; blob HEAD cũng khớp. Không ghi normalized bytes ra artifact. Cả 7 artifact thiếu đều không tracked tại HEAD. Kết quả relocation của clean baseline và source hiện tại giống hệt nhau. Hai branch labels detached/fix khác nhau nhưng đều không thể thỏa assertion branch lịch sử; đó không phải regression do implementation.

Evidence: `evidence/followup/{baseline_clean_full.txt,post_fix_full.txt,baseline_clean.xml,post_fix_full.xml,baseline_comparison.json,evaluation_diagnostics.json,checksum_eol_analysis.json,baseline_status_after.txt,baseline_head.txt}`. Full baseline và post-fix commands nằm trong logs/tool history; launcher dùng interpreter chung `.venv/state2/Scripts/python.exe`, `-m pytest tests -q --tb=short` với basetemp/JUnit riêng.

Kết luận: năm lỗi có trước State 2 đã được tái hiện trên baseline sạch. Không sửa Evaluation artifacts, manifests, assertions hoặc thresholds để làm PASS. G2-09 vẫn BLOCKED vì yêu cầu full suite không còn failure chưa giải quyết; Evaluation owner/QA cần cung cấp artifacts/backups và chốt protocol validation tương ứng checkout hiện hành. Quyền collection hai runtime temp directories ở workspace gốc vẫn là vấn đề môi trường riêng, không xuất hiện ở clean baseline.
