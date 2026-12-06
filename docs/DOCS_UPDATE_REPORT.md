# BÁO CÁO CẬP NHẬT TÀI LIỆU DỰ ÁN (ĐỒNG BỘ MỐC W4–W9)

> **Phạm vi:** Rà soát và đồng bộ toàn bộ tài liệu `.md` theo mã nguồn thực tế **MVP V2** (`b84f094`) và ánh xạ với **Lộ trình 7 tuần (W4–W10)**.  
> **Nguyên tắc thực hiện:** Mọi số liệu, tên file, symbol, API và commit hash đều đối chiếu trực tiếp từ mã nguồn và lịch sử Git; không điền số liệu giả lập cho các hạng mục chưa chạy thực nghiệm.

---

## 1. Bối cảnh trước khi cập nhật

- Nhiều tài liệu `.md` trong `docs/`, `backend/`, `frontend/`, `configs/`, `data/`, `evaluation/` và `tests/` vẫn giữ mô tả từ **Tuần 4–5** (ghi nhận hệ thống chỉ có API mock, Dockerfile/Compose rỗng, chưa có test suite, chưa có UI hoặc chưa có corpus).
- Trong khi đó, mã nguồn thực tế đến PR `#13` (`b84f094`) đã hoàn thiện MVP V2 gồm: FastAPI 7 nhóm route, quản lý phiên ẩn danh bằng Bearer token + SQLite TTL, pipeline B1 (54 tài liệu → 5,941 chunks), Hybrid Retrieval (BM25 + Qdrant Dense + RRF + BGE Reranker), Groq (`openai/gpt-oss-120b`), Quiz kiểm chứng 3 bước, Study Roadmap theo DAG tiên quyết, Streamlit 4 màn hình, Docker Compose 3 containers và 164 hàm unit/integration tests.
- Dự án còn thiếu bộ khung tài liệu chuẩn hóa theo **Evaluation Rubric (07)** và **Submission Package (06)** (Problem Framing, Architecture Design Pack, Weekly Logbook, Engineering Report Draft).

---

## 2. Chi tiết các file `.md` đã cập nhật & tạo mới

### 2.1. Tài liệu mới tạo trong `docs/`

| File mới | Mục đích & Ánh xạ tiến độ | Nội dung chính |
|---|---|---|
| `docs/PROBLEM_FRAMING.md` | Chuẩn hóa **R1** & **W4/W9** | Xác định target user, pain points, **10 use cases đại diện** (`UC-01` → `UC-10`), explicit non-goals, constraints, chỉ tiêu mục tiêu thiết kế và 5 design trade-offs. |
| `docs/ARCHITECTURE_DESIGN_PACK.md` | Chuẩn hóa **Submission 03** & **W9** | Sơ đồ System-Context, Component, Sequence Diagrams (Upload, Chat, Quiz 3-pass), Interface Contracts và Pseudocode (Hybrid Retrieval + Fallback, Roadmap DAG Topo Sort, Session TTL). |
| `docs/WEEKLY_PROGRESS_AND_LOGBOOK.md` | Ánh xạ **W4–W10** & **Submission 07** | Đối chiếu từng đầu việc Team A/B/C/D qua 7 tuần với lịch sử commit/PR thực tế (`8279ffd` → `b84f094`), bảng `git shortlog` và mẫu Logbook họp nhóm/nhật ký AI. |
| `docs/ENGINEERING_REPORT_DRAFT.md` | Khung **Submission 01** (W9) | Hoàn thiện Chương 1–6 & 8 từ code/dữ liệu thật; đánh dấu rõ `[CHỜ DỮ LIỆU THỰC NGHIỆM]` tại Chương 7 (Evaluation & Error Analysis). |
| `docs/DOCS_UPDATE_REPORT.md` | Báo cáo tổng kết đợt cập nhật | Tài liệu này — tóm tắt phạm vi thay đổi, đối chiếu và danh sách phần chờ dữ liệu thật. |

### 2.2. Tài liệu đã có được cập nhật đồng bộ

| File | Thay đổi chính |
|---|---|
| `README.md` | Bổ sung mục liên kết tới bộ tài liệu kỹ thuật & báo cáo mới trong `docs/`. |
| `docs/architecture.md` | Cập nhật từ trạng thái PoC mock W4 sang kiến trúc MVP V2 thực tế (4 luồng chính + lưu ý tầng Safety D2 còn trống). |
| `docs/setup.md` | Cập nhật hướng dẫn chạy local (Python 3.11), Docker Compose 3 containers, `pytest` và `smoke_groq.py`. |
| `docs/ownership.md` | Cập nhật trạng thái triển khai thực tế của từng thành viên A1–D2. |
| `docs/folder_structure.md` | Cập nhật cây thư mục đầy đủ và trạng thái từng file/folder hiện tại. |
| `docs/failure_catalogue.md` | Bổ sung 6 nhóm rủi ro kiến trúc/vận hành (`RISK-01` → `RISK-06`), safeguards hiện có vs. thiếu, và giữ trống bảng lỗi thực nghiệm chờ D1/D2. |
| `data/corpus/README.md` | Cập nhật thống kê thực tế **54 file → 5,941 chunks** (`21.31s`) từ `pipeline_report.json` và ghi chú thiếu provenance nguồn gốc. |
| `data/runtime/README.md` | Cập nhật mô tả `study_sessions.sqlite3`, `sessions/`, `qdrant_local/`, `debug_chunks/`. |
| `configs/README.md` | Cập nhật vai trò thực tế của `retrieval.mvp.yaml`, `retrieval.example.yaml` và `generation.example.yaml`. |
| `backend/app/document_processing/README.md` | Cập nhật pipeline B1 đã triển khai (PyMuPDF, python-docx, NFC cleaner, chunker 512/100, metadata). |
| `backend/app/orchestration/README.md` | Cập nhật 7 module orchestration đang chạy và ghi chú chưa nối Guardrail / Clarification. |
| `backend/app/generation/prompts/README.md` | Cập nhật `dsa_prompts.py` và structured JSON prompts của Quiz/Roadmap. |
| `frontend/screens/README.md` & `frontend/components/README.md` | Cập nhật trạng thái 4 màn hình Streamlit đã hoàn thành và `show_study_metadata`. |
| `tests/README.md`, `tests/unit/README.md`, `tests/integration/README.md` | Cập nhật danh mục **130 unit tests** (12 file), **34 integration tests** (9 file) và 3 smoke scripts. |
| `evaluation/metrics/README.md` | Phân biệt rõ `retrieval_metrics.py` (đã code + 13 unit tests) vs. `answer_metrics.py` và `safety_metrics.py` (chưa triển khai). |

---

## 3. Các hạng mục chưa hoàn thành trong đợt này (chờ code D2 & dữ liệu thực nghiệm D1)

1. **Code nguồn chưa chạm tới trong PR tài liệu này:** `backend/app/safety/guardrail.py`, `backend/app/safety/policies.py` (D2), luồng Clarification trong `orchestration/`, và thay đổi local chưa commit ở `backend/app/orchestration/request_flow.py` (giữ riêng ngoài PR tài liệu).
2. **Evaluation & Red-Team chưa có dữ liệu thật:** Chưa có `evaluation/datasets/dsa_benchmark_v1.jsonl`, `evaluation/datasets/redteam.jsonl`, `evaluation/metrics/answer_metrics.py`, `evaluation/metrics/safety_metrics.py`, `evaluation/scripts/run_redteam.py`, kết quả trong `evaluation/results/` và báo cáo `evaluation/reports/BENCHMARK_REPORT.md`.
3. **Hồ sơ W9–W10 chờ bổ sung cuối:** Số liệu thực nghiệm cho Chương 7 `ENGINEERING_REPORT_DRAFT.md` & Mục 3 `failure_catalogue.md`, bảng đóng góp ngoài Git + nhật ký AI của 8 thành viên trong `WEEKLY_PROGRESS_AND_LOGBOOK.md`, Slide và Video Demo.
