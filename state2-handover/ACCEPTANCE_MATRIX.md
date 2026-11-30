# G2-01–G2-10 — giữ nguyên ngưỡng

Người dùng đã xác nhận giữ nguyên các ngưỡng trong plan; đã duyệt `truncated_text` và policy Quiz cùng nhóm ngày 2026-11-30. Không đổi ground truth, dataset hoặc mẫu số. **QA sign-off: chưa có. Không gate nào được developer tự ghi PASS.**

| Gate | Ngưỡng giữ nguyên | Evidence hiện tại | Trạng thái / phần còn thiếu |
|---|---|---|---|
| G2-01 | Router/target regression 100% | Targeted 255 tests đạt; full suite không có failure mới; plans trước/sau và kiểm tra so sánh/alias. | READY_FOR_REVIEW; QA xác nhận targets thực chất. |
| G2-02 | Chat A và B riêng: 33/40 → ≤4/40 false abstention | Mock natural/partial/negative/scoped evidence đạt. | BLOCKED: thiếu eval index; chưa có 40 records mỗi config và human answerability review. |
| G2-03 | Mỗi config ≥32/40 grounded useful answers | Grounded fallback được xác minh qua API với mock SDK; smoke nhỏ lịch sử. | BLOCKED: chưa có 40×2 outputs và QA kiểm tra grounding/citations. |
| G2-04 | OOD/unanswerable 8/8, edge 9/9, 0 rò scope | Session/document lifecycle, empty/missing, partial và timeout API tests đạt. | BLOCKED cho gate đầy đủ: chưa chạy lại 20 robustness/9 edge theo protocol live. |
| G2-05 | 0 text length bị nhãn JSON; SDK/error/deadline tests đạt; trace Q018 | None/text → truncated_text; JSON object/schema → truncated_json; format sai → invalid_output trước SDK; API extractive và frontend mapping đã xác minh. | Code/mock READY_FOR_REVIEW; gate tổng BLOCKED vì chưa có Q018 live trace trên index chuẩn. Đã gỡ blocker chờ duyệt contract. |
| G2-06 | Mock 5/5 mọi fixture; live ≥6/8 sạch 5/5, ≥32/40 verified | 8 nhóm hợp lệ mocked HTTP đủ 5/5; raw same-group được nhận ở API. | BLOCKED: chưa 8 live cases/human quality review. Giữ 8 ca gốc; raw probe bổ sung được ghi riêng. |
| G2-07 | 0 avoidable 429 trong mock pacing; live phân loại 429; topic policy rõ | Quota/concurrent/deadline tests đạt; same-group accepted, mixed/unknown list 422; UI gửi list và hiển thị lỗi Backend. | BLOCKED cho gate đầy đủ: chưa 8 live cases, quota production còn chưa cấu hình và ledger chỉ trong một process. Không còn chờ quyết định topic policy. |
| G2-08 | 4/4 Roadmap grounded và đủ topic có evidence | 4 mục tiêu nguyên văn mocked HTTP có supported topics và prerequisites hợp lệ; probe catalog 0/4 → 4/4. | BLOCKED: thiếu eval index và QA review 4 live outputs. |
| G2-09 | Reliability Windows 10/10; full 0 unresolved failures; pip check sạch | Sau sửa LLM: 10/10 lượt ×31 tests; targeted 255 đạt; full 429 đạt/5 fail; baseline sạch 332 đạt/cùng 5 fail, 0 failure mới; pip check sạch. | BLOCKED: năm baseline failures vẫn chưa giải quyết; root collection runtime WinError 5. Không bỏ test hoặc đổi ngưỡng dù xác nhận lỗi có trước State 2. |
| G2-10 | Bảo toàn research/config/runtime, API/session và secrets | 372 protected checksums và 3 user files không đổi; lifecycle tests đạt; contract/error/policy changes đã được duyệt; không stage/commit. | READY_FOR_REVIEW về diff/integrity; baseline byte-hash vấn đề đã được đối chiếu, không sửa artifacts. |

Nguồn evidence mới: `evidence/followup/targeted.txt`, `post_fix_full.txt`, `baseline_clean_full.txt`, JUnit XML và `baseline_comparison.json`; `evaluation_diagnostics.json`, `checksum_eol_analysis.json`; `fallback_response.json`; `reliability/`; `integrity_comparison.json`, `pip_check.txt`.

Raw QZ_03 lịch sử trả 422 vẫn được giữ nguyên trong State 1. Theo quyết định sản phẩm mới, raw `Tree, BST & AVL` là input hợp lệ; HTTP 200 khi thiếu evidence có thể vẫn abstained. Không tính HTTP 200 là Quiz full success; không sửa ca chuẩn hóa hoặc mẫu số 8 để cải thiện metric.

QA Lead: __________ Date: __________ Accepted SHA: __________

Checklist accepted: **0/6**; gates accepted: **0/10**. Quyết định: **BLOCKED / chưa chuyển State 3**.
