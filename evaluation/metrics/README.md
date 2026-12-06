# Chỉ số đánh giá

## Trạng thái từng module

| File | Phụ trách | Trạng thái | Chi tiết |
| --- | --- | --- | --- |
| `retrieval_metrics.py` | D1 | **Đã hoàn thành** | Triển khai `precision_at_k`, `recall_at_k`, `reciprocal_rank`, `mrr_at_k`, `ndcg_at_k` (graded relevance 0/1/2), kiểm tra chặt `labels_complete=True`, xử lý duplicate/IDCG=0, có 13 unit tests trong `tests/unit/test_retrieval_metrics.py`. |
| `answer_metrics.py` | D1 | **Chưa triển khai** | Hiện chỉ là placeholder (`"Not implemented."`). Cần bổ sung các phép đo chất lượng câu trả lời (correctness, faithfulness, citation validity, abstention accuracy). |
| `safety_metrics.py` | D2 | **Chưa triển khai** | Hiện chỉ là placeholder (`"Scaffold only; not implemented."`). Cần bổ sung phép đo chặn đúng (TPR), chặn nhầm (FPR) và tỷ lệ bỏ sót tấn công trên bộ red-team. |
