# Hợp đồng dữ liệu MVP V2

`backend/app/schemas/contracts.py` định nghĩa DocumentChunk, Citation, ChatRequest, QuizRequest, RoadmapRequest và các phản hồi. OpenAPI được tạo ở FastAPI `/docs`.

## Phiên tạm

| Endpoint | Input | Kết quả |
| --- | --- | --- |
| `POST /api/sessions` | Không cần body | 201 với `token`, `workspace_id`, `corpus_id`, `expires_at` (Unix UTC). |
| `DELETE /api/sessions/current` | `Authorization: Bearer <token>` | 200 khi đã xóa, 202 khi đã thu hồi token và đang chờ dọn. |
| `POST /api/upload` | Bearer token và multipart `file` | Kết quả lập chỉ mục PDF/DOCX trong phiên. |
| `GET /api/documents` | Bearer token | Danh sách tài liệu của phiên. |
| `DELETE /api/documents/{document_id}` | Bearer token | Xóa tài liệu và chunks của tài liệu trong phiên. |

Token nằm trong HTTP Authorization. Backend tự xác định workspace/corpus, từ chối token sai, hết hạn hoặc bị thu hồi với 401. Nếu yêu cầu kèm ID không khớp, backend trả 403. API scope legacy vẫn dùng `workspace_id` và `corpus_id` cho dữ liệu cũ. Scope phiên tạm luôn yêu cầu bearer token.

## Tính năng học

Các endpoint dùng bearer token của phiên. Request trong phiên chỉ cần các trường sau:

| Endpoint | Body | Trường chính của phản hồi |
| --- | --- | --- |
| `POST /api/chat` | `{"query":"..."}` | `answer`, `citations`, `generation_mode`, `generation_error`. |
| `POST /api/quiz` | `{"topic":"BFS","num_questions":3}` | `requested_count`, `generated_count`, `questions`. Mỗi câu giữ đáp án, giải thích, nhãn nguồn và `evidence` với tên file, trang, trích đoạn. |
| `POST /api/roadmap` | `{"topic":"Tree"}` | `items` có `id`, `title`, `objective`, `key_knowledge`, `prerequisites`, `sources`, `support_quote`. Kèm `citations`, `uncovered_topics`, `warnings`. |

`topic` phải có từ 1 đến 150 ký tự sau khi bỏ khoảng trắng ở hai đầu. Roadmap tìm nội dung phù hợp trong phiên hiện tại và trả về các bước ôn từ cơ bản đến nâng cao. Giao diện hiển thị mục tiêu và kiến thức trọng tâm. API giữ các trường nguồn để kiểm tra căn cứ.

Quiz nhận một chủ đề hoặc danh sách các khái niệm thuộc cùng một nhóm kiến thức được nhận diện. `Tree, BST & AVL` và `Độ phức tạp thời gian và không gian` được chấp nhận; `Tree, Graph, Sorting`, `Tree or Graph`, `Tree / Graph`, `Tree + Sorting`, `BFS hoặc Quick Sort` và chủ đề quá rộng bao trùm toàn môn học như `Cấu trúc dữ liệu và giải thuật` trả HTTP 422. Dấu phẩy/chấm phẩy/gạch chéo/dấu cộng (giữ nguyên `C++`) và liên từ `and`/`or`/`và`/`hoặc` được chuẩn hóa NFKC; danh sách có mục rỗng, không nhận diện được hoặc trộn nhóm bị từ chối. Một chủ đề tự do không chứa dấu nối danh sách vẫn được hỗ trợ. Chấp nhận input không bảo đảm có evidence: các bộ lọc nguồn, scope và kiểm chứng câu hỏi vẫn áp dụng.

`generation_error=truncated_text` báo plain-text response bị cắt (`finish_reason=length`). Chat bỏ text chưa hoàn chỉnh và dùng `generation_mode=extractive` với trích đoạn và citations từ evidence đã chọn. Mọi nhãn citation ngoài phạm vi `1..len(evidence)` hoặc sai định dạng số (ví dụ `[0]`, `[99]`, `[-1]`, `[1, 99]`, `[1-3]` ngoài code block và không gắn tên biến mảng) không được chấp nhận ở chế độ `llm` mà fallback sang `extractive` với `generation_error=invalid_output`. Khi câu hỏi yêu cầu độ phức tạp thời gian/không gian (hoặc cả hai), Chat kiểm tra bằng chứng thực chất theo từng facet cho đúng thuật toán và ghi rõ facet còn thiếu nếu chỉ có bằng chứng một phần. JSON object/schema bị cắt vẫn là `truncated_json`; JSON không đọc được là `invalid_json`, dữ liệu không đạt schema/nội dung là `invalid_output`. Đường gọi live bắt buộc có `GROQ_TOKENS_PER_MINUTE > 0` (fail-closed với `not_configured` và 0 SDK call khi `TPM=0`, kể cả khi `RPM > 0` hoặc `RPD > 0`, trừ khi bật tường minh `GROQ_ALLOW_UNCONFIGURED_QUOTA=true` cho phát triển cục bộ; live acceptance phải tắt cờ bypass). Các lỗi quota, rate limit, xác thực và timeout giữ nguyên mã. Schema response và nhãn citation không đổi; frontend hiển thị thông báo `truncated_text` khi dùng fallback extractive.

`/api/revision` là alias có đánh dấu deprecated của Roadmap. Các trường lịch ngày, thời lượng, trình độ của Revision cũ đã được gỡ. `label` trong bằng chứng là nhãn 1-based. `correct_index` của Quiz là 0-based. `X-Process-Time-MS` ghi thời gian xử lý request.
