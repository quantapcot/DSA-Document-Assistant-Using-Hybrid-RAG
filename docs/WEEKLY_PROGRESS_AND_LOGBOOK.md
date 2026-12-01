# Tiến độ 7 tuần (W4–W10) & Team Logbook

Tài liệu này ánh xạ trực tiếp **Lộ trình 7 tuần (W4–W10)** với **lịch sử commit/PR thực tế trong Git** (`8279ffd` → `b84f094`) và hiện trạng tệp nguồn trong repository, phục vụ làm bằng chứng tiến độ và tổng hợp báo cáo.

---

## 1. Bảng ánh xạ tổng quan theo các mốc tuần (W4–W10)

| Tuần | Mục tiêu kế hoạch | Mốc thực tế trong Git / Code | Trạng thái tổng thể | Khoảng trống còn lại |
|---|---|---|---|---|
| **W4** | Framing, Contracts & Infra Setup | `8279ffd` → `d41555b` (PR `#1`, `#2`, `#3`, 13/10–01/11) | **Hoàn thành** (có điều chỉnh ChromaDB → Qdrant ở `b382bbf`) | Chưa có file Proposal gốc lưu trong repo; D2 chưa lưu 10 câu Prompt Injection vào `evaluation/datasets/`. |
| **W5** | Core Parsing & Search Engine | `27c9ad3` → `8c48d4d` (PR `#4`, `#5`, `#6`, 06/11–18/11) | **Hoàn thành phần Engineering (A, B, C)** | D1 chưa tạo file Ground Truth 25–30 câu; D2 chưa tạo file 20 câu Red-Teaming trong `evaluation/datasets/`. |
| **W6** | MVP Release & RAG Integration | `cdb4461` → `b5115e1` (PR `#7`, `#8`, `#10`, 20/11–23/11) | **Hoàn thành phần RAG/UI/Docker** | **Thiếu D2 Guardrail** (`safety/guardrail.py` rỗng, chưa nối vào Router); D1/C1 chưa chạy Baseline trên Ground Truth thật. |
| **W7** | Advanced Features & Eval Cycle 1 | `be01b1f` → `b84f094` (PR `#9`, `#11`, `#12`, `#13`, 22/11–25/11) | **Vượt yêu cầu về tính năng MVP V2; xong khung Eval Retrieval** | **Thiếu số liệu Eval Đợt 1:** chưa có file Ground Truth để chạy `run_benchmark.py`, chưa code `answer_metrics.py`, chưa chạy 20 test Red-Team. |
| **W8** | Ablation Study & Hardening | Có sẵn `run_ablation.py`, `plot_retrieval_metrics.py`, `docker-compose.yml` | **Chưa hoàn thành** | Chờ Ground Truth từ D1 để chạy 4 cấu hình + ablation, chưa có Error Taxonomy thực nghiệm trong `failure_catalogue.md`, chưa ghi biên bản Reproducibility Check Docker. |
| **W9** | Code Freeze & Submission Package | Đã cập nhật bộ `.md` kiến trúc, framing, logbook, khung báo cáo | **Đang thực hiện** | Cần vá ngay `backend/.env.example` (lộ key), bổ sung D2 Guardrail & chạy D1/D2 trước khi xuất PDF Engineering Report (12–18 trang) & `Failure_and_Risk_Pack.pdf`. |
| **W10** | Slide, Demo Video & Final Defense | Có `README.md` hướng dẫn demo local | **Chưa bắt đầu** | Chưa có Slide thuyết trình, Video Demo, kịch bản demo luồng chặn tấn công và bảng xác nhận đóng góp ngoài Git của cả 8 thành viên. |

---

## 2. Ánh xạ chi tiết từng tuần & bằng chứng theo Team

### Tuần 4 — Khởi tạo dự án, Contracts & Khung hạ tầng (`8279ffd` → `d41555b`)
* **Team A (A1, A2, A3):**
  * `af6a2a1` / PR `#1` (`45ee5e7`, 20/10): Dựng khung FastAPI (`/health`, `/api/chat` mock), cấu trúc `app/`.
  * `cdaed75`, `11d30c4` (21/10): Tổ chức lại cấu trúc thư mục gốc (`backend/`, `frontend/`, `configs/`, `data/`, `evaluation/`, `tests/`, `docs/`).
  * `8896f79`, `a47befe`, `878de94` / PR `#3` (`d41555b`, 28/10–01/11): Dựng khung Streamlit 4 màn hình, `.env.example`, `requirements.txt`, `.vscode/tasks.json` & `launch.json`.
* **Team B (B1):** Thống nhất `DocumentChunk` trong `backend/app/schemas/contracts.py`; khung `document_processing/`.
* **Team C (C1, C2):**
  * `b382bbf` / PR `#2` (`9affd53`, 27/10): **Quyết định đổi cấu hình VectorDB từ ChromaDB sang Qdrant** (`configs/retrieval.example.yaml`, `backend/app/core/config.py`).
  * Định nghĩa `RAGResponse`, `Citation`, `GuardrailResult` trong `contracts.py`.
* **Team D (D1, D2):**
  * Thu thập corpus mở rộng lên **54 file** (vượt mục tiêu 15 slide) — được commit ở đầu W5 (`27c9ad3`).
  * *Chưa có trong repo:* 10 câu Prompt Injection mẫu của D2.

### Tuần 5 — Bóc tách tài liệu, Hybrid Search & UI Upload (`27c9ad3` → `8c48d4d`)
* **Team B (B1):** `27c9ad3`, `a56ab57` / PR `#4` (`13010e2`, 06–08/11): Hoàn thiện `document_parser.py`, `text_cleaner.py`, `chunker.py`, `metadata.py`, chạy `data/corpus/run_pipeline.py` trên **54/54 file** ra **5,941 chunks** trong `21.31s` (`BAO_CAO_CONG_VIEC_DA_THUC_HIEN.md`).
* **Team C (C1, C2):**
  * `ba6c227`, `09ec872`, `99c7cb1` / PR `#5` (`920f765`, 10–11/11): Hoàn thiện `keyword_search.py` (BM25 + PyVi), `vector_store.py`, `vector_search.py`, `hybrid_search.py` (RRF + BM25 scope cache + fingerprint), `reranker.py` (`BAAI/bge-reranker-v2-m3` + đo VRAM RTX 5060).
  * `edcbbf1` / PR `#6` (`8c48d4d`, 17–18/11): C2 thiết kế `dsa_prompts.py`, `citations.py`, `abstention.py`, `rag_engine.py`; A1 nối `ingestion_flow.py`, `/api/upload`, `GET/DELETE /api/documents`; A2 hoàn thiện `upload_ui.py`; A3 viết `backend/Dockerfile`, `frontend/Dockerfile`, `docker-compose.yml`.
* **Team D (D1, D2):** *Chưa hoàn thành* file Ground Truth 25–30 câu và 20 câu Red-Teaming trong `evaluation/datasets/`.

### Tuần 6 — Tích hợp hệ thống MVP & Rào chắn an toàn (`cdb4461` → `b5115e1`)
* **Kế hoạch điều phối:** `cdb4461` / PR `#7` (`3015cb2`, 20/11): Lập 4 kế hoạch sửa lỗi & đánh giá (`docs/plans/01..04`).
* **Team A & C & B:**
  * `67ccfe4` (20/11), `d10ffc8` (20/11), `f0fa2bf` (22/11), `71b7f07` / PR `#8` (`626a2e4`, 23/11), PR `#10` (`b5115e1`, 23/11): Hoàn thiện Chat UI + Citations, hỗ trợ upload tuần tự tối đa 10 file, lọc chủ đề Quiz/Revision không có trong tài liệu, sửa JSON parsing & reliability.
  * *Ghi chú kỹ thuật cho B1:* Cơ chế chống trùng khi upload lại dùng **SHA-256 theo tên file** + `upload_revision` UUID trong `upload.py` / `ingestion_flow.py` (thay cho MD5 hash).
* **Team D (D1, D2):**
  * *Chưa hoàn thành:* D2 chưa hiện thực `backend/app/safety/guardrail.py` và chưa gắn vào trước `intent_router` của A1; D1 & C1 chưa có số liệu baseline BM25 vs Dense trên tập Ground Truth thật.

### Tuần 7 — Phát triển nâng cao (Quiz & Roadmap) & Đánh giá đợt 1 (`be01b1f` → `b84f094`)
* **Team A & C (Nâng cấp MVP V2):**
  * `546d2b5`, `9381697` / PR `#12` (`deaecbb`, 23–24/11): Chuẩn hóa Quiz MVP có bằng chứng nguồn.
  * `ed990f3`, `7fb12b1`, `bf9f08c` / PR `#13` (`b84f094`, 24–25/11): Chuyển sang **Groq (`openai/gpt-oss-120b`)** thống nhất cho Chat/Quiz/Roadmap; bổ sung **Session ẩn danh Bearer token + SQLite TTL cleanup** (`study_sessions.py`, `sessions.py`); nâng cấp Quiz thành kiểm chứng 3 bước (`quiz_generator.py`); nâng cấp Revision thành **Study Roadmap có đồ thị tiên quyết DAG** (`study_planner.py`, `revision_generator.py`); hoàn thiện `ObservabilityMiddleware` + `StudyMetrics`; mở rộng bộ test lên 164 hàm test (`unit` + `integration`).
* **Team D & C (Công cụ đánh giá Retrieval):**
  * `be01b1f`, `9ef7dcf` / PR `#9` (`689c68a`, 22–23/11): Triển khai `retrieval_metrics.py` (`P@K`, `R@K`, `MRR@K`, `nDCG@K`) và `plot_retrieval_metrics.py`.
  * `9a104dc`, `a10bc9b`, `29acbf4`, `f2ee0f1` / PR `#11` (`91e9238`, 23/11): Hoàn thiện `run_benchmark.py` (hỗ trợ K=1..15, tách warmed latency & production latency profile) và `export_annotation_candidates.py` (xuất XLSX để người gán nhãn chấm mù).
* **Khoảng trống W7:** Chưa có kết quả gán nhãn Ground Truth thật để chạy Benchmark Đợt 1; `answer_metrics.py` (Faithfulness/Correctness) chưa triển khai; chưa có `redteam.jsonl` và `run_redteam.py`.

### Tuần 8–10 — Ablation, Hardening, Đóng gói & Bảo vệ
* **W8:** Script `run_ablation.py` và `plot_retrieval_metrics.py` đã sẵn sàng nhưng **chưa có lần chạy thực nghiệm nào** vì thiếu file Ground Truth trong `evaluation/datasets/`. `docs/failure_catalogue.md` mới có phần phân tích rủi ro kiến trúc, chưa có danh mục lỗi thực nghiệm.
* **W9:** Đã cập nhật bộ tài liệu `.md` (`PROBLEM_FRAMING.md`, `ARCHITECTURE_DESIGN_PACK.md`, `ENGINEERING_REPORT_DRAFT.md`, `docs/architecture.md`, `docs/setup.md`, `docs/ownership.md`). Cần đóng băng code sau khi hoàn thiện Guardrail D2, dọn API key khỏi `backend/.env.example`, và chạy benchmark thật.
* **W10:** Chưa có Slide và Video Demo.

---

## 3. Thống kê đóng góp từ lịch sử Git (Bằng chứng kỹ thuật có kiểm chứng)

Thống kê từ `git shortlog -sn --all` tính đến commit `b84f094`:

| Tài khoản Git | Số commit | Phạm vi đóng góp quan sát được trong Git log |
|---|---:|---|
| `quantapcot` | 27 | Refactor cấu trúc, migrate Qdrant, toàn bộ Retrieval & Reranker, Parallel plans, Study quality improvements, Benchmark/Annotation scripts, MVP V2 (Groq, Sessions, Roadmap, Quiz 3-pass) |
| `Minh Quân` | 19 | Khởi tạo repo, README, review & merge PR `#1` → `#13` |
| `phutrong666777-oss` | 7 | Kickoff FastAPI skeleton, Week 4 Frontend & Infra (`.vscode/`, `requirements.txt`), Week 5 C2 LLM & Document Management API & Docker |
| `DanhHocCode` | 2 | Nạp 54 file raw DSA (`dataset_raw/`) và triển khai pipeline B1 (`document_processing` + `run_pipeline.py`) |
| `Kiến Quốc` | 2 | Gate từ chối chủ đề thiếu trong tài liệu và logic sinh đủ 5 câu Quiz |
| `Nguyen Minh Cuong` | 2 | Triển khai `retrieval_metrics.py` (`EVAL-02`) và `plot_retrieval_metrics.py` |

> [!WARNING]
> **Lưu ý cho mục 07 & 08 khi nộp bài:**
> 1. Bảng trên **chỉ phản ánh các commit trực tiếp lên Git**; các công việc không nằm trong Git (họp nhóm, chuẩn bị slide, gán nhãn dữ liệu, viết báo cáo Word/PDF) **chưa có log ghi nhận**.
> 2. Danh sách trong `README.md` ghi **8 thành viên** (vượt khung 5–7 sinh viên của môn học nếu chưa có xác nhận giảng viên), và số commit trên Git hiện chênh lệch lớn giữa các tài khoản. Nhóm cần bổ sung **Bảng xác nhận công việc từng tuần của cả 8 thành viên** và **Nhật ký sử dụng & kiểm chứng công cụ AI** ở mục 4 dưới đây trước khi bảo vệ W10.

---

## 4. Mẫu Logbook họp nhóm & Nhật ký sử dụng AI (Nhóm tự điền xác nhận)

| Tuần | Thành viên tham gia | Công việc thực tế ngoài Git / Offline | Công cụ AI đã sử dụng & Cách kiểm chứng |
|---|---|---|---|
| W4–W5 | *(Điền tên)* | *(Ví dụ: Tìm & lọc 54 tài liệu DSA, thống nhất schema)* | *(Ví dụ: Dùng AI hỗ trợ viết regex cleaner → kiểm chứng bằng `pipeline_report.json` trên 54 file)* |
| W6–W7 | *(Điền tên)* | *(Ví dụ: Thiết kế UX 4 màn hình, rà soát prompt tiếng Việt)* | *(Ví dụ: Kiểm chứng bằng 164 unit/integration tests)* |
| W8–W10 | *(Điền tên)* | *(Ví dụ: Gán nhãn XLSX Ground Truth, soạn Red-team, làm Slide/Video)* | *(Điền cách verify kết quả)* |
