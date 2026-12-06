# Integration tests

Các bài kiểm thử tích hợp đã triển khai (tổng 34 hàm `test_*`):

| File | Số hàm test | Phạm vi kiểm tra |
| --- | ---: | --- |
| `test_document_lifecycle.py` | 9 | Upload PDF/DOCX, liệt kê, thay thế trùng tên, xóa tài liệu và dọn index |
| `test_annotation_candidates.py` | 6 | Xuất workbook XLSX ứng viên gán nhãn và kiểm tra toàn vẹn OpenPyXL |
| `test_chat_retrieval_api.py` | 6 | Endpoint `/api/chat` qua FastAPI TestClient với intent so sánh/tổng quan/thiếu bằng chứng |
| `test_p0_production_config.py` | 4 | Nạp YAML config, override `QDRANT_MODE`/`QDRANT_URL`, `/ready` check |
| `test_study_quality_api.py` | 4 | Endpoints `/api/quiz`, `/api/roadmap`, `/api/revision` và schema validation |
| `test_debug_chunks_lifecycle.py` | 3 | Vòng đời debug chunks khi upload, ghi đè, xóa tài liệu và hết hạn phiên |
| `test_study_sessions.py` | 3 | Tạo/xác thực/thu hồi Bearer token, cô lập phiên A/B, TTL cleanup qua restart |
| `test_retrieval_pipeline.py` | 2 | Pipeline Parse → Clean → Chunk → Index → Hybrid Search |
| `test_retrieval_evaluation.py` | 1 | Chạy `run_benchmark.py` với `RetrievalEngine` giả lập và xuất kết quả |

Chưa có integration test cho Guardrail (D2) và chưa có benchmark tích hợp chạy trên Ground Truth thật.
