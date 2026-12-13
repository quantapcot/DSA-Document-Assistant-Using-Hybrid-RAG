# STATE 7 — AUTOMATED MACHINE-VERIFIABLE SCORING & HUMAN ADJUDICATION PACKAGE

**Script tái lập:** `scripts/score_state7_automated.py` (hỗ trợ `--repo-root`, `--review-dir`, `STATE7_REVIEW_DIR` — không phụ thuộc đường dẫn cứng)  
**JSON Report:** `artifacts/state7_automated_closure/state7_automated_scoring_report.json`  
**Human Adjudication Package (57 đơn vị):** `artifacts/state7_automated_closure/human_adjudication_package.json`  
**Số cuộc gọi Groq Live mới:** `0`  
**Giả lập Human Adjudication:** `False` (tuyệt đối không tự điền phán quyết hoặc chữ ký của Project Owner)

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

## 2. Kết quả Machine-Verifiable theo đúng định nghĩa State 4 (44/44 kịch bản)

| Cổng / Hạng mục | Định nghĩa chuẩn State 4 | Kết quả Machine-Verifiable | Phân loại | Yêu cầu Human Review |
| :--- | :--- | :--- | :---: | :--- |
| **Wave 1 — `G4-08`** | False abstention `≤ 10%` (`n=20`) | `2/20` (`10.0%`: `HO4-01`, `HO4-14`) | **PASS** *(quan sát)* | Giữ đủ `2` ca abstained trong mẫu số `n=20` |
| **Wave 1 — `G4-09`** | Citation-label validity `= 100%` | `20/20` (`18/18` câu trả lời có nhãn hợp lệ) | **PASS** | — |
| **Wave 1 — `G4-07` & `G4-10`** | Đúng/đủ `≥ 80%` (`n=20`), Faithfulness `≥ 90%` | Chưa có nhãn ngữ nghĩa con người | **PENDING** | **18** đơn vị câu trả lời (`+2` abstained trong mẫu số) |
| **Wave 2 — `G4-12`** | Bộ Quiz sạch `5/5` đạt `≥ 6/8` (Core 8) | **`0/8`** bộ `5/5` hoàn chỉnh *(lịch sử Wave 2)* | **`STRUCTURAL FAIL`** | Phê duyệt ngân sách rerun Phase C (`d6b3491`) hoặc waiver |
| **Wave 2 — `G4-13`** | Câu Quiz Joint Semantic PASS `≥ 32/40` (Core 8) | Trần cấu trúc **`20/40 (50.0%) < 32/40`** *(lịch sử Wave 2)* | **`STRUCTURAL FAIL`** | **28** câu đã sinh (`20` core + `8` probe) giữ riêng chờ review/waiver |
| **Wave 2 — Structural Only** | Cấu trúc MCQ (không phải `G4-13` semantic PASS) | `28/28` hợp lệ cấu trúc (`20/20` core, `8/8` probe) | **PASS** *(structural)* | Không được đồng nhất với `G4-13` semantic PASS |
| **Wave 3 — Roadmap DAG** | Cấu trúc DAG phi chu trình (`RM_02`, `RM_03`) | `2/2` acyclic *(cờ tự động: `RM_03` có `0` cạnh tiên quyết & `uncovered_topics`)* | **PASS** *(structural)* | **2** đơn vị lộ trình (`RM_02`, `RM_03`) |
| **Wave 4 — Tutor Non-Judge** | Hoàn tất schema (`12` ca) & Provenance (`0` giả `judge_confirmed`) | Hoàn tất: **`FAIL`** (`9/12` hợp lệ, `3/12` `truncated_json`: `TUT_05/06/08`); Provenance: **`PASS`** | **PARTIAL / FAIL** | **9** phản hồi hợp lệ (`3` ca `truncated_json` đã sửa ở `de77e34`, chờ rerun) |

---

## 3. Hàng đợi Human Adjudication đầy đủ (57 đơn vị hoạt động + 5 ngoại lệ + 6 ca Judge)

- **Tổng số đơn vị cần chấm chủ quan:** **`57`** đơn vị (`18` Chat + `28` Quiz lịch sử + `2` Roadmap + `9` Tutor Non-Judge hợp lệ) — được xuất đầy đủ kèm ngữ cảnh, câu trả lời thực tế, trích dẫn và rubric tại `artifacts/state7_automated_closure/human_adjudication_package.json`.
- **Theo dõi tách biệt:** `2` ca Chat abstained (`HO4-01`, `HO4-14`), `3` ca Tutor lỗi `truncated_json` (`TUT_05`, `TUT_06`, `TUT_08`), và `6` kịch bản `wave4_tutor_judge` chưa chạy live.
