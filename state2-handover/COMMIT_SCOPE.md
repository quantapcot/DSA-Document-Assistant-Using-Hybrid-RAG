# Phạm vi commit Backend Code Review

Người dùng yêu cầu commit với message `fix(backend): complete state 2 backend improvements` và push branch `fix/state-2-backend`, không merge main.

- Include: 25 file source/test/API contract đã khớp snapshot, cùng tài liệu, scripts tái lập và evidence State 2 trong `state2-handover/`.
- Exclude, giữ nguyên: `.vscode/settings.json`, `apply_mvp_v2_p0_fixes.py`, `docs/plans/STATE_2_BACKEND_FIXING.md`. Đây là ba file người dùng có từ trước.
- Không include `.env`, credentials, `.venv`, caches, runtime, Qdrant index, Evaluation datasets/ground truth/artifacts gốc. Metadata/checksum và query-plan traces trong handover là evidence, không phải bản sao index hoặc ground truth.
- Các log baseline thất bại, intermediate repro và kết quả cuối được giữ làm evidence quá trình sửa. Không có test temp directories hoặc runtime payloads trong commit.
- Log `.txt` được đổi sang UTF-8/LF và bỏ trailing whitespace; giá trị/assertion/counts không thay đổi. File Evaluation và ba file người dùng không được normalize.

Staging dùng danh sách đường dẫn cụ thể tại `evidence/review/commit_paths.txt`, không dùng `git add -A`. Preflight kiểm tra secret, file bị cấm, hashes ba file người dùng, source snapshot và branch. Diff index được kiểm tra trước commit. Remote branch được kiểm tra trước push; không force push.

Targeted trước commit phải đạt. Full suite vẫn còn năm failure Evaluation đã tái hiện trên baseline sạch (xem `BASELINE_COMPARISON.md`); không bỏ test hoặc sửa threshold để tạo kết quả PASS. QA chưa ký nghiệm thu và không chuyển State 3.
