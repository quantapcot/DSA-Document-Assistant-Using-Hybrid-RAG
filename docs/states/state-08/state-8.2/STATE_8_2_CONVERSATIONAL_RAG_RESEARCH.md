# STATE 8.2 — CONVERSATIONAL RAG RESEARCH & ARCHITECTURE DESIGN (PHASE B)

- **Repository:** `DSA-Document-Assistant-Using-Hybrid-RAG`
- **Branch:** `feat/state-8-2-conversational-rag`
- **Date:** `2026-12-15`

---

## 1. Tổng quan Tài liệu Nghiên cứu (Paper-Grounded Analysis)

### 1.1. Paper nền tảng trong repository: *Query Rewriting for Retrieval-Augmented Large Language Models* (`docs/papers/final/01_Query_Rewriting_RAG.pdf`)
- **Tác giả & Hội nghị:** Xinbei Ma, Yeyun Gong, Pengcheng He, Hai Zhao, Nan Duan — **EMNLP 2023** (pp. 5303–5315).
- **Ý tưởng cốt lõi:** Đề xuất mô hình **Rewrite–Retrieve–Read** thay vì *Retrieve-then-Read* truyền thống nhằm thu hẹp khoảng cách ngữ nghĩa giữa câu hỏi đầu vào $x$ và truy vấn tìm kiếm $\tilde{x}$ phù hợp cho retriever đóng băng (frozen retriever) và reader LLM hộp đen (black-box reader).
- **Phát hiện thực nghiệm quan trọng áp dụng trực tiếp cho hệ thống của chúng ta:**
  1. **Tách biệt $x$ (original input) và $\tilde{x}$ (retrieval query):** Bước *Read* luôn đọc `[doc, x]` (bằng chứng truy xuất + câu hỏi gốc của người dùng), không dùng $\tilde{x}$ để thay thế hoàn toàn ý định gốc $x$.
  2. **Adaptive "None" retrieval:** Trong phân tích trên AmbigNQ (§6.1, trang 8), việc dự đoán truy vấn `"None"` khi không cần truy xuất mới đạt F1 `78.7%` (LLM rewriter) trên tập các mẫu mà truy xuất dư thừa làm giảm chất lượng — củng cố tính hợp lý của nhánh bỏ qua retrieval (ví dụ lời chào, câu hỏi làm rõ hoặc tái sử dụng bằng chứng đủ mạnh).
  3. **Ràng buộc tài nguyên của bản Trainable Rewriter (T5-large + PPO):** Dù trainable rewriter (770M params) cải thiện Hit Ratio từ `76.4%` lên `82.2%` trên AmbigNQ, việc huấn luyện & vận hành thêm một mô hình 770M tham số trên CPU Docker local sẽ làm tăng mạnh RAM và độ trễ khởi động, không phù hợp với ràng buộc triển khai local của đồ án.

### 1.2. Các hướng nghiên cứu liên quan về Conversational RAG & Adaptive Retrieval
1. **Conversational Query Rewriting (CQR) — QReCC / CONQRR / CHIQ:**
   - *CONQRR* (Wu et al., EMNLP 2022) tối ưu CQR bằng RL theo retrieval metric.
   - *CHIQ* (Mo et al., EMNLP 2024) tách bước làm giàu/giải quyết nhập nhằng lịch sử hội thoại trước khi viết lại truy vấn, chỉ ra rằng việc đưa toàn bộ lịch sử thô vào rewriter dễ gây nhiễu chủ đề (topic drift) và tốn token.
2. **Conversational Dense Retrieval — ConvDR (Yu et al., SIGIR 2021):**
   - Huấn luyện dual-encoder để mã hóa trực tiếp lịch sử hội thoại thành vector truy vấn mà không cần bước viết lại văn bản.
   - **Đánh giá phù hợp:** Đòi hỏi thay đổi hoặc fine-tune encoder và ảnh hưởng tới nhánh BM25 (không tương thích trực tiếp với nguyên tắc giữ nguyên `intfloat/multilingual-e5-small` + BM25 PyVi trong State 8.2).
3. **Adaptive Retrieval — Adaptive-RAG (Jeong et al., NAACL 2024):**
   - Định tuyến động chiến lược truy xuất theo độ phức tạp và nhu cầu thông tin của truy vấn (`no retrieval` / `single-step` / `multi-step`), tránh lãng phí tài nguyên cho câu hỏi đơn giản mà vẫn đảm bảo độ phủ cho câu hỏi phức tạp.
4. **History Selection & Context Compression:**
   - Thay vì nhồi toàn bộ lịch sử vào prompt, chỉ chọn các lượt liên quan đến chủ đề hiện tại (dựa trên thực thể, độ gần thời gian và tương đồng ngữ nghĩa nhẹ), đồng thời tách biệt rạch ròi lịch sử hội thoại khỏi tài liệu xác minh để giảm hiện tượng *hallucination* và *prompt injection* qua lịch sử.

---

## 2. So sánh Ba Hướng Kiến trúc

| Tiêu chí đánh giá | Hướng 1: Rule-based hiện tại (`b5727b87`) | Hướng 2: Pure LLM-based CQR (mọi lượt đều gọi LLM rewrite) | Hướng 3 (ĐƯỢC CHỌN): Hybrid Contextual Resolution + Selective History + Adaptive Retrieval |
| --- | --- | --- | --- |
| **Chất lượng xử lý follow-up tự nhiên** | Thấp: gãy ở tham chiếu ẩn (`"trường hợp đó"`, `"đơn giản hơn đi"`, `"cái thứ nhất"`, chủ đề ngoài `_ALIASES`) | Cao: xử lý tốt hầu hết ngữ cảnh phức tạp và song ngữ Việt–Anh | Cao: xử lý tức thì đại từ, số thứ tự, so sánh, diễn giải lại, ví dụ, topic switch, chủ đề ngoài alias; kích hoạt LLM rewrite có điều kiện cho câu phức tạp khó phân giải |
| **Latency (CPU local + Groq)** | Thấp ở bước rewrite (~1ms), nhưng luôn tốn `3–7s` retrieval dư thừa | Cao: luôn cộng thêm `1–2.5s` cho LLM rewrite call ở mọi lượt follow-up (kể cả câu đơn giản) | **Tối ưu nhất:** ~1–5ms cho >80% lượt; tiết kiệm thêm `3–7s` khi tái sử dụng bằng chứng hợp lệ (`evidence reuse`) hoặc bỏ qua retrieval cho `greeting`/`clarification` |
| **Token consumption & Groq API calls** | `1` LLM call / turn (không rewrite LLM) | `2` LLM calls / turn cho mọi follow-up → tăng ~30–50% RPM/TPM, dễ chạm giới hạn Groq Free/Tier thấp | **Mục tiêu `1` LLM call** cho đa số lượt (`0` cho greeting/clarification, tối đa `2` logical calls khi thực sự cần LLM rewrite) |
| **Hỗ trợ tiếng Việt & song ngữ** | Tốt với các từ khóa có sẵn trong regex, yếu khi diễn đạt tự nhiên | Rất tốt với LLM mạnh | Tốt trên cả tiếng Việt và tiếng Anh nhờ kết hợp chuẩn hóa không dấu, nhận diện ý định học tập, liên kết ngữ nghĩa E5/token và LLM fallback song ngữ |
| **An toàn bằng chứng & chống rò rỉ** | Tốt (vì bỏ qua history ở generation) nhưng gây trải nghiệm gãy khúc | Rủi ro nếu không kiểm soát: LLM rewrite có thể bị prompt injection từ history | Rất cao: lọc injection trong history, gắn `scope_fingerprint` Qdrant cho cache bằng chứng, tự động hủy cache khi upload/xóa/đổi workspace |
| **Độ phức tạp triển khai & bảo trì** | Thấp nhưng dễ phình regex khi thêm trường hợp mới | Trung bình, phụ thuộc hoàn toàn vào provider và quota | Trung bình, mô-đun hóa rõ (`ConversationContextManager`, `query_rewriter`, `request_flow`, `rag_engine`), dễ giải thích và kiểm thử offline |

---

## 3. Phân biệt Rõ Phương pháp từ Paper vs. Engineering Adaptations

### Paper-derived Methods
1. **Rewrite–Retrieve–Read decoupling** (*Ma et al., EMNLP 2023*): Tách biệt `original_query` ($x$) gửi cho reader/generator khỏi `retrieval_query` ($\tilde{x}$) gửi cho retriever; hỗ trợ nhánh `"None"` retrieval khi không cần truy xuất mới.
2. **History-denoised contextualization** (*CHIQ, Mo et al., EMNLP 2024*): Chọn lọc và chuẩn hóa lịch sử liên quan trước khi đưa vào bước phân giải truy vấn và sinh câu trả lời, tránh đưa lịch sử nhiễu.
3. **Adaptive routing** (*Adaptive-RAG, Jeong et al., NAACL 2024*): Định tuyến động giữa `none` / `reuse` / `hybrid_merge` / `retrieve` dựa trên loại truy vấn và độ đầy đủ của bằng chứng.
4. **RAGChecker diagnostic framework** (*Ru et al., NeurIPS 2024*): Tái sử dụng adapter `evaluation/diagnostics/ragchecker_adapter.py` để phân tách chỉ số công thức gốc khỏi heuristic proxy cục bộ.

### Engineering Adaptations (Thiết kế thực dụng cho Đồ án Local)
1. **Không huấn luyện T5/PPO hay ConvDR:** Bảo toàn 100% mô hình embedding `intfloat/multilingual-e5-small`, `BAAI/bge-reranker-v2-m3`, chỉ mục Qdrant hiện tại và giữ RAM thấp trên máy local.
2. **3-Tier Hybrid Resolution:** Ưu tiên xử lý cục bộ (`0` LLM calls) cho các dạng hội thoại phổ biến (greeting, clarification, ordinal reference, comparison follow-up, simplify/example refinement, topic switch, dynamic entity extraction + semantic topic re-linking), chỉ gọi LLM rewrite có điều kiện (budgeted `max_tokens=96`, key `CHAT` riêng) khi bước cục bộ không thể phân giải một câu nối tiếp có ngữ cảnh.
3. **Scope-Fingerprinted Evidence Reuse Cache:** Lưu tham chiếu bằng chứng của lượt trước trong `ConversationContextStore` cô lập theo `(workspace_id, corpus_id, conversation_id)` và đối chiếu trực tiếp với Qdrant `scope_fingerprint` + hook vô hiệu hóa tại `upload.py`, `documents.py`, `study_sessions.py`.
4. **Strict Trust Boundary trong Generation Prompt:** Phân vùng rõ `NGỮ CẢNH HỘI THOẠI GẦN ĐÂY (CHỈ ĐỂ HIỂU Ý ĐỊNH — KHÔNG PHẢI BẰNG CHỨNG)` với `CONTEXT (BẰNG CHỨNG TÀI LIỆU ĐÃ XÁC MINH)` và lọc bỏ các mẫu prompt injection trong history trước khi tạo prompt.

> **Nguyên tắc thực nghiệm:** Mọi nhận định về hiệu quả giảm latency, token hay tăng độ chính xác follow-up chỉ được khẳng định **sau khi** chạy đầy đủ benchmark 30+ kịch bản so sánh Baseline vs. State 8.2 và phân tích ablation ở Phase D.
