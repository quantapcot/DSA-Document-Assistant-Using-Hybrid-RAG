# FINAL PAPER-TO-CODE MAPPING (STATE 3 — RAG OPTIMIZATION)

**Ngày lập:** 2026-12-03 (Asia/Saigon)  
**Nhánh làm việc:** `feat/state-3-rag-optimization` (khởi tạo từ checkpoint đóng băng State 2 `13377120f7fe059acd267fc7e89d14d2c937c243` / mã nguồn đã kiểm chứng `55b0c046eabf66ab854d654e5f63e6ce2caba70e`)  
**Nguyên tắc khoa học:** Phân tách rạch ròi giữa **phương pháp nguyên bản từ bài báo (Paper-Derived)** và **điều chỉnh kỹ thuật cho hệ thống DSA (Engineering Adaptation)**; không khẳng định mức cải thiện trước khi chạy thực nghiệm đối chứng trên corpus DSA.

---

## Tổng quan 5 bài báo đã đọc toàn văn (`docs/papers/final/`)

| ID | Tệp PDF (số trang) | Bài báo, Tác giả & Hội nghị | Chức năng đích | Mức áp dụng |
|---|---|---|---|---|
| **P01** | `01_Query_Rewriting_RAG.pdf` (13 trang) | *Query Rewriting for Retrieval-Augmented Large Language Models* — Ma et al. (SJTU, MSRA, Azure AI), **EMNLP 2023** | Chat RAG (Query Rewriting & Multi-turn) | **Adaptation** (conditional rewrite; không train T5-PPO) |
| **P02** | `02_RAGChecker.pdf` (29 trang) | *RAGChecker: A Fine-grained Framework for Diagnosing Retrieval-Augmented Generation* — Ru et al. (Amazon AWS AI, SJTU, Westlake), **NeurIPS 2024** | Chat RAG + Offline Evaluation Diagnostics | **Adaptation** (offline claim-level diagnostic adapter + prompt/chunk insights; không chạy online hot path) |
| **P03** | `03_ConQuer.pdf` (13 trang) | *ConQuer: A Framework for Concept-Based Quiz Generation* — Fu et al. (Stanford, UCSD), **NAACL 2025 SRW** | Quiz Generation | **Adaptation** (concept-grounded + stage summary + 5-dim rubric; thay Wikipedia bằng scoped DSA corpus + thêm verifier độc lập) |
| **P04** | `04_Planning_First_Question_Second.pdf` (15 trang) | *Planning First, Question Second: An LLM-Guided Method for Controllable Question Generation* — Li & Zhang (HIT), **Findings of ACL 2024** | Quiz Generation | **Adaptation** (structured JSON question blueprint cho 1–5 MCQs; không fine-tune BART/T5 và không paraphrase từng điểm) |
| **P05** | `05_Concept_Extraction.pdf` (11 trang) | *Automatic concept extraction for learning domain modeling: A weakly supervised approach using contextualized word embeddings* — De Kuthy et al. (IWM Tübingen, TUM), **BEA 2025** | Study Topics + Shared Concept Inventory | **Adaptation** (contrastive salience + dual-seed/embedding candidate discovery kết hợp heading/metadata; hỗ trợ cụm đa từ VI/EN, 0-LLM mặc định) |

---

## 1. P01 — Query Rewriting for Retrieval-Augmented LLMs (EMNLP 2023)

- **Nguyên lý thực tế (Paper-Derived):** Kiến trúc `Rewrite–Retrieve–Read` chèn bước viết lại truy vấn $\tilde{x}$ (có thể trả `None`, 1 truy vấn hoặc nhiều truy vấn phân tách bằng `;`) trước retriever. Hai biến thể: (1) Frozen LLM few-shot ICL (`gpt-3.5-turbo`), (2) Small trainable rewriter (`T5-large` 770M) warm-up từ mẫu đúng + RL PPO với reward $R_{\text{lm}} - \beta \text{KL}(\pi_\theta \| \pi_0)$ ($R_{\text{lm}} = \text{EM} + \text{F1} + \text{Hit}$).
- **Kết quả & Giả định gốc:** HotpotQA EM tăng `30.47 -> 32.80` (LLM) / `34.38` (PPO); AmbigNQ BM25 hit tăng `76.4% -> 82.2%`; PopQA adaptive `None` F1 `78.7%`. Giả định: truy vấn đơn lượt tiếng Anh, có tập huấn luyện lớn (13k–90k mẫu), không có ràng buộc 8K TPM.
- **Hạn chế:** Không xử lý hội thoại nhiều lượt tự nhiên (single-turn), `T5-large` tiếng Anh không hỗ trợ dấu tiếng Việt, PPO đòi hỏi hàng nghìn rollout không khả thi dưới 8K TPM.
- **Phần thích ứng kỹ thuật (Engineering Adaptation):**
  - Chỉ kích hoạt rewrite khi truy vấn là **follow-up mơ hồ** (chứa đại từ `"nó"`, `"thuật toán đó"`, `"cách trên"`, `"it"`, `"that"`) hoặc truy vấn dài/phức tạp nhiều ý chưa rõ anchor. Câu hỏi đã tự đủ nghĩa -> **0 LLM rewrite calls** (kế thừa cơ chế adaptive `None`).
  - Hỗ trợ `history` giới hạn (`recent_turns`, validate theo session/scope) để phân giải thành standalone retrieval query (ưu tiên rule-based coreference trước, fallback 1 call ngắn có budget nhỏ `<=300` tokens); giữ `original_query` cho bước generation.
  - Phát sinh `;`-separated sub-queries song ngữ VI/EN cho câu hỏi so sánh/đa khái niệm để BM25 + Qdrant + RRF + BGE reranker tăng recall mà không tăng số lần gọi LLM.
- **Ánh xạ mã nguồn:** `backend/app/schemas/contracts.py` (`ChatRequest.history`), `backend/app/api/routes/chat.py`, `backend/app/orchestration/intent_router.py`, `backend/app/orchestration/chat_retrieval.py`, `backend/app/orchestration/request_flow.py`, `frontend/api_client.py`, `frontend/screens/chat_ui.py`.
- **Rủi ro & Cách đo:** Rủi ro rewrite làm lệch ý định/lộ thông tin sang chủ đề khác hoặc tốn thêm token. Đo bằng A/B trên 40 câu Chat + bộ multi-turn/paraphrase (false abstention, groundedness, latency, rewrite trigger rate, tokens/answer).

---

## 2. P02 — RAGChecker (NeurIPS 2024)

- **Nguyên lý thực tế (Paper-Derived):** Khung chẩn đoán mịn cấp **claim-level entailment** trên nền `RefChecker` (`Llama3-70B-Instruct`): tách phản hồi $m$ và ground truth $gt$ thành tập claims, phân loại `r-chunk` vs `irr-chunk`, đo tách bạch **Retriever** (`Claim Recall`, `Context Precision`) và **Generator** (`Faithfulness`, `Context Utilization`, `Relevant Noise Sensitivity NS(I)`, `Irrelevant Noise Sensitivity NS(II)`, `Hallucination`, `Self-Knowledge`).
- **Kết quả & Giả định gốc:** Meta-evaluation trên 280 cặp đạt Pearson/Spearman Overall `61.93 / 60.90` (vượt xa RAGAS/TruLens/ARES). Phát hiện cốt lõi: (1) `NS(I)` (`26.2–36.5%`) lớn gấp `5–10x` `NS(II)` (`3.5–6.1%`); (2) chunk trung bình + ít $k$ (ví dụ 300 tokens @ $k=10$) cho Context Precision tốt hơn chunk nhỏ + $k$ lớn dưới cùng context budget; (3) overlap `0.0 vs 0.2 vs 0.4` ít tác động lên F1/CR; (4) prompt tư duy phản biện (Fig. 9) tăng `Faithfulness` (`92.2 -> 93.6`) và `CU` (`59.2 -> 63.7`).
- **Hạn chế:** Đòi hỏi $gt$ dài, tốn nhiều LLM calls/mẫu (không thể chạy online dưới 8K TPM), mặc định chỉ tiếng Anh và không tách `Neutral` vs `Contradiction`.
- **Phần thích ứng kỹ thuật (Engineering Adaptation):**
  - Xây dựng **offline diagnostic adapter** trong `evaluation/diagnostics/ragchecker_adapter.py` xuất `(query, gt_answer, answer, retrieved_chunks, raw_hits, accepted_hits)` để chẩn đoán lỗi do Retriever vs Filter (`filter_rejected_true_evidence` — nhãn tự thiết kế, ghi rõ không phải metric nguyên bản của RAGChecker) vs Generator.
  - Áp dụng trực tiếp 2 kết luận thực nghiệm của P02 vào Core RAG & Prompting: (1) chọn ít chunk chính xác cao sau BGE reranker + kiểm soát context budget thay vì đổ nhiều chunk nhiễu; (2) áp dụng hướng dẫn chống nhiễu `NS(I)` kiểu Fig. 9 vào `backend/app/prompts/dsa_prompts.py` và đánh giá A/B giữa `CU` và `NS(I)`.
- **Ánh xạ mã nguồn:** `evaluation/diagnostics/` (mới, offline), `backend/app/prompts/dsa_prompts.py`, `backend/app/generation/rag_engine.py`, `backend/app/orchestration/chat_retrieval.py`.
- **Rủi ro & Cách đo:** Rủi ro cross-lingual entailment phạt nhầm bản dịch VI/EN đúng. Kiểm chứng bằng bộ đánh giá offline song ngữ + đối chiếu Human QA.

---

## 3. P03 — ConQuer (NAACL 2025 SRW)

- **Nguyên lý thực tế (Paper-Derived):** Pipeline 4 bước `Concept Extraction -> External Knowledge Retrieval (chunk=128, overlap=50, top_k=3) -> Summarization -> Quiz Generation (3 MCQs)` và rubric chấm 5 chiều (`Educational Value`, `Diversity`, `Area Relevance`, `Difficulty Appropriateness`, `Comprehensiveness`).
- **Kết quả & Giả định gốc:** `GPT-4o-mini` đạt `77.52%` pairwise win rate (`+4.8%` điểm TB). Kết quả ablation quan trọng nhất: **bỏ bước `Summary` (`-Summary`) gây sụt điểm mạnh nhất (`-5.42%`, Avg `75.70 -> 71.60`)**, bỏ `Concept Extraction` giảm `-2.66%`.
- **Hạn chế:** Không có runtime verification (luôn đặt đáp án đúng ở Option A!), dựa vào Wikipedia ngoài tài liệu, không đánh giá bởi con người, 3–4 bước LLM tuần tự dễ vượt 8K TPM.
- **Phần thích ứng kỹ thuật (Engineering Adaptation):**
  - Thay nguồn Wikipedia bằng **Scoped DSA Concept Inventory** (`ConceptRecord` từ tài liệu đã upload) — đảm bảo 100% nguyên lý bám sát slide, không trôi ngoài phạm vi môn học.
  - Áp dụng phát hiện `-Summary` bằng **stage-specific evidence selection / compact concept digest** (chọn đúng 2–4 đoạn tinh gọn cho từng concept thay vì nhồi 16 chunk thô vào mọi bước) để giảm token mạnh mà không mất chứng cứ.
  - Bổ sung **independent verification** (deterministic DSA solver cho bài tính toán/trace + independent LLM checker cho câu lý thuyết) và xáo trộn vị trí đáp án.
  - Tái sử dụng 5 chiều rubric của ConQuer làm thang chấm chất lượng Quiz trong đánh giá offline/Human QA.
- **Ánh xạ mã nguồn:** `backend/app/generation/quiz_generator.py`, `backend/app/orchestration/study_evidence.py`, `backend/app/orchestration/request_flow.py`, `backend/app/schemas/quiz_topics.py`.

---

## 4. P04 — Planning First, Question Second / PFQS (Findings of ACL 2024)

- **Nguyên lý thực tế (Paper-Derived):** Tách QG thành 2 pha: (1) sinh **Answer Plan** theo thuộc tính nội dung (`attribute`) và 2 trục độ khó (`local/summary`, `explicit/implicit`), (2) sinh câu hỏi có điều kiện trên plan.
- **Kết quả & Giả định gốc:** Trên `FairytaleQA`, PFQS vượt `DQAG` (`+0.159` ROUGE-L MAP@1); đặc biệt trên `SLMQ` (nhiều câu hỏi cùng nhãn), Prompt-only chỉ đạt `0.385` còn `+Prompt,Plan` đạt **`0.443`**, và zero-shot LLM tăng độ tuân thủ `ex_or_im` thêm **`+13–14%`**.
- **Hạn chế:** Chỉ sinh open-ended QA (không có MCQ/distractors), giả định văn xuôi liên tiếp 3 câu (`s_{j-1}, s_j, s_{j+1}`), dùng MiniLM + luật stopword tiếng Anh, và paraphrase từng điểm bằng nhiều call LLM.
- **Phần thích ứng kỹ thuật (Engineering Adaptation):**
  - Chuyển đổi Answer Plan thành **JSON Question Blueprint** tạo **cục bộ (0 LLM calls)** hoặc gộp 1 bước gọn cho `1..5` slots: `(slot, concept_id, dsa_attribute in {definition, complexity, trace, edge_case, comparison}, cognitive_level in {recall, understand, apply}, source_labels)`.
  - Dùng Blueprint để cưỡng bức **đa dạng hóa ngay từ đầu** (mỗi slot nhận 1 concept/góc độ khác nhau -> giảm trùng lặp, giảm vòng refill tốn token từ 3 pass xuống 1–2 pass!).
  - Kết hợp **deterministic DSA solvers** (cho các dạng tính toán/trace có thể kiểm chứng toán học như hash linear probing, BST insertion/traversal, Big-O lookup) + independent LLM checker cho các dạng suy luận mở.
- **Ánh xạ mã nguồn:** `backend/app/generation/quiz_generator.py`, `backend/app/generation/quiz_blueprint.py` (mới), `backend/app/generation/quiz_solvers.py` (mới, deterministic), `backend/app/generation/study_output.py`.

---

## 5. P05 — Automatic Concept Extraction / GlossEx (BEA 2025)

- **Nguyên lý thực tế (Paper-Derived):** Pipeline `GlossEx` gồm 4 bước không dùng LLM sinh: (1) POS-tag/lemmatize, (2) lọc từ vựng nổi bật so với corpus ngôn ngữ phổ thông (Lemay et al., 2005, tần suất $\ge 4$), (3) BERT contextualized embedding theo câu + agglomerative clustering ($|S|/4$ cụm), (4) lọc cụm theo khoảng cách Euclidean trên fastText giữa 2 danh sách hạt giống nhiễu $V_{\text{target}}$ vs $V_{\text{edu}}$.
- **Kết quả & Giả định gốc:** Trên 28 sách giáo khoa kinh tế tiếng Đức, `GlossEx-subtlex` đạt **F1 `0.559`** (P `0.518`, R `0.645`), vượt xa `tf-idf` (`0.230`), `RAKE` (`0.283`) và `Glossary` (`0.382`), tiệm cận `Supervised` (`0.589`).
- **Hạn chế:** Chỉ trích xuất **từ đơn (single-word noun/verb)**, bỏ qua hoàn toàn cấu trúc heading/metadata của tài liệu, loại bỏ khái niệm xuất hiện `< 4` lần, Precision ~0.52–0.54 (lẫn từ phổ thông), không có provenance/chunk mapping.
- **Phần thích ứng kỹ thuật (Engineering Adaptation):**
  - Xây dựng **Shared Concept Inventory (`ConceptRecord`)** thay thế Learning Roadmap bằng **Study Topics** trên đường mặc định **0 LLM calls**:
    1. **Structural Heading & Metadata Mining:** Trích xuất từ PDF bookmarks/TOC, `section` metadata, và heading sạch (kế thừa bộ lọc chống rác của Fix B State 2).
    2. **Multi-word Bilingual DSA Candidate Discovery:** Mở rộng vượt hạn chế từ đơn của P05 bằng trích xuất cụm đa từ VI/EN (longest-match alias + n-gram noun phrases + tái sử dụng embedding MiniLM hiện có để gom cụm/khám phá khái niệm mới với đối sánh hạt giống $V_{\text{DSA}}$ vs $V_{\text{pedagogical\_boilerplate}}$).
    3. **Evidence Status Classification:** Tách rõ `supported` (có định nghĩa/giải thích/thuật toán/ví dụ thực chất) khỏi `mentioned_only` (chỉ nhắc tên thoáng qua hoặc nằm trong TOC) và `uncertain` — không giả định thứ tự slide là thứ tự prerequisite!
    4. **Cache theo scope/fingerprint:** Gắn `workspace_id`, `corpus_id`, `document_version`, tự động invalidate khi upload/delete/session cleanup.
- **Ánh xạ mã nguồn:** `backend/app/document_processing/` (metadata/TOC), `backend/app/orchestration/concept_inventory.py` (mới), `backend/app/orchestration/study_evidence.py`, `backend/app/generation/study_planner.py`, `backend/app/api/routes/study_topics.py` (mới), `backend/app/api/routes/revision.py` (giữ tương thích ngược legacy), `backend/app/schemas/contracts.py`, `frontend/screens/revision_ui.py`.
