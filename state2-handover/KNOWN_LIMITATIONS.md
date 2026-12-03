# Known limitations và blocker

| Mức | Vấn đề / tác động | Điều kiện tháo gỡ / owner / State |
|---|---|---|
| P0 | Không có `qdrant_eval` và bản sao AC-04; chưa chạy được đúng 40 Chat mỗi cấu hình, 8 Quiz, 4 Roadmap và 20 robustness. | Evaluation owner cung cấp bản sao đã hash; Backend/QA dùng runtime và output riêng. State 2. |
| P1 | Full `tests/` có 5 failure Evaluation: thiếu 7 artifact, checksum working tree khác manifest, assertion branch/SHA lịch sử và 5 backup vắng mặt. | Evaluation owner/QA đối chiếu `evaluation_integrity.json`, cung cấp bản gốc và duyệt protocol kiểm tra. Không sửa manifest hoặc assertion trong đợt này. |
| P1 | Root pytest không collection được hai thư mục runtime cũ, WinError 5. | Owner môi trường quyết định quyền truy cập hoặc checkout độc lập; không xóa runtime để đạt test. Toàn bộ test source vẫn được chạy bằng `pytest tests`. |
| P1 | Python 3.13.13 khác 3.11.9 của State 1; bốn failure timing lịch sử không tái hiện. | QA kiểm tra lại trên Windows/Python 3.11 và xác nhận giải trình. Logs hiện có không chứng minh bốn node ID lịch sử. |
| P1 | Quota production mặc định 0, dù probe báo token limit 8.000; admission chỉ nằm trong một process. | Owner cấu hình limit thật cho account/model. Nhiều worker hoặc công cụ dùng cùng key cần admission bên ngoài dùng chung; không triển khai hạ tầng State 7 ở đây. |
| P1 | Ground truth vẫn DRAFT, `human_validated=false`; chưa có human QA cho output sau sửa. | QA Lead nghiệm thu theo rubric trong plan. Human validation và held-out chính thức thuộc State 4. |
| P2 | Từ vựng dựa trên rules còn giới hạn; query chưa nhận diện dùng fallback bảo thủ. | Ghi ca còn lỗi trong QA. Tối ưu retrieval/pool/context thuộc State 3; không nhận evidence chỉ dựa vào score cao. |
| P2 | Reservation theo UTF-8 bảo thủ có thể giảm context hoặc trả partial sớm. | Ghi usage thực riêng theo stage; QA đánh giá grounding và số câu. Không coi estimate là token count chính xác. |
| P2 | HTTP cancellation không bảo đảm dừng SDK in-flight; usage từ call trả muộn có thể nằm ngoài summary middleware đã ghi. | SDK vẫn có remaining timeout; logs provider theo stage vẫn ghi usage. Không diễn giải HTTP 504 như provider đã dừng ngay. |
| P2 | Có branch/commit review State 2 theo yêu cầu người dùng; chưa có PR hoặc accepted SHA do QA ký. | Ba file gốc vẫn ngoài commit. Review commit không đồng nghĩa nghiệm thu hoặc cho phép merge main. |

Không triển khai State 3–8, không đổi BM25/dense/RRF/reranker/chunking/pool/Top-K, không chạy optimization sweep hoặc sửa UI/UX. Smoke nhỏ không chứng minh sản phẩm sẵn sàng production.

Follow-up: đã gỡ blocker phê duyệt truncated_text và Quiz policy. Năm failure Evaluation được tái hiện trên clean HEAD baseline; mọi mismatch byte-hash được phân tích là CRLF, không ghi lại artifact. Chi tiết ở BASELINE_COMPARISON.md.

Follow-up: đã gỡ blocker phê duyệt truncated_text và Quiz policy. Năm failure Evaluation được tái hiện trên clean HEAD baseline; mọi mismatch byte-hash được phân tích là CRLF, không ghi lại artifact. Chi tiết ở BASELINE_COMPARISON.md.
