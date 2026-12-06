# Unit tests

Các bài kiểm thử đơn vị đã triển khai (tổng 130 hàm `test_*`, sử dụng provider/mock giả lập khi cần):

| File | Số hàm test | Phạm vi kiểm tra |
| --- | ---: | --- |
| `test_optimizations.py` | 43 | Tối ưu hóa BM25 cache, fingerprint, invalidation, batching, xử lý thiết bị |
| `test_study_quality.py` | 27 | Chất lượng sinh Quiz 3-pass, Roadmap dependency graph, trích đoạn & validation |
| `test_retrieval_metrics.py` | 13 | Precision@K, Recall@K, MRR@K, nDCG@K và kiểm tra `labels_complete` |
| `test_generation_fixes.py` | 10 | Citation filtering, abstention threshold, confidence score, extractive fallback |
| `test_llm_reliability.py` | 8 | Phân loại lỗi 429/401/402/timeout, retry có giới hạn, budget deadline, che secret |
| `test_retrieval_benchmark.py` | 7 | Validation ground truth, warmup vs latency, production latency profile |
| `test_chat_retrieval.py` | 6 | Query planning (`intent_router`), so sánh đa chủ đề, lọc bằng chứng |
| `test_debug_chunks.py` | 5 | Xuất và dọn file `debug_chunks` JSONL |
| `test_keyword_search.py` | 4 | Tokenization tiếng Việt, BM25Retriever, chuẩn hóa chunk |
| `test_embeddings.py` | 1 | Khởi tạo và sinh embedding vector |
| `test_hybrid_search.py` | 1 | RRF fusion và hybrid retrieval |
| `test_reranker.py` | 1 | Cross-encoder reranking và xử lý đầu vào |

Chưa có unit test cho `backend/app/safety/` (do `guardrail.py` và `policies.py` chưa được triển khai).
