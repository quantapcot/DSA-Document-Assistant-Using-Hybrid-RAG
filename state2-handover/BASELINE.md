# Baseline và môi trường

- Plan: `docs/plans/STATE_2_BACKEND_FIXING.md`, đọc toàn bộ; `ROADMAP_TO_FINAL.md` không có trong checkout.
- Plan SHA: `108118aad9e74e4b0746a85bdbabb1f24a0dff04`; checkout: `main@0a0eefa3a721fd0ca7b48f58d0644244f6a96bb5`.
- `git diff` hai SHA không có thay đổi backend/frontend/configs/tests/docs. Khác biệt chủ yếu là bổ sung artifact Evaluation và workbook, xóa PDF báo cáo. Log: `evidence/baseline/main_vs_plan.txt`.
- Ban đầu có `.vscode/settings.json`, `apply_mvp_v2_p0_fixes.py`, `docs/plans/STATE_2_BACKEND_FIXING.md` untracked. Không stash, reset, sửa hoặc đưa chúng vào commit. Không tạo branch khi tree bẩn, không fetch/cherry-pick/commit/push/merge.
- OS: Windows 11 build 26200; Python 3.13.13, pytest 9.2.0; monotonic `QueryPerformanceCounter`, resolution `1e-7`. Chỉ có Python 3.13 trên máy, không có venv Python 3.11 cũ. Dependency được cài vào `.venv/state2`, không sửa requirements hay Python hệ thống. Xem `environment.json`, `dependencies.txt`, logs cài dependency.
- Không đọc/in/log key; chỉ kiểm tra có cấu hình. Model hiện tại `openai/gpt-oss-120b`. Timeout giữ 30/90/40/45 giây theo task; HTTP 90/240/240 giây. Session TTL/cleanup giữ 8h/300s.
- Retrieval YAML giữ pool 10, final-k 5, RRF k60, BM25 1.5/0.75, multilingual MiniLM, BGE reranker max512. Không sửa model, chunk 512/100, candidate pool, Top-K hoặc defaults. Không chạy lại pool30 vì thiếu eval index.
- `qdrant_eval` và `ac04_eval_runtime/qdrant_eval_copy` không tồn tại. `qdrant_local` chỉ hash file, không mở client hoặc dùng cho benchmark. Hash corpus/Evaluation/config/retrieval/document-processing và index có thể đọc: `evidence/integrity/before.json`.

## Bằng chứng trước sửa

| Case | Expected / Actual | Evidence |
|---|---|---|
| S2.6 reliability | Báo cáo cũ ghi 4 failure nhưng môi trường này 20/20; không có node ID thất bại để khẳng định chính là bốn ca lịch sử. | `evidence/baseline/reliability_windows.txt` |
| S2.6 float | `(t+0.8)-t = 0.8000000000465661`; Windows có thể không tick giữa hai lần đọc, làm `<=0.8` flaky. | `environment.json` |
| S2.1/S2.2/S2.4/S2.5 | 21 regression mới failed, 2 passed trên source chưa sửa. | `evidence/baseline/new_regressions.txt` |
| Router 40q | Query → intent/targets trước sửa, không suy ra metric answerability từ target count. | `router.json`, `probe_complete.json` |
| Quiz topic gate | 1/8 topic hợp lệ nhận được passage trong bộ tổng hợp; raw comma probe vẫn 422. | `probe_complete.json` |
| Roadmap | 0/4 mục tiêu nguyên văn nhận catalog từ bộ passage tổng hợp. | `probe_complete.json` |
| Text length | Source HEAD luôn ném `truncated_json` với `finish_reason=length`, bất kể response_format; State 1 Q018 là evidence live lịch sử. Chưa sửa vì chờ quyết định error contract. | `llm_client._call_groq`, E04 và raw Config B |

`probe.py --baseline` chạy đúng nội dung module từ `git show HEAD:<path>` trong module objects riêng, không đổi checkout hoặc artifact. Cặp probe dùng cùng passage tổng hợp và input gốc; không phải live retrieval, không dùng để chấm G2-02/03/06/08.

## Các vấn đề Evaluation có sẵn trong checkout

`evidence/baseline/evaluation_integrity.json` ghi 7 file vắng mặt, 5 working-tree checksum khác manifest nhưng SHA-256 blob HEAD khớp manifest; các frozen chunk files cũng khác checksum manifest. Assertion Stage 05 còn yêu cầu `feat/final-readiness` và main SHA lịch sử `b84f094...`, trong khi main hiện tại là `0a0eefa...`; không có 5 local backups. Không normalize/rewrite artifact hay nới assertion trong State 2. Hash trước/sau vẫn khớp hoàn toàn.

Lần chạy root `pytest -q` còn collection errors tại `data/runtime/pytest_all_tmp`, `data/runtime/pytest_p0_tmp` do WinError 5. Không đổi ACL hoặc xóa runtime; dùng toàn bộ `tests/` để kiểm tra toàn bộ test source có thể truy cập.

## Follow-up sau phê duyệt

Đã tạo `fix/state-2-backend` từ HEAD0a0eefa..., giữ nguyên diff và ba file người dùng; staging area rỗng. Clean worktree tại cùng HEAD phục vụ đối chiếu: 332 passed/5 failed, so với429 passed/cùng5 failed của State2. Đây là kiểm chứng sạch bổ sung cho chẩn đoán tĩnh ban đầu, không checkout commit cũ vào workspace đang sửa. Xem `BASELINE_COMPARISON.md` và `evidence/followup/`.
