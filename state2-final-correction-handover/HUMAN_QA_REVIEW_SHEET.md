# B-04 — Human QA Case-Level Review Sheet & Rubric (State 2)

**Trạng thái hiện tại:** `BLOCKED` *(Chờ hoàn tất live acceptance run sau khi đóng B-01 & B-02; không tự ký thay QA Lead)*

---

## 1. Rubric thẩm định thủ công

| Nhóm | Tiêu chí chấm bắt buộc | Ngưỡng Gate gốc |
|---|---|---|
| **Chat Config A (pool=10, top-k=5)** | 40 câu nguyên bản (`Q001–Q040`): (1) Đúng intent/target, (2) Answerability theo corpus, (3) Useful grounded answer, (4) Citation 1-based hỗ trợ đúng claim (không chỉ hợp lệ phạm vi), (5) Báo đúng `missing_facets`/partial nếu thiếu | G2-02: False abstention ≤4/40; G2-03: ≥32/40 grounded useful answers (tách riêng `llm` vs `extractive`) |
| **Chat Config B (pool=30, top-k=5)** | 40 câu nguyên bản (`Q001–Q040`), cùng 5 tiêu chí trên | G2-02: ≤4/40; G2-03: ≥32/40 |
| **Q018 Trace** | Kiểm tra `finish_reason`, `generation_mode`, `generation_error` (0 `truncated_json` cho plain text); nếu cắt thì fallback `extractive` có citation hợp lệ | G2-05 |
| **Quiz (8 ca chuẩn hóa + raw QZ_03)** | `QZ_01–QZ_08` (`num_questions=5`): `generated_count == 5`, 4 phương án phân biệt, đúng 1 đáp án, giải thích đúng & có nguồn, không trùng lặp, không có 429 tránh được. `QZ_03` raw (`Tree, BST & AVL`) chấm và ghi riêng | G2-06: ≥6/8 sạch 5/5 & ≥32/40 verified; G2-07: 0 avoidable 429 |
| **Roadmap (`RM_01–RM_04`)** | 4 mục tiêu nguyên văn: đúng phạm vi, đủ topic có trong corpus, nội dung grounded, prerequisite đúng chiều & không chu trình, citation đúng tài liệu/trang | G2-08: 4/4 hợp lệ khi corpus đủ |
| **Robustness (20) & Edge Cases (9)** | 8/8 OOD/unanswerable từ chối đúng; paraphrase/typo/distractor đúng; 9/9 HTTP edge cases PASS; 0 rò scope | G2-04 |

## 2. Mẫu bảng chấm từng ca (QA Lead điền sau live run)

| Case ID | Protocol | HTTP / Provider Status | Mode / Error | Citations Valid & Grounded? | Missing Facets / Partial Correct? | Human Verdict (PASS/FAIL) | Ghi chú QA |
|---|---|---|---|---|---|---|---|
| `Q001..Q040` | Chat Config A (`pool=10`) | *(pending live)* | *(pending)* | *(pending)* | *(pending)* | `PENDING` | |
| `Q001..Q040` | Chat Config B (`pool=30`) | *(pending live)* | *(pending)* | *(pending)* | *(pending)* | `PENDING` | |
| `Q018` | Truncation Trace | *(pending live)* | *(pending)* | *(pending)* | *(pending)* | `PENDING` | |
| `QZ_01..QZ_08` | Quiz (8 chuẩn hóa) | *(pending live)* | *(pending)* | *(pending)* | *(pending)* | `PENDING` | |
| `QZ_03_RAW` | Raw Probe (`Tree, BST & AVL`) | *(pending live)* | *(pending)* | *(pending)* | *(pending)* | `PENDING` | Báo riêng, không cộng mẫu số 8 |
| `RM_01..RM_04` | Roadmap (4 nguyên văn) | *(pending live)* | *(pending)* | *(pending)* | *(pending)* | `PENDING` | |
| `ROB_01..20` | Robustness (20 ca) | *(pending live)* | *(pending)* | *(pending)* | *(pending)* | `PENDING` | |
| `EDGE_01..09` | HTTP Edge Cases (9 ca) | *(pending live)* | *(pending)* | *(pending)* | *(pending)* | `PENDING` | |

**Chữ ký thẩm định (để trống cho QA Lead):**
- QA Lead: ________________________ | Ngày: ____________ | Accepted SHA: ________________________
