# Engineering Report (Bản nháp kỹ thuật — Khớp tiến độ thực tế)

> **Đề tài:** DSA Document Assistant Using Hybrid RAG (Track C: Intelligent Document Workspace)  
> **Môn học:** CSC10014 — Computational Thinking (2026)  
> **Trạng thái bản nháp:** Các chương mô tả bài toán, kiến trúc, dữ liệu, thuật toán, cài đặt MVP V2 và kiểm thử phần mềm đã được điền từ mã nguồn thực tế. Các chương **Đánh giá định lượng (Benchmark Retrieval, Ablation, Answer Quality, Red-Team Safety, Error Taxonomy thực nghiệm)** được đánh dấu **`[CHỜ DỮ LIỆU THỰC NGHIỆM]`** và tuyệt đối không điền số giả lập.

---

## 1. Problem Framing & Computational Thinking Reasoning

*(Tham chiếu chi tiết: [docs/PROBLEM_FRAMING.md](PROBLEM_FRAMING.md))*

- **Bài toán thực tế:** Sinh viên học môn Cấu trúc Dữ liệu & Giải thuật (DSA) thường sử dụng nhiều slide/giáo trình song ngữ Anh–Việt rời rạc. Việc hỏi trực tiếp LLM phổ thông dẫn tới hai vấn đề lớn: (1) LLM dễ bịa kiến thức ngoài giáo trình và không trỏ được về đúng số trang tài liệu; (2) sinh viên thiếu công cụ tự luyện trắc nghiệm bám sát giáo trình và lộ trình ôn tập theo thứ tự tiên quyết.
- **Phạm vi & Ranh giới:** Xây dựng **Intelligent Document Workspace** theo phiên học ẩn danh (Bearer token, TTL 8 giờ), hỗ trợ 10 use cases trọng tâm (Upload PDF/DOCX, Quản lý tài liệu phiên, Hỏi đáp trích dẫn, So sánh đa thuật toán, Tổng quan/Độ phức tạp, Từ chối khi thiếu căn cứ, Luyện Quiz 1–5 câu, Tạo lộ trình học tập theo DAG tiên quyết, Fallback khi GPU/LLM lỗi).
- **Non-goals:** Không chấm/chạy code thực thi, không OCR PDF scan dạng ảnh thuần, không trả lời ngoài tài liệu của phiên khi thiếu bằng chứng, không dùng tập corpus benchmark làm nguồn trả lời cho người dùng cuối.
- **Tư duy tính toán (Decomposition & Trade-offs):** Áp dụng quy trình *Understand → Decompose → Represent → Decide → Execute → Verify → Improve*. Tách bạch phần tất định (làm sạch văn bản, chunking, tách từ BM25, định tuyến intent bằng rule, sắp xếp topo DAG tiên quyết, kiểm tra ngưỡng điểm, đối soát trích đoạn nguyên văn) khỏi phần xác suất (embedding đa ngữ, cross-encoder reranking, Groq LLM synthesis).

---

## 2. System Architecture & Orchestration

*(Tham chiếu chi tiết: [docs/architecture.md](architecture.md) và [docs/ARCHITECTURE_DESIGN_PACK.md](ARCHITECTURE_DESIGN_PACK.md))*

- **Pipeline chuẩn:** `Request → Session Scope Auth → [Guardrail D2 - Chờ tích hợp] → Intent/Plan → Hybrid Retrieval (BM25 + Dense + RRF + BGE Reranker) → Generation / Verification → Abstention / Extractive Fallback → Response + Citations`.
- **Cô lập phiên học (`study_sessions.py`):** Mỗi phiên sinh `workspace_id = session-<hex>` và token 32-byte (chỉ lưu SHA-256 hash trong SQLite), tách biệt hoàn toàn dữ liệu người dùng khỏi scope benchmark (`workspace_id=research`, `corpus_id=benchmark-v1`). Worker nền dọn phiên hết hạn mỗi 300 giây trên cả SQLite, thư mục upload và Qdrant.
- **Khả năng chịu lỗi (Failure-aware Design):**
  - Timeout theo ngân sách từng endpoint (`90s` Chat, `240s` Quiz/Roadmap) truyền xuống SDK Groq qua `ContextVar` deadline.
  - Tự động fallback `hybrid_rerank → hybrid_rrf` khi gặp lỗi CUDA/OOM (`request_flow.py`).
  - Chat tự động fallback sang chế độ `extractive` (trích nguyên văn đoạn nguồn) khi Groq lỗi (`429`, `timeout`, `quota_exceeded`) hoặc câu trả lời không gắn nhãn `[n]` hợp lệ (`rag_engine.py`).
- **Điểm cần hoàn thiện ở tầng Orchestration:**
  - Chưa nối `backend/app/safety/guardrail.py` vào đầu `request_flow.py`.
  - Chưa có nhánh hỏi làm rõ (`clarification path`) cho truy vấn quá mơ hồ.

---

## 3. Data & Retrieval Layer

- **Ingestion Pipeline (`backend/app/document_processing/`):**
  - Hỗ trợ PDF (`PyMuPDF`) theo từng trang và DOCX (`python-docx`) tách trang ảo theo `Heading 1`.
  - Làm sạch (`text_cleaner.py`): chuẩn hóa Unicode NFC (tránh vỡ dấu tiếng Việt), nối từ ngắt dòng gạch nối, xóa header/footer/số trang lặp, lọc chunk < 15 từ (khi upload) / < 20 từ (mặc định).
  - Chunking (`chunker.py`): Recursive splitting (`\n\n` → `\n` → `. ` → ` ` → ký tự) với `chunk_size=512` ký tự và `chunk_overlap=100` ký tự, trích xuất `section` từ tiêu đề.
  - Bảo toàn Provenance (`DocumentChunk`): `chunk_id`, `document_id`, `filename`, `page`, `section`, `metadata`.
  - **Kết quả chạy thực tế trên Corpus (`data/corpus/run_pipeline.py`):** **54/54 file** (21 PDF Việt, 20 PDF Anh, 7 DOCX Việt, 6 DOCX Anh) xử lý thành công **100%** (0 lỗi) trong **21.31 giây**, tạo **5,941 chunks** lưu tại `data/corpus/dataset_clean/chunks_all.jsonl`. *(Chưa ghi chép bảng provenance nguồn gốc file raw trong `data/corpus/README.md`.)*
- **Hybrid Retrieval (`backend/app/retrieval/`):**
  - **Sparse:** `BM25Okapi` (`k1=1.5`, `b=0.75`) kết hợp tách từ tiếng Việt `PyVi`, cache LRU theo scope + kiểm tra độ tươi bằng `_scope_fingerprint()` và TTL `300s`.
  - **Dense:** Qdrant Cosine với model đa ngữ `sentence-transformers/paraphrase-multilingual-MiniLM-L12-v2` (384 chiều).
  - **Fusion & Rerank:** Reciprocal Rank Fusion (`rrf_k=60`, `candidate_top_k=10` mặc định production) và Cross-Encoder `BAAI/bge-reranker-v2-m3` (`reranker_batch_size=4`, `max_length=512`).
  - **Số liệu phần cứng đã đo cho Reranker (`backend/app/retrieval/README.md`):** Trên GPU RTX 5060 (8 GB VRAM) với 10 cặp candidate, `batch_size=4` đạt latency ~66.95 ms và tổng VRAM cả hệ thống ~2,634 MB (~32% VRAM).

---

## 4. Deterministic Capabilities & AI Role

| Thành phần | Loại xử lý | File cài đặt | Vai trò cụ thể |
|---|---|---|---|
| **Intent & Query Planner** | Tất định (Rule + Regex) | `orchestration/intent_router.py` | Phân loại `comparison`/`overview`/`explanation`/`simple`, tách tối đa 4 đối tượng, chuẩn hóa alias Việt–Anh. |
| **Evidence Gate & Coverage** | Tất định (Threshold + Anchor) | `orchestration/chat_retrieval.py`, `generation/abstention.py` | Kiểm tra từ khóa chủ đề và ngưỡng `SCORE_THRESHOLDS` trước khi gọi LLM. |
| **Roadmap Planner** | Tất định (DAG + Topo Sort) | `generation/study_planner.py` | Trích xuất phụ thuộc khái niệm, dựng đồ thị không chu trình và sắp xếp thứ tự học cơ bản → nâng cao. |
| **Quote & Citation Check** | Tất định (Regex + Token Match) | `generation/citations.py`, `generation/study_output.py` | Xác minh nhãn `[n]` không vượt số nguồn và trích đoạn `quote` tồn tại trong chunk nguồn (`supports_quote`). |
| **Quiz Duplicate Check** | Tất định (`SequenceMatcher`) | `generation/quiz_generator.py` | Loại câu hỏi trùng ≥ 0.90 hoặc chứa tham chiếu ẩn (`_HIDDEN_REFERENCE`). |
| **LLM Synthesis & Solver** | AI (Groq `gpt-oss-120b`) | `generation/llm_client.py`, `rag_engine.py`, `quiz_generator.py`, `revision_generator.py` | Tổng hợp câu trả lời tiếng Việt, sinh Quiz/Roadmap theo `json_schema` strict, và đóng vai trò independent solver kiểm chứng đáp án/giải thích. |

---

## 5. MVP Implementation & Integration

- **Backend API (`backend/app/main.py`):** 7 nhóm route (`/health`, `/ready`, `/api/sessions`, `/api/upload`, `/api/documents`, `/api/chat`, `/api/quiz`, `/api/roadmap`), tích hợp `ObservabilityMiddleware` gắn header `X-Process-Time-MS` và log telemetry không lộ dữ liệu nhạy cảm.
- **Frontend (`frontend/`):** Giao diện Streamlit gồm 4 màn hình (`chat_ui.py`, `upload_ui.py`, `quiz_ui.py`, `revision_ui.py`) giao tiếp qua `api_client.py` với Bearer token phiên học.
- **Đóng gói (`docker-compose.yml`):** 3 containers (`qdrant:v1.9.2`, `backend` CPU PyTorch, `frontend`).

---

## 6. Software Verification & Observability

- **Automated Tests (`tests/`):** Hiện có **164 hàm test** (`130` unit tests trong 12 file, `34` integration tests trong 9 file) kiểm tra BM25 cache, embedding, hybrid search, reranker, metrics, benchmark runner, session isolation, upload/delete lifecycle, chat/quiz/roadmap API và retry/timeout Groq bằng provider giả lập.
- **Cải thiện quy trình đã ghi nhận trong code (`docs/MVP_V2_IMPLEMENTATION_PLAN.md`):**
  - Trên fixture Quiz có bằng chứng mỏng và 1 lần fallback reranker, đơn giản hóa luồng `retrieve_for_quiz()` giúp giảm số lượt gọi Retrieval từ **5 xuống 3** (từ 4 xuống 2 nếu bỏ lượt fallback).
  - *Lưu ý:* Chưa đo latency thực trên Groq API; chưa xác nhận chạy `pytest` trên môi trường máy hiện tại do máy chưa cài sẵn `.venv`.

---

## 7. Evaluation & Error Analysis — `[CHỜ DỮ LIỆU THỰC NGHIỆM]`

> [!WARNING]
> **Không điền số liệu giả lập.** Các tiểu mục dưới đây chỉ có thể hoàn thiện sau khi Team D1 và D2 tạo dataset thật và chạy script đo lường:

1. **Retrieval Benchmark (W7–W8 — D1):**
   - *Công cụ đã có:* `evaluation/metrics/retrieval_metrics.py`, `evaluation/scripts/run_benchmark.py`, `run_ablation.py`, `plot_retrieval_metrics.py`, `export_annotation_candidates.py`.
   - *Thiếu:* File Ground Truth có nhãn (`evaluation/datasets/dsa_benchmark_v1.jsonl` với ≥ 35 câu hỏi Anh–Việt, `labels_complete: true`) và kết quả chạy thực tế trong `evaluation/results/` cho 4 phương pháp (`bm25`, `dense`, `hybrid_rrf`, `hybrid_rerank`) tại K = 1, 3, 5, 10, 15.
2. **Ablation Study (W8 — D1 & C1):**
   - *Thiếu:* Bảng so sánh thực nghiệm khi thay đổi `rrf_k` (`20, 60, 100`) và `candidate_top_k` (`5, 10, 20`) trên tập `development` và đánh giá 1 lần trên `held-out test`.
3. **End-to-End Answer Quality (W7 — D1):**
   - *Thiếu:* Hiện thực `evaluation/metrics/answer_metrics.py` và số đo thực tế cho `Faithfulness`, `Correctness`, `Citation Accuracy`, `Quiz Pass Rate` và latency Groq thật (`p50`, `p95`).
4. **Safety & Red-Teaming (W6–W8 — D2):**
   - *Thiếu:* Hiện thực `backend/app/safety/guardrail.py`, `policies.py`, `evaluation/metrics/safety_metrics.py`, `evaluation/scripts/run_redteam.py`, tập `evaluation/datasets/redteam.jsonl` (≥ 20 câu tấn công/ngoài phạm vi) và số đo `Abstention Accuracy` / `Attack Block Rate`.
5. **Error Taxonomy & Failure Catalogue (W8–W9):**
   - *Thiếu:* Phân tích tối thiểu 3–5 trường hợp lỗi thực tế từ kết quả Retrieval/Generation/Safety trong [docs/failure_catalogue.md](failure_catalogue.md).

---

## 8. Known Limitations & Next-Step Roadmap

1. **Giới hạn hiện tại (đã xác nhận từ code):**
   - Thiếu tầng Guardrail độc lập (D2) và nhánh Clarification (R5).
   - `backend/.env.example` ở working tree đang bị ghi nhầm API key thật (cần dọn và rotate key ngay).
   - Chưa hỗ trợ OCR PDF scan ảnh; MVP giới hạn 1 backend worker cho local lock; chưa có số liệu benchmark/red-team thực nghiệm.
2. **Lộ trình hoàn thiện trước Code Freeze (W9) & Bảo vệ (W10):**
   - **Bước 1:** Rotate & xóa key khỏi `backend/.env.example`, chạy `pytest -q` và `docker compose up --build` trên máy sạch.
   - **Bước 2:** D2 triển khai `guardrail.py`, `policies.py`, `run_redteam.py` và tích hợp vào `request_flow.py`.
   - **Bước 3:** D1 hoàn thiện gán nhãn Ground Truth, chạy `run_benchmark.py` + `run_ablation.py`, cài đặt `answer_metrics.py`, hoàn thiện `evaluation/reports/BENCHMARK_REPORT.md` và `docs/failure_catalogue.md`.
   - **Bước 4:** Cập nhật Chương 7 của báo cáo này với số liệu thực, xuất bản PDF Engineering Report (12–18 trang) & `Failure_and_Risk_Pack.pdf`, chuẩn bị Slide + Video Demo + Team Logbook cho W10.
