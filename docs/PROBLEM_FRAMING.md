# Problem Framing, Computational Thinking & Design Trade-offs

Tài liệu này chuẩn hóa ranh giới bài toán (**R1**) và lập luận Tư duy Tính toán (**CT Reasoning**) cho dự án **DSA Document Assistant Using Hybrid RAG (Track C: Intelligent Document Workspace)**.

---

## 1. Target User & Pain Points

- **Đối tượng sử dụng chính:** Sinh viên đại học đang học hoặc ôn thi môn **Cấu trúc Dữ liệu & Giải thuật (DSA)** sử dụng đồng thời nhiều slide bài giảng, giáo trình và tài liệu tiếng Việt – tiếng Anh.
- **Vấn đề thực tế (Pain points):**
  1. **Tìm kiếm rời rạc giữa nhiều định dạng & ngôn ngữ:** Thuật ngữ DSA thường pha trộn Việt–Anh (ví dụ: *"Cây nhị phân tìm kiếm"* vs *"BST"*, *"duyệt theo chiều rộng"* vs *"BFS"*), khiến tìm kiếm từ khóa thuần túy dễ bỏ sót hoặc tìm kiếm ngữ nghĩa thuần dễ trượt ký hiệu Big-O và tên thuật toán chính xác.
  2. **LLM thông thường dễ ảo giác (Hallucination):** Khi hỏi dựa trên giáo trình riêng của lớp, LLM hay trả lời theo kiến thức tổng quát bên ngoài, sai ký hiệu hoặc không chỉ ra được trang slide gốc để sinh viên kiểm chứng.
  3. **Ôn tập thiếu cấu trúc:** Sinh viên khó tự tổng hợp câu hỏi trắc nghiệm bám sát giáo trình (và câu hỏi LLM sinh ra dễ bị sai đáp án, thiếu ngữ cảnh hoặc lặp ý) và khó sắp xếp thứ tự học các khái niệm phụ thuộc lẫn nhau (ví dụ: *Mảng / Đệ quy → Merge Sort*, *BST → Cây AVL*).

---

## 2. Representative Use Cases (10 Use Cases đại diện)

| ID | Use Case | Tác nhân / Màn hình | Luồng xử lý & Kết quả mong đợi |
|---|---|---|---|
| **UC-01** | Khởi tạo & quản lý phiên học ẩn danh | Sinh viên (`app.py`) | Tự động cấp Bearer token và workspace cô lập (`session-<hex>`), hỗ trợ tạo phiên mới hoặc xóa phiên thu hồi token ngay. |
| **UC-02** | Nạp tài liệu PDF/DOCX theo lô | Sinh viên (`upload_ui.py`) | Upload tối đa 10 file/lượt (≤ 15 MB/file), chuẩn hóa Unicode NFC, chunking theo cấu trúc và lập chỉ mục riêng cho phiên. |
| **UC-03** | Quản lý & cập nhật kho tài liệu phiên | Sinh viên (`upload_ui.py`) | Liệt kê file đã nạp (số trang, số chunks, dung lượng), ghi đè khi trùng tên, hoặc xóa tài liệu khỏi cả đĩa và Qdrant. |
| **UC-04** | Hỏi đáp lý thuyết / độ phức tạp DSA | Sinh viên (`chat_ui.py`) | Truy xuất Hybrid + Rerank, trả lời tiếng Việt kèm trích dẫn `[n]` trỏ tới `filename`, `page`, `section` và `snippet`. |
| **UC-05** | So sánh nhiều thuật toán / cấu trúc | Sinh viên (`chat_ui.py`) | `intent_router` tách tối đa 4 đối tượng (vd. *Quick Sort vs Merge Sort*), truy xuất bằng chứng cho từng đối tượng và báo rõ nếu có đối tượng thiếu căn cứ. |
| **UC-06** | Tổng quan phân loại chủ đề | Sinh viên (`chat_ui.py`) | Tổng hợp các loại/phương pháp trong tài liệu (vd. *Graph traversal* mở rộng sang *BFS/DFS*) và giữ đúng phân biệt thuật ngữ. |
| **UC-07** | Từ chối trả lời khi thiếu bằng chứng | Hệ thống (`abstention.py`) | Khi workspace rỗng hoặc điểm truy xuất dưới ngưỡng / lệch chủ đề, trả chế độ `abstained` thay vì để LLM tự suy diễn. |
| **UC-08** | Luyện tập trắc nghiệm kiểm chứng nguồn | Sinh viên (`quiz_ui.py`) | Chọn 1 chủ đề và 1–5 câu hỏi; hệ thống sinh + giải độc lập + kiểm tra trùng ý; chấm điểm và gợi ý chủ đề cần ôn lại. |
| **UC-09** | Tạo lộ trình ôn tập theo tiên quyết | Sinh viên (`revision_ui.py`) | Nhập chủ đề (vd. `Tree`), hệ thống quét tài liệu phiên, sắp xếp topo các bước từ cơ bản đến nâng cao kèm mục tiêu & kiến thức trọng tâm. |
| **UC-10** | Dự phòng khi LLM/GPU gặp sự cố | Hệ thống (`request_flow.py`, `rag_engine.py`) | Tự động fallback `hybrid_rerank → hybrid_rrf` khi lỗi CUDA/OOM, hoặc chuyển sang chế độ `extractive` nếu Groq lỗi/trả lời thiếu citation. |

---

## 3. Explicit Non-Goals (Ngoài phạm vi hệ thống)

1. **Không làm trình biên dịch / chấm code tự động (Online Judge):** Hệ thống không thực thi mã nguồn C++/Python/Java của sinh viên.
2. **Không dùng kiến thức ngoài tài liệu phiên để trả lời trực tiếp:** Trợ lý từ chối (`abstained`) khi nội dung không xuất hiện trong tài liệu đã tải lên.
3. **Không xây dựng hệ thống tài khoản dài hạn (LMS):** Dữ liệu học tập chỉ tồn tại tạm thời theo phiên ẩn danh (TTL 8 giờ), không lưu hồ sơ cá nhân lâu dài.
4. **Không hỗ trợ OCR cho PDF scan dạng ảnh thuần:** Bộ parser (`PyMuPDF`) trích xuất lớp văn bản text-layer; PDF không có lớp text sẽ bị từ chối rõ ràng (`No readable text`).
5. **Không dùng corpus benchmark để trả lời cho người dùng cuối:** Kho `benchmark-v1` tách biệt và bị khóa ghi/xóa qua API.

---

## 4. Constraints (Ràng buộc kỹ thuật & vận hành)

- **Dung lượng & số lượng upload:** Tối đa `15 MB/file`, tối đa `10 file/lượt` trên UI; chỉ chấp nhận `.pdf` và `.docx`.
- **Ngân sách thời gian (Timeouts):** Chat tối đa `90s/request` (`30s/LLM call`), Quiz và Roadmap tối đa `240s/request`.
- **Tài nguyên phần cứng & concurrency:** Hỗ trợ cả GPU CUDA (~2.6 GB VRAM cho MiniLM + BGE Reranker) lẫn CPU fallback; bản MVP chạy `1 worker` (`--workers 1`) để khóa đồng bộ thao tác ghi/xóa trên Qdrant local và filesystem.
- **Bảo mật phiên & dữ liệu:** Bearer token chỉ lưu dạng SHA-256 hash; không ghi secret/prompt/nội dung thô vào log telemetry.

---

## 5. Measurable Success Criteria (Chỉ tiêu mục tiêu thiết kế)

> [!NOTE]
> Các ngưỡng dưới đây là **chỉ tiêu mục tiêu thiết kế (Target / Acceptance Criteria)** để đánh giá hệ thống khi chạy thực nghiệm. Phần số đo thực tế sẽ được cập nhật sau khi Team D1 & D2 hoàn tất tập Ground Truth và Red-Team (xem `evaluation/reports/`).

| Hạng mục | Chỉ số đo lường | Ngưỡng mục tiêu thiết kế | Trạng thái đo đạc |
|---|---|---|---|
| **Ingestion Pipeline** | Tỷ lệ xử lý thành công trên corpus chuẩn | 100% file có text layer không lỗi crash | **Đã đạt trên corpus 54 file** (`54/54`, `5,941 chunks`, `21.31s`) |
| **Retrieval Quality** | Recall@5, MRR@5, nDCG@15 (Hybrid Rerank vs BM25/Dense) | Hybrid Rerank cải thiện MRR & nDCG so với single-retriever | **Chờ dữ liệu Ground Truth** từ D1 |
| **Retrieval Latency** | Warm latency (Production Top-5 / pool 10) | p95 < 2,000 ms/query (khớp mục tiêu W7 C1) | **Chờ chạy `--latency-profile production`** |
| **Grounding & Quiz Quality** | Tỷ lệ câu trả lời/Quiz có citation hợp lệ & quote khớp nguồn | 100% câu trả lời `llm` có citation hợp lệ; 0 quote giả | **Đảm bảo bởi code kiểm tra**, chờ đo trên tập thực |
| **Safety & Abstention** | Abstention Accuracy & Attack Block Rate (Red-team) | Chặn đúng prompt injection / từ chối đúng out-of-corpus | **Chưa đo** (chờ Guardrail D2 & `redteam.jsonl`) |
| **Regression Testing** | Tỷ lệ Pass unit & integration tests | 100% PASS không skip | **Đã viết 164 hàm test** (chạy giả lập) |

---

## 6. Computational Thinking Decomposition & Design Trade-offs

Dự án áp dụng phân tách **Understand → Decompose → Represent → Decide → Execute → Verify → Improve**:

1. **Hybrid Retrieval (`BM25 + Dense + RRF + BGE Reranker`) thay vì Vector Search đơn thuần:**
   - *Trade-off:* Tốn thêm RAM/VRAM (~2.6 GB VRAM hoặc latency CPU cao hơn) và cần quản lý cache BM25 theo scope.
   - *Lý do chọn:* Tài liệu DSA vừa có câu diễn giải tiếng Việt (cần Dense đa ngữ) vừa có ký hiệu đặc thù như `AVL`, `O(n log n)`, `BFS` (cần khớp từ khóa chính xác của BM25). Kết hợp RRF + Cross-Encoder giúp cân bằng cả hai mặt và có fallback về `hybrid_rrf` khi thiếu GPU.
2. **Rule-based Intent Router (`intent_router.py`) thay vì LLM Router:**
   - *Trade-off:* Tập alias và mẫu câu phải bảo trì bằng tay, kém linh hoạt với câu hỏi hoàn toàn tự do ngoài mẫu.
   - *Lý do chọn:* Độ trễ gần 0 ms, hoàn toàn tất định (deterministic), tiết kiệm quota/rate-limit Groq cho bước tổng hợp câu trả lời và đảm bảo luôn có fallback an toàn (`simple` target).
3. **Quiz 3-Pass Verification & Python Quote Check (`quiz_generator.py`, `study_output.py`):**
   - *Trade-off:* Tăng số lần gọi LLM (tối đa 3 lượt/pass khi có lỗi) và độ trễ endpoint Quiz (`240s` budget).
   - *Lý do chọn:* 1-pass LLM sinh trắc nghiệm rất hay tạo câu hỏi thiếu ngữ cảnh (*"theo hình trên"*), nhiều đáp án đúng, hoặc giải thích sai. Tách bước giải độc lập không cho checker thấy đáp án của draft + kiểm tra `supports_quote()` bằng Python loại bỏ câu kém chất lượng trước khi tới tay sinh viên.
4. **Study Roadmap dựa trên DAG Tiên quyết (`study_planner.py`) thay cho lịch học theo ngày cứng nhắc:**
   - *Trade-off:* Không sinh lịch phân bổ theo số giờ/ngày cá nhân hóa.
   - *Lý do chọn:* Tài liệu upload trong một phiên thường chỉ phủ một phần giáo trình; ép lập lịch theo ngày dễ sinh nội dung bịa. Dựng đồ thị phụ thuộc khái niệm và sắp xếp topo bằng Python bảo đảm thứ tự học bám sát tài liệu thực tế có trong phiên.
5. **Phiên học ẩn danh bằng Bearer Token + SQLite TTL thay vì hệ thống đăng ký tài khoản:**
   - *Trade-off:* Mất phiên khi hết hạn 8 giờ hoặc xóa trình duyệt.
   - *Lý do chọn:* Giảm độ phức tạp hạ tầng đăng nhập, bảo vệ quyền riêng tư tài liệu upload của từng sinh viên và tự động giải phóng dung lượng VectorDB/đĩa.
