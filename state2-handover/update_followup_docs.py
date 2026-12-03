"""Refresh handover after the user's approved contract/policy follow-up."""
from pathlib import Path

ROOT = Path(__file__).resolve().parent

documents = {
"SUMMARY.md": """# State 2 — kết quả triển khai và điều kiện nghiệm thu

Cập nhật ngày 2026-11-30 (Asia/Saigon), sau khi người dùng duyệt `truncated_text` và policy Quiz cùng nhóm kiến thức. **Chưa có QA PASS; chưa đủ điều kiện chuyển State 3.** Giữ nguyên G2-01–G2-10, ground truth, datasets và mẫu số.

Đã tạo branch `fix/state-2-backend` từ HEAD hiện tại, bảo toàn toàn bộ thay đổi State 2. SHA trước/sau vẫn `0a0eefa3a721fd0ca7b48f58d0644244f6a96bb5`: chưa commit, push hoặc merge; staging area rỗng. Ba file người dùng có từ trước được kiểm tra hash và giữ nguyên, không stage. Snapshot source hiện tại ở `evidence/post_fix/source_snapshot.json`.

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
""",
"ACCEPTANCE_MATRIX.md": """# G2-01–G2-10 — giữ nguyên ngưỡng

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
""",
"API_CONTRACT_CHANGES.md": """# API contract và cấu hình

Cập nhật theo phê duyệt của người dùng ngày 2026-11-30. Giữ nguyên endpoint và JSON response schema; `generation_error` vẫn nullable string. Quiz correct_index giữ 0-based; source/citation labels giữ 1-based; `/api/revision` vẫn alias deprecated.

## Truncation được áp dụng

| Response contract | finish_reason=length | Xử lý |
|---|---|---|
| None hoặc type=text | truncated_text | Chat bỏ partial text, dùng extractive fallback với evidence/citations. Frontend hiển thị thông báo đã được xác minh qua regression. |
| type=json_object hoặc json_schema | truncated_json | Structured-output validation/retry policy giữ nguyên; không ép JSON dở thành dữ liệu hợp lệ. |
| Format không phải Mapping, thiếu/type sai/không hỗ trợ hoặc không serialize được | invalid_output | Chặn trước admission/SDK trong generate_answer, không biến lỗi contract thành provider failure. |

Kiểm tra format dựa vào type và schema contract, không suy từ task name. JSON Schema hạ về JSON Object Mode trên model không hỗ trợ vẫn giữ truncated_json. JSON lỗi cú pháp giữ invalid_json; schema/content failure giữ invalid_output. Auth, quota, rate limit, timeout và retry policies không đổi; không tăng max token mặc định.

Evidence: `tests/integration/test_state2_contracts_api.py`, `evidence/followup/contracts_verified.txt`, `fallback_response.json`. `TRUNCATED_TEXT_PROPOSAL.patch` được giữ như proposal lịch sử đã duyệt; implementation bổ sung guard type/serialization an toàn hơn proposal ban đầu.

## Quiz cùng nhóm kiến thức

Topic vẫn NFKC, trim và 1–150 ký tự. Một topic tự do không chứa cú pháp danh sách tiếp tục được hỗ trợ. Danh sách có dấu phẩy/chấm phẩy hoặc conjunction phải được nhận diện đầy đủ và mọi concept thuộc cùng một nhóm:

- Array/Dynamic Array/Linked List và các biến thể.
- Stack/Queue/Deque/Priority Queue.
- Tree/Binary Tree/BST/AVL/Heap và các cây được nhận diện.
- Graph/traversal/BFS/DFS/Dijkstra/Bellman Ford/Shortest Path.
- Searching/Sorting và các thuật toán tìm kiếm/sắp xếp được nhận diện.
- Complexity/Big O/Omega/Theta.
- Hashing và probing.
- Algorithm Design/Recursion/Dynamic Programming/Divide and Conquer/Greedy và các kỹ thuật được nhận diện.

`Tree, BST & AVL` được chấp nhận; `Tree, Graph, Sorting` trả HTTP 422. Mục rỗng hoặc không nhận diện được trong danh sách bị từ chối. BST không bị xem là Binary Search do longest-specific alias matching. Policy nằm trong `schemas/quiz_topics.py`; không thay evidence acceptance, scope hay các checker của Quiz.

Frontend bỏ chặn tất cả punctuation; Backend là nơi quyết định nhóm. Lỗi 422 vẫn hiển thị qua API client. Đây là thay đổi input contract đã được phê duyệt; raw QZ_03 lịch sử vẫn bất biến. Tám ca chuẩn hóa và mẫu số benchmark không đổi; raw probe mới được báo riêng, không cộng vào full-success denominator.

## Các cấu hình từ lượt triển khai trước

| Biến | Default | Ý nghĩa |
|---|---:|---|
| GROQ_REQUESTS_PER_MINUTE |0| RPM đã xác minh; 0=chưa cấu hình |
| GROQ_TOKENS_PER_MINUTE |0| TPM gồm prompt+completion/reasoning reservation; 0=chưa cấu hình |
| GROQ_REQUESTS_PER_DAY |0| Rolling 24h admission; 0=chưa cấu hình |

Ledger dùng chung Chat/Quiz/Roadmap trong một process, keyed bằng digest baseURL/key/model; không lưu raw key. Không điều phối được các process/công cụ khác dùng cùng key. Không tự sửa `.env`. UTF-8 estimate là reservation bảo thủ, khác usage thực; giữ labels/schema/instructions khi pack nguồn.

Timeout per-task 30/90/40/45 và HTTP 90/240/240 giây giữ nguyên. HTTP cancellation có thể giải phóng caller nhưng không bảo đảm dừng SDK in-flight. `ChatEvidence.missing_facets` là nội bộ, chỉ tạo note trong answer. Logs giữ safe usage/reservation/stage/finish_reason và rejection counts, không chứa raw key/prompt/document.
""",
"BASELINE_COMPARISON.md": """# Đối chiếu năm failure trên baseline sạch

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
""",
}

for name, text in documents.items():
    (ROOT / name).write_text(text, encoding="utf-8")

# Keep the original survey/before-fix evidence, add current follow-up facts.
baseline = ROOT / "BASELINE.md"
text = baseline.read_text(encoding="utf-8")
marker = "\n## Follow-up sau phê duyệt\n"
text = text.split(marker)[0] + marker + """
Đã tạo `fix/state-2-backend` từ HEAD0a0eefa..., giữ nguyên diff và ba file người dùng; staging area rỗng. Clean worktree tại cùng HEAD phục vụ đối chiếu: 332 passed/5 failed, so với429 passed/cùng5 failed của State2. Đây là kiểm chứng sạch bổ sung cho chẩn đoán tĩnh ban đầu, không checkout commit cũ vào workspace đang sửa. Xem `BASELINE_COMPARISON.md` và `evidence/followup/`.
"""
baseline.write_text(text, encoding="utf-8")

register = ROOT / "FIX_REGISTER.md"
text = register.read_text(encoding="utf-8")
text = text.replace("**Truncation correction được chuẩn bị trong patch, chưa áp dụng.**", "**Đã áp dụng truncated_text sau phê duyệt**, cùng guard Mapping/type/serialization và thông báo frontend.")
text = text.replace("S2.3 còn BLOCKED bởi quyết định contract.", "Mock SDK/API fallback đã đạt; chỉ còn thiếu Q018 live trace/index và QA sign-off.")
text = text.replace("Frontend và schemas chưa đổi.", "Lượt follow-up bổ sung frontend error mapping/Quiz compatibility, schemas/contracts và quiz_topics; chi tiết bên dưới.")
text = text.replace("Baseline20/20; sau24/24 ×10 lượt; không skip/xfail.", "Baseline20/20; lượt đầu24/24 ×10, sau phê duyệt LLM31/31 ×10; không skip/xfail.")
text = text.replace("Giữ cả ba stage; defaults quota0 nghĩa chưa cấu hình, không giả định tài khoản khác có8000TPM. Policy comma unchanged.", "Giữ cả ba stage; quota0 nghĩa chưa cấu hình. Sau phê duyệt, validator nhận danh sách cùng nhóm và từ chối mixed/unknown list; UI giao validation cho Backend. Tám ca benchmark không đổi.")
marker = "\n## Follow-up đã được phê duyệt\n"
text = text.split(marker)[0] + marker + """
- S2.3: `llm_client._response_format_contract` kiểm tra Mapping/type/serialization trước token estimate/SDK; format sai → invalid_output. None/text length → truncated_text; JSON object/schema length → truncated_json, kể cả model fallback. Frontend map đã cập nhật. `fallback_response.json` xác minh API trả đúng passage/citation và bỏ partial text. Không tăng token budget hoặc đổi grounding.
- S2.4: thêm `schemas/quiz_topics.py`, cập nhật `QuizRequest` và frontend validation; Tree/BST/AVL được nhận, Tree/Graph/Sorting bị422 trước retrieval. Danh sách phải có mọi phần tử được nhận diện và cùng nhóm. Giữ NFKC/length, evidence gates và ba checker stages. Existing UI test nay kiểm tra lỗi từ Backend và việc gửi raw group; test reject cũ BFS/graph đổi thành BFS/sorting vì BFS/graph thuộc cùng nhóm theo policy mới được duyệt.
- Regression mới: `tests/integration/test_state2_contracts_api.py` có33 cases (formats, lỗi type, fallback, topic/API); targeted255 đạt. Full429 đạt/5fail; clean baseline332 đạt/cùng5fail;0failure mới. Reliability31tests ×10lượt đều đạt.
- Năm Evaluation failures đã chứng minh có trước State2; root causes và từng nodeID ở `BASELINE_COMPARISON.md`. Không sửa/skip/xfail Evaluation.
- Files bổ sung lượt này: `schemas/{contracts,quiz_topics}.py`, `generation/llm_client.py`, `frontend/{api_client,screens/quiz_ui}.py`, `docs/data_contracts.md`, test contracts và các regression UI/study liên quan. Branch đã tạo; chưa stage/commit/push/merge. Tất cả QA decisions vẫn chưa ký.
"""
register.write_text(text, encoding="utf-8")

limitations = ROOT / "KNOWN_LIMITATIONS.md"
text = limitations.read_text(encoding="utf-8")
text = "\n".join(line for line in text.split("\n") if not line.startswith("| P0 | Text bị cắt"))
text = text.replace("Working tree ban đầu bẩn; chưa có fix branch, commit, PR hoặc accepted SHA.", "Đã có fix/state-2-backend và bảo toàn tree bẩn ban đầu; chưa có commit, PR hoặc accepted SHA.")
text += "\nFollow-up: đã gỡ blocker phê duyệt truncated_text và Quiz policy. Năm failure Evaluation được tái hiện trên clean HEAD baseline; mọi mismatch byte-hash được phân tích là CRLF, không ghi lại artifact. Chi tiết ở BASELINE_COMPARISON.md.\n"
limitations.write_text(text, encoding="utf-8")

state3 = ROOT / "STATE3_HANDOVER.md"
text = state3.read_text(encoding="utf-8")
marker = "\n## Cập nhật follow-up\n"
text = text.split(marker)[0] + marker + """
Branch hiện tại `fix/state-2-backend`, chưa commit hoặc QA accepted SHA. Truncated_text và Quiz cùng nhóm đã được duyệt/triển khai; đọc API_CONTRACT_CHANGES.md trước khi tích hợp. Năm failure không phải regression State2: đã tái hiện trên clean baseline cùngHEAD. Không tự xem chúng là PASS; G2-09 và các gate live vẫn chặn GO State3. Không thay ngưỡng/dataset/mẫu số.
"""
state3.write_text(text, encoding="utf-8")
