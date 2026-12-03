# State 2 — kết quả triển khai và điều kiện nghiệm thu

Cập nhật ngày 2026-11-30 (Asia/Saigon), sau khi người dùng duyệt `truncated_text` và policy Quiz cùng nhóm kiến thức. **Chưa có QA PASS; chưa đủ điều kiện chuyển State 3.** Giữ nguyên G2-01–G2-10, ground truth, datasets và mẫu số.

Branch review: `fix/state-2-backend`, tạo từ baseline `0a0eefa3a721fd0ca7b48f58d0644244f6a96bb5`, bảo toàn toàn bộ thay đổi State 2. Người dùng đã yêu cầu commit/push để Backend Code Review; fix SHA là Git commit chứa hồ sơ này, chưa phải accepted SHA do QA ký. Ba file người dùng có từ trước được kiểm tra hash và giữ nguyên ngoài commit. Snapshot source ở `evidence/post_fix/source_snapshot.json`; danh sách commit cụ thể ở `evidence/review/commit_paths.txt`.

| Mục | Implementation và evidence |
|---|---|
| S2.1 | Router nhận khái niệm VI/EN, câu dài và so sánh có tiêu chí; giữ query semantic, fallback bảo thủ và tối đa 4 retrievals. |
| S2.2 | Evidence có kiểm tra body/scope/metadata/score; loại TOC, empty scope không tìm kiếm; thiếu complexity vẫn trả phần có căn cứ và báo facet thiếu. |
| S2.3 | Đã áp dụng patch được duyệt: text length → `truncated_text`, JSON object/schema length → `truncated_json`; type và khả năng serialize của response_format được kiểm tra trước admission/SDK. Fallback API thực sự trả extractive và citations đúng, bỏ text chưa hoàn chỉnh. Frontend có thông báo tương ứng. |
| S2.4 | `Tree, BST & AVL` hợp lệ; `Tree, Graph, Sorting` trả 422. Danh sách phải được nhận diện đầy đủ và thuộc cùng nhóm; giữ length/NFKC validation. Frontend chuyển validation nhóm về Backend. Giữ shared quota admission, token packing và ba stage kiểm chứng Quiz. |
| S2.5 | Cùng matcher tại inventory/catalog; giữ Heap/Space Complexity, source-backed prerequisites, ordering và warnings. |
| S2.6 | Clock giả cho test bound float; sau sửa LLM chạy lại 10/10 lượt, mỗi lượt 31 tests. Bốn failure lịch sử không tái hiện trên Python 3.13.13; không suy luận node ID. |

Kết quả mới nhất:

- Targeted: **255 passed**, không skip/xfail (`evidence/followup/targeted.txt`).
- Full `tests/`: **429 passed, 5 failed, 0 skipped, 0 xfailed** (`post_fix_full.txt`, JUnit XML).
- Baseline sạch tại cùng HEAD trong `.venv/state2-baseline-clean`: **332 passed, đúng cùng 5 failed**, không skip/xfail. Worktree baseline vẫn sạch sau test. So sánh JUnit: **0 failure mới** (`baseline_comparison.json`).
- Năm failure đều có trước State 2: 7 artifact không nằm trong HEAD; 5 checksum relocation và 2 checksum chunk lệch vì CRLF; validator khóa branch/SHA lịch sử và yêu cầu backup local chưa có. Không sửa/normalize Evaluation artifacts, không nới assertion. Xem `BASELINE_COMPARISON.md`.
- SDK/API regression xác minh None/text/JSON formats, malformed format, JSON model fallback; thực tế trả `extractive`/`truncated_text`, citation [1] đúng file/trang và không lộ partial text (`fallback_response.json`).
- `pip check` và `git diff --check` sạch. **372 checksum được bảo vệ và 3 file người dùng không đổi** (`integrity_comparison.json`).

Không gọi live Groq trong lượt follow-up này. Bằng chứng smoke lịch sử của lượt trước được giữ nguyên: connectivity 100 tokens; functional smoke 6 calls/4.073 tokens. Đó không phải benchmark 40×2 Chat, 8 Quiz hoặc 4 Roadmap và không thay human review.

Các sửa đổi contract đã được người dùng phê duyệt và được ghi tại `docs/data_contracts.md`, `API_CONTRACT_CHANGES.md`. Không còn blocker chờ duyệt `truncated_text` hoặc Quiz policy. Vẫn thiếu index Evaluation chuẩn để chạy các gate live; năm failure baseline và quyền collection runtime còn chặn G2-09. Chi tiết gate ở `ACCEPTANCE_MATRIX.md`, root causes/files ở `FIX_REGISTER.md`, điều kiện tháo gỡ ở `KNOWN_LIMITATIONS.md`.

Implementation có regression để review; số mục được QA nghiệm thu vẫn **0/6**, gates **0/10**. Không tự công bố QA PASS hoặc GO State 3.

Kiểm tra trước commit: targeted tests được chạy lại và ghi tại `evidence/review/targeted_precommit.txt`; secret scan và bảo toàn user files ở `commit_preflight.json`. Logs text trong handover được chuẩn hóa UTF-8/LF và bỏ trailing whitespace để review diff; không thay nội dung kiểm thử, artifact Evaluation hoặc dữ liệu runtime. Xem `COMMIT_SCOPE.md`.
