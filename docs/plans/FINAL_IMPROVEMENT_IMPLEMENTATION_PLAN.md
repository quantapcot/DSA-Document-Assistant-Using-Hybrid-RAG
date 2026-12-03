# FINAL IMPROVEMENT IMPLEMENTATION PLAN

**Dự án:** Intelligent Document Workspace — DSA Document Assistant Using Hybrid RAG  
**Giai đoạn:** Final (không còn MVP)  
**Ngày lập:** 02/12/2026  
**Loại tài liệu:** Kế hoạch kỹ thuật để Codex triển khai, kiểm thử và bàn giao  
**Phạm vi:** Chat RAG, Quiz Generation, Learning Roadmap → Study Topics; các phụ thuộc về Evaluation và Groq  
**Branch làm việc được yêu cầu:** `fix/state-2-backend`  
**State 2 baseline tham chiếu:** `23748c5d2a8d95ecbaa2ad5be6cdfa61d31d4b0b`

> **Cơ sở:** `STATE_2_BACKEND_TECHNICAL_AUDIT.md` (02/12/2026), đặc biệt §§4–5, 8–11 và các phát hiện A01–A18 (§10). Những kết quả trong audit là **hiện trạng đã ghi nhận**, không phải kết quả được cam kết sau khi triển khai. Khi chạy, Codex phải xác minh Git HEAD, mã nguồn và file hiện có; không giả định repository vẫn đứng tại SHA nói trên.

---

## 0. Mục tiêu, nguyên tắc và ranh giới

### 0.1. Mục tiêu sản phẩm Final

| Chức năng | Trạng thái cần đạt | Nguyên tắc dữ liệu |
|---|---|---|
| **Chat RAG** | Hiểu câu hỏi tự nhiên Việt/Anh, paraphrase, câu hỏi dài và follow-up nhiều lượt; giảm **false abstention** | Trả lời **chỉ dựa trên evidence của tài liệu thuộc đúng scope**, citation hợp lệ; thiếu căn cứ thì từ chối hoặc trả lời phần được chứng minh |
| **Quiz** | Tạo câu hỏi DSA đa dạng, có vận dụng, không phải chỉ diễn đạt lại slide; xác minh đáp án và giải thích | **Concept từ tài liệu**, ví dụ/tình huống có thể sáng tạo; kiến thức nền, lời giải và nguồn phải được kiểm chứng độc lập |
| **Study Topics** *(thay mục tiêu Learning Roadmap trên UI Final)* | Tự động liệt kê **những kiến thức thực sự được giảng dạy** trong các file đã upload; không bắt buộc thứ tự học | Phát hiện từ heading + nội dung chunks + metadata, đối chiếu evidence, có file/trang; **không phỏng đoán prerequisite** |
| **Cross-cutting** | Quản lý rate limit 8K TPM, chi phí token, stability và reproducible Evaluation | Không sửa ground truth, thresholds hoặc benchmark cũ để hợp thức hóa kết quả |

**Không thuộc phạm vi:** fine-tuning/train LLM, đổi Groq provider/model mặc định, thay toàn bộ Qdrant/RRF/reranker, tạo chương trình học tự động có ngày/giờ, dùng kiến thức ngoài file để bổ sung câu trả lời Chat, hoặc triển khai đầy đủ thuật toán nghiên cứu nếu một biến thể nhẹ đã phù hợp.

### 0.2. Quy tắc bắt buộc cho Codex

1. **Đọc audit và paper trước khi code.** Đối chiếu từng phát hiện với code HEAD; ghi rõ đâu là defect xác nhận, giới hạn thiết kế, giả thuyết cần benchmark, hoặc blocker môi trường.
2. **Làm trên branch `fix/state-2-backend`.** Trước khi thay đổi: `git status -sb`, `git rev-parse HEAD`, kiểm tra untracked/modified. Không reset, force-push, merge vào `main` hoặc xóa dữ liệu người dùng. Nếu HEAD khác baseline, ghi rõ và đối chiếu diff để không ghi đè code mới.
3. **Chia implementation thành các đợt có tests**, không viết lại cả ba chức năng trong một commit khó review. Bảo toàn API đang dùng hoặc có lớp tương thích và migration rõ ràng.
4. **Không tự báo PASS** cho G2 gates hoặc Final gates dựa vào mock/synthetic-only. Live, human review, runtime integrity là các loại bằng chứng riêng.
5. **Không chạy Groq hàng loạt** khi chưa dự toán quota. Không in key/token/PII trong log, artifact, commit hoặc report.
6. Nếu giải pháp dựa trên paper chỉ lấy *ý tưởng* mà không tái lập thuật toán gốc, **ghi rõ là adaptation**, không ghi là “đã implement nguyên paper”.
7. Giữ cách đo và dữ liệu State 2; Final có thêm bộ acceptance criteria độc lập do yêu cầu Study Topics đã thay đổi.

---

## 1. Research package — Paper → mục tiêu triển khai

**Vị trí người dùng dự kiến đã lưu:** `docs/papers/final/`. Tên file dưới đây là tên quy ước; Codex phải liệt kê file thực tế và map theo **nội dung** nếu tên khác. Nếu file thiếu/không đọc được, báo trong report, không suy diễn phương pháp từ tiêu đề.

| ID | Paper / link chính thức | Áp dụng chủ yếu | Phạm vi áp dụng phù hợp |
|---|---|---|---|
| **P01** | **Query Rewriting in Retrieval-Augmented Large Language Models**, EMNLP 2023 — https://aclanthology.org/2023.emnlp-main.322/ | Chat | Ý tưởng **Rewrite–Retrieve–Read**; chỉ rewrite follow-up/underspecified query; không yêu cầu train rewriter bằng RL |
| **P02** | **RAGChecker: A Fine-grained Framework for Diagnosing Retrieval-Augmented Generation**, NeurIPS 2024 — https://proceedings.neurips.cc/paper_files/paper/2024/hash/27245589131d17368cccdfa990cbf16e-Abstract.html | Chat + Evaluation | Đánh giá và chẩn đoán theo claims/evidence; **adapter offline**; không đưa bộ checker vào hot path Chat |
| **P03** | **ConQuer: A Framework for Concept-Based Quiz Generation**, NAACL SRW 2025 — https://aclanthology.org/2025.naacl-srw.9/ | Quiz | Concept-based generation, coverage và evaluation theo chiều sư phạm; không mặc định tái lập toàn framework/external knowledge |
| **P04** | **Planning First, Question Second: An LLM-Guided Method for Controllable Question Generation**, Findings of ACL 2024 — https://aclanthology.org/2024.findings-acl.280/ | Quiz | **Question blueprint/answer plan** trước khi sinh câu hỏi; thử cấu trúc JSON deterministic để hạn chế thêm lượt LLM |
| **P05** | **Automatic concept extraction for learning domain modeling: A weakly supervised approach using contextualized word embeddings**, BEA 2025 — https://aclanthology.org/2025.bea-1.13/ | Study Topics + Quiz shared concepts | Tham khảo concept mining bằng embeddings/weak supervision; ưu tiên **rules + headings + semantic candidate discovery** trước khi nghĩ đến training |

**Tài liệu bổ sung:** Nếu có `02_RAGChecker_Supplemental.zip`, chỉ dùng để xem `checking.py`, `rag_eval.py`, inputs/outputs và tái lập logic đánh giá; cân nhắc thư viện chính thức https://github.com/amazon-science/RAGChecker. Không copy toàn bộ code, requirements hoặc benchmark vào production. Kiểm tra license/provenance và lệnh có khả năng log API key trước khi dùng.

**Research deliverable**: `docs/research/FINAL_PAPER_TO_CODE_MAPPING.md` với mỗi paper: nguyên lý thực tế, assumptions, phần thích ứng, modules, rủi ro và cách đo. Không trộn hiệu quả trong bài báo với hiệu quả chưa đo trên corpus DSA.

---

## 2. Phân loại công việc theo audit và ưu tiên

**Lưu ý:** Chỉ số Axx dưới đây là ID phát hiện trong `STATE_2_BACKEND_TECHNICAL_AUDIT.md` §10, không phải tên task mới.

| ID | Nhóm | Mức ưu tiên | Hiện trạng audit | Kết quả mong muốn |
|---|---|---|---|---|
| **F00** | Baseline & QA | P0 | 429 pass/5 fail full suite trong handover; 189 pass targeted tại audit; G2 chưa nghiệm thu; eval indexes thiếu | Giữ baseline, xác minh tests/repro và tách blockers lịch sử khỏi regressions |
| **F01** | Chat Router | P0 | **A06** complexity target sai; **A07** “đó thì” bị nhận Graph; **A09** tách `Divide and Conquer` | Correct topic, facet và intent cho câu tự nhiên |
| **F02** | Chat Evidence | P0 | **A04** nhầm Binary Search/BST; **A05** cho phép citation `[99]`; **A18** nghi ngờ lexical hard gate | Đúng topic, không citation giả, giảm false abstention mà không tăng hallucination |
| **F03** | Chat Conversation | P0 | **A10** Backend không nhận history | Follow-up nhiều lượt dùng context đúng scope |
| **F04** | Quiz Topic Gate | P0 | **A02** nhận `Tree or Graph`, `Tree / Graph`, `Tree &` | Reject nhóm không liên quan/connector rỗng; giữ nhóm cùng họ hợp lệ |
| **F05** | Quiz Quality | P0 | Live từng tạo thiếu câu; không có benchmark 8×5/human review; pipeline 3 stage kế thừa trước State 2 | Concept-grounded + planned questions + verified output, đa dạng và đúng đáp án |
| **F06** | Study Topics | P0 | **A01**, **A08** mất Heap và concept trong một câu; Roadmap cũ có graph prerequisite sai **A03** | Inventory bao phủ các concepts được dạy, nguồn hợp lệ, không cần prerequisite |
| **F07** | Provider Quota | P0 | **A11** quota loaded 0/0/0; **A12** chỉ ledger một process; 8K TPM đã gây 429 | Pacing/admission phù hợp môi trường, phân loại provider vs local limit, tránh retry vô ích |
| **F08** | Evaluation & Delivery | P0 | G2-02/03/04/06 và live bị block; **A13–A14** eval artifacts & SQLite checksum | Final benchmark/tables/human QA, không giả lập nghiệm thu |
| **F09** | Perf/optional research | P1 | Nhiều stage lặp context, không đo tokens/verified question | Evidence selection theo stage; compression chỉ khi A/B chứng minh có lợi |

**Vấn đề A03:** Vì UI Final bỏ prerequisite, **không đầu tư tiếp inference graph làm thành phần chính**. Nhưng nếu `/api/roadmap` vẫn hoạt động, phải sửa/guard lỗi phủ định hoặc đánh dấu API cũ là legacy rõ ràng để không tiếp tục trả prerequisite sai. Không được âm thầm ẩn lỗi bằng việc chỉ đổi tên tab.

---

## 3. Thứ tự thực hiện và điều kiện qua giai đoạn

**Khuyến nghị dependency:** Baseline/Instrumentation → Chat hard defects & conversational RAG → Shared Concept Inventory / Study Topics → Concept Quiz → Quota/performance tuning → Final A/B & integration. **Quota safety phải bật sớm**, không đợi cuối dự án.

| Phase | Nội dung | Điều kiện đi tiếp |
|---|---|---|
| **0 — Baseline** | Reproduce A01–A09; test commands, snapshot configs, contracts, sample corpus; instrument traces và token usage | Có trước/sau để so, không đụng frozen evaluation assets |
| **1 — Chat** | F01/F02/F03; P01/P02; tests paraphrase, follow-up, grounding & citations | Không xuất hiện false positives trên negatives; tests chuyên biệt đạt |
| **2 — Shared Concepts & Study Topics** | F06; P05; heading/content concept mining, cache, API/UI; guard legacy Roadmap | Có gold inventory và precision/recall + session lifecycle tests |
| **3 — Quiz** | F04/F05; P03/P04; blueprint, creative questions, deterministic+LLM verification | Chất lượng/citation và completion được so sánh cùng corpus, không chỉ mock |
| **4 — Quota & performance** | F07/F09; stage-budget, bounded batching, retries/pacing và evidence selection | Không có avoidable 429 do app trên mô phỏng; p50/p95/tokens được báo rõ |
| **5 — Final QA** | F08; compare, negative/security, eval/human acceptance, docs | Báo cáo trung thực Verified/Failed/Blocked; chưa có chứng cứ thì giữ Blocked |

**Các phase có thể chia branch/commit nhỏ trong cùng branch hiện tại; không yêu cầu merge `main`.** Sau mỗi phase: unit + integration + manual QA sample; ghi `before → after`, data và commit, tránh gộp benchmark nhiều thay đổi rồi không biết cải thiện do đâu.

---

## 4. Phase 0 — Baseline, diagnostics và integration contracts

### 4.1. Công việc

- [ ] Đọc `STATE_2_BACKEND_TECHNICAL_AUDIT.md` đầy đủ và đối chiếu HEAD. Chạy lại reproducer §14.3 theo cách an toàn; biến A01–A09 thành regression tests phù hợp (không cần giữ test dựa trên bug cũ).
- [ ] Tạo inventory các source hiện có và API contracts: `/api/chat`, `/api/quiz`, `/api/roadmap`, session/upload/delete, error and citation fields.
- [ ] Chụp baseline tests: targeted/unit/integration; full `tests/` khi môi trường an toàn. Nếu 5 Evaluation failures từ trước vẫn tồn tại, report **exact IDs**, không xóa test hay dữ liệu.
- [ ] Không tự xóa/reindex `data/runtime/qdrant_local`, `qdrant_eval`, artifacts. Audit ghi có SQLite SHA drift và thiếu eval index; chỉ đối chiếu/provenance, yêu cầu người sở hữu dữ liệu xác nhận trước mọi thao tác ghi.
- [ ] Bổ sung opt-in diagnostic trace **không có nội dung bí mật**: plan/target, query đã rewrite, raw hit IDs/scores/methods, lý do từng hit bị loại, accepted citations, generation mode/error, stage latency/token usage.
- [ ] Thiết kế versioned **ConceptRecord** dùng chung cho Study Topics và Quiz. Chốt schema trước khi sửa ingestion.

### 4.2. Hợp đồng dữ liệu gợi ý (thiết kế, chưa phải schema production)

```text
ConceptRecord {
  canonical_id, name, aliases[], category?,
  workspace_id, corpus_id, document_id, filename,
  sources: [{chunk_id, page, section?, short_snippet}],
  evidence_status: supported | mentioned_only | uncertain,
  extraction_method: heading | rule | semantic | optional_llm,
  document_version_or_fingerprint
}
```

Nên giữ **source of truth là chunks và metadata trong scope**. Không tự coi `mentioned_only` là kiến thức đã dạy. Dùng version/fingerprint để invalidate cache khi upload/delete/reprocess; tránh nhân bản toàn bộ chunk text làm cache khó đồng bộ.

**Đầu ra:** `docs/reports/FINAL_BASELINE_AND_REPRO.md`, bộ regression tests (nếu có code changes), diagnostics có thể bật/tắt, và API compatibility note.

---

## 5. Phase 1 — Chat RAG: tự nhiên, hội thoại và vẫn grounded

**Paper:** P01 (Rewrite–Retrieve–Read), P02 (RAGChecker evaluation).  
**Audit:** A04, A05, A06, A07, A09, A10, A16, A18.

### 5.1. Vấn đề cụ thể cần sửa

1. **Router/facets:** `Explain space complexity of BFS` đang ra target Complexity; comparison có thể thêm Complexity như entity; alias `Divide and Conquer` bị split thành Divide/Conquer; accent folding nhận `đó thì` thành Graph.
2. **Evidence:** `Binary Search` hiện có thể nhận passage chỉ về `Binary Search Tree`; `_anchors` yêu cầu lexical alias, có khả năng loại chunk đúng ngữ nghĩa.
3. **Citations:** Model trả `[1]` kèm `[99]` nhưng answer vẫn giữ `[99]` trong prose; cần tính toàn vẹn citation cả response text, không chỉ field citations.
4. **Conversation:** UI có history nhưng API chỉ gửi query, follow-up như “Tại sao nó phải xoay?” không resolve được “nó”.

### 5.2. Phương pháp triển khai

- [ ] **Router sửa theo span/intent-aware parsing:** bảo vệ multiword concepts trước khi tách conjunction; `Complexity` là facet nếu có thuật toán, không là target; xử lý accent collisions có điều kiện ngữ cảnh/token gốc; kiểm thử VI/EN, typo, hỏi gián tiếp.
- [ ] **Conversational query resolution:** dùng `recent_turns` có giới hạn (được scope/session xác nhận). Khi câu hỏi tự đủ nghĩa, **không gọi LLM rewrite**; khi có đại từ/follow-up, tạo standalone retrieval query bằng rule hoặc một call nhỏ có budget. Lưu `original_query` cho generation; không biến rewrite thành câu trả lời.
- [ ] **Contract tối thiểu:** mở rộng `/api/chat` tương thích ngược với optional `history`/`conversation_id` hoặc session-backed history; validate vai trò, số turn, length và ownership. Frontend gửi đúng scope, tránh user có thể giả mạo assistant/history của session khác. Có đường reset khi delete session.
- [ ] **Retrieval:** vẫn Hybrid BM25 + Dense + RRF + reranker. Đánh giá raw top-k trước filter; chỉ làm adaptive retry nếu thiếu evidence và có budget. Không nâng toàn bộ top-k hoặc tắt score threshold vô điều kiện.
- [ ] **Evidence validation:** thay hard alias thành **high-precision lexical OR conditional semantic evidence**, có negative guard cho tên gần giống (Binary Search vs BST), topic shift và TOC-only. Thử lựa chọn (a) reranker + answerability heuristics, (b) semantic verifier có budget khi ambiguous; A/B so sánh chứ không áp đặt một cách.
- [ ] **Citation sanitation:** phát hiện label ngoài range/không được dùng hoặc prose khẳng định không có căn cứ; regenerate có giới hạn hoặc extractive/abstain an toàn. Không chỉ xóa chuỗi `[99]` rồi giữ luận điểm không được hỗ trợ.
- [ ] **RAGChecker adapter offline:** xuất query, gt_answer (nếu có), answer, retrieved_context và stage trace; đánh giá faithfulness/correctness trên reviewed subset. Diagnostic `filter_rejected_true_evidence` là nhãn **tự thiết kế** cần raw + accepted hits, không được gọi đó là metric nguyên bản của RAGChecker.

### 5.3. File/module dự kiến xem xét (xác minh lại trước khi sửa)

- `backend/app/orchestration/intent_router.py`, `chat_retrieval.py`, `request_flow.py`
- `backend/app/generation/rag_engine.py`, `citations.py`, `abstention.py`, `prompts/dsa_prompts.py`
- `backend/app/schemas/contracts.py`, `backend/app/api/routes/chat.py`, `backend/app/orchestration/study_sessions.py`
- `frontend/api_client.py`, `frontend/screens/chat_ui.py`
- `evaluation/` adapter/diagnostics độc lập, chỉ thêm chứ không phá report gốc.

### 5.4. Acceptance cases bắt buộc

| ID | Test | Điều mong đợi |
|---|---|---|
| C01 | `Explain space complexity of BFS` | Target BFS, facet complexity, không mất thuật toán |
| C02 | `Compare BFS and DFS and their time complexity` | Targets BFS/DFS, Complexity là facet |
| C03 | `Compare Divide and Conquer and Dynamic Programming` | Giữ nguyên Divide and Conquer và Dynamic Programming |
| C04 | `Còn thuật toán đó thì sao?` sau hỏi AVL | Resolve từ history; không hiểu `đó thì` là Graph |
| C05 | `Binary Search` với nguồn chỉ nói BST | Không chấp nhận làm bằng chứng về thuật toán Binary Search |
| C06 | Answer citation `[1]`, `[99]` | Không phát response chứa citation không hợp lệ |
| C07 | Cùng câu với 3–5 paraphrases khác nhau | Tăng/giữ answerability khi file đủ nguồn; không thêm ngoài file |
| C08 | Follow-up chuyển chủ đề, empty/OOD/cross-session | Không leak, không ghép sai ngữ cảnh, có abstention đúng |

**Tiêu chí đánh giá:** theo tập Chat State 2 nếu phục hồi được index (40 câu/config A/B, giữ thresholds); thêm tập paraphrase/multi-turn có human review. So sánh false abstention, answer correctness, citation precision, groundedness, retrieval/filter traces, latency/tokens. **Không hứa đạt ngưỡng trước khi chạy.**

---

## 6. Phase 2 — Shared Concept Inventory và Study Topics thay Roadmap

**Paper:** P05 (educational concept extraction); các bước extraction/caching đơn giản là adaptation của nhóm.  
**Audit:** A01, A03, A08, A14; các giới hạn §4.5 và §5.4.

### 6.1. Quyết định sản phẩm

- **Final UI:** **Study Topics / Danh mục kiến thức ôn tập**, **không bắt buộc thứ tự học**, không tự dựng prerequisite, không hứa “optimal roadmap”.
- **Đầu ra:** tập các kiến thức có evidence, hiển thị nhóm chủ đề, tên canonical, nguồn file/trang, có thể filter và đánh dấu đã học.
- **Điều kiện:** File được upload có thể mất mục lục, không theo thứ tự, chỉ đề cập tên một chủ đề mà không dạy chi tiết. Không xem thứ tự slide là thứ tự prerequisite.

### 6.2. Phương pháp kỹ thuật

1. **Heading discovery:** ưu tiên bookmarks/TOC và section metadata nếu có, fallback layout/heading signals; không giả định mọi PDF được parse heading chính xác.
2. **Concept candidate discovery:** alias/regex VI-EN + longest-match/dedup; từ các chunks phát hiện **mọi** concept trong cùng câu, không chỉ `next()` concept đầu. Đối với thuật ngữ ngoài vocabulary, thử Keyphrase/embedding candidate discovery (ưu tiên tái sử dụng embedding model, không bắt buộc train).
3. **Evidence validation:** phân biệt đề cập thoáng qua vs nội dung giảng dạy có ví dụ/định nghĩa/thuật toán; lưu trạng thái uncertain nếu yếu, không tự nâng thành supported.
4. **Scope-aware aggregation:** per-document/source provenance, canonical normalization, không gộp nhầm Binary Search và Binary Search Tree; giữ nhiều nguồn cùng concept nhưng giới hạn payload UI.
5. **Caching:** tạo/update inventory khi upload/reprocess hoặc lazy build từ chunks hiện có; invalidate khi delete, session cleanup, document version thay đổi. Không lấy dữ liệu workspace khác; không scan/reindex toàn bộ corpus vô hạn mỗi lần mở tab.
6. **Token:** đường phổ biến **0 Groq calls** cho inventory; nếu có optional LLM hỗ trợ disambiguation phải ghi điều kiện gọi, budget và kết quả để đo riêng.
7. **UI/API:** bổ sung `/api/study-topics` hoặc versioned endpoint độc lập; chuyển tab Roadmap Final sang Study Topics. Giữ `/api/roadmap`/`/api/revision` nếu cần compatibility, nhưng không dùng kết quả prerequisite cũ làm danh sách topics mới.
8. **Legacy Roadmap safety:** sửa hoặc guard A03 (`does not require recursion` không được suy thành prerequisite), A01 và A08 nếu API cũ còn phục vụ; nếu legacy bị deprecate thì có docs/warning/test rõ ràng.

### 6.3. Contract output gợi ý

```text
StudyTopicsResponse {
  workspace_id?, corpus_id?, topic_filter?,
  topics: [{canonical_id, name, category?, evidence_status,
            sources:[{filename,page,section?,snippet?}], progress?}],
  total, warnings[], extraction_version
}
```

**Progress** phải lưu theo session/user được kiểm soát nếu hỗ trợ bền vững; không chỉ lưu một checkbox vĩnh viễn bằng Streamlit key chung. Có thể triển khai progress session-local ở Final bước đầu nhưng cần ghi rõ lifetime.

### 6.4. Acceptance cases

- [ ] Input `Tree` + passage riêng `Heap` với giải thích heap là complete binary tree: **không mất Heap im lặng** nếu theo taxonomy đã chốt Heap thuộc phạm vi Tree; nếu chỉ xem Tree là generic concept, phải có policy và test rõ ràng.
- [ ] Một passage có cả `Binary Tree` và `Heap` → inventory phát hiện đúng **hai** concepts.
- [ ] Bilingual `cây nhị phân tìm kiếm`/`BST` được gộp đúng; Binary Search không gộp thành BST.
- [ ] PDF có/không có TOC; trang chỉ có tiêu đề nhưng không có nội dung → không đánh dấu supported vô điều kiện.
- [ ] Upload, duplicate upload, delete, reset session, multi-file và cross-workspace → cache nhất quán; không leak.
- [ ] Nếu source không đủ tin cậy, trạng thái `uncertain`/`mentioned_only` rõ ràng, không bịa thêm topic.
- [ ] Đánh giá với danh sách concept gold được người đọc tài liệu xác nhận: **Precision, Recall, F1, coverage, unsupported-topic rate**. Thêm số Groq calls, tokens và thời gian build/cache-hit.

**File/module dự kiến:** `backend/app/document_processing/`, `backend/app/orchestration/study_evidence.py`, `backend/app/generation/study_planner.py`, `backend/app/api/routes/revision.py`, schemas/API routes mới, ingestion/delete/session hooks, `frontend/screens/revision_ui.py`, unit/integration tests. Đường dẫn chính xác phải kiểm tra trước khi code.

---

## 7. Phase 3 — Concept-based Quiz + planned generation

**Paper:** P03 (ConQuer) + P04 (Planning First, Question Second).  
**Audit:** A02; §4.4, §5.3; live Quiz chỉ được thử ở quy mô nhỏ, chưa chứng minh chất lượng.

### 7.1. Nguyên tắc nội dung

**Được phép:** PDF có nguyên lý Linear Probing → LLM tự sinh số liệu hash table mới; PDF có BFS → đặt đồ thị mới và hỏi thứ tự duyệt kèm assumptions rõ ràng.  
**Không được phép:** Dùng kiến thức ngoài tài liệu như *sự thật được trích dẫn từ file*; đưa câu hỏi mà không xác minh đáp án; ghi một snippet chứng minh nguyên lý như thể nó chứa đúng ví dụ số liệu mới.

### 7.2. Thay đổi pipeline

```text
Scoped concept evidence (reuse inventory when trustworthy)
    -> Question blueprint: concept + learning objective + reasoning type + source labels
    -> Candidate generation: 1..5 self-contained MCQs + plausible distractors
    -> Verification: deterministic algorithms where applicable; independent LLM checks elsewhere
    -> Citation/evidence + explanation audit + diversity control
    -> Verified-only QuizResponse with accurate requested/generated counts
```

- [ ] **Sửa topic validation A02 trước:** bắt `or`, `hoặc`, `/`, conjunction cuối rỗng, hỗn hợp aliases; không nhận Tree/Graph/Sorting một cách vô tình. Giữ group `Tree, BST & AVL` hợp lệ theo policy cũ.
- [ ] Từ `ConceptRecord` hoặc validated evidence chọn concept(s) nằm trong topic yêu cầu, **không biến topic filter thành OR trên nhiều họ không liên quan**.
- [ ] **Blueprint** cho mỗi slot: `concept_id`, mục tiêu kiểm tra, answer strategy, yêu cầu context, source support, dạng ứng dụng; tạo đa dạng hơn nhờ phân phối distinct objectives, không chỉ tăng temperature.
- [ ] **Candidate generation** cho phép bài tập mới có dữ liệu/giả định rõ; câu hỏi không đòi người học phải đọc PDF mới trả lời được. Stem và options không chứa chỉ dẫn “theo slide/trên hình” khi hình không có trong câu.
- [ ] **Verifier** tách `source_supports_principle` khỏi `example_answer_is_correct`. Với bài tính toán DSA, dùng deterministic solver khi implement được; các dạng khó vẫn có checker độc lập. Không cho model tự chấm hoàn toàn kết quả của chính mình.
- [ ] **Distractor quality:** 3 đáp án sai nhưng hợp lý, unique correct answer; tránh lựa chọn quá dễ loại, sai định dạng hoặc không cùng loại.
- [ ] **Explanation & evidence:** giải thích ngắn, đúng thuật toán, source bảo chứng nguyên lý. Có thể hiển thị nhãn “ví dụ do hệ thống tạo” nếu cần để minh bạch.
- [ ] **Quota-aware batching/refill:** không gửi 5 câu trong 1 batch nếu reservation dự kiến vượt TPM; tránh loop retry khi quota không thể có kịp trước deadline. Giữ partial result có nguyên nhân và không làm sai `generated_count`.
- [ ] Lưu stage rejection reason: invalid candidate, ambiguous answer, not self-contained, unsupported evidence, duplicate, provider/rate limit. Không biến tất cả thành `invalid_output` chung trong analytics.

### 7.3. Test matrix

| Nhóm | Ca cần có |
|---|---|
| Topic gate | `Tree, BST & AVL` accept; `Tree, Graph, Sorting`, `Tree or Graph`, `Tree / Graph / Sorting`, `Tree &` reject |
| Fact-based | Định nghĩa, phân biệt Queue/BFS/DFS; nguồn trực tiếp hỗ trợ đáp án |
| Application | Hash Linear Probing, BFS/DFS duyệt đồ thị với neighbor ordering rõ, AVL rotations, sorting trace |
| Quality | 4 options, 1 đáp án, phù hợp cognitive level, distractors hợp lý, không duplicate |
| Evidence | Source chỉ hỗ trợ nguyên lý, số liệu ví dụ mới đã được tính lại và giải thích; quote là thật |
| Failure | Thời gian hết, 429, insufficient context, invalid_json, content rejection, partial Quiz |
| Scope | Quiz của workspace A không dùng chunks của B; hỗ trợ delete/session changes |

**Evaluation đề xuất:** A/B baseline State2 vs Concept-Based vs Concept-Based+Blueprint với cùng corpus, topics, số câu, temperature và quota window có kiểm soát. Các metrics: full 5/5 rate, verified questions/request, human answer accuracy, grounding precision, cognitive diversity, distractor quality, tokens/verified question, p50/p95 latency, failed/rejected stage distribution. Giữ bộ 8 live topics và 40 questions khi có quota/scope chuẩn; nếu thiếu thì ghi Blocked, không thay mẫu số.

**File/module dự kiến:** `backend/app/schemas/quiz_topics.py`, `contracts.py`, `backend/app/orchestration/request_flow.py`, `study_evidence.py`, `backend/app/generation/quiz_generator.py`, `rag_engine.py`, `llm_client.py`, `frontend/screens/quiz_ui.py`, tests.

---

## 8. Phase 4 — Provider budget, context efficiency và độ ổn định

**Cơ sở thực tế:** 30 RPM / 1.000 RPD / 8.000 TPM theo console được người dùng cung cấp cho model `openai/gpt-oss-120b`; thực tế một response dùng 7.866 tokens rồi request kế tiếp bị HTTP 429. Handover audit cho thấy `GROQ_*` loaded 0/0/0, tức admission nội bộ chưa được cấu hình. **Đây là giá trị runtime được ghi nhận, không tự coi là quota cho mọi project hoặc mọi thời điểm.**

### 8.1. Việc cần làm

- [ ] Kiểm tra `backend/.env.example` và runtime effective settings (chỉ in tên/giá trị quota an toàn; không in API key). Nếu dùng nhiều process, ledger hiện không global; hoặc khóa 1 worker, hoặc dùng shared limiter có test, hoặc ghi rõ giới hạn triển khai.
- [ ] Đo usage thực tế theo **stage**: prompt, completion, reasoning (nếu provider báo), reservation, remaining quota, latency, retry, model và stage. Phân biệt local admission `rate_limit` với upstream HTTP 429.
- [ ] Respect `Retry-After` và deadline; không spin vô ích để đến 240s. Nếu request quá lớn, **chia batch/giảm source selection** trước khi gửi thay vì chỉ chờ.
- [ ] Evidence selection theo câu hỏi/concept; checker chỉ nhận các passages cần kiểm chứng. Không nén làm mất quote hoặc cắt chỉ còn TOC. Kiểm tra source/label mapping sau selection.
- [ ] Với Chat, tránh gọi LLM rewrite khi câu hỏi tự đủ nghĩa. Với Study Topics, mục tiêu mặc định 0 LLM API calls. Với Quiz, so sánh 3-stage hiện tại với blueprint/solver mới trên cùng nhiệm vụ.
- [ ] Test retry/backoff/429/504/cancel và bị hủy giữa call; ghi giới hạn `abandon_on_cancel=True` không kill worker/SDK.

### 8.2. Acceptance

- Test giả lập limits window, reservation in-flight, concurrent calls, retry-after (không cần provider thật) và quota không đủ cho một candidate batch.
- Báo **tokens/answer** (Chat), **tokens/verified question** (Quiz), **Groq calls/inventory** (Study Topics), latency p50/p95, quota rejections, upstream 429.
- Với live smoke có giới hạn ngân sách: ghi request count, token total và timestamp, không tự chạy benchmark lớn nếu chưa được phê duyệt.
- **Không kết luận hết 429** nếu chỉ test một worker/mock; báo rõ deployment/topology và tác động các ứng dụng khác dùng chung key.

---

## 9. Phase 5 — Final Evaluation, regression và QA

### 9.1. Ma trận thí nghiệm tối thiểu

| Chức năng | Baseline | Biến thể cần so | Metrics chính | Human review |
|---|---|---|---|---|
| Chat | State 2 | semantic gate, + rewrite, + bounded adaptive retrieval | False abstention, grounded useful answers, citation fidelity, OOD rejection, latency/tokens | Có, kể cả từ chối sai và trả lời sai |
| Quiz | State 2 | concept generation, + blueprint/solver | Verified rate, answer accuracy, distractors, difficulty/cognitive range, cost | Có, đáp án/citation/giải thích |
| Study Topics | Heading-only | Heading+rules, + embedding candidate detection | Concept precision/recall/F1, coverage, duplicate/unsupported rate, build/cache latency | Có, concept gold per document |

**Đo trên cùng files và cùng scope**; mỗi output có run ID, commit SHA, config/model, document hashes, prompt version, token usage và thời gian. Không pha trộn mock Qdrant `:memory:` với persistent benchmark và gọi đó là live result.

### 9.2. QA gates đề xuất cho Final (chưa phải thresholds đã được phê duyệt)

- **FG-01 Chat semantic:** regression A04–A07/A09/C01–C08 pass; giảm false abstention trên answerable set **mà không tăng** unsupported answers / OOD acceptance; original citation labels luôn hợp lệ.
- **FG-02 Multi-turn isolation:** follow-ups đúng chủ đề, topic switch đúng, không dùng history của phiên khác; các inputs không có history vẫn tương thích.
- **FG-03 Quiz:** policy invalid topics reject; 4 options/1 đáp án; human accuracy/grounding không giảm; generated_count khớp thực; tỷ lệ full quiz và cost được báo bằng số.
- **FG-04 Study Topics:** high precision trên gold concepts, báo recall/coverage và false positives; không lấy TOC-only làm supported; upload/delete/cache/session không leak.
- **FG-05 Provider:** tests quota/deadline/concurrency pass; usage được instrument; tránh upstream429 có thể kiểm soát theo topology thí nghiệm, không hứa loại bỏ limit provider.
- **FG-06 Regression & data:** không có failure mới chưa giải thích trên tests; giữ frozen ground truth, corpus và Evaluation, nêu riêng 5 failures lịch sử; không sửa SQLite runtime để ép checksum match.
- **FG-07 Handover:** tài liệu, API examples, migration notes, test commands và risks đầy đủ; QA người dùng mới ký duyệt.

**Giữ riêng G2-01–G2-10 lịch sử.** Audit nói G2-07/08/09 failed/block, các gate khác chưa có live/human QA. Study Topics đổi requirements nên **không lấy nó để tuyên bố G2-08 cũ đạt**. Không đổi mốc hoặc hạ thresholds sau khi thấy kết quả.

### 9.3. Lỗi hạ tầng/integrity cần xử lý song song

- 5 failures Evaluation cũ: phân loại và phục hồi **artifacts/backups gốc** nếu chủ sở hữu cung cấp; không sửa checksum expected/branch locks một cách giả tạo.
- Thiếu `qdrant_eval` / copies: không thay bằng `qdrant_local` rồi báo comparable benchmark; cần restore index chuẩn đúng corpus hoặc rebuild có version/provenance mới và báo không trực tiếp so sánh được.
- SQLite runtime SHA drift: chụp metadata/provenance, xác nhận owner và trạng thái logical corpus; không xóa hoặc thay bằng snapshot không rõ nguồn.
- Không nói “State 2 QA passed” khi người duyệt chưa sign-off. Có thể tiếp tục development Final trên baseline với backlog blockers được quản lý rõ.

---

## 10. Mapping source, tests và ownership

| Workstream | Source ưu tiên | Tests nên bổ sung | Deliverable |
|---|---|---|---|
| Chat | `intent_router.py`, `chat_retrieval.py`, `request_flow.py`, `rag_engine.py`, `citations.py`, chat schemas/routes/frontend | Router regressions; API follow-ups; scope/OOD/citation; semantic filter negatives | Chat pipeline + diagnostic report |
| Concepts/Study Topics | `study_evidence.py`, `study_planner.py`, ingestion/parser/chunker, new topic service/routes, frontend revision UI | Concept extraction, gold coverage, cache invalidation, upload/delete/session | Shared concept inventory + Study Topics UI/API |
| Quiz | `quiz_topics.py`, `quiz_generator.py`, `request_flow.py`, `llm_client.py`, frontend quiz | Topic gate, blueprint, deterministic DSA solvers, verifier/citations, partial/refill | Concept-grounded Quiz + quality report |
| Provider | `provider_budget.py`, `llm_client.py`, telemetry/config/middleware | Quota admission/concurrency, 429, timeout, pacing | Usage traces + bounded retry behavior |
| Evaluation | existing `evaluation/`, new offline adapter for RAGChecker | Input/output schema, deterministic diagnostics, metric consistency, no provider side-effects | Before/after metrics, human QA sheets |

**Phân công theo nhóm** có thể chia Backend/Integration, Data/Preprocessing, Generation/AI, Evaluation/QA. Đồng bộ **ConceptRecord/API contract** giữa Data–Quiz–Frontend trước khi chia làm song song.

---

## 11. Handover bắt buộc và Definition of Done

Sau mỗi phase, Codex phải trả lại:

1. **Summary**: đã làm gì và lý do, liên hệ ID Axx/Fxx và paper Pxx.
2. **Changes**: source files/functions/lines, API contracts hoặc migration.
3. **Tests**: lệnh chạy, số passed/failed/skipped, loại mock/real, đúng phạm vi.
4. **Evaluation**: bảng before/after với cùng dữ liệu; nếu không đo được, ghi Blocked và lý do, không nội suy.
5. **Risks**: lỗi tồn tại, token cost, limitations và cách rollback.
6. **Git**: branch/HEAD, commit(s) theo workstream, working-tree status. Không merge `main`, không force push và không commit secrets/runtime corpus.

**Tài liệu đề xuất tạo trong repository:**

```text
docs/research/FINAL_PAPER_TO_CODE_MAPPING.md
docs/reports/FINAL_BASELINE_AND_REPRO.md
docs/reports/FINAL_CHAT_IMPROVEMENT.md
docs/reports/FINAL_STUDY_TOPICS.md
docs/reports/FINAL_QUIZ_IMPROVEMENT.md
docs/reports/FINAL_PROVIDER_BUDGET.md
docs/reports/FINAL_EVALUATION_AND_ACCEPTANCE.md
```

**Definition of Done cho một workstream:** Code + tests + contract + trace + reproducible evaluation + human review khi cần. Trạng thái có thể là **Implemented / Verified on mocks / Verified on real corpus / Human accepted / Blocked**, phải ghi riêng; không gom làm một nhãn “done”.

---

## 12. Prompt ngắn để Codex thực thi theo file plan

> Hãy đọc `STATE_2_BACKEND_TECHNICAL_AUDIT.md`, file `FINAL_IMPROVEMENT_IMPLEMENTATION_PLAN.md` này và 5 papers trong `docs/papers/final/`. Thực hiện đúng kế hoạch trên branch `fix/state-2-backend`. Bắt đầu Phase 0: kiểm tra Git, đối chiếu audit với HEAD, reproduce A01–A09, thiết kế data contracts và lập mapping paper→code. Sau đó triển khai **từng phase** (Chat → Study Topics → Quiz → Provider/Evaluation), chạy regression tests và tạo handover cho từng phần trước khi chuyển phase tiếp theo. Không thay đổi ground truth/frozen artifacts, không gọi Groq hàng loạt, không merge main hoặc force push. Nếu một bước không thể nghiệm thu vì thiếu corpus/index/QA/quota, vẫn hoàn thành phần code/test có thể chứng minh và ghi Blocked trung thực. Ưu tiên sửa lỗi có reproducer; mọi cải tiến từ paper phải được so sánh với baseline, không tự nhận là tốt hơn khi chưa có số liệu.

---

### Phụ lục A — Nguồn chính và phạm vi tuyên bố

- **Audit của nhóm:** `STATE_2_BACKEND_TECHNICAL_AUDIT.md`, §§4–5 (implementation/flows), §8 (testing), §9 (G2 gates), §10 (A01–A18), §11 (performance), §14.3 (reproducers).
- **State 2 implementation:** commit `23748c5d2a8d95ecbaa2ad5be6cdfa61d31d4b0b`; các file/line cụ thể trong audit áp dụng tại SHA này, cần kiểm tra lại nếu HEAD thay đổi.
- **Papers:** P01–P05 tại §1; chỉ diễn giải ý tưởng sau khi đã đọc PDF thật.
- **Giới hạn của tài liệu này:** Đây là **plan**, không phải báo cáo code đã được sửa, QA đã PASS hoặc kết quả A/B benchmark đã có.
