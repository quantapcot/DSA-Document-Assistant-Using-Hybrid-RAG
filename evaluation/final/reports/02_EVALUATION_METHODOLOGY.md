# 02 — PHƯƠNG PHÁP LUẬN ĐÁNH GIÁ (EVALUATION METHODOLOGY)

Tài liệu này giải thích lý do thiết kế từng nhóm thực nghiệm, quy trình chuẩn bị dữ liệu và Ground Truth, ý nghĩa toán học của các chỉ số đo lường, và các quy tắc kiểm soát tính trung thực khoa học áp dụng xuyên suốt dự án.

---

## 1. Triết Lý & Mục Tiêu Đánh Giá

Hệ thống **DSA Document Assistant Using Hybrid RAG** tích hợp đồng thời nhiều phân hệ phức tạp: xử lý tài liệu/OCR, truy xuất lai (BM25 + Dense + RRF + Cross-Encoder Reranker), đóng gói ngữ cảnh, sinh câu trả lời đa lượt, sinh đề trắc nghiệm, trích xuất chủ đề & lộ trình ôn tập, AI Code Tutor và chấm code trực tuyến qua Judge0. Vì mỗi tầng lỗi có thể che khuất tầng lỗi khác (ví dụ lỗi `intent_router` ở AC-04 che khuất hoàn toàn năng lực của `A4` Hybrid Rerank), quy trình đánh giá được thiết kế theo **chiến lược phân tầng (Layered Evaluation)**:

1. **Tầng 1 — Corpus, Chunking, Indexing & OCR:** Kiểm chứng chất lượng đầu vào trước khi truy xuất (độ phủ nguồn, cắt cụt tokenizer, provenance, CER/WER và tỷ lệ OCR một phần).
2. **Tầng 2 — Retrieval & Evidence Packing (Độc lập với LLM):** Đo chất lượng xếp hạng (`nDCG`, `MRR`, `Recall`) và độ đầy đủ bằng chứng (`CER@15`, `Packed CER`) với `0` chi phí LLM để loại bỏ nhiễu sinh văn bản.
3. **Tầng 3 — Generation & Study Features (Controlled → Live Groq):** Đo chất lượng sinh câu trả lời, Quiz, Roadmap, AI Tutor, Conversational RAG trên cả môi trường kiểm soát (offline/mock) và môi trường thật (`openai/gpt-oss-120b` qua Groq API).
4. **Tầng 4 — Robustness, Safety, Performance & Full-Stack Acceptance:** Kiểm chứng phòng thủ prompt injection, từ chối ngoài phạm vi, cô lập tài khoản, độ trễ/token, hồi quy tự động và hạ tầng thật (Docker, PG16, Qdrant `v1.20.3`, Judge0 VM, Chrome E2E).

---

## 2. Chuẩn Bị Dữ Liệu & Xây Dựng Ground Truth

| Bộ dữ liệu | Quy mô & Thành phần | Quy trình xây dựng & Đóng băng | Mức xác minh |
|---|---|---|---|
| **Frozen DSA Corpus v1** | `54` tài liệu PDF/DOCX (`1.733` trang chuẩn hóa), `6.366` Recursive chunks / `13.390` Adaptive chunks / `9.763` Token-Aware chunks | Làm sạch văn bản, bảo toàn metadata `(doc_id, filename, page)`, kiểm tra `0` lỗi provenance | `MACHINE_VERIFIED` |
| **Q40 Benchmark (`v1` → `v3`)** | `40` câu hỏi DSA song ngữ (`24` VI + `16` EN), `91` Knowledge Units (KUs), `107` source evidence spans | Khởi tạo ở Stage 03 (`9.068` nhãn pooled `Judged@60=1,000`); nâng cấp `v3` với yêu cầu KU `single`/`alternative`/`jointly_necessary` | `state7_v2` PO Signed-Off |
| **Held-Out 20 (`HO20 v2`)** | `20` câu hỏi DSA độc lập không dùng để tinh chỉnh tham số retrieval | Xây dựng riêng ở State 4 để kiểm tra khả năng tổng quát hóa; công khai minh bạch việc quan sát sơ bộ offline (không tuning) | `state7_v2` PO Signed-Off |
| **Retrieval Judgments v2** | `2.219` cặp `(query, chunk)` chấm mù đôi trên thang `0/1/2/3` | Giải quyết toàn bộ `4` cặp `PENDING` từ State 4 → `0 PENDING` trong `state7_v2` | **`HUMAN_VERIFIED` (PO)** |
| **Concept Inventory GT v2** | `107` khái niệm DSA nguyên tử (`91` supported, `9` mentioned-only, `7` absent, `0` PENDING) | Tách 3 khái niệm kép (`REF-IND-03/05/09`) và chốt toàn bộ 16 mục `PENDING` bởi Project Owner (`2026-12-13`) | **`HUMAN_VERIFIED` (PO)** |
| **Robustness & Negative Controls** | `27` ca (`22` eligible + `5` negative controls: `4` confirmed unanswerable + `1` re-adjudicated `ROB_UNANS_01`) | Bao phủ OOD, Unanswerable, Prompt Injection, Distractor, Paraphrase, Typo/Noisy, Multi-turn | **`HUMAN_VERIFIED` (PO)** |
| **Conversational Benchmark (S8.2)** | `32` kịch bản / `112` lượt song ngữ VI–EN (follow-up, topic-switch, coreference, safety) | Đóng băng tại `evaluation/conversational/benchmark_scenarios.json`; chạy apples-to-apples qua `--backend-path` | `VERIFIED_RAW` |
| **Quiz Benchmark (S8.4)** | `10` kịch bản (`4` Dev + `4` Held-Out + `2` Abstention) + `600` property seeds + `3` chủ đề Live (`15` câu/chế độ) | Tách Dev/Held-Out trước khi chỉnh sửa code để tránh overfitting prompt | `VERIFIED_RAW` |
| **Real-World OCR & Practice** | `7` mẫu OCR tổng hợp + `6` bộ slide DSA thật (`425` trang); `18` bài DSA (`54` public + `164` hidden testcases) | Private hidden bundle giữ ngoài Git (SHA-256 ghim trong `golden.json`) chống rò rỉ đáp án | `REAL_INTEGRATION` |

---

## 3. Ý Nghĩa & Công Thức Tính Các Nhóm Chỉ Số

### 3.1. Truy xuất Thông tin (Information Retrieval)
- **Precision@K & Pooled Recall@K:** Tỷ lệ chunk liên quan trong Top-K và tỷ lệ chunk liên quan tìm thấy trên tổng tập ứng viên đã gán nhãn (pooled).
- **MRR@K (Mean Reciprocal Rank):** Trung bình nghịch đảo thứ hạng của kết quả liên quan đầu tiên: $\text{MRR}@K = \frac{1}{|Q|} \sum_{q=1}^{|Q|} \frac{1}{\text{rank}_q}$.
- **Graded nDCG@K:** Đánh giá chất lượng xếp hạng có trọng số theo bậc liên quan $rel_i \in \{0, 1, 2, 3\}$:
  $$\text{DCG}@K = \sum_{i=1}^{K} \frac{2^{rel_i} - 1}{\log_2(i + 1)}, \qquad \text{nDCG}@K = \frac{\text{DCG}@K}{\text{IDCG}@K}$$
- **Judged@K:** Tỷ lệ vị trí Top-K có nhãn Ground Truth (`1,000` đảm bảo không bị thiên lệch do tài liệu chưa gán nhãn).

### 3.2. Bao phủ Bằng chứng & Đóng gói Ngữ cảnh (Evidence & Context Packing)
- **Evidence Recall@K & Knowledge Unit (KU) Coverage:** Tỷ lệ đơn vị kiến thức bắt buộc của câu hỏi được tìm thấy trong Top-K.
- **Complete Evidence Rate (`CER@K`):** Tỷ lệ câu hỏi mà tập Top-K bao phủ **đồng thời tất cả (AND)** các KU bắt buộc (có xét quan hệ `alternative` / `jointly_necessary`).
- **Packed Complete Evidence Rate (`Packed CER`):** Tỷ lệ câu hỏi giữ nguyên đủ bằng chứng bắt buộc **sau khi** đi qua bộ lọc trùng lặp và giới hạn ngân sách ngữ cảnh (`<= 2.560` tokens ở State 6.8.2).

### 3.3. Chất lượng Sinh, Trích dẫn & Tính trung thực
- **Citation-Label Validity (6 lớp — `G4-09`):** Kiểm tra tất định mọi nhãn `[k]` trong câu trả lời đều hợp lệ, trỏ đúng nguồn tồn tại, không rò rỉ nhãn ngoài biên và phân biệt cú pháp mảng code (`arr[0]`, `[7]`).
- **Citation Faithfulness (`G4-10`) & Diagnostic Proxies:** Tỷ lệ phát biểu (claims) trong câu trả lời được ngữ cảnh trích dẫn trực tiếp hỗ trợ (entailed). Báo cáo phân tách rành mạch giữa LLM NLI (`RAGChecker` State 4) và heuristic `lexical_entailment_proxy` (State 8.2).
- **False Abstention (`G4-08`):** Tỷ lệ câu hỏi có bằng chứng hợp lệ trong corpus nhưng hệ thống lại từ chối trả lời.

### 3.4. Quiz, Study Topics, Roadmap & Conversational RAG
- **Quiz:** Phân tách **Generated Yield** (số câu tạo ra / số câu yêu cầu), **Clean Full-Set Rate** (tỷ lệ bộ đạt đủ `5/5` câu sạch), **Joint Semantic PASS** (đạt đồng thời 7 chiều đúng kiến thức, đúng đáp án, duy nhất đáp án, giải thích nhất quán, không lộ nguồn ẩn, đúng chủ đề, grounding), và **Cross-Attempt Duplication** (tỷ lệ câu lặp lại giữa 2 lần sinh liên tiếp).
- **Study Topics:** Precision và Recall trên tập khái niệm `supported` của `state7_v2` (có tính khoảng bất định khi còn `PENDING` ở State 4).
- **Roadmap:** Tách biệt **DAG cấu trúc hợp lệ** (không chu trình theo thuật toán Kahn) với **trình tự sư phạm & grounding** (không đặt chủ đề nâng cao làm tiên quyết cho nền tảng, `0` `unsupported_excerpt`).
- **Thống kê:** Paired Bootstrap (`B = 10.000` mẫu lặp) cho khoảng tin cậy 95% (95% CI) và hiệu chỉnh đa kiểm định **Holm-Bonferroni** ($\alpha = 0,05$).

---

## 4. Quy Tắc Phân Tách Giao Thức & Tính Trung Thực Khoa Học

Toàn bộ bộ tài liệu `evaluation/final/` tuân thủ nghiêm ngặt 10 ranh giới phân tách sau:
1. **Offline vs Live:** Không bao giờ đánh đồng độ trễ/độ chính xác trên mock LLM offline với kết quả gọi Groq API thực tế.
2. **Mocked vs Real Provider / Infrastructure:** Phân tách rõ unit test/MSW với kiểm thử trên PostgreSQL 16, Qdrant `v1.20.3`, Docker Compose và Judge0 Ubuntu VM thật.
3. **Retrieval-Only vs End-to-End:** Tách biệt hiệu năng truy xuất thuần (`nDCG`, `CER@15`) với chất lượng sinh câu trả lời cuối cùng.
4. **Q40 vs HO20 vs các tập benchmark khác:** Không gộp chung mẫu số của Q40 v1, Q40 v3, HO20 v2 và tập mẫu nhỏ State 8.4 (`n=3`).
5. **Human-Confirmed vs AI-Assisted:** Chỉ `G4-02` (Ground Truth v2) và `G4-16` (HTTP Edge Cases) + `34` đơn vị QA State 4 là `HUMAN_VERIFIED`; mọi đánh giá ngữ nghĩa live của State 7/8 giữ nghiêm nhãn `human_verified = false`.
6. **Structural Validation vs Semantic Validation:** `HTTP 200`, JSON hợp lệ hoặc DAG không chu trình **không** đồng nghĩa với đúng ngữ nghĩa.
7. **Estimated vs Reserved vs Reported Tokens:** Phân biệt rõ ước lượng nội bộ (`provider_budget.estimate_tokens`), ngân sách giữ chỗ (`reserved`), và số đo thực tế từ API (`usage.total_tokens`).
8. **Logical LLM Calls vs Actual Provider Calls:** Tách riêng số bước suy luận logic với tổng số request HTTP thực tế (bao gồm retry/429).
9. **Generated Yield vs Verified Yield:** Phân biệt số câu hỏi sinh ra với số câu vượt qua kiểm định ngữ nghĩa.
10. **Hoàn thành thực nghiệm vs Đạt ngưỡng chất lượng:** Chạy đủ 100% kịch bản (như State 4 `158/158`) chỉ có nghĩa là hoàn tất đo kiểm, **không** biến `FAIL` hoặc `BLOCKED` thành `PASS`.
