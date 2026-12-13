# STATE 7 — AUTOMATED MACHINE-VERIFIABLE SCORING & EXCEPTION QUEUE

**Script tái lập:** `scripts/score_state7_automated.py`  
**JSON Report:** `artifacts/state7_automated_closure/state7_automated_scoring_report.json`  
**Số cuộc gọi Groq Live mới:** `0`  
**Giả lập Human Adjudication:** `False` (tuyệt đối không giả lập phán quyết của Project Owner)

---

## 1. Kiểm chứng toàn vẹn 5 gói đánh giá lịch sử (SHA-256)

| Tệp gói (`D:\DSA-State7-External-Review\`) | Trạng thái | SHA-256 |
| :--- | :---: | :--- |
| `STATE7_EVALUATION_PACKAGE.zip` | **PASS** | `CC3414736FB80CF059B9E9F9DCEED40FDBDB595FE137BE63F1589551B0992735` |
| `STATE7_WAVE4_COMPLETE_REVIEW_PACKAGE.zip` | **PASS** | `2AB6BCD4CAD9B129E6C1B0B84F3C240FAFD34A1BF37DF03503916EEA17918097` |
| `STATE7_RM03_REVIEW_PACKAGE.zip` | **PASS** | `3E5CF45098E22B19D166F4AED5786060BF89111E8A1DFC2EAA72A02CCFAAF867` |
| `STATE7_WAVE2_REVIEW_PACKAGE.zip` | **PASS** | `57FE847C875C30ABF835A3C3F240E71C2E5B42712426CA253CC9F2F24F586963` |
| `STATE7_FINAL_INTEGRATION_PACKAGE.zip` | **PASS** | `657EE6019BF3F92CEFDAE8C229D23953263E500D048EF6076C5F5972DD05C0F8` |

---

## 2. Kết quả Machine-Verifiable trên 44/44 kịch bản State 7 Non-Judge

| Wave | Kịch bản | Tiêu chí kiểm tra tự động (Machine-Verifiable) | Kết quả | Tiêu chí chủ quan (Human Review) |
| :--- | :---: | :--- | :---: | :--- |
| **Wave 1 — Chat HO20** | 20 | Tính đầy đủ câu trả lời & toàn vẹn tham chiếu citation `[k]` | **`20 / 20 PASS`** (`13` LLM, `5` extractive, `2` abstained: `HO4-01`, `HO4-14`) | `G4-07` & `G4-10` trên **18** câu đã trả lời (`HUMAN_ADJUDICATION_PENDING`) |
| **Wave 2 — Quiz** | 10 (Core 8 + 2 Probe) | Cấu trúc `28/28` câu đã sinh (4 options phân biệt, `correct_index`, citations, không hidden ref) | **`28 / 28 PASS`** | Chất lượng học thuật & distractor (`HUMAN_ADJUDICATION_PENDING`) |
| **Wave 2 — Quiz (Lịch sử)** | Core 8 | `G4-12` Slot yield (`20/40 = 50.0%`) & `G4-13` Bộ 5/5 hoàn chỉnh (`0/8`) | **`STRUCTURAL FAIL`** *(đã khắc phục ở Phase C, chờ rerun có phê duyệt)* | Quyết định PO: cấp ngân sách rerun Phase C hay waiver |
| **Wave 3 — Roadmap** | 2 (`RM_02`, `RM_03`) | Kiểm tra DAG phi chu trình (Kahn topological sort) | **`2 / 2 PASS`** *(cảnh báo tự động: `RM_03` có `prerequisite_edges = 0` và `uncovered_topics > 0`)* | Tính hợp lý sư phạm & phủ KU (`HUMAN_ADJUDICATION_PENDING`) |
| **Wave 4 — Tutor Non-Judge** | 12 | Hoàn tất schema (`9/12` hợp lệ, `3/12` `truncated_json`: `TUT_05`, `TUT_06`, `TUT_08`) & Provenance (`0` giả mạo `judge_confirmed`) | Hoàn tất: **`FAIL` (`9/12`)**; Provenance: **`PASS`** | Chất lượng sư phạm của **9** phản hồi hợp lệ (`HUMAN_ADJUDICATION_PENDING`) |

---

## 3. Danh sách ngoại lệ tối giản cần Project Owner quyết định (Minimal Human Exception Queue)

1. **Wave 1 (`G4-07`, `G4-10`):** Chỉ cần rà soát **18** câu đã trả lời (`HO4-02`..`HO4-13`, `HO4-15`..`HO4-20`); 2 câu abstained (`HO4-01`, `HO4-14`) và toàn vẹn citation `20/20` đã được tự động xác nhận.
2. **Wave 2 (`G4-12`, `G4-13`):** Lịch sử Wave 2 là `STRUCTURAL FAIL`. Phase C đã sửa tận gốc trong mã nguồn (`d6b3491`); cần quyết định của Project Owner về việc cấp ngân sách chạy live kiểm chứng lại Phase C sau kỳ reset Groq TPD hoặc chấp nhận ngoại lệ có giới hạn.
3. **Wave 3 (`RM_02`, `RM_03`):** Rà soát 2 lộ trình (đặc biệt `RM_03` đã bị gắn cờ tự động về `0` cạnh tiên quyết và `uncovered_topics`).
4. **Wave 4 Non-Judge:** Chỉ cần rà soát **9** phản hồi hợp lệ (`TUT_01..04`, `TUT_07`, `TUT_09..12`); 3 ca `truncated_json` (`TUT_05`, `TUT_06`, `TUT_08`) đã được phân loại lỗi tự động.
