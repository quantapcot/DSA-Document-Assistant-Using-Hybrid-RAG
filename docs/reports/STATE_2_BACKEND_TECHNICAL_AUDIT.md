# STATE 2 BACKEND — FULL IMPLEMENTATION AUDIT & TECHNICAL REVIEW

Ngày audit: **02/12/2026, Asia/Saigon**. Ngôn ngữ: tiếng Việt. Phạm vi: audit chỉ đọc; file mới duy nhất là báo cáo này.

## 1. Executive Summary

**Kết luận: State 2 có các bản sửa thực chất, nhưng chưa đủ điều kiện nghiệm thu toàn bộ hoặc chuyển State 3.** Phần phân loại truncation và extractive fallback đã được chứng minh bằng đường SDK giả lập → API → response/citations → thông báo Frontend. Router, evidence filtering, topic matching và provider admission đã thay đổi đúng các tầng cần sửa. Tuy nhiên, các kiểm tra độc lập phát hiện lỗi coverage Roadmap, validation Quiz và grounding còn tồn tại. Không dùng HTTP 200, tên mode hoặc số tests đạt để thay thế kiểm tra nội dung.

| Lớp kết luận | Kết quả audit |
| --- | --- |
| Code đã triển khai | Sáu hạng mục đều có thay đổi liên quan; S2.3 đạt mức Implemented về code/mock; S2.1/S2.2/S2.4/S2.5/S2.6 chỉ Partially Implemented theo toàn bộ yêu cầu. Chi tiết §4. |
| Automated tests | Audit chạy lại **189 passed, 0 failed, 0 skipped**; handover targeted cuối ghi **255 passed**. JUnit full State 2: **429 passed, 5 failed, 0 skipped**; baseline sạch: **332 passed, cùng 5 failed, 0 skipped**. Không có failure ID mới trong hai XML; điều này không loại trừ regression chưa có test. Nguồn §8. |
| Live validation | Hồ sơ có một connectivity response và sáu calls functional smoke: tổng **7 provider responses, 4.173 tokens**. Quiz smoke chỉ yêu cầu một câu, Roadmap một chủ đề; không phải benchmark G2. Không có lần gọi provider trong audit này. |
| Human QA | Không có sign-off; handover để trống Accepted SHA và ghi 0/10 gates accepted. Audit không gán QA PASS. |
| Vấn đề chính | Topic ngắn Tree mất Heap so với baseline; Quiz nhận Tree or Graph; prerequisite sai từ câu phủ định; Chat nhận BST làm evidence Binary Search và giữ citation [99] khi đã có [1]. Reproducer và nguồn §10, §14. |
| Blockers | Thiếu hai eval index chuẩn; thiếu outputs/review 40×2 Chat, 8 Quiz, 4 Roadmap; năm lỗi Evaluation chưa giải quyết; checksum một SQLite runtime hiện khác snapshot bàn giao. |

Các kết luận trên dựa vào implementation, Git diff, hai JUnit XML, các logs và probes mới; không mặc định handover đúng. Riêng “giữ Heap” trong FIX_REGISTER đúng với fixture RM_02 có nêu Heap rõ ràng, **không đúng cho mọi cách hỏi Tree**: xem A01. Cơ chế Candidate → Checker → Explanation Audit của Quiz và phần lớn planner/verification Roadmap đã tồn tại trước State 2, không phải toàn bộ đều do commit này tạo ra.

## 2. Audit Scope & Git Baseline

### 2.1. Mốc Git quan sát trực tiếp

| Thuộc tính | Giá trị |
| --- | --- |
| Repository | D:/Project/DSA-Document-Assistant-Using-Hybrid-RAG |
| Branch | fix/state-2-backend |
| HEAD | 23748c5d2a8d95ecbaa2ad5be6cdfa61d31d4b0b |
| Commit | fix(backend): complete state 2 backend improvements; 30/11/2026 22:56:31 +07:00 |
| Parent / main / origin/main tại local refs | 0a0eefa3a721fd0ca7b48f58d0644244f6a96bb5 |
| origin/fix/state-2-backend tại local ref | Cùng SHA HEAD |
| Baseline ban đầu của plan | 108118aad9e74e4b0746a85bdbabb1f24a0dff04 |
| Diff được quy cho State 2 | Một commit từ 0a0eefa… đến 23748c5…; 140 files, 11.109 insertions, 36 deletions |
| Phân bổ | 25 files source/tests/contracts; 115 files handover/scripts/evidence |

Không fetch trong audit chỉ đọc; các origin refs là trạng thái local quan sát được, không phải xác nhận remote tại thời điểm hiện tại. Commit/branch có thể xem tại [commit State 2](https://github.com/quantapcot/DSA-Document-Assistant-Using-Hybrid-RAG/commit/23748c5d2a8d95ecbaa2ad5be6cdfa61d31d4b0b) và [branch](https://github.com/quantapcot/DSA-Document-Assistant-Using-Hybrid-RAG/tree/fix/state-2-backend).

Handover BASELINE.md, dòng 3–10, cùng evidence/baseline/main_vs_plan.txt đối chiếu baseline plan với main mới: source/config/tests liên quan không đổi; main có bổ sung Evaluation và tổ chức tài liệu. Vì vậy audit dùng parent 0a0eefa… làm before, không quy mọi thay đổi lịch sử từ SHA plan cho State 2. Hai full-test trees trong BASELINE_COMPARISON.md cũng dùng cùng baseline này.

### 2.2. Working tree và giới hạn đọc

Đầu audit, tracked working tree và index sạch. Bốn nhóm untracked đã có:

- .vscode/settings.json
- apply_mvp_v2_p0_fixes.py
- docs/plans/STATE_2_BACKEND_FIXING.md
- docs/papers/

Ba file đầu là ba file người dùng được handover xác định bảo toàn. Audit tính lại SHA-256 và khớp cả ba với evidence/followup/user_files_before.json. Không stage hay sửa chúng; không áp dụng papers. Git status cảnh báo Permission denied cho data/runtime/pytest_all_tmp và data/runtime/pytest_p0_tmp; không sửa ACL hoặc xóa các thư mục đó.

Đã kiểm tra toàn bộ danh mục 115 handover files và đọc nội dung văn bản/scripts/JSON/XML/patch; đọc source bị thay đổi và các caller, validator, scope/session, retrieval, generation, Frontend và regression liên quan. Với Evaluation, đọc năm báo cáo chính thức, schema/manifests và records cần đối chiếu; không cần đọc từng dòng dữ liệu lớn. Không chạy các helper có tác dụng ghi lại handover, export figures hoặc benchmark.

Git diff không có thay đổi dưới backend/app/retrieval/, backend/app/document_processing/, configs/, evaluation/ hoặc data/. Điều này xác minh phạm vi commit, không chứng minh mọi runtime file hiện còn nguyên như snapshot lịch sử; checksum drift được ghi riêng tại §8.6.

### 2.3. Quy ước bằng chứng

Các line ranges bên dưới là của HEAD 23748c5…, trừ khi ghi baseline. Các path rút gọn llm_client.py, rag_engine.py, study_planner.py, revision_generator.py, quiz_generator.py, citations.py thuộc backend/app/generation/; intent_router.py, chat_retrieval.py, request_flow.py, study_evidence.py, study_sessions.py thuộc backend/app/orchestration/. Prefix evidence/ trong tham chiếu handover là state2-handover/evidence/.

“Verified” là kết luận audit cho một tiêu chí hoặc cơ chế có bằng chứng, không phải chữ ký QA. “Confirmed defect” đòi hỏi repro hoặc đường code xác định; “Hypothesis” không được tính như bug đã xảy ra. Các probes mới chỉ dùng dữ liệu tổng hợp, code thật và mock tại boundary được nêu; không đại diện phân phối corpus.

## 3. State 2 Requirements vs Implementation Matrix

Nguồn yêu cầu: docs/plans/STATE_2_BACKEND_FIXING.md, S2.1–S2.6 dòng 185–369 và gates dòng 380–391. Tên sáu hạng mục giữ theo plan; mô tả audit bổ sung “Reliability & Integration” không làm S2.6 trở thành một hạng mục triển khai rộng hơn timing.

| Hạng mục | Plan yêu cầu | Thực tế code | Evidence có | Khoảng trống / kết luận |
| --- | --- | --- | --- | --- |
| S2.1 | Trích khái niệm VI/EN tự nhiên, dài, đa đối tượng; facet tách khỏi target; giữ 4 searches | concept_targets, mở aliases, specificity/overlap, query gốc, comparison/facet parsing | test_state2_backend.py:16–53; router before/after 40 plans | Complexity có thể thành target sai; conjunction trong Divide and Conquer bị chẻ; accent collision mới. Partially Implemented. |
| S2.2 | Giảm false abstention có kiểm chứng; partial; citations/scope; trace | Definition FACT có thể giữ khi thiếu complexity; missing_facets; TOC gate mọi intent; rejection counts; empty precheck | Unit/API partial/negative/scope; tests 189 audit | Chưa 40×2 real records; hard lexical gate còn; Binary Search nhận BST; citation không hợp lệ còn trong answer. Partially Implemented. |
| S2.3 | Text/JSON truncation khác nhau; JSON/schema/errors/retry/deadline; fallback rõ | Format Mapping/type/serialization guard; truncated_text/JSON; usage; Retry-After HTTP date; clamp deadline | test_state2_contracts_api.py:31–80; test_state2_llm.py; fallback_response.json | Code/mock Implemented; Q018 live và QA Unverified. |
| S2.4 | Đủ câu verified; quota chung; token budget; coherent topic; bounded supplemental | ProviderBudget/settings/packing; same-group validator; primary rỗng cũng supplemental; không bỏ checker | Fake quota/concurrency; 8 mocked groups ×5 slots; một live Quiz 1 câu lịch sử | Limits hiện 0; guard bỏ lọt “or”; không chia nhỏ draft batch theo quota; chưa 8 live/quality review. Partially Implemented. |
| S2.5 | Matcher đồng bộ inventory/catalog/titles; grounded items; không silent omissions/prereq sai | Shared concept matching, Heap/Space Complexity vocabulary, catalog telemetry; warning thiếu foundation verified | Bốn raw goals × synthetic HTTP fixtures; catalog probe; topo tests | Short Tree regression; nhiều concept trong một câu mất mục; negation gây prerequisite sai. Partially Implemented. |
| S2.6 | Repro/explain bốn timing failures; fake clock đúng namespace; 10 Windows runs; full suite sạch | Một parametrized test thay real clock bằng binding fake và approx; remaining clamp; thêm boundaries | Baseline 20/20, final 10×31/31, pip check; full baseline comparison | Chưa xác định đúng bốn historic IDs; khác Python; full còn năm failures. Partially Implemented. |

Người dùng đã chấp thuận additive truncated_text, Quiz cùng nhóm và giữ nguyên thresholds. Audit giữ những quyết định này, không coi việc nới input cùng nhóm đã được duyệt là tự ý hạ validation; vấn đề là implementation policy chưa phủ hết cú pháp (§10 A02).

## 4. Detailed Review S2.1–S2.6

### 4.1. S2.1 — Chat Intent & Natural Language

**Mục tiêu và before.** Baseline _target chỉ map alias nguyên cụm, _natural_target chủ yếu tiền tố; câu dài dễ trở thành cả anchor. State 1 ghi Q001 Dynamic Array, Q004 Linked List comparison, Q006 Deque bị từ chối. Đây là lỗi phối hợp router + evidence, không phải router tự trả 82,5% abstained. Nguồn: plan dòng 185–205; evaluation/reports/04_system_evaluation.md:62,87; baseline intent_router.py trong git show 0a0eefa:….

**Phương pháp và thay đổi.** intent_router.py:10–60 mở từ vựng DSA/VI/EN, một số typo có chủ đích như Djikstra. match_text:100–104 chuẩn hóa NFKC/casefold, đ→d, bỏ dấu và ký tự nối; không sửa index. concept_targets:110–130 dò boundary, ưu tiên span cụ thể, chặn overlap rồi dedup. _natural_target:145–158 giữ query diễn đạt dài nhưng gắn alias ngắn khi nhận đúng một concept. _comparison:161–191 tách phần tiêu chí trước giữa/between và một số facets, gom entities, giới hạn bốn targets, ghi unsearched. plan_chat_query:194–253 có các nhánh comparison, explanation, overview, complexity và simple; Graph traversal thêm BFS/DFS followups, Sorting overview có planning riêng.

Before flow: câu → prefix/exact alias hoặc nguyên cụm → anchor dài → bị hard gate loại. After flow: câu → concepts cụ thể/facets → SearchTarget canonical + query gốc/alternate → tối đa bốn normalized searches → coverage. Không có LLM intent classifier hoặc mô hình paraphrase; không có intent “ứng dụng” với branch riêng, dạng hỏi đó đi nhánh chung. Unknown vẫn giữ fallback, không tự map mọi từ vào DSA.

**Contracts/tests.** SearchTarget và ChatQueryPlan giữ cấu trúc tương thích; không thêm request history. tests/unit/test_state2_backend.py:16–53 kiểm targets VI/EN, dài, typo, complexity/facet và unknown. Tests chat_retrieval cũ kiểm bilingual/search bound. evidence/baseline/router.json và evidence/post_fix/probe_complete.json chứa traces; đây là deterministic plans, không phải 40 grounded answers.

**Giới hạn.** “Paraphrase” ở đây là câu chứa aliases có thể nhận diện, không phải hiểu mọi diễn đạt tương đương. Dijktra chưa được nhận như Dijkstra trong probe Unicode đúng; Djikstra có. Compare Divide and Conquer and Dynamic Programming bị chẻ thành Divide/Conquer/Dynamic Programming. Explain space complexity of BFS chọn Complexity, bỏ BFS và complexity=False. Câu “Còn thuật toán đó thì sao?” bị map Graph do đó thì → do thi trùng đồ thị; baseline giữ unknown phrase. Nguồn và repro A06/A07/A09.

**Hội thoại:** frontend/screens/chat_ui.py:51–59,76–98 lưu lịch sử để vẽ UI, nhưng ask_question chỉ gửi query hiện tại; frontend/api_client.py:86–92 và schemas/contracts.py:39–46 không có history/messages. SessionRegistry quản lý quyền/scope, không quản lý ngữ cảnh hội thoại. Vì vậy hỗ trợ multi-turn tham chiếu đại từ là **Not Implemented**; đây không được giả định là một deliverable đã hoàn tất của S2.1.

**Tình trạng:** Partially Implemented. Alias/planning thực sự cải thiện các fixtures; tính đúng đắn trên corpus và các corner cases chưa đầy đủ.

### 4.2. S2.2 — Chat Retrieval & Evidence

**Before/root cause.** _anchors chạy trước score; thiếu alias/Graph context/complexity làm score cao không có tác dụng. TOC từng chỉ bị kiểm trong comparison; yêu cầu complexity làm mất cả đoạn định nghĩa hữu ích. Baseline còn tìm kiếm dù scope đã biết rỗng. Nguồn: git diff chat_retrieval.py và request_flow.py; plan dòng 209–231.

**Code thực tế.** chat_retrieval.py _contains:38–51 dò alias dạng token; _matches_body:54–58; _anchors:61–73 yêu cầu body đủ tối thiểu bảy từ, chứa target, Graph có context, loại TOC thiếu FACT. Với complexity, FACT có thể thay cho notation để giữ phần định nghĩa. _confirmed:76–87 chấp nhận đạt threshold theo method hoặc bằng chứng độc lập tại section/đầu body với FACT/notation; không đơn giản cho mọi score cao đi qua. _pack:94–109 round-robin/dedup tối đa năm passages.

retrieve_chat_evidence:112–183 giới hạn normalized searches, lọc scope, filename/text, anchor rồi confirm; tạo covered theo labels thực tế sau packing, missing/unsearched và no_results/off_topic/weak_evidence. Counter ghi initial/scoped hits, metadata/anchor/score rejects, duplicates và labels; missing_facets:176–181 ghi complexity chưa có căn cứ. Metadata gate không kiểm mọi field/page như một schema chunk đầy đủ; citations có page mặc định, không nên quảng bá là đã validate metadata tuyệt đối.

request_flow.retrieve_for_study:70–90 thêm empty precheck và trả ChatEvidence.workspace_empty khi xác định rỗng. _scope_is_empty:48–59 dùng scoped scroll; engine mock không có client không được tự coi rỗng. execute_retrieval:134–189 giữ hybrid_rerank, fallback hybrid_rrf cho nhóm lỗi reranker/device, cùng workspace/corpus. Method-specific thresholds vẫn ở generation/abstention.py:12,28–41: rerank 0,25; RRF 0,015; dense 0,40; BM25 5.

**After flow.** Phần định nghĩa có căn cứ có thể tới generation dù thiếu complexity; rag_engine._coverage_note:78–87 thông báo facet/đối tượng thiếu. build_chat_response:97–147 dùng citation labels trong coverage; comparison phải có label assignment tương ứng các nhóm, nếu model không đủ thì dùng extraction. Empty/no evidence trả abstained; provider lỗi có evidence có thể trả extractive với generation_error. Partial không tự biến thành full answer.

**Scope/citations.** Production engine truy xuất theo scope_filter; evidence layer tiếp tục loại payload có scope khác. Payload thiếu scope được mặc định là scope request trong chat_retrieval:128 và diverse_evidence:76: đây là defense phụ thuộc tầng engine trả đúng scope, không phải validator zero-trust cho mọi dict. Không tái hiện leak từ production path. Session bearer kiểm tra identity/403 vẫn nguyên ở study_sessions.resolve_scope:130–154. cited_labels giữ labels 1-based nhưng chỉ lọc danh sách hợp lệ, không xóa nhãn sai trong prose (A05).

**Tests/bằng chứng.** test_state2_backend.py:69–96 kiểm body/scope/TOC và partial complexity. tests/integration/test_chat_retrieval_api.py:91–143 kiểm partial comparison, sources hai phía, empty/wrong scope; tests/unit/test_generation_fixes.py:48–68 kiểm labels/extraction. Các tests này trong targeted logs; audit chạy lại các unit liên quan. Chưa có 40 records/config A/B sau sửa; không báo đạt ≤4/40 hoặc ≥32/40.

**Rủi ro đã xác nhận:** Binary Search vẫn nhận passage chỉ nói binary search tree; valid+invalid labels vẫn giữ [99]. Hard alias/FACT/length checks còn có thể bỏ paraphrase hợp lệ; chưa lượng hóa trên corpus. **Tình trạng:** Partially Implemented.

### 4.3. S2.3 — LLM Generation & Error Handling

**Before/root cause.** _call_groq gán mọi finish_reason=length thành truncated_json, cả Chat plain text. Q018 Config B là ca lịch sử; fallback extractive đã có nhưng error label sai. Retry-After chỉ đọc số; remaining có thể âm. Nguồn git diff llm_client.py, plan dòng 235–259.

**Implementation.** llm_client._response_format_contract:40–53 nhận None hoặc Mapping, kiểm type là text/json_object/json_schema và JSON serialization; lỗi thành invalid_output trước budget/SDK trong generate_answer:143–148. _call_groq:56–84 giữ OpenAI-compatible SDK max_retries=0, reasoning_effort=low cho GPT-OSS; model ngoài danh sách JSON Schema được hạ JSON Object mode. Khi length, type text/None → truncated_text; JSON object/schema → truncated_json, kể cả model fallback. Không suy lỗi từ tên task.

classify_error:87–116 tách auth 401/403, quota cứng/daily, rate limit tạm thời 429, timeout/408/504, upstream 5xx. Nội bộ provider_unavailable map về public provider. _remaining:119–120 clamp ≥0. _retry_after:123–131 nhận giây hoặc HTTP date. generate_answer:134–222 tối đa ba attempts; chỉ transient errors được retry; delay nền 1/2 giây, tôn trọng Retry-After và remaining, dừng nếu yêu cầu chờ >5 giây. Hạn mức/task deadlines vẫn giữ, không tăng max tokens để che lỗi.

**JSON/schema phân tầng.** Invalid format object là invalid_output; JSON syntax qua generate_study_json:181–223 là invalid_json khi decode thất bại; row validation/quality fail thuộc invalid_output ở generators. structured_rows:156–178 tạo strict required/additionalProperties=false; riêng JSON Schema request không thay thế Pydantic và content checks. Không “sửa” JSON bị cắt thành output đã xác minh.

**Fallback/end-to-end.** build_chat_response:120–147 bắt LLMError, bỏ partial chưa kiểm chứng, dùng nguyên passages được chọn và citations; frontend/api_client.py:10–25 thêm thông báo truncated_text, chat_ui.show_study_metadata:14–29 hiển thị khi extractive. Backend docs/data_contracts.md:25–29 và handover API_CONTRACT_CHANGES.md:5–17 ghi hợp đồng mới.

**Bằng chứng mạnh nhất:** tests/integration/test_state2_contracts_api.py:19–80 giả lập SDK trả length với UNVERIFIED_PARTIAL; API thật trả đúng đoạn BFS, filename bfs.pdf/page 7/label 1, mode extractive/error truncated_text, không giữ marker partial; kiểm luôn message Frontend. Cùng file kiểm None/text/JSON/MappingProxyType, malformed type không gọi SDK và JSON Schema model fallback. evidence/followup/fallback_response.json lưu response tương ứng. Audit chạy lại tests này thành công, do đó xác nhận fallback thực sự hoạt động trong đường integration mock này, không chỉ có nhánh code.

test_state2_llm.py:26–76 kiểm deadline hết/tiny/provider trả trễ/HTTP-date/permanent-transient. test_llm_reliability.py kiểm strict schemas, backoff, long retry-after và HTTP504; telemetry stage/usage ghi safe counts, reset ContextVars tại llm_client:188–199. Chưa có Q018 live trace sau patch trên index chuẩn.

**Tình trạng:** Implemented về code/contract/mock. Live Q018 và nghiệm thu toàn G2-05: Unverified/Partially Verified, không QA PASS.

### 4.4. S2.4 — Quiz & Provider Budget

**Before/root cause.** Nhóm topic hợp lệ bị fallback all-words hoặc fullmatch loại; primary rỗng không có supplemental. Nhiều calls candidate/checker/audit/refill dùng token trong cùng cửa sổ; 6.500 ký tự không phải 6.500 tokens. Validator cũ cấm comma/semicolon nên raw QZ_03 422 theo policy cũ. Nguồn plan:261–299; evaluation/reports/04_system_evaluation.md:65,89.

**Thay đổi thật.** study_evidence.quiz_topic_filter:252–270 thêm recognized-concept predicates, family expansion và residual constraints; _concept_predicates:288–309 dùng longest-specific concepts để phân biệt BST/Binary Search. request_flow.retrieve_for_quiz:93–117 giữ top-k 8 và tối đa một supplemental; điều kiện mới vẫn bổ sung khi primary rỗng. diverse_evidence dùng apply_threshold=False đã có từ baseline, không được mô tả như State 2 vừa bỏ score threshold; topic/body/scope/quality checks còn.

schemas/quiz_topics.coherent_quiz_topic:24–50 là validator mới; groups:7–18 mô tả một teaching unit. contracts.QuizRequest:52–69 giữ NFKC/trim/length 1–150, query alias và count 1–5; Tree, BST & AVL được nhận, Tree, Graph, Sorting trả 422 trước retrieval. frontend/screens/quiz_ui.py bỏ chặn punctuation tại UI và giao quyết định cho Backend.

**Luồng kiểm chứng kế thừa, vẫn nguyên.** quiz_generator.py không có diff trong State 2:

1. _candidates:70–107 kiểm slot, bốn options khác nhau, stem/options không thiếu ngữ cảnh, sources hợp lệ.
2. _check_answers:133–179 chỉ gửi stem/options/labels, không lộ đáp án/explanation candidate cho solver. Checker phải unique_answer/on_topic/self_contained/vietnamese=true, đáp án khớp, source thuộc citations và quote có trong passage.
3. _review_explanations:182–222 kiểm supported/distinct với câu đã nhận.
4. _verified_questions:248–284 giữ approved slots, refill tối đa ba passes; exact/near duplicates bị loại với SequenceMatcher ≥0,90; không dùng câu đã reject để đủ số.
5. generate_quiz:287–338 giữ verified questions khi thiếu số, generated_count=len(questions), trả partial/unavailable và lỗi; không evidence thì abstained. Deadline/margin hoặc provider/content lỗi đều có thể làm thiếu câu.

**Quota/token.** provider_budget.py mới: estimate_tokens:20–25 dùng UTF-8 bytes + framing + schema như ước lượng bảo thủ, không phải tokenizer thật. ProviderBudget.acquire:41–71 lock/atomic admission theo digest baseURL/key/model, RPM/TPM/rolling24h RPD, giữ reservation in-flight, chờ từng bước ≤1 giây trong deadline. finish:73–81 reconcile usage thật nếu có. llm_client:155–199 dùng chung ledger cho Chat/Quiz/Roadmap và log reservation/usage stage. Settings:23–26 defaults 0 = không cấu hình; loaded settings trong audit cũng 0/0/0, nghĩa admission không pacing thực tế.

rag_engine.generate_study_json:181–223 giữ schema/instructions/source labels, pack đoạn nguồn theo configured TPM, tính cả completion reservation; không đủ minimum thì rate_limit. Cơ chế chọn source ký tự 6.500/max950 của Quiz vẫn tồn tại phía trước. Không thấy triển khai chia draft Quiz thành batch nhỏ theo quota: _draft_batch:225–245 vẫn gửi các pending slots cùng lượt. Ledger giới hạn một call và cửa sổ, không tự biến toàn request năm câu thành workload chắc chắn đủ budget.

**Tests/bằng chứng.** test_state2_quota.py:26–105 kiểm TPM/reasoning reservation, in-flight, model buckets, RPM/RPD, oversized, concurrency và pack schema/labels. test_state2_contracts_api.py:83–107 kiểm hai quyết định policy qua request/API. test_study_quality.py kiểm wrong answers/quotes/duplicate/refill/partial. test_study_quality_api.py:70–112 chạy tám topic groups đủ năm slots với mock solver/auditor; fixture:144–163 dùng Qdrant memory, embeddings/reranker giả lập. Các câu mock chung chung và boolean checks đã dựng sẵn, nên đây là chứng minh workflow/counts/scope, không phải 40 câu chất lượng được người kiểm tra.

**Còn thiếu.** Tree or Graph vượt guard rồi matching chấp nhận cả hai nhóm (A02); config quota hiện chưa bật; không có live8×5 sau sửa. Live smoke một câu với ba stages không đạt ngưỡng G2-06. **Tình trạng:** Partially Implemented.

### 4.5. S2.5 — Learning Roadmap

**Before/root cause.** Mục tiêu dài bị all-terms/fullmatch lọc trước generation; bốn ca lịch sử có inventory_reads=1/provider calls=0. Không được quy mọi lỗi cho prompt/LLM khi chưa đến provider. Inventory và catalog đều lọc, cần sửa đồng bộ. Nguồn plan:303–335; study_evidence và study_planner baseline diff.

**Code/thay đổi.** study_evidence.roadmap_topic_filter:323–345 giữ exact broad family branch rồi nhận concepts từ mục tiêu tự nhiên, OR các predicate của khái niệm đã nhận diện; không OR mọi từ chung. curriculum_inventory:102–138 scroll Qdrant theo workspace/corpus, lọc body và log scoped/matched. study_planner.build_curriculum:104–130 dùng lại filter, dedup văn bản, tối đa hai source/topic, cắt passage 700 ký tự; _titles:87–101 lọc heading và nhận concept theo câu. _CONCEPTS:10–28 thêm Heap/Space Complexity; log catalog thêm tại129.

**Planning/grounding kế thừa.** curriculum_dependencies:137–180 dùng concept tags, explicit relation regex và FOUNDATIONS có điều kiện co-mention; có cycle guard. order_topics:183–191 topo sort rồi basic/advanced priority. roadmap_batches:194–205 giới hạn ROADMAP_MAX_TOPICS mặc định20 và source budget14000. revision_generator:153–215 draft → Pydantic/source/quote validation → LLM review → assembly; chỉ trả supported items, prereq IDs đã xuất hiện trước. _valid_drafts:92–114 kiểm label/quote; _review_drafts:117–150 kiểm objective và bullets on_topic/supported.

State 2 thêm warning nếu prerequisite trong graph chưa được verified/không xuất hiện ở output tại revision_generator:181,194,206–207; không viết lại dependency inference hoặc tăng kiểm chứng ngữ nghĩa của cạnh. Reviewer không nhận prerequisites graph: claims ở117–131 chưa chứa cạnh, graph chỉ được gắn vào item ở193–196.

**Before/after:** goal dài → inventory rỗng/catalog rỗng → abstained trước LLM; sau sửa các raw RM_01–04 có thể match từng concept ở những passages khác nhau → catalog → deterministic ordering → LLM draft/review → validated items/partial. Matcher exact broad family cũ vẫn ưu tiên trước matcher mới, gây bất nhất Tree/Heap.

**Contracts/tests.** Endpoint/items không đổi: contracts.py:93–125; topic 1–150, item gồm id/title/objective/key_knowledge/prerequisites/sources/support_quote, response có warnings/uncovered_topics. test_state2_backend.py:56–66,120–144 và test_study_quality_api.py:33–67 dùng nguyên raw goal từ State1, fixtures có từng topic cùng tài liệu ngoài scope. Test cũ test_study_quality.py:224–372 kiểm topo, quote, partial, headings. Chưa có bốn raw goals chạy corpus thật sau sửa.

**Defects đã tái hiện.** Short Tree mất Heap so với baseline và assembly không báo uncovered; một câu Binary Tree + Heap chỉ lấy concept đầu; “does not require recursion” vẫn sinh BFS→Recursion. Có ID tồn tại/không cycle/đứng trước không đủ để chứng minh prerequisite đúng nội dung. Chi tiết A01/A03/A08. **Tình trạng:** Partially Implemented.

### 4.6. S2.6 — Reliability & Integration

**Before và chẩn đoán đúng mức.** State1 E01/E04/E05 nói bốn timing failures nhưng không có bốn node IDs/logs tương ứng. Baseline chạy trên Python3.13.13 trong handover đạt20/20; không tái hiện failures lịch sử Python3.11.9. environment.json ghi QueryPerformanceCounter resolution1e-7 và phép (t+0.8)-t=0.8000000000465661: giải thích hợp lý cho bound <=0,8 nhưng không chứng minh chính là cả bốn lỗi cũ.

**Thay đổi thực tế.** test_llm_reliability.py:32–48 thay module binding llm_client.time bằng monotonic cố định, remaining assert approx(0.8). Không patch monotonic toàn process trong test đó; timeout task 2/3/4/5 vẫn được assert. test_state2_llm.py:14–55 thêm expired/negative/tiny remaining và provider-return-after-deadline. llm_client._remaining clamp; request_flow.study_request_budget:29–39 reset ContextVar với HTTP504; run_in_threadpool:42–45 abandon_on_cancel=True. Hủy HTTP không hard-kill thread hoặc SDK in-flight; handover không nên được hiểu là đã giải quyết triệt để resource cancellation.

**Bằng chứng.** evidence/followup/reliability/summary.json và mười logs đều31/31, 0 skip/xfail; lần cũ evidence/pytest_windows/ là24/24×10, không cộng thành số độc lập cho cùng phiên bản cuối. pip check lịch sử và audit đều sạch. Full tests/ vẫn năm lỗi Evaluation; root pytest collection bị WinError5 tại runtime temp dirs. Không đánh tráo tests/ với root pytest full collection.

**Dependency/runtime.** Audit dùng .venv/state2/Scripts/python.exe, Windows11 build26200, Python3.13.13, pytest9.2.0; packages hiện: FastAPI0.165.0, Pydantic2.14.4, OpenAI3.60.0, qdrant-client1.20.0, sentence-transformers5.7.0, torch2.15.0. pip check chỉ xác minh dependency requirements, không chứng minh GPU/model/corpus hoặc endpoint production hoạt động.

**Session/cleanup compatibility.** Không có diff State2 ở main.py/study_sessions.py/routes lifecycle. Lifespan main.py:61–104 tạo engine/warmup, sweeper và close client; SessionRegistry:35–127 hash token, TTL/revoke, cleanup scope và retry tombstone; resolve_scope:130–154 enforce bearer, chỉ legacy ở development/test. Historical targeted tests có session/document lifecycle; audit không tạo/xóa session runtime thật. **Tình trạng:** Partially Implemented; timing deterministic được kiểm chứng, full gate chưa đạt.

## 5. Backend Architecture & End-to-End Flows

### 5.1. Thành phần dùng chung và ingestion

Ứng dụng là Streamlit → requests → FastAPI; retrieval engine singleton nạp tại lifespan. RetrievalEngine.retrieve (retrieval/hybrid_search.py:335–371) kết hợp BM25 theo scope, dense cùng scope, RRF và reranker tùy method. rrf_fuse:197–212 cộng reciprocal rank; scope_filter (retrieval/vector_store.py:79–89) là AND workspace_id/corpus_id. Candidate pool, embedding, BM25/RRF/reranker và config không đổi trong State2.

Upload đi upload._save_and_index:105–140/route:143 trở đi → document_parser.parse_document:100 trở đi → text_cleaner.clean_text:47 trở đi → chunker.chunk_text:104 trở đi → indexing.build_index:77–156/_commit_index:159–213. Deletion dùng document_filter/index delete và cache invalidation. Chunker defaults512 ký tự/overlap100, không phải tokens (chunker.py:13–15). Không chạy ingestion/index rebuild trong audit.

### 5.2. Chat

| Bước | File/function | Xử lý / nhánh kết thúc |
| --- | --- | --- |
| Frontend | chat_ui.render_chat_ui:47–122 → api_client.ask_question:86–92/_study_request:103–119 | Chỉ query hiện tại, scope hoặc bearer; response.ok chỉ biểu thị HTTP success. |
| API/deadline/scope | routes/chat.chat_endpoint:11–17 → request_flow.study_request_budget/retrieve_for_study | Deadline90s default; scope không hợp lệ401/403; engine thiếu503; empty precheck trước retrieval. |
| Plan | intent_router.plan_chat_query:194–253 | Deterministic aliases/regex, targets/alternate/followups, ≤4 logical searches. |
| Retrieval | request_flow.execute_retrieval:134–189 → RetrievalEngine.retrieve | Embedding/reranker tạo latency; rerank exception chọn RRF fallback; không gọi LLM ở bước này. |
| Filtering | chat_retrieval.retrieve_chat_evidence:112–183 | Body/scope/metadata/anchor/score; pack≤5; coverage và reason; empty evidence → abstained. |
| Generation | rag_engine.build_chat_response:97–147 → llm_client.generate_answer | Một logical text call; bounded provider retries; valid source labels/comparison assignment; lỗi/no valid citations → extractive. |
| Output | citations.py:13–62; RAGResponse | 1-based labels; partial note; mode/error/confidence heuristic. Frontend hiện answer và nguồn, giữ history UI. |

Bottlenecks: đến bốn searches tuần tự, mỗi search có thể rerank rồi RRF fallback (vì vậy bốn logical searches không đồng nghĩa tối đa bốn engine invocations); BM25 cache rebuild/fingerprint đọc scope; embedding/reranker cold start; provider admission và generation. Không có semantic answer entailment checker tương đương Quiz.

### 5.3. Quiz

Frontend create_quiz → Pydantic QuizRequest/coherent_quiz_topic (invalid422 trước retrieval) → study_request_budget240s → resolve_scope/empty check → hybrid top8/filter/diversity → một supplemental nếu cần → generate_quiz trong worker → Candidate → độc lập answer checker → explanation auditor → dedup/refill≤3 → verified-only response. Sources/quotes dùng labels của evidence đã chọn, không dùng nguồn ở workspace khác. Nguồn routes/quiz.py:15–25; request_flow.py:93–117; quiz_generator.py:58–338.

No evidence kết thúc abstained trước provider; zero verified với provider/content failure là unavailable; một phần verified vẫn trả questions/counts và generation_error phù hợp. Ba stages đều dùng LLM qua generate_study_json; slot normalization, quote matching, dedup và count bookkeeping là deterministic. Mỗi pass có thể tới ba logical calls, tối đa ba passes; client tối đa ba SDK attempts/logical call, tức upper bound cấu trúc có thể tới27 SDK attempts nếu deadline/quota cho phép. Không đồng nhất refill count với provider retry count.

### 5.4. Roadmap

Frontend create_roadmap → RoadmapRequest422 khi schema/length sai → routes/revision.roadmap_endpoint:11–16 (cả alias /api/revision deprecated) → scope/deadline240s → inventory_for_roadmap:120–131 → curriculum_inventory scoped scroll → filter → catalog → deterministic dependency graph/topo/batching → LLM drafts → deterministic rows/quotes → LLM content review → assembly giữ verified steps, warnings/uncovered_topics.

Roadmap không bắt đầu từ hybrid top-k: inventory quét payloads scope theo trang256 (study_evidence.py:102–138). Catalog không có thì abstain mà không gọi LLM; drafts đều bị loại thì unavailable; partial giữ các bước hợp lệ. Cost phụ thuộc số chunks scope và số batches/topics, không chỉ một retrieval request. LLM không xây graph prerequisites; không có calendar/progress personalization. Source/number-of-topics caps vẫn nguyên.

## 6. Code Changes Inventory (files/functions)

Danh mục dưới đây lấy trực tiếp git diff --name-status 0a0eefa HEAD, không lấy theo lời tự khai. A=thêm, M=sửa. Đây là đủ25 files ngoài handover.

| File | Loại | Thay đổi liên quan |
| --- | --- | --- |
| backend/.env.example | M | Ví dụ RPM/TPM/RPD, không có key thật; không sửa .env. |
| backend/app/api/middleware/observability.py | M | dispatch:14–35 thêm inventory/provider retry/content retry/token metrics. |
| backend/app/core/config.py | M | Settings:23–26 thêm quota fields defaults0/ge0. |
| backend/app/core/telemetry.py | M | StudyMetrics:6–18 thêm token_usage/stage-related counters. |
| backend/app/generation/llm_client.py | M | _response_format_contract, _call_groq, _remaining, _retry_after, generate_answer; §4.3. |
| backend/app/generation/provider_budget.py | A | estimate_tokens, Reservation, ProviderBudget.acquire/finish; §4.4. |
| backend/app/generation/rag_engine.py | M | _coverage_note và generate_study_json TPM-aware source packing/stage propagation. |
| backend/app/generation/revision_generator.py | M | missing_prerequisites tracking/warning:181,194,206–207. |
| backend/app/generation/study_planner.py | M | _CONCEPTS Heap/Space Complexity; build_curriculum logging. |
| backend/app/orchestration/chat_retrieval.py | M | ChatEvidence.missing_facets; _anchors; trace counters; final coverage facets. |
| backend/app/orchestration/intent_router.py | M | Aliases, concept_targets, specificity, _natural_target/_comparison/plan_chat_query. |
| backend/app/orchestration/request_flow.py | M | Empty Chat precheck, supplemental Quiz when primary empty. |
| backend/app/orchestration/study_evidence.py | M | Space Complexity pattern, inventory metrics, _study_concepts/_concept_predicates, Quiz/Roadmap filters. |
| backend/app/schemas/contracts.py | M | QuizRequest.single_topic delegates coherent policy; schema response không đổi. |
| backend/app/schemas/quiz_topics.py | A | Groups/coherent_quiz_topic same-group policy. |
| docs/data_contracts.md | M | Same-group input và truncated_text/fallback contract. |
| frontend/api_client.py | M | Generation message truncated_text. |
| frontend/screens/quiz_ui.py | M | Bỏ punctuation rejection cục bộ theo input policy đã duyệt. |
| tests/integration/test_state2_contracts_api.py | A | 33 cases formats/type/fallback/frontend/topic/API. |
| tests/integration/test_study_quality_api.py | M | Bốn raw Roadmap goals và tám valid Quiz groups với synthetic/mock fixtures. |
| tests/unit/test_generation_fixes.py | M | UI contract test theo Backend policy và raw groups. |
| tests/unit/test_llm_reliability.py | M | Deterministic module clock/approx cho remaining budget. |
| tests/unit/test_state2_backend.py | A | Natural plans, body/scope/TOC, partial complexity, Quiz/Roadmap filters. |
| tests/unit/test_state2_llm.py | A | Deadline boundary/late SDK/HTTP-date/error classes. |
| tests/unit/test_state2_quota.py | A | Quota windows/concurrency/packing/unknown residual. |

115 handover files gồm12 Markdown,12 Python,1 proposal patch,26 JSON,2 XML và62 TXT theo danh mục extensions của commit; nhóm chính: baseline environment/probes, post-fix/intermediate tests, followup baseline comparison/contract/integrity, reliability runs và review preflight. Không dùng proposal patch làm bằng chứng duy nhất implementation; patch thiếu guard bổ sung đã có trong code. Danh sách path đầy đủ: state2-handover/evidence/review/commit_paths.txt và git show --name-status HEAD.

Những thành phần quan trọng **không có diff State2**: quiz_generator.py (ba stages/refill), citations.py, study_sessions.py/main.py/lifecycle routes, retrieval engine/models/configs/chunking, Evaluation datasets/ground truth/results. Việc audit mô tả chúng là để kiểm chứng behavior sau thay đổi callers, không gán công phát triển mới cho commit.

## 7. API Contracts & Compatibility

| Contract | Before → after | Bằng chứng / đánh giá |
| --- | --- | --- |
| Endpoint/response shape | Không đổi /api/chat, /api/quiz, /api/roadmap; /api/revision vẫn deprecated alias | routes chat:11,quiz:15,revision:11–12; contracts.RAGResponse:29–36,QuizResponse:87–90,RoadmapResponse:122–125. |
| generation_error | Thêm giá trị truncated_text trong nullable string; JSON length giữ truncated_json | llm_client:25–29,40–84; docs/data_contracts.md; approved patch. Additive semantic change, consumer dùng enum đóng cần cập nhật. |
| Plain text length | Không phát partial như hoàn chỉnh; extraction từ evidence đã chọn | test_state2_contracts_api:62–80 chứng minh actual answer/citation, không chỉ flag. |
| response_format | Mapping/type/serialization validation → invalid_output trước SDK khi key đã cấu hình | test_state2_contracts_api:44–59. Đây là guard format, không phải validator mọi JSON Schema theo metaschema. |
| Quiz input | Cấm comma/semicolon → cho recognized related groups | contracts:60–69; quiz_topics:24–50; test same/mixed groups. Đây là thay đổi sản phẩm đã duyệt, implementation còn A02. |
| Quiz count/sources | count1–5; generated_count=len verified; correct_index0-based; citation/source1-based | contracts:52–90; quiz_generator:287–338; không đổi. |
| Roadmap input/output | Topic1–150, extra forbid; nguồn/quote/prereq/warnings giữ | contracts:93–125; không thêm fields ngày/thời lượng/cấp độ. |
| Scope/session | Bearer quyết định actual scope; ID không khớp403; legacy chỉ development/test | study_sessions.resolve_scope:130–154; API client._scope:40–43 không gửi IDs khi có token. Không có migration scope. |
| HTTP timeout | Backend request deadlines90/240/240; health công bố; client +10s margin | config:27–33; frontend/api_client:8–9,68–79,103–119; reliability test:137–172. |

Frontend có mapping lỗi generation nhưng chỉ Chat show_study_metadata hiện thông báo extractive rõ. Quiz hiển thị answer/warning cho partial (quiz_ui:31–36), Roadmap hiển thị warnings (revision_ui:28–34). API client trả True khi HTTP ok; callers phải xem mode/count/items/error. Không dùng response.ok để xác nhận Quiz/Roadmap đúng.

Không thấy contract mất session lifecycle trong diff/tests. Tuy vậy RAGResponse.is_safe mặc định True (contracts.py:34) không phải chứng cứ guardrail đã chạy; các route Chat/Quiz/Roadmap không gọi một guardrail engine riêng. Prompt instructions và scope là những lớp đang tồn tại, không đủ để kết luận đã bảo đảm mọi prompt injection/security case. Negative controls G2-04 cần protocol evidence riêng.

## 8. Testing & Evaluation Evidence

### 8.1. Các kiểm tra được chạy mới trong audit

| Kiểm tra | Kết quả | Phạm vi |
| --- | --- | --- |
| Pytest an toàn, no bytecode/cache | **189 passed in9.03s; 0 failures/skips** | Bảy files liệt kê lệnh §14; mocked/deterministic, không live SDK, không mở disk Qdrant. |
| pip check | No broken requirements found | Cùng .venv/state2 interpreter; không cài/update dependencies. |
| Inline probes | Các kết quả A01–A09 tại §10/§14 | Dữ liệu tổng hợp, source thật; provider boundary được mock khi cần; baseline module nạp từ git show trong RAM. |
| Git checks | git diff/index diff rỗng; git diff --check sạch trước tạo report | Không ghi Git; sau audit chỉ thêm report ngoài bốn nhóm untracked cũ. |
| Secret pattern scan | 140 committed State2 paths; 0 hits theo patterns đã kiểm | Groq/OpenAI/GitHub tokens, AWS access IDs, private-key headers; không phải chứng minh toán học không còn mọi loại bí mật. Không in value. |
| Integrity | Ba user files khớp;371/372 protected entries khớp snapshot | Một SQLite runtime khác, chi tiết §8.6. |

Audit không rerun full suite vì nhiều tests sử dụng temporary files, validators/artifact outputs hoặc model/runtime paths; dùng XML/logs đã có và kiểm source để đối chiếu. Không có kết quả full suite mới bị suy diễn từ targeted run. Không tạo test/log files mới do ràng buộc chỉ một report.

### 8.2. Tests lịch sử và phân biệt intermediate/final

| Evidence trong handover | Passed / failed / skipped | Ý nghĩa |
| --- | --- | --- |
| evidence/baseline/new_regressions.txt | 2 /21 /0 | Reproductions mới trước sửa, không phải full baseline. |
| evidence/baseline/reliability_windows.txt |20 /0 /0 | Môi trường mới không tái hiện bốn historic timing failures. |
| evidence/followup/baseline_clean.xml + baseline_clean_full.txt |332 /5 /0;337 total | Source baseline sạch0a0eefa…, cùng Python/dependencies. |
| evidence/followup/post_fix_full.xml + post_fix_full.txt |429 /5 /0;434 total | Full tests/ trên implementation sau phê duyệt. |
| evidence/followup/targeted.txt |255 /0 /0 | Final targeted,196 warnings. |
| evidence/review/targeted_precommit.txt |255 /0 /0 | Precommit repeat,196 warnings,19.16s; không cộng vào unique test count. |
| evidence/followup/reliability/run_1…10.txt |31 /0 /0 mỗi lượt |10/10 runs trên Windows; summary khớp từng log. |
| evidence/post_fix/full_pytest.txt |Collection errors | Root discovery vào runtime dirs không truy cập được; không phải full passing run. |

Intermediate logs còn được giữ: router_initial17 failures; chat13 failures; full_tests6 failures; contracts_initial1 failure; full_tests_final396 passed/5failed trước final followup429. Đây là tiến trình sửa, không thay kết quả cuối bằng chọn log đẹp. Hai XML cuối không có skip/xfail; tăng337→434 là thêm97 collected test cases, không thay mẫu số80 Chat/8 Quiz/4 Roadmap của gates.

Các helper không hoàn toàn tái lập đúng baseline sau commit: probe.py:12–23 dùng git show HEAD khi có --baseline, nên hiện tại sẽ lấy State2 thay vì0a0eefa…; verify_handover.main:20–28 lấy working diff/untracked để tạo source snapshot, nên chạy lại trên checkout đã commit sạch sẽ tạo danh mục source khác snapshot cũ. Audit không chạy hai helper ghi output này; tự đọc fixed-SHA blobs và các artifacts hiện có. Đây là giới hạn của tooling bàn giao, không phải bằng chứng các logs lịch sử bị làm giả.

### 8.3. Năm failures baseline và sau State2

Audit parse hai JUnit: tập failure IDs giống hệt, không added/resolved IDs. Bảng chẩn đoán đối chiếu code/log ở BASELINE_COMPARISON.md và evidence/followup/{baseline_comparison,evaluation_diagnostics,checksum_eol_analysis}.json:

| Failure ID (rút prefix tests.unit.) | Nguyên nhân trong evidence | Phân loại |
| --- | --- | --- |
| test_ac04_completion::test_ac04_validation_6_figures_zero_secrets_and_preserved_stage04_05 | AC04 đủ6 PNG/6SVG và secret/report/link checks; overall false do inherited Stage04/05 integrity | Pre-existing, chưa xử lý. |
| test_consolidation::test_relocation_manifest_and_path_resolution |161/168 artifacts đọc được;7 missing,5 byte-hash mismatches | Pre-existing. |
| test_consolidation::test_exact_5_official_reports_and_readonly_validation |10PNG/10SVG,34 originals,5 official reports/parity có; overall false do relocation/frozen inputs | Pre-existing. |
| test_stage05_visualizations::test_stage04_inputs_and_git_baseline_intact |Historical branch/main assertions, thiếu required artifacts/backups;52/59 Stage04 files;2 frozen chunk hashes khác | Pre-existing; không thể đạt bằng sửa Backend. |
| test_stage05_visualizations::test_all_28_logical_figures_png_svg_and_manifests_valid |28PNG/28SVG và groups/references hợp lệ, input_integrity_ok=false | Pre-existing. |

Checksum analysis đọc-only cho thấy5 relocation+2 chunk mismatches khớp manifest nếu CRLF→LF **trong bộ nhớ**, blob HEAD cũng khớp. Bảy missing artifacts không có trong HEAD. Validator còn khóa feat/final-readiness, main b84f09450f213b03ad57ef8b388f482ee0f0eaa2, Stage04 checkpoint966ecfa415b274680a521cce1a65229d8ac32d40 và5 local backups; baseline hiện0a0eefa…/branch khác. Không được sửa Evaluation bytes/assertions/branch label để làm xanh.

Đây là xác minh “không có failure mới trong suite đã chạy”, không chứng minh “không có regression chức năng”: A01 là counterexample tìm mới bằng probe. G2-09 vẫn không đạt full0 unresolved.

### 8.4. Mock, Qdrant thật và corpus thật

- Router/quota/reliability tests chủ yếu pure functions, fake clocks và Mock SDK; không có Groq tokens.
- test_state2_contracts_api dùng FastAPI thật và SDK length mock, retrieval stub; không có corpus/Qdrant thật.
- test_study_quality_api dùng upload PDF tổng hợp + Qdrant implementation thật ở :memory:, nhưng embedding dimension2/fixed vectors và rerank scorer0,85 được monkeypatch (fixture:144–163). Các output/reviews LLM giả. Không tương đương persistent eval index/embedding/reranker/corpus thật.
- Session/document integration lịch sử dùng tmp paths/in-memory hoặc local registry tạm và fake embeddings. Có giá trị cho lifecycle/scope, không chứng minh corpus benchmark sau sửa.
- probe.py so sánh synthetic evidence matcher/catalog: Quiz1/8→8/8 và Roadmap0/4→4/4. Những mẫu số đó là fixtures matcher/catalog, không phải eight live Quiz full success hoặc four grounded Roadmaps.

### 8.5. Live evidence thật sự có gì

evidence/post_fix/live_smoke_external.json lưu provider response HTTP200/finish_reason stop/model openai/gpt-oss-120b, usage76 prompt+24 completion=100 tokens; headers tại thời điểm đó ghi1000 requests/8000 tokens. Không coi đó là giới hạn hiện hành của mọi tài khoản.

evidence/post_fix/functional_smoke.json/.txt, bounded_functional_smoke.py:1–51 ghi6 calls,4073 tokens, exit0: Chat612; Quiz candidate738/checker827/explanation735; Roadmap draft667/review594. Functional smoke yêu cầu một câu Quiz và một roadmap step, dùng passages tổng hợp đưa vào generators; không thực thi đầy đủ UI→HTTP→persistent corpus như bộ G2. Không lưu raw full answers/questions/items để audit thủ công nội dung; assertions/logs xác minh đường gọi và basic structured checks.

Tổng hai lần có responses:7 calls/4173 tokens. live_smoke.json cũ chỉ có SDK attempt trong sandbox, không nhận response; live_smoke_attempts.md phân biệt điều này. Không cộng attempt thất bại thành paid response/tokens. Không có live benchmark mới trong audit và không khẳng định quota hiện đã hết: thiếu run/eval index và cấu hình quota là blockers quan sát được.

### 8.6. Integrity: bằng chứng lịch sử và hiện trạng khác nhau

evidence/followup/integrity_comparison.json tuyên bố372 protected entries/3 user files unchanged trong lần bàn giao; các before/after snapshots của lần đó khớp. Audit tính lại hiện tại: **371/372 khớp**, riêng:

| Path | SHA-256 snapshot protected_after | SHA-256 đọc tại audit |
| --- | --- | --- |
| data/runtime/qdrant_local/collection/dsa_chunks_v1/storage.sqlite |5b7275e95f734ae2aaa42af2b5f8bc7d0ef28412a73e2423e935cce99548a6ec |bbfbf1de6e6451194d8e9d45ec04e91dfd65f6dca40e585745a3dbb5aef13491 |

Kích thước file đọc:65.249.280 bytes. Audit chỉ đọc bytes để hash, không mở Qdrant local client, không viết database. Không có snapshot riêng tại thời điểm bắt đầu audit để kết luận thời điểm/actor/nguyên nhân thay đổi; SQLite byte drift cũng chưa chứng minh logical corpus thay đổi. Không quy lỗi này cho commit State2 và không khẳng định index hiện nguyên vẹn. Cần owner xác minh provenance nếu muốn đóng G2-10.

Hai paths data/runtime/qdrant_eval và data/runtime/ac04_eval_runtime/qdrant_eval_copy không có; local index khác không được tự coi là bản thay thế benchmark chuẩn. Ba user files hiện khớp before snapshot. Pattern secret scan commit không có hits; không đưa actual .env/key vào báo cáo.

## 9. G2-01–G2-10 Acceptance Matrix

Giữ **nguyên** các ngưỡng người dùng xác nhận, nguồn plan dòng380–391 và diễn giải393–400. Verdict là audit; không thay sign-off QA. Với gate có cả failure đã tái hiện và thiếu live evidence, cột verdict ưu tiên failure, đồng thời ghi blocker.

| Gate | Acceptance criteria gốc | Evidence có | Evidence thiếu / sai khác | Audit verdict |
| --- | --- | --- | --- | --- |
| G2-01 |100% router/target regression tests mới và cũ đạt; query plans before/after |Targeted255 lịch sử,189 audit; aliases/targets và40 plan traces |A06/A07/A09 cho thấy targets sai ngoài fixtures; chưa human review đầy đủ target intents |Partially Verified |
| G2-02 |False abstention **≤4/40 riêng từng config A và B**; QA xác minh answerable subset riêng |Mock natural/partial/negative và filter traces |Không có40 records/config sau sửa, thiếu eval indexes và human answerability review; không đổi mẫu số |Blocked |
| G2-03 |**≥32/40 mỗi config** grounded useful answers; phân biệt LLM/extractive/coverage |Grounded extraction API mock đã xác minh; nhỏ live smoke |Thiếu80 outputs/citations trên corpus và human grounding/usefulness review; A04/A05 làm tăng lo ngại chất lượng |Blocked |
| G2-04 |GiữOOD/unanswerable **8/8**, edge **9/9**, **0 scope leakage**; partial/typo/paraphrase/distractor regression |Scope/session/lifecycle/empty/partial API tests; engine scoped filter |Chưa rerun20 robustness/9 edge theo protocol chuẩn; không suy tất cả negative controls từ mocks |Blocked |
| G2-05 |**0 text length bị nhãn truncated_json**, mock text/JSON/error/deadline đạt; traceQ018 |Format/type/SDK/API/frontend tests; actual extraction; deadline/error cases |Chưa Q018 live trace trên chuẩn index; không có human accepted SHA |Partially Verified |
| G2-06 |Mock **5/5 mọi fixture đủ evidence**; live **≥6/8 full5/5 sạch lỗi**, **≥32/40 verified questions**; ca khác có nguyên nhân |8 mocked HTTP groups×5 slots; pipeline checker/quote/dedup tests; live smoke1 câu |Không có8 live cases,40 reviewed questions, token/call traces tương ứng; mock checks true không chứng minh pedagogical quality |Blocked |
| G2-07 |**0 avoidable429** trong mock quota; live mục tiêu0 avoidable429 và phân loại external429; topic policy có tests rõ |Atomic quota/fake windows/concurrency/deadline tests; hai group decisions đúng |A02 xác nhận mixed-group input lọt; loaded quota0/0/0; chưa live8cases hoặc multi-process coordination |Failed — policy còn lỗ hổng; live phần quota Blocked |
| G2-08 |**4/4** raw Roadmap đúng topic/grounded nếu corpus đủ; **không thiếu chủ đề có evidence mà không báo** |4 raw goals trên synthetic HTTP fixtures; catalog/topo/quote tests |A01/A08 silent coverage loss; A03 prerequisite trái nguồn; chưa4 live corpus outputs/human review |Failed — có counterexamples; bộ4 live Blocked |
| G2-09 |Windows reliability **10/10**; full suite **0 unresolved failures**; pip check sạch |10×31/31 logs; baseline/post-fix XML; pip check audit sạch |5 failures vẫn tồn tại; root collection WinError5; historic4IDs chưa được xác định trên3.11.9 |Failed — reliability subcheck verified, full criterion chưa đạt |
| G2-10 |Không đổi corpus/index/default method ngoài duyệt; API/session lifecycle không mất; không ghi secret |Git phạm vi hẹp,25+115files,legacy/session tests,approved contracts,secret scan0hits,3userhashes |Current SQLite hash khác historic snapshot; lifecycle/corpus production chưa tái xác minh; stale “không commit” trong matrix |Partially Verified — current runtime integrity chưa đóng |

Không tính thresholds bằng synthetic matcher counts hoặc giảm mẫu số để bỏ ca khó. Baseline ground truth chưa được human-validated theo plan; cần rubric cho changed abstention/remaining abstention/negative controls/Quiz/Roadmap, không tự sửa nhãn để giảm false abstention.

## 10. Confirmed Bugs, Risks & Technical Debt

P0 = mất dữ liệu/rò dữ liệu hoặc failure hệ thống nghiêm trọng có bằng chứng; P1 = sai chức năng/grounding/coverage/policy cần giải quyết trước đóng gate; P2 = lỗi biên hoặc giới hạn thiết kế/tính vận hành. Không có bằng chứng đủ để gán P0 trong phạm vi audit.

### A01 — Short Tree mất Heap và không báo thiếu

**P1 — Confirmed defect; regression được đối chiếu baseline.** Input topic Tree; passage section Heap: “A heap is a complete binary tree with the parent key larger than its children.” Baseline catalog có Heap và Binary Tree; HEAD chỉ Tree Fundamentals. Dùng real build/assembly và mock draft/review hợp lệ: items chỉ Tree Fundamentals, warnings=[], uncovered_topics=[].

Root cause: _CONCEPTS mới nhận Heap (study_planner.py:16) khiến heading Heap phải qua matches(title) ở _titles:92; exact-family Tree trong study_evidence.py:312–328 vẫn thiếu Heap, ưu tiên trước concept matcher có Heap:292. First concept của câu là Heap cũng bị loại ở _titles:96–98 rồi fallback generic Tree:99. Không có registry requested concepts so với actual catalog để báo mất topic. Đây là khác biệt thực sự so với baseline; regression test hiện có: test_state2_backend.py:56–60 chỉ dùng raw goal nêu Heap rõ nên không bắt được short Tree.

### A02 — Quiz policy bỏ lọt nhóm không liên quan và connector rỗng

**P1 — Confirmed defect trong thực thi policy đã duyệt; không khẳng định mọi cú pháp này mới xuất hiện ở State2.** QuizRequest(Tree or Graph) hợp lệ; quiz_topic_filter chấp nhận cả Tree-only và Graph-only passages. Tree / Graph / Sorting cũng hợp lệ; Tree & và Tree and hợp lệ. Hai ca đã thống nhất Tree, BST & AVL được nhận và Tree, Graph, Sorting bị từ chối đều đúng.

Root cause: quiz_topics._JOIN:21 không chứa or/slash; early return True:30–31 bỏ qua concept-family check. _CONNECTORS có or:19, nên _study_concepts(strict=True) vẫn trích cả Tree/Graph và predicate OR ở study_evidence:267/273–309 cho evidence. Empty checks chỉ split comma/semicolon:32–34; conjunction rỗng không bị phát hiện. Test_state2_contracts_api:83–107 chưa có những variants này. Chính sách giữ nguyên; không sửa code trong audit.

### A03 — Phủ định bị biến thành prerequisite khẳng định

**P1 — Confirmed defect; dependency inference có trước State2, chưa được xử lý.** Catalog T1=BFS, T2=Đệ quy; source BFS: “BFS uses a queue to visit vertices and does not require recursion.” curriculum_dependencies trả T1:[T2], trái câu nguồn.

_DEPENDENCY (study_planner.py:36–39) match require mà không xét does not. references/explicit/direct:166–179 thêm cạnh; cycle guard chỉ ngăn cycle, không kiểm entailment. revision_generator._review_drafts:117–150 không thấy graph; assembly:193–196 gắn cạnh sau review. Warning mới chỉ phát hiện prerequisite chưa xuất hiện, không phát hiện cạnh sai ngữ nghĩa khi cả hai có mặt.

### A04 — Chat Binary Search nhận evidence chỉ nói BST

**P1 — Confirmed defect; lexical acceptance path tồn tại trước State2.** Query Binary Search; duy nhất hit score0,99: “A binary search tree stores ordered keys in nodes with left and right child pointers.” retrieve_chat_evidence nhận1passage, covered Binary Search:[1], reason=None.

chat_retrieval._contains/_anchors/_confirmed:38–87 chấp nhận substring alias binary search bên trong binary search tree cùng FACT/score. Quiz filter đã có phân biệt chuyên biệt _BINARY_SEARCH và longest-span (study_evidence:202–203,288–309), Chat chưa dùng cùng cơ chế. Đây là nguy cơ grounded-wrong-topic dù citations có nguồn thật; không phải chứng cứ provider đã tự bịa một đáp án cụ thể.

### A05 — Citation không hợp lệ còn hiển thị khi có ít nhất một citation đúng

**P1 — Confirmed defect; có trước State2.** Mock model text “BFS uses a queue [1]. Extra unsupported citation [99].” với một passage; build_chat_response giữ generation_mode=llm, answer còn [99], citations chỉ label1.

citations.cited_labels:13–17 chỉ trả các số trong range, không báo invalid labels. rag_engine.build_chat_response:131–147 coi có valid labels là đủ cho nhánh thường; không scrub hoặc reject toàn answer nếu thêm99. Điều này không chứng minh nội dung câu đầu sai; nó chứng minh citation fidelity chưa được bảo đảm cho toàn prose.

### A06 — Complexity facet vẫn thành target hoặc làm mất algorithm

**P1 — Confirmed defect; representation thay đổi nhưng baseline cũng chưa xử lý tốt những câu này.** Explain space complexity of BFS → targets=[Complexity], complexity=False. Compare BFS and DFS and their time complexity → targets=[BFS,DFS,Complexity], complexity=True.

plan_chat_query:202–221 loại Complexity ở biến concepts bên ngoài, nhưng _natural_target:145–158 có thể lại chọn prefix Space Complexity; _comparison:161–186 tự parse trước đó giữ Complexity như concept entity. Baseline tương ứng chọn nguyên “space complexity of BFS” và “their time complexity”, không phải before đúng. Test explanation “Explain BFS and DFS…” hiện đạt không chứng minh mọi facet/comparison syntax đều đúng.

### A07 — Accent folding nhận “đó thì” thành Graph

**P2 — Confirmed defect; mới so với baseline trên cùng query Unicode.** “Còn thuật toán đó thì sao?” → Graph tại HEAD, baseline giữ nguyên unknown phrase. match_text:100–104 bỏ dấu làm đó thì và đồ thị cùng do thi; concept_targets:110–130 dò toàn câu, alias Graph ở _ALIASES:12. Không cần có lịch sử để chứng minh đây là nhận nhầm một phrase không nói Graph. Chưa lượng hóa tần suất trên hội thoại thật.

### A08 — Nhiều concepts trong một câu chỉ lấy concept đầu

**P2 — Confirmed defect; logic next() kế thừa baseline.** Topic Review Binary Tree and Heap; text “A binary tree has at most two children per node, while a heap is a complete binary tree with heap order.” → catalog chỉ Binary Tree. _titles:95–98 dùng next(_concept_mentions(sentence)), không duyệt các mention còn lại; uncovered_topics của generator chỉ biết catalog entries, không biết Heap chưa vào catalog. Test multi-concept hiện có không bao phủ mọi bố trí trong một câu. Kết hợp A01 gây mất coverage im lặng.

### A09 — Alias chứa and bị comparison splitter phá

**P2 — Confirmed defect; tái hiện cả baseline và HEAD.** Compare Divide and Conquer and Dynamic Programming → Divide, Conquer, Dynamic Programming. _comparison:169–185 split conjunction trước khi bảo vệ span alias đầy đủ; alias Divide and Conquer mới trong _ALIASES không khắc phục splitter kế thừa. Mất đơn vị khái niệm, có thể dùng hết search slots hoặc báo missing sai.

### Các giới hạn và blockers khác

| ID | Severity / phân loại | Bằng chứng và tác động |
| --- | --- | --- |
| A10 |P2 / Design limitation |Không có conversation history Backend: contracts.ChatRequest39–46, Frontend api_client86–92; UI history chỉ local. Follow-up thiếu target cần context không được giải quyết. |
| A11 |P1 / Environment/configuration blocker |Loaded GROQ RPM/TPM/RPD đều0; ProviderBudget.acquire:44–45 trả None khi không có limits. Có code limiter không có nghĩa đang hạn chế429 trong deployment. |
| A12 |P1 / Design limitation theo deployment |ProviderBudget.buckets/lock là process-local:35–39,84; multi-worker hoặc tool khác dùng cùng key không chia sẻ reservations; restart mất ledger. Chưa test quota liên process. |
| A13 |P1 / Environment/infrastructure blocker |5 Evaluation failures, missing historical artifacts/backups và root temp ACL; evidence §8.3. Không phải regression mới được thấy trong JUnit, vẫn chặn full gate. |
| A14 |P1 / Environment/integrity blocker |SQLite hash khác protected_after, chưa rõ lúc nào/tại sao; §8.6. Không đủ evidence để quy actor hoặc logical-data corruption. |
| A15 |P2 / Design limitation |abandon_on_cancel=True ở request_flow:42–45 không stop worker/SDK; concurrent abandoned work có thể giữ resources/quota. Không tái hiện leak thread kéo dài trong audit. |
| A16 |P2 / Design limitation |Chat chỉ kiểm labels/coverage, confidence_score là heuristic trong rag_engine:27–41; không semantic entailment verification. Không được đọc confidence như xác suất đúng. |
| A17 |P2 / Confirmed tooling defect và documentation debt |probe.py --baseline dùng HEAD thay vì fixed baseline; verify_handover.main snapshot theo working diff nên không tái tạo25source files trên clean committed tree (§8.2). ACCEPTANCE_MATRIX G2-10 còn “không stage/commit”; KNOWN_LIMITATIONS có đoạn follow-up trùng. Historical snapshots không phải current attestations. |
| A18 |P2 / Hypothesis requiring tests |Hard FACT/alias/≥7-word gate có thể loại paraphrase/chunks công thức hợp lệ; extraction có thể đủ source nhưng chưa hữu ích. Chưa có reviewed corpus để định lượng; không gán thêm false-abstention count. |

Không có bằng chứng scope leak production từ các probes ở đây. Không vì chưa thấy leak mà kết luận mọi security case đã đạt; không thử prompt injection live hoặc sửa guardrails.

## 11. Performance, Latency, Token & Provider Limitations

Không có benchmark latency State2 trên cùng corpus/config/hardware đủ để kết luận tăng tốc. Những thời gian9,03s/23,02s là test durations, không phải p50/p95 người dùng.

| Thành phần | Cơ chế / giới hạn có thật | Hàm / nguồn |
| --- | --- | --- |
| Chat retrieval |≤4 normalized logical searches, sequential; mỗi lần có thể rerank→RRF fallback |intent_router:6,189–191; chat_retrieval:118–156; request_flow:160–189 |
| Quiz retrieval |Top8, một supplemental khi thin/empty; không đổi candidate pool engine mặc định |request_flow:100–113; hybrid_search:346–370 |
| Roadmap inventory |Scoped scroll hết payloads, page256; catalog dedup giữ2sources/topic và700chars/passsage |study_evidence:102–138; study_planner:118–128 |
| Quiz generation |3 stages/pass,≤3passes; completion draft1000+425×pending, checker1800; evidence6500chars/max950 |quiz_generator:24–26,133–148,225–245,297–304 |
| Roadmap generation |Default20topics/14000source budget; draft+review mỗi batch; invalid/truncated rows có thể retry từng item |study_planner:194–205; revision_generator:37–89,117–150 |
| LLM deadlines |Task30/90/40/45s; HTTP90/240/240s; max3attempts; Retry-After>5 không ngủ lâu |config:27–33; llm_client:150–218 |
| Provider budgets |Request estimate gồm prompt/schema/completion; quota wait dùng deadline HTTP; actualusage reconcile |provider_budget:20–81; llm_client:155–199 |
| Cấu hình hiện |RPM/TPM/RPD=0/0/0 → pacing tắt; không tự lấy provider headers để cập nhật limits |Settings23–26; acquire44–45; audit config snapshot |

UTF-8 estimate bảo thủ có thể làm từ chối/giảm context sớm hơn actual-token accounting; packing giữ schema/labels nhưng có thể cắt mất đoạn quan trọng nằm cuối source. Không có đánh giá grounded recall trước/sau packing trên corpus thật. Completion budget không giảm tự động theo quota; request có schema/instructions/completion tự vượt budget thì bị rate_limit trước SDK thay vì chia Quiz thành batch phù hợp.

RPD là rolling24h, không khẳng định trùng cơ chế reset của provider; timestamps minute được giữ tới finish cho thận trọng. Response usage giúp reconcile nhưng actual limits/server consumption bên ngoài process không được phản ánh đầy đủ. Local admission rejection rate_limit và upstream429 dùng cùng public code; cần telemetry phân biệt khi review “avoidable429”, không đếm mọi public rate_limit thành HTTP429 provider.

Session sweeper main._sweep_sessions:20–29 định kỳ cleanup; cancellation và inventory/model work vẫn có thể tiếp tục trong thread. Các giới hạn này ảnh hưởng latency/capacity nhưng audit không đo memory, worker saturation hoặc p95 nên không kết luận đã tối ưu hay bị memory leak.

## 12. Completed vs Pending Work

| Đã kiểm chứng hoàn thành ở phạm vi hẹp | Còn chưa hoàn thành/nghiệm thu |
| --- | --- |
| Branch/commit State2 xác định rõ; diff không chạm retrieval/chunking/config Evaluation mặc định |Không chứng minh runtime SQLite hiện bằng snapshot; hai eval index thiếu |
| Text/JSON truncation theo format; bad format type chặn an toàn; grounded extractive fallback qua API mock và Frontend mapping |Q018 live trace/corpus chuẩn và QA review |
| Alias/concept matching, trace counters, partial complexity và empty precheck đã có tests |Router A06/A07/A09; false abstention/grounded success40×2 chưa đo lại |
| Same-family Tree/BST/AVL accepted; mixed comma Tree/Graph/Sorting rejected |Policy connector bypass A02 |
| Shared admission atomic trong một process, quota fake tests và TPM-aware source packing |Loaded quotas0, live quota evidence và phân phối nhiều process; Quiz batching theo quota chưa thấy triển khai |
| Ba stages Quiz không bị gỡ; rejected candidates không được fill số;8 mock groups đủ5slots |8 live cases/40câu quality review; full success≥6/8 và verified≥32/40 chưa xác minh |
| Bốn raw Roadmap goals match synthetic inventory/catalog; nguồn/prereq-ID order tests có |ShortTree/Heap, same-sentence coverage, negated prerequisite;4live grounded roadmaps |
| Fake-clock change, boundary tests, historical Windows10×31 và pip check |Historic4IDs chưa tái hiện đúng môi trường; full5failures/root ACL chưa giải quyết |
| Ba user files còn nguyên; commit secret-pattern scan không thấy token/private-key patterns |Không có human QA Accepted SHA hoặc chữ ký gate |

Đây là danh mục trạng thái còn thiếu của State2, **không phải implementation plan cho Final/State3–8**. Không áp dụng papers, thay retrieval strategy, thay model/chunking/pool/top-k, sửa ground truth hoặc đề xuất hạ gate.

## 13. Final Audit Verdict

**Không đủ bằng chứng để gọi State2 hoàn tất nghiệm thu.** Có implementation đáng kể và automated regression evidence tốt cho nhiều nhánh; S2.3 đặc biệt đã đáp ứng đúng quyết định contract và có fallback được kiểm chứng thực tế qua mocked API. Nhưng các counterexamples A01–A09 bác bỏ kết luận bao quát “coverage/validation/grounding đã hoàn chỉnh”, và năm failure full suite chưa giải quyết vẫn trái G2-09.

Tách bốn trạng thái:

1. **Code implementation:** một phần đã hoàn chỉnh; các phần còn lại Partially Implemented theo §4.
2. **Automated tests:** targeted đã đạt trong phạm vi chạy; full tests/ còn5failures; probes mới tìm thêm functional defects.
3. **Live validation:** chỉ có smoke nhỏ lịch sử; gates corpus/live chưa đủ evidence.
4. **Human QA:** chưa có approval; audit không thay chữ ký người nghiệm thu.

Không hạ thresholds, không đổi mẫu số hoặc dữ liệu để đóng gates. G2-07/G2-08 có functional counterexamples; G2-09 không đạt full criterion; G2-02/G2-03/G2-04/G2-06 và các phần live khác đang thiếu chuẩn index/protocol outputs/review. G2-10 chỉ xác minh được commit scope và nhiều integrity checks, chưa đóng current runtime drift. **Giữ trạng thái chưa chuyển State3.**

## 14. Appendix: Git, Commands, Probes & Evidence

### 14.1. Git và bảo toàn workspace

Các lệnh chỉ đọc đã sử dụng:

~~~powershell
git branch --show-current
git rev-parse HEAD main origin/main origin/fix/state-2-backend
git status -sb
git log --format="%H %ad %s" --date=iso-strict -3
git diff --stat
git diff --cached --stat
git diff --check
git diff --name-status 0a0eefa3a721fd0ca7b48f58d0644244f6a96bb5 HEAD
git diff 0a0eefa HEAD -- backend/app/retrieval backend/app/document_processing configs evaluation data
git show 0a0eefa:backend/app/orchestration/intent_router.py
git show 0a0eefa:backend/app/generation/study_planner.py
~~~

Không fetch/checkout/reset/stage/commit/push/merge. Report được thêm mới; source/tests/configs/docs cũ không có working-tree diff, index rỗng. Không chạy scripts có thao tác ghi như verify_handover.py, prepare_review_commit.py, update_followup_docs.py, evaluation exports hoặc live benchmark.

### 14.2. Lệnh test audit đã chạy

~~~powershell
$env:PYTHONDONTWRITEBYTECODE='1'
$env:PYTHONUTF8='1'
.venv/state2/Scripts/python.exe -B -m pytest -p no:cacheprovider tests/unit/test_chat_retrieval.py tests/unit/test_state2_backend.py tests/unit/test_state2_llm.py tests/unit/test_state2_quota.py tests/unit/test_study_quality.py tests/unit/test_llm_reliability.py tests/integration/test_state2_contracts_api.py -q --tb=short
.venv/state2/Scripts/python.exe -B -m pip check
~~~

Kết quả ghi trực tiếp trong tool output của audit:189passed in9.03s; pip check sạch. Không tạo JUnit/log artifact mới. Full-suite counts trong báo cáo đọc từ hai XML handover, không trình bày như một run mới.

### 14.3. Reproducer tối giản cho các phát hiện mới

Các snippets dưới đây mô tả đúng probes đã thực thi trong RAM; để tái lập độc lập, đặt backend vào PYTHONPATH. Không lưu chúng thành tests hoặc sửa code trong audit. Với tiếng Việt qua PowerShell stdin, probes xác nhận dùng Unicode escapes để tránh encoding làm biến ký tự thành “?”. Những kết quả Unicode từ lần thử encoding lỗi bị loại, không dùng làm evidence.

~~~python
from app.orchestration.intent_router import plan_chat_query
from app.generation.study_planner import build_curriculum, Topic, curriculum_dependencies
from app.schemas.contracts import QuizRequest

# A01: HEAD -> ["Tree Fundamentals"].
hit = {
    "filename": "heap.pdf", "page": 1, "section": "Heap",
    "text": "A heap is a complete binary tree with the parent key larger than its children."
}
print([t.title for t in build_curriculum([hit], "Tree")[0]])
# Same fixture against baseline modules loaded from git show:
# ["Heap", "Binary Tree"].

# A08: -> ["Binary Tree"], absent Heap.
text = ("A binary tree has at most two children per node, while a heap is a "
        "complete binary tree with heap order.")
print([t.title for t in build_curriculum(
    [{"filename": "mixed.pdf", "page": 1, "text": text}],
    "Review Binary Tree and Heap"
)[0]])

# A03: -> {"T1": ["T2"], "T2": []}.
catalog = [Topic("T1", "BFS", (1,)), Topic("T2", "\u0110\u1ec7 quy", (2,))]
passages = [
    {"text": "BFS uses a queue to visit vertices and does not require recursion."},
    {"text": "Recursion is a process where a function calls itself."},
]
print(curriculum_dependencies(catalog, passages))

# A02: valid despite unrelated groups; filter also accepts either family's body.
QuizRequest(topic="Tree or Graph")
QuizRequest(topic="Tree / Graph / Sorting")
QuizRequest(topic="Tree &")

# A06 / A09:
for query in [
    "Explain space complexity of BFS",
    "Compare BFS and DFS and their time complexity",
    "Compare Divide and Conquer and Dynamic Programming",
]:
    p = plan_chat_query(query)
    print([t.name for t in p.targets], p.complexity)
# ["Complexity"], False
# ["BFS", "DFS", "Complexity"], True
# ["Divide", "Conquer", "Dynamic Programming"], False

# A07: Unicode-correct current Graph; baseline unknown.
print([t.name for t in plan_chat_query(
    "C\u00f2n thu\u1eadt to\u00e1n \u0111\u00f3 th\u00ec sao?"
).targets])
~~~

Baseline comparison không checkout: lấy source bằng git show, exec vào ModuleType trong bộ nhớ, đăng ký sys.modules để dataclasses/import hoạt động, rồi restore module bindings. A01 so sánh cùng ba modules router/study_evidence/planner; A07 so sánh cùng query với exact baseline router. Không import provider để gọi live.

~~~python
# A04: real evidence filtering, one fake retrieval boundary.
import asyncio
from app.orchestration.chat_retrieval import retrieve_chat_evidence
async def retrieve(_):
    return [{
        "filename": "bst.pdf", "page": 1, "score": .99,
        "text": ("A binary search tree stores ordered keys in nodes "
                 "with left and right child pointers.")
    }], "hybrid_rerank"
ctx = asyncio.run(retrieve_chat_evidence(
    plan_chat_query("Binary Search"), retrieve, "alice", "uploads"))
# len(ctx.passages) == 1; ctx.covered == {"Binary Search": (1,)}

# A05: real Chat assembly with only text-generation boundary mocked.
from unittest.mock import patch
from app.generation import rag_engine
ev = [{"filename": "bfs.pdf", "page": 1, "score": .99,
       "text": "BFS uses a queue to visit vertices layer by layer."}]
with patch.object(rag_engine, "generate_answer",
                  return_value="BFS uses a queue [1]. Extra unsupported citation [99]."):
    result = rag_engine.build_chat_response("BFS", ev)
# mode llm; answer still [99]; citations labels [1].
~~~

Heap assembly probe giữ build_curriculum/graph/assembly thật nhưng mock _draft_batch và _review_drafts để cung cấp validated rows theo catalog. Kết quả warnings=[], uncovered_topics=[] chứng minh thiếu topic không bị assembly phát hiện; không chứng minh LLM thật sẽ viết nội dung nào.

### 14.4. Evidence index

| Nguồn | Dùng để xác minh |
| --- | --- |
| docs/plans/STATE_2_BACKEND_FIXING.md:185–369,380–400 |Scope sáu tasks, thresholds, quy tắc không đổi denominator |
| evaluation/reports/01_environment.md:29,49–62 |Python baseline, historic timing limitations |
| evaluation/reports/02_chunking_indexing.md:27–68 |Chunking/index baseline và giới hạn; không sửa trong State2 |
| evaluation/reports/03_dataset_ground_truth.md:41–65 |Ground-truth baseline/validity; không thay nhãn |
| evaluation/reports/04_system_evaluation.md:57–90 |AC04 calls/tokens,33/40 mỗi config,Quiz15câu,Roadmap0/4 |
| evaluation/reports/05_final_evaluation.md:38–72 |Tổng hợp State1 và threats; không phải nghiệm thu State2 |
| state2-handover/BASELINE.md; evidence/baseline/environment.json,main_vs_plan.txt,router.json,new_regressions.txt |Before source/environment/reproduction |
| state2-handover/FIX_REGISTER.md; SUMMARY.md; API_CONTRACT_CHANGES.md; ARCHITECTURE.md |Các tuyên bố được đối chiếu với source, không tự thân đủ proof |
| state2-handover/BASELINE_COMPARISON.md; evidence/followup/baseline_clean.xml,post_fix_full.xml,baseline_comparison.json |Counts và exact failure IDs hai trees |
| evidence/followup/evaluation_diagnostics.json,checksum_eol_analysis.json |Missing artifacts/branch locks/CRLF causes |
| evidence/followup/contracts_verified.txt,fallback_response.json,targeted.txt |Approved truncation/topic tests và actual extraction response |
| evidence/followup/reliability/summary.json,run_1.txt…run_10.txt |Final10Windows runs×31tests |
| evidence/post_fix/live_smoke_external.json,functional_smoke.json,functional_smoke.txt,live_smoke_attempts.md |Provider response counts/actual usage và giới hạn smoke |
| evidence/integrity/before.json,after.json; evidence/followup/protected_after.json,integrity_comparison.json,user_files_before.json,user_files_after.json |Integrity lịch sử so với hash audit hiện tại |
| evidence/review/commit_paths.txt,commit_preflight.json,targeted_precommit.txt; COMMIT_SCOPE.md |Scope140files,precommit evidence,3exclusions |
| state2-handover/ACCEPTANCE_MATRIX.md; KNOWN_LIMITATIONS.md; STATE3_HANDOVER.md |QA chưa ký,blocked gates và giới hạn được khai báo |

Các paths evidence/ trong bảng vẫn có prefix state2-handover/ theo quy ước §2.3. Không tạo thêm log/probe/dataset ngoài báo cáo. Audit không sửa source code, tests, configs, Evaluation artifacts, runtime hoặc tài liệu có sẵn; không thực hiện Git write operations.
