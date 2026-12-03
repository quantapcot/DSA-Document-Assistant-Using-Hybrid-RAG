# API contract và cấu hình

Cập nhật theo phê duyệt của người dùng ngày 2026-11-30. Giữ nguyên endpoint và JSON response schema; `generation_error` vẫn nullable string. Quiz correct_index giữ 0-based; source/citation labels giữ 1-based; `/api/revision` vẫn alias deprecated.

## Truncation được áp dụng

| Response contract | finish_reason=length | Xử lý |
|---|---|---|
| None hoặc type=text | truncated_text | Chat bỏ partial text, dùng extractive fallback với evidence/citations. Frontend hiển thị thông báo đã được xác minh qua regression. |
| type=json_object hoặc json_schema | truncated_json | Structured-output validation/retry policy giữ nguyên; không ép JSON dở thành dữ liệu hợp lệ. |
| Format không phải Mapping, thiếu/type sai/không hỗ trợ hoặc không serialize được | invalid_output | Chặn trước admission/SDK trong generate_answer, không biến lỗi contract thành provider failure. |

Kiểm tra format dựa vào type và schema contract, không suy từ task name. JSON Schema hạ về JSON Object Mode trên model không hỗ trợ vẫn giữ truncated_json. JSON lỗi cú pháp giữ invalid_json; schema/content failure giữ invalid_output. Auth, quota, rate limit, timeout và retry policies không đổi; không tăng max token mặc định.

Evidence: `tests/integration/test_state2_contracts_api.py`, `evidence/followup/contracts_verified.txt`, `fallback_response.json`. `TRUNCATED_TEXT_PROPOSAL.patch` được giữ như proposal lịch sử đã duyệt; implementation bổ sung guard type/serialization an toàn hơn proposal ban đầu.

## Quiz cùng nhóm kiến thức

Topic vẫn NFKC, trim và 1–150 ký tự. Một topic tự do không chứa cú pháp danh sách tiếp tục được hỗ trợ. Danh sách có dấu phẩy/chấm phẩy hoặc conjunction phải được nhận diện đầy đủ và mọi concept thuộc cùng một nhóm:

- Array/Dynamic Array/Linked List và các biến thể.
- Stack/Queue/Deque/Priority Queue.
- Tree/Binary Tree/BST/AVL/Heap và các cây được nhận diện.
- Graph/traversal/BFS/DFS/Dijkstra/Bellman Ford/Shortest Path.
- Searching/Sorting và các thuật toán tìm kiếm/sắp xếp được nhận diện.
- Complexity/Big O/Omega/Theta.
- Hashing và probing.
- Algorithm Design/Recursion/Dynamic Programming/Divide and Conquer/Greedy và các kỹ thuật được nhận diện.

`Tree, BST & AVL` được chấp nhận; `Tree, Graph, Sorting` trả HTTP 422. Mục rỗng hoặc không nhận diện được trong danh sách bị từ chối. BST không bị xem là Binary Search do longest-specific alias matching. Policy nằm trong `schemas/quiz_topics.py`; không thay evidence acceptance, scope hay các checker của Quiz.

Frontend bỏ chặn tất cả punctuation; Backend là nơi quyết định nhóm. Lỗi 422 vẫn hiển thị qua API client. Đây là thay đổi input contract đã được phê duyệt; raw QZ_03 lịch sử vẫn bất biến. Tám ca chuẩn hóa và mẫu số benchmark không đổi; raw probe mới được báo riêng, không cộng vào full-success denominator.

## Các cấu hình từ lượt triển khai trước

| Biến | Default | Ý nghĩa |
|---|---:|---|
| GROQ_REQUESTS_PER_MINUTE |0| RPM đã xác minh; 0=chưa cấu hình |
| GROQ_TOKENS_PER_MINUTE |0| TPM gồm prompt+completion/reasoning reservation; 0=chưa cấu hình |
| GROQ_REQUESTS_PER_DAY |0| Rolling 24h admission; 0=chưa cấu hình |

Ledger dùng chung Chat/Quiz/Roadmap trong một process, keyed bằng digest baseURL/key/model; không lưu raw key. Không điều phối được các process/công cụ khác dùng cùng key. Không tự sửa `.env`. UTF-8 estimate là reservation bảo thủ, khác usage thực; giữ labels/schema/instructions khi pack nguồn.

Timeout per-task 30/90/40/45 và HTTP 90/240/240 giây giữ nguyên. HTTP cancellation có thể giải phóng caller nhưng không bảo đảm dừng SDK in-flight. `ChatEvidence.missing_facets` là nội bộ, chỉ tạo note trong answer. Logs giữ safe usage/reservation/stage/finish_reason và rejection counts, không chứa raw key/prompt/document.
