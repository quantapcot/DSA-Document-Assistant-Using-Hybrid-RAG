# Phân công và ranh giới trách nhiệm A1–D2

Đường dẫn dưới đây tính từ thư mục gốc repo. Bảng dưới đây phản ánh **ranh giới sở hữu** và **trạng thái triển khai thực tế** tính đến mốc hiện tại (sau PR `#13` / MVP V2).

| Người | Phần sở hữu chính | Đầu ra / phối hợp | Trạng thái hiện tại trong mã nguồn |
| --- | --- | --- | --- |
| **A1** | `backend/app/api/`, `backend/app/orchestration/` | API, Intent Router, nối luồng session/upload/documents/chat/quiz/roadmap; tích hợp guardrail D2 | **Đã triển khai** toàn bộ routes, middleware, `study_sessions`, `intent_router`, `chat_retrieval`, `request_flow`, `ingestion_flow`, `study_evidence`. Còn chờ tích hợp Guardrail của D2. |
| **A2** | `frontend/` | Bốn màn hình, API client, hiển thị trích dẫn và trạng thái từ chối | **Đã triển khai** `app.py`, `api_client.py` (Bearer token session) và 4 màn hình (`chat_ui`, `upload_ui`, `quiz_ui`, `revision_ui`). |
| **A3** | Dockerfile, Compose, cấu hình môi trường, tích hợp | Môi trường chạy tái lập, hướng dẫn chạy, integration tests | **Đã triển khai** `docker-compose.yml`, `backend/Dockerfile`, `frontend/Dockerfile`, `.env.example`, `.vscode/`, `requirements.txt`. Còn cần test reproducible check trên máy sạch và giữ `.env.example` sạch secret. |
| **B1** | `backend/app/document_processing/` | PDF/DOCX → danh sách `DocumentChunk` có nguồn gốc | **Đã triển khai** `document_parser.py`, `text_cleaner.py`, `chunker.py`, `metadata.py`, đã chạy sạch 54 file raw thành 5,941 chunks. |
| **C1** | `backend/app/retrieval/` | Embedding, Qdrant index, BM25 + vector search, RRF fusion, BGE reranker | **Đã triển khai** đầy đủ 4 phương thức (`bm25`, `dense`, `hybrid_rrf`, `hybrid_rerank`), BM25 scope cache + fingerprint, model validation và tests. |
| **C2** | `backend/app/generation/` | Sinh câu trả lời/quiz/roadmap bằng Groq, trích dẫn, xác minh, từ chối khi thiếu bằng chứng | **Đã triển khai** `llm_client.py`, `rag_engine.py`, `quiz_generator.py`, `revision_generator.py`, `study_planner.py`, `study_output.py`, `citations.py`, `abstention.py`, `dsa_prompts.py`. |
| **D1** | `data/corpus/`, `evaluation/` (benchmark, chỉ số chất lượng, ablation) | Corpus, ground truth, Recall@K/MRR/nDCG, correctness/faithfulness, báo cáo | **Đã làm một phần:** Có corpus 54 file (5,941 chunks), `retrieval_metrics.py`, `run_benchmark.py`, `run_ablation.py`, `plot_retrieval_metrics.py`, `export_annotation_candidates.py`. **Chưa có** Ground Truth thật trong `evaluation/datasets/`, chưa triển khai `answer_metrics.py`, chưa có kết quả benchmark/ablation thực nghiệm trong `results/` & `reports/`. |
| **D2** | `backend/app/safety/`, red-team, `docs/failure_catalogue.md` | Guardrail, testcase tấn công/lạc đề, safety metrics, danh mục lỗi & rủi ro | **Chưa hoàn thiện:** `safety/guardrail.py` và `evaluation/scripts/run_redteam.py` còn rỗng; `safety/policies.py` và `evaluation/metrics/safety_metrics.py` mới là scaffold; chưa có `redteam.jsonl`; `docs/failure_catalogue.md` chưa có dữ liệu lỗi thực nghiệm. |

## Ranh giới cần giữ

- **A1 tích hợp guardrail; D2 viết quy tắc và logic kiểm tra.** Không tạo hai bộ lọc trùng lặp ở route và safety.
- **A1 định tuyến ý định; C2 tạo nội dung.** Route HTTP và Intent Router là hai tầng tách biệt.
- **A1 nhận upload và điều phối lưu file; B1 đọc/làm sạch/chia chunk; C1 lập chỉ mục.**
- **C2 từ chối do thiếu bằng chứng (`abstained`); D2 từ chối do vi phạm chính sách an toàn/phạm vi (`is_safe=False`).** Không gộp hai lý do thành một cờ duy nhất.
- **C1 phụ trách code kết nối và truy xuất Qdrant; A3 phụ trách chạy dịch vụ/volume Docker.**
- **A1 điều phối schema chung (`schemas/contracts.py`); B1, C1, C2, D2 xác nhận contract thuộc phần mình.**
