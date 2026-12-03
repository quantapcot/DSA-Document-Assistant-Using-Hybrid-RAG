# STATE 3 — ĐẶC TẢ TỐI ƯU HÓA RAG & CẢI TIẾN SẢN PHẨM FINAL (STATE 3 RAG OPTIMIZATION)

**Ngày lập:** 2026-12-03 (Asia/Saigon)  
**Nhánh làm việc:** `feat/state-3-rag-optimization`  
**Mốc Baseline:** State 2 Frozen Checkpoint `13377120f7fe059acd267fc7e89d14d2c937c243` (Code SHA `55b0c046eabf66ab854d654e5f63e6ce2caba70e`, `520/520` tests PASS)  
**Trạng thái đặc tả:** `DRAFT_FOR_OWNER_AND_QA_APPROVAL` *(Không chỉnh sửa mã nguồn ứng dụng cho tới khi đặc tả này được phê duyệt; không chạy Groq live khi TPD đang cạn.)*

---

## 1. Kiến trúc dự án hiện tại & Baseline

- **Kiến trúc hiện tại:** Streamlit UI (`frontend/`) -> FastAPI (`backend/app/main.py`, middleware observability, session TTL 8h) -> Orchestration (`intent_router.py`, `chat_retrieval.py`, `study_evidence.py`, `request_flow.py`) -> Hybrid Retrieval (`QdrantLocal` + BM25 + `paraphrase-multilingual-MiniLM-L12-v2` + RRF $k=60$ + `BAAI/bge-reranker-v2-m3`) -> Generation (`rag_engine.py`, `quiz_generator.py`, `revision_generator.py`, `llm_client.py`, `provider_budget.py`) -> Groq `openai/gpt-oss-120b` (`30 RPM / 8,000 TPM / 1,000 RPD / 200,000 TPD`).
- **Baseline định lượng chi tiết:** Xem [STATE_3_BASELINE_ANALYSIS.md](file:///D:/DSA-State2-Review/docs/reports/STATE_3_BASELINE_ANALYSIS.md). Tóm tắt:
  - Core RAG (State 1): `recursive_512_100` truncation `43.20%`, overlap redundancy `20.33%`; A4 `pool=10` nDCG@5 `0.6357` vs `pool=30` `0.7039`; A4 `K=5` Complete Evidence `55.0%` vs `K=15` `80.0%`; context budget `2,048` tokens cân bằng tốt nhất (`Correctness 0.95`, `Faithfulness 0.925`, `Completeness 0.933`).
  - Chức năng (State 2): `520/520` tests PASS; Chat false abstention `4/40` (A) & `3/40` (B); Negative controls `8/8`; Edge `9/9`; Quiz/Roadmap đã xóa lỗi local TPM (`wait_ms=0.0`) nhưng còn 13 ca live chờ Groq TPD reset.

---

## 2. Phân tích chi tiết 5 bài báo nghiên cứu (Đọc toàn văn)

Bảng đối chiếu đầy đủ nguyên lý, giả định, thực nghiệm, hạn chế và ánh xạ mã nguồn nằm tại [FINAL_PAPER_TO_CODE_MAPPING.md](file:///D:/DSA-State2-Review/docs/research/FINAL_PAPER_TO_CODE_MAPPING.md):

1. **P01 — Query Rewriting for RAG (Ma et al., EMNLP 2023):** `Rewrite–Retrieve–Read` (frozen ICL & T5-PPO) cải thiện HotpotQA (`30.47 -> 34.38` EM) và AmbigNQ hit (`76.4% -> 82.2%`), hỗ trợ adaptive `None`. *Adaptation:* Conditional conversational query rewriting (chỉ rewrite follow-up/mơ hồ; giữ 0-call cho câu tự đủ nghĩa; không train T5-PPO).
2. **P02 — RAGChecker (Ru et al., NeurIPS 2024):** Đánh giá mịn cấp claim-level (`Claim Recall`, `Context Precision`, `Faithfulness`, `CU`, `NS(I)`, `NS(II)`, `Hallucination`), tương quan người chấm `61.93 / 60.90`. Chứng minh `NS(I)` lớn gấp 5–10x `NS(II)` và chunk trung bình + ít $k$ tối ưu Context Precision. *Adaptation:* Offline diagnostic adapter (không đưa vào hot path) + prompt chống nhiễu `NS(I)` kiểu Fig. 9.
3. **P03 — ConQuer (Fu et al., NAACL 2025 SRW):** Concept-based Quiz (`77.52%` win rate), chứng minh bỏ `Summary` giảm mạnh nhất (`-5.42%`), đề xuất 5 chiều rubric. *Adaptation:* Thay Wikipedia bằng Scoped DSA Concept Inventory + stage-specific evidence digest + thêm verifier độc lập.
4. **P04 — Planning First, Question Second (Li & Zhang, Findings ACL 2024):** Lập Answer Plan trước khi sinh câu hỏi giúp tăng `SLMQ` (`0.385 -> 0.443`) và độ tuân thủ độ khó (`+13–14%`). *Adaptation:* Structured JSON Question Blueprint (0-LLM hoặc 1 bước gọn) cho `1..5` MCQs + deterministic DSA solvers.
5. **P05 — GlossEx (De Kuthy et al., BEA 2025):** Trích xuất khái niệm giáo dục không dùng LLM sinh (Lemay contrastive salience + BERT clustering + dual-seed fastText), đạt F1 `0.559` vs `tf-idf` `0.230`. *Adaptation:* Mở rộng sang cụm đa từ VI/EN + kết hợp PDF bookmarks/TOC/headings/metadata + phân loại `supported` vs `mentioned_only` (0 LLM calls mặc định).

---

## 3. Ba vấn đề sản phẩm lớn & Mục tiêu Core RAG

1. **Chatbot (Thiếu ngữ cảnh & Hội thoại nhiều lượt):** Thiếu `history` trên `/api/chat`, `pool=10` & `K=5` giới hạn Complete Evidence ở `55%`, bộ lọc lexical bỏ lọt paraphrase (`ROB_PARA_01`), chưa có chẩn đoán `NS(I)`/`filter_rejected_true_evidence`.
2. **Quiz (Chi phí token cao & Lặp câu hỏi):** Lặp lại nguyên văn chunks thô qua 3 stage + refill; chưa có Blueprint phân bổ mục tiêu câu hỏi; chưa có deterministic solver cho dạng bài tính toán/trace DSA.
3. **Learning Roadmap -> Study Topics:** Thứ tự tài liệu không phải thứ tự prerequisite hợp lệ; tạo Roadmap bằng LLM tốn token/chậm; cần chuyển sang **Study Topics** (trích xuất khái niệm thực sự được dạy kèm nguồn file/trang, `0` LLM calls mặc định), giữ lộ trình cá nhân hóa cho State 6.
4. **Core RAG (Bảo toàn toàn bộ mục tiêu State 3 gốc):** Tối ưu Recursive chunking 512–100, overlap & token truncation (`43.20%`), Hybrid Retrieval (BM25 + Dense + RRF + BGE Reranker), Candidate Pool (`10 -> 30`), Top-K & Context Budget (`~2,048` tokens), Latency và Citation quality.

---

## 4. Giải pháp kỹ thuật đề xuất (Tách bạch Paper-Derived vs Engineering Adaptation)

### 4.1. Workstream A — Core RAG Optimization (`S3.1`)
- *Paper-Derived (P02):* Tối ưu cân bằng `chunk_size / overlap / K` theo nguyên lý tăng `Context Precision` và giảm `NS(I)` dưới context budget cố định; áp dụng hướng dẫn chống nhiễu `NS(I)` kiểu Fig. 9.
- *Engineering Adaptation:*
  - Thử nghiệm token-aware chunking (ví dụ `256–384` chars / `<=128` MiniLM tokens hoặc đánh giá embedding max_length lớn hơn trên nhánh thực nghiệm) và đo trực tiếp `truncation_rate`, `nDCG@5`, `Complete Evidence@K`.
  - Đánh giá nâng mặc định `candidate_top_k: 10 -> 30` (đã đo tăng `+0.0682` nDCG@5 chỉ thêm `+348ms`) và mở rộng ngữ cảnh đóng gói theo **token budget (`~1,800–2,048` tokens)** thay vì cắt cứng 5 chunks.

### 4.2. Workstream B — Conversational & Semantic Chat RAG (`S3.2`)
- *Paper-Derived (P01, P02):* `Rewrite–Retrieve–Read` có điều kiện (adaptive `None`) + chẩn đoán offline theo claim/evidence (`RAGChecker` adapter).
- *Engineering Adaptation:*
  - Mở rộng `ChatRequest` tương thích ngược với `history: list[ChatTurn] | None` (giới hạn 4–6 lượt gần nhất, validate role/length/session scope).
  - Bộ `conversational_rewriter.py`: rule-based coreference trước; chỉ gọi LLM rewrite ngắn (`<=250` tokens) khi câu hỏi là follow-up mơ hồ; phát sinh sub-queries song ngữ khi cần.
  - Thay hard lexical gate bằng **high-precision lexical OR conditional semantic evidence** (kèm negative guard chống nhầm `Binary Search` vs `BST`, chống TOC-only, và giữ nguyên bảo vệ thực thể đặc thù Fix C để bảo toàn `8/8` negative controls!).

### 4.3. Workstream C — Shared Concept Inventory & Study Topics (`S3.3`)
- *Paper-Derived (P05):* Contrastive domain salience + đối sánh hạt giống $V_{\text{DSA}}$ vs $V_{\text{edu/boilerplate}}$ + gom cụm ngữ nghĩa bằng embedding (không dùng LLM sinh).
- *Engineering Adaptation:*
  - Định nghĩa schema chung `ConceptRecord` (`canonical_id`, `name`, `aliases`, `category`, `workspace_id`, `corpus_id`, `document_id`, `filename`, `sources[]`, `evidence_status: supported | mentioned_only | uncertain`, `extraction_method`, `fingerprint`).
  - Kết hợp 3 nguồn: PDF TOC/bookmarks + clean headings + trích xuất cụm đa từ VI/EN trên toàn bộ câu (không chỉ `next()` concept đầu) + tùy chọn embedding candidate discovery.
  - Endpoint mới `/api/study-topics` (**0 LLM calls mặc định**, cache theo scope/fingerprint, tự invalidate khi upload/delete/cleanup); giữ `/api/roadmap` và `/api/revision` tương thích ngược (đánh dấu legacy/deprecated rõ ràng, không dùng đồ thị prerequisite cũ làm danh sách Study Topics).

### 4.4. Workstream D — Token-Efficient Concept-Based & Planned Quiz (`S3.4`)
- *Paper-Derived (P03, P04):* Concept-grounded Quiz + stage-specific evidence digest (P03 `-Summary` insight) + Structured Question Blueprint cho 1–5 slots (P04 `SLMQ` insight) + 5-dim evaluation rubric.
- *Engineering Adaptation:*
  - Tái sử dụng `ConceptRecord` từ Study Topics để chọn đúng 2–4 đoạn tinh gọn cho từng concept (giảm mạnh prompt tokens lặp lại).
  - Sinh **Question Blueprint JSON** cục bộ (0 LLM calls) phân bổ `(slot, concept, dsa_attribute, cognitive_level, source_labels)` để tránh trùng ý và giảm số pass refill.
  - Giữ **kiểm chứng độc lập**: thêm **deterministic DSA solvers** (`quiz_solvers.py`) cho các dạng tính toán/trace chuẩn (ví dụ hash probing, BST/AVL/Heap thao tác cơ bản, Big-O đối chiếu) kết hợp independent LLM checker cho câu lý thuyết/khái niệm; tách `source_supports_principle` khỏi `example_answer_is_correct`.

### 4.5. Workstream E — Offline RAGChecker Diagnostics & Token/Latency Telemetry (`S3.5`)
- *Paper-Derived (P02):* Claim-level diagnostic metrics (`CR`, `CP`, `Faithfulness`, `CU`, `NS(I)`, `NS(II)`, `Hallucination`).
- *Engineering Adaptation:* Adapter offline trong `evaluation/diagnostics/ragchecker_adapter.py` + nhãn tự thiết kế `filter_rejected_true_evidence` (ghi rõ là adaptation); chuẩn hóa telemetry `tokens/answer`, `tokens/verified_question`, `calls/inventory`, `p50/p95 latency`.

---

## 5. Các module mã nguồn dự kiến chỉnh sửa (Sau khi được phê duyệt)

| Workstream | Module hiện có cần sửa | Module mới dự kiến |
|---|---|---|
| Core RAG (`S3.1`) | `configs/retrieval.mvp.yaml`, `backend/app/retrieval/hybrid_search.py`, `backend/app/document_processing/chunker.py`, `backend/app/prompts/dsa_prompts.py` | `.local-qa/state3/ablation_core_rag.py` |
| Chat RAG (`S3.2`) | `backend/app/schemas/contracts.py`, `backend/app/api/routes/chat.py`, `backend/app/orchestration/intent_router.py`, `chat_retrieval.py`, `request_flow.py`, `backend/app/generation/rag_engine.py`, `citations.py`, `frontend/api_client.py`, `frontend/screens/chat_ui.py` | `backend/app/orchestration/query_rewriter.py` |
| Study Topics (`S3.3`) | `backend/app/orchestration/study_evidence.py`, `backend/app/api/routes/revision.py`, `backend/app/api/routes/documents.py`, `backend/app/main.py`, `frontend/screens/revision_ui.py` | `backend/app/orchestration/concept_inventory.py`, `backend/app/api/routes/study_topics.py` |
| Quiz (`S3.4`) | `backend/app/generation/quiz_generator.py`, `backend/app/schemas/quiz_topics.py`, `backend/app/generation/study_output.py`, `frontend/screens/quiz_ui.py` | `backend/app/generation/quiz_blueprint.py`, `backend/app/generation/quiz_solvers.py` |
| Diagnostics (`S3.5`) | `backend/app/core/telemetry.py` | `evaluation/diagnostics/ragchecker_adapter.py` |

---

## 6. Checklist triển khai chi tiết State 3

- [ ] **S3.0 — Phê duyệt đặc tả & Khóa hợp đồng dữ liệu:** Duyệt đặc tả này; chốt schema `ConceptRecord`, `ChatRequest.history`, `StudyTopicsResponse`, `QuestionBlueprint`.
- [ ] **S3.1 — Core RAG Ablation & Tuning (Offline trước):** Đo A/B chunking (512–100 vs token-aware), overlap, `candidate_top_k` (10 vs 30), context budget (1,024 vs 2,048), prompt chống `NS(I)`.
- [ ] **S3.2 — Conversational & Semantic Chat RAG:** Triển khai `query_rewriter.py` (conditional), hỗ trợ `history` có kiểm soát scope, semantic evidence filter có negative guard, giữ nguyên `8/8` negative controls & citation validity `100%`.
- [ ] **S3.3 — Shared Concept Inventory & Study Topics:** Triển khai `concept_inventory.py` (0-LLM mặc định, `supported` vs `mentioned_only`), `/api/study-topics`, cache invalidation khi upload/delete/session cleanup, chuyển tab UI Final và bảo toàn tương thích ngược `/api/roadmap`.
- [ ] **S3.4 — Concept-Based & Blueprint Quiz + Deterministic Solvers:** Sửa topic gate (chặn `or`, `/`, rỗng), tích hợp `ConceptRecord`, `quiz_blueprint.py`, `quiz_solvers.py`, stage-specific evidence compression, giữ nguyên independent verification.
- [ ] **S3.5 — Offline RAGChecker Adapter & Efficiency Telemetry:** Xây adapter chẩn đoán offline, xuất bảng before/after về token efficiency (`tokens/answer`, `tokens/verified_question`, `calls/inventory`) và latency (`p50/p95`).
- [ ] **S3.6 — Kiểm thử tích hợp, A/B Evaluation & Bàn giao State 4:** Full regression (`0` lỗi mới), báo cáo A/B trung thực, cập nhật Human QA sheets.

---

## 7. Phụ thuộc & Thứ tự thực thi

```mermaid
flowchart LR
    S30["S3.0 Phê duyệt đặc tả & Contracts"] --> S31["S3.1 Core RAG Offline Ablation"]
    S30 --> S33["S3.3 Shared Concept Inventory & Study Topics"]
    S31 --> S32["S3.2 Conversational & Semantic Chat RAG"]
    S33 --> S34["S3.4 Concept-Based & Blueprint Quiz"]
    S32 --> S35["S3.5 RAGChecker Adapter & Telemetry"]
    S34 --> S35
    S35 --> S36["S3.6 A/B Experiments & State 4 Handover"]
```

---

## 8. Yêu cầu Unit & Integration Testing

- **Chat (`S3.2`):** C01–C08 (multi-turn follow-up, topic switch, cross-session isolation, paraphrase, `Binary Search` vs `BST`, citation `[99]` rejection, `8/8` negative controls).
- **Study Topics (`S3.3`):** Multi-concept trong 1 đoạn (`Binary Tree` + `Heap`), song ngữ VI/EN deduplication, phân biệt `supported` vs `mentioned_only` (TOC-only không được là `supported`), `0` Groq calls mặc định, upload/duplicate/delete/session-cleanup cache invalidation, tương thích ngược `/api/roadmap`.
- **Quiz (`S3.4`):** Topic gate (`Tree, BST & AVL` accept; `Tree or Graph`, `Tree / Graph`, `Tree &` reject), Blueprint diversity (không trùng mục tiêu giữa các slot), deterministic solver correctness, independent verifier không bị bypass, `generated_count == len(questions)`, quota/429/timeout handling.
- **Core RAG & Integrity:** Giữ nguyên 100% bộ test State 2 + B-03 (`520/520` tests + 5 negative tamper tests) và không chỉnh sửa frozen datasets/ground truth.

---

## 9. Tiêu chí nghiệm thu & Mục tiêu định lượng được phê duyệt (State 3 Acceptance Criteria — FG-01..FG-07)

*(Đây là mục tiêu kỹ thuật để đối chiếu thực nghiệm, không phải kết luận định sẵn; chỉ đánh dấu `PASS` sau khi có bằng chứng đo lường đối chứng + QA duyệt, không tự báo `PASS` chỉ từ mock.)*

| Hạng mục | Mục tiêu định lượng (Project Owner Approved Targets) |
|---|---|
| Embedding truncation rate | `<= 10%` (giảm từ `43.20%` trên `recursive_512_100`) |
| nDCG@5 (pool=30 matched) | `>= 0.70` |
| Complete evidence coverage | `>= 70%` (tăng từ `55.0%` tại `K=5`) |
| Original negative controls | `8/8` (`100%`) |
| Original HTTP edge cases | `9/9` (`100%`) |
| Paraphrase cases | Mục tiêu `3/3` |
| Citation range validity | `100%` |
| Study Topics precision / recall | Precision `>= 85%`, Recall `>= 75%` |
| TOC-only concepts bị gắn nhãn `supported` | `0` (`0%`) |
| Default Study Topics LLM calls | `0` |
| Quiz tokens / verified question | Giảm ít nhất `30%` so với baseline đối chứng |
| Quiz clean completion | `>= 6/8` sạch `5/5`, `>= 32/40` verified questions |
| Windows reliability & Full regression | `10/10` Windows reliability; `0` unresolved failures |

- **FG-01 (Core RAG):** Giảm rõ rệt embedding truncation rate so với `43.20%` mà không làm giảm `nDCG@5` (`>=0.70` trên A4 `pool=30`); nâng `Complete Evidence` ở top-context được đóng gói so với baseline `55.0%` (`K=5`).
- **FG-02 (Chat Conversational & Semantic):** Đạt 100% ca C01–C08; cải thiện xử lý paraphrase (`ROB_PARA_01..03`) và multi-turn follow-up mà **không** làm suy giảm `8/8` negative controls, `9/9` edge cases hay citation validity `100%`.
- **FG-03 (Study Topics):** Precision/Recall/F1 trên tập gold concept do người đọc tài liệu xác nhận; `0` LLM calls trên đường mặc định; `0%` TOC-only bị gắn nhãn `supported`; cache nhất quán khi upload/delete/reset.
- **FG-04 (Quiz Efficiency & Quality):** Giảm rõ rệt `tokens/verified_question` so với baseline State 2; giữ nguyên kiểm chứng độc lập; đạt tỷ lệ hoàn thành `5/5` sạch cao hơn baseline dưới cùng trần `8,000 TPM`; đánh giá bằng 5 chiều rubric + Human QA.
- **FG-05 (Provider & Stability):** `0` avoidable local/upstream 429 trong mô phỏng và live có kiểm soát; `10/10` Windows reliability.
- **FG-06 (Regression & Integrity):** `0` regression trên toàn bộ `pytest tests` (`520+` tests + test mới); `pip check` sạch; bảo toàn toàn bộ artifacts State 1 & State 2.
- **FG-07 (Handover):** Đủ báo cáo A/B, migration notes, Human QA sheets và snapshot đóng băng cho State 4.

---

## 10. Thiết kế thí nghiệm A/B & Ablation

| Chức năng | Baseline (Control) | Biến thể thí nghiệm (Treatment) | Dữ liệu đo cố định |
|---|---|---|---|
| **Core RAG** | A4 (`recursive_512_100`, `pool=10`, `K=5`) | (T1) `pool=30`; (T2) token-aware chunking; (T3) context budget `2,048` + Fig. 9 prompt | `questions_40.jsonl` + frozen corpus 54 tài liệu |
| **Chat RAG** | State 2 frozen (`55b0c04`) | (T1) + semantic filter; (T2) + conditional rewrite + multi-turn | `questions_40.jsonl` + `robustness_questions.jsonl` (20) + bộ multi-turn mới (15–20 chuỗi) |
| **Study Topics** | Heading-only (State 2 Fix B) | (T1) Heading + rules đa từ; (T2) + embedding candidate discovery & `supported`/`mentioned_only` | Tập gold concept trên mẫu tài liệu DSA (Human-annotated) |
| **Quiz** | State 2 (`55b0c04`) | (T1) + Concept digest; (T2) + Question Blueprint; (T3) + Deterministic solvers | `8` chủ đề Quiz gốc + raw `QZ_03` (`num_questions=5`, `8,000 TPM`) |

---

## 11. Chỉ số Hiệu quả Token & Độ trễ (Token Efficiency & Latency Metrics)

Mọi thí nghiệm A/B bắt buộc báo cáo đầy đủ:
- **Chat:** `tokens/answer` (prompt + completion + rewrite nếu có), `rewrite_trigger_rate`, `p50/p95 retrieval_ms`, `p50/p95 e2e_ms`.
- **Quiz:** `tokens/verified_question`, `provider_calls/quiz`, `refill_passes/quiz`, `deterministic_verified_ratio`, `p50/p95 e2e_ms`.
- **Study Topics:** `groq_calls/inventory` (mục tiêu `0`), `cold_build_ms`, `cache_hit_ms`.
- **Quota:** `local_tpm_wait_ms`, `local_rate_limit_count`, `upstream_429_count`, `tpd_consumed_pct`.

---

## 12. Rủi ro & Hạn chế

1. **Hạn mức ngày Groq TPD (`200,000` tokens/ngày trên gói free):** Rủi ro gián đoạn live A/B nếu chạy nhiều biến thể cùng ngày -> phải tối ưu & lọc biến thể hoàn toàn **offline** trước, chỉ chạy live có ngân sách phê duyệt cho cấu hình ứng viên tốt nhất.
2. **Độ trễ CPU reranker (`BAAI/bge-reranker-v2-m3` trên CPU):** Ở môi trường không có CUDA, `pool=30` tốn ~1.6–6s/truy vấn -> cần đo kỹ latency và cân nhắc bật GPU hoặc tối ưu batch size reranker.
3. **Đánh đổi giữa giảm false abstention và tăng hallucination (`NS(I)`):** Mọi nới lỏng lexical filter ở Chat đều phải đi kèm negative controls (`8/8`) và RAGChecker `Faithfulness`/`NS(I)`.
4. **Tính tương thích ngược API:** Giữ nguyên `/api/roadmap` và `/api/revision` hoạt động ổn định trong khi đưa `/api/study-topics` vào UI Final.

---

## 13. Yêu cầu bàn giao sang State 4 (Re-Evaluation & Human Validation)

- Commit SHA đóng băng của State 3 đã đạt `0` regression và được QA Lead ký duyệt.
- Bộ dữ liệu A/B before/after (State 1 vs State 2 frozen vs State 3) trên cùng corpus & mẫu số.
- Adapter `RAGChecker` offline sẵn sàng để State 4 chạy đánh giá toàn diện cùng ground truth đã được con người thẩm định (`human_validated=true`) và tập held-out độc lập.
- Lưu ý rõ các ca State 2 live còn treo (13 ca Quiz/Roadmap) nếu chưa chạy lại trước khi hợp nhất.

---

## 14. Đề xuất cập nhật Roadmap to Final tổng thể

| State | Phạm vi cập nhật đề xuất | Trạng thái |
|---|---|---|
| **State 1 — Evaluation** | Khóa baseline, 5 báo cáo, 10 biểu đồ hợp nhất, 34 biểu đồ gốc | `COMPLETED` |
| **State 2 — Backend Fixing** | 12 lỗi Backend + B-03 (`520/520` tests PASS, `8/8` negative controls, Chat A/B đạt ngưỡng) | **`FROZEN — PENDING LIVE ACCEPTANCE`** (còn 13 ca Quiz/Roadmap chờ TPD + B-04 Human QA) |
| **State 3 — RAG Optimization & Final Core** | Core RAG (chunking/pool/budget) + Conversational Chat (P01/P02) + Study Topics thay Roadmap (P05) + Concept/Blueprint Quiz (P03/P04) | **`INITIALIZED (PLANNING & RESEARCH READY)`** |
| **State 4 — Official Re-Evaluation** | Human-validated ground truth, held-out set, RAGChecker offline & so sánh chính thức State 1–2–3 | `NEXT AFTER STATE 3` |
| **State 5 — Frontend Final UI/UX** | Giao diện Final hoàn chỉnh cho Conversational Chat, Concept Quiz và Study Topics | `PLANNED` |
| **State 6 — Personalization & Accounts** | Tài khoản, tiến độ học tập bền vững, **Personalized Learning Path / Roadmap** | `PLANNED` |
| **State 7 & 8 — Security, Deployment & Final Docs** | Bảo mật toàn hệ thống, triển khai production, báo cáo & bảo vệ đồ án | `PLANNED` |
