# STATE 5 — KẾ HOẠCH TRIỂN KHAI FRONTEND & TÍCH HỢP (FRONTEND IMPLEMENTATION PLAN)

**Ngày lập:** 2026-12-04 (Asia/Saigon)
**Nhánh làm việc State 5:** `feat/state-5-frontend` (tách trực tiếp từ checkpoint đóng băng State 3: `67b2c7872a47a4a1ab6d4f9b2f9148c21a283bd6`)
**Trạng thái hiện tại:** **`PLANNING & HANDOVER READY — AWAITING TECH STACK APPROVAL BEFORE IMPLEMENTATION`**
**Quy tắc quản trị:**
- Bảo toàn cấu trúc **8 State chính** của dự án; không tạo substate.
- **Không** triển khai tính năng của **State 6** (chưa làm triển khai Docker/cloud sản xuất, chưa làm monitoring/CI-CD nâng cao, chưa mở rộng Auth/DB người dùng đa tài khoản).
- **Không** tự chọn hay di chuyển sang framework frontend mới trước khi có phê duyệt tường minh từ Project Owner.
- **Không** sửa đổi mã nguồn Backend (`backend/`), chỉ mục Qdrant, hay kịch bản đánh giá (`evaluation/`) trên nhánh này trừ khi có thay đổi hợp đồng API được phê duyệt riêng.

---

## 1. Tham Chiếu Triển Khai Frontend Hiện Tại (Streamlit Reference)

Mã nguồn giao diện hiện có nằm trong thư mục `frontend/` (chạy trên Streamlit, kết nối FastAPI qua `requests`):
- `frontend/app.py`: Layout 1 phiên học ẩn danh tại một thời điểm (`SessionRegistry`), sidebar kiểm tra `/health`, tự động tạo/gia hạn phiên `/api/sessions`, nút tạo phiên mới & xóa phiên `/api/sessions/current`, điều hướng 4 màn hình chính.
- `frontend/api_client.py`: Client HTTP tới `BACKEND_URL` (`http://127.0.0.1:8000`), quản lý header `Authorization: Bearer <token>`, timeout động đọc từ `/health` (`chat: 90s`, `quiz: 240s`, `revision: 240s`), `build_bounded_history()` (tối đa 6 tin nhắn, lọc lỗi, giới hạn 500 ký tự), và ánh xạ mã lỗi `generation_error_message()`.
- `frontend/screens/upload_ui.py`: Tải lên PDF/DOCX (`/api/upload`), liệt kê (`/api/documents`) và xóa tài liệu (`/api/documents/{document_id}`).
- `frontend/screens/chat_ui.py`: Giao diện hỏi đáp DSA có gợi ý mẫu, hiển thị trích dẫn nguồn (`Citations`), cảnh báo chế độ `extractive` / `abstained`, điểm hỗ trợ nguồn (`confidence_score`), gửi kèm `history` giới hạn và tự reset hội thoại khi đổi `(workspace_id, corpus_id)`.
- `frontend/screens/quiz_ui.py`: Tạo bài trắc nghiệm 1–5 câu theo 1 chủ đề DSA (`/api/quiz`), chọn đáp án và chấm điểm kèm giải thích & nguồn dẫn.
- `frontend/screens/revision_ui.py`: Giao diện 2 tab — `Chủ đề học tập (Study Topics)` gọi `POST /api/study-topics` và `Lộ trình ôn tập (Legacy Roadmap)` gọi `POST /api/roadmap`.
  *(Lưu ý kỹ thuật cho lập trình viên State 5: `frontend/api_client.py::get_study_topics()` hiện gửi key `"topic"`, trong khi schema đóng băng `StudyTopicsRequest` của Backend nhận key `"topic_filter"` với `extra="forbid"`. Cần căn chỉnh lại payload phía Frontend sang `"topic_filter"` khi bắt đầu triển khai State 5.)*

---

## 2. Phương Án Công Nghệ Frontend Đề Xuất (Chờ Project Owner Phê Duyệt)

Chưa được phép di chuyển framework trước khi Project Owner chọn 1 trong 2 phương án sau:

| Tiêu chí | Phương án A: Nâng cấp trực tiếp trên Streamlit (Hiện có) | Phương án B: SPA tách biệt (React + Vite + TypeScript + Tailwind/shadcn) |
|---|---|---|
| **Tốc độ triển khai** | Nhanh nhất (tái sử dụng `api_client.py` & kiểm thử `AppTest` sẵn có) | Trung bình–chậm hơn (cần dựng dự án frontend mới + mock server) |
| **Trải nghiệm UI/UX** | Bị giới hạn bởi mô hình rerun toàn trang của Streamlit | Giao diện hiện đại, phản hồi mượt, dễ kiểm soát state, loading, layout 2 cột |
| **Rủi ro tích hợp** | Rất thấp (`CORS`, `Bearer token`, `AppTest` đã hoạt động) | Thấp–trung bình (FastAPI đã bật `CORSMiddleware`, cần kiểm thử E2E) |
| **Khuyến nghị** | Phù hợp nếu ưu tiên hoàn thành nhanh, ít rủi ro kỹ thuật | Phù hợp nếu yêu cầu sản phẩm trình diễn UI/UX chuyên nghiệp cao |

---

## 3. Bảy Nhóm Công Việc Triển Khai State 5 (7 Implementation Groups)

### Nhóm 1 — Thiết kế UI/UX & Bố cục Ứng dụng (UI/UX Design & Application Layout)
- Thiết kế hệ thống giao diện thống nhất (bảng màu học thuật DSA, typography rõ cho công thức `O(n log n)` và code block, trạng thái Empty/Loading/Error/Abstained nhất quán).
- Bố cục khung chính: Thanh điều hướng (Chat, Tài liệu, Trắc nghiệm, Chủ đề học tập), thanh trạng thái kết nối Backend (`/health` & `/ready`), bộ điều khiển phiên học (hiển thị trạng thái phiên, nút "Tạo phiên mới" và "Xóa phiên hiện tại" có xác nhận).
- Thiết kế responsive trên màn hình desktop & tablet.

### Nhóm 2 — Quản lý Tài liệu (Document Management)
- Khu vực kéo-thả / chọn tệp tải lên PDF & DOCX (`POST /api/upload`), hiển thị tiến trình đang xử lý (embedding có thể mất tới 5 phút cho tài liệu lớn).
- Danh sách tài liệu đã nạp trong phiên hiện tại (`GET /api/documents`): tên tệp, số trang/chunk, trạng thái sẵn sàng.
- Thao tác xóa từng tài liệu có hộp thoại xác nhận (`DELETE /api/documents/{document_id}`), đồng thời làm mới danh sách Study Topics sau khi thêm/xóa tài liệu (do Backend tự động invalidate cache).
- Xử lý rõ các lỗi: tệp rỗng, định dạng không hỗ trợ (`400`/`422`), tài liệu không có chữ trích xuất được.

### Nhóm 3 — Giao diện Chatbot Hội thoại (Conversational Chatbot Interface)
- Khung chat đa lượt với danh sách câu hỏi gợi ý khi hội thoại trống và nút "Xóa hội thoại".
- Quản lý `history` giới hạn (tối đa 6 tin nhắn gần nhất, loại bỏ tin lỗi, cắt tối đa 500 ký tự/tin) gửi kèm `POST /api/chat`; tự động xóa sạch lịch sử khi đổi phiên/workspace/corpus.
- Thành phần hiển thị nguồn minh chứng tái sử dụng (`CitationDrawer` / `CitationCard`): nhãn `[1]`, tên tệp, số trang, tiêu đề mục (`section`), trích đoạn (`snippet`).
- Phân biệt trực quan 3 chế độ phản hồi: `llm` (bình thường), `extractive` (cảnh báo nhẹ kèm lý do từ `generation_error`), và `abstained` (thông báo rõ tài liệu không có bằng chứng, không hiện điểm tin cậy giả).
- Kiểm tra đầu vào phía client: không cho gửi chuỗi rỗng và giới hạn `<= 2,000` ký tự (khớp `ChatRequest.query`).

### Nhóm 4 — Giao diện Luyện tập Trắc nghiệm (Quiz Interface)
- Form nhập **một chủ đề DSA duy nhất** (`<= 150` ký tự, hỗ trợ chọn nhanh từ danh sách Study Topics `supported`) và số câu hỏi (`1..5`), gửi `POST /api/quiz`.
- Trạng thái chờ rõ ràng (timeout lên tới 240s) + xử lý lỗi chủ đề ghép nhiều nhóm không liên quan (`422` từ `coherent_quiz_topic`).
- Chế độ làm bài tương tác: hiển thị câu hỏi + 4 lựa chọn, ẩn đáp án & giải thích trước khi người dùng bấm "Chấm bài".
- Màn hình kết quả sau khi chấm: điểm số (`X/Y`), tô màu đúng/sai, giải thích chi tiết và trích dẫn nguồn (`evidence`) cho từng câu, cùng thông báo rõ nếu chỉ tạo được `< requested_count` câu đạt kiểm tra.

### Nhóm 5 — Giao diện Chủ đề Học tập (Study Topics Interface)
- Màn hình chính hiển thị danh mục khái niệm trích xuất trực tiếp từ tài liệu (`POST /api/study-topics`, **`0` LLM call**, phản hồi nhanh) với ô lọc `topic_filter` và bộ lọc bật/tắt `include_mentioned_only`.
- Phân tách trực quan 2 trạng thái bằng chứng:
  - `supported` (Đầy đủ bằng chứng — có nút hành động nhanh "Hỏi về chủ đề này" / "Tạo Quiz").
  - `mentioned_only` (Chỉ nhắc qua — hiển thị nhãn cảnh báo để sinh viên biết tài liệu chưa trình bày sâu).
- Hiển thị nhóm phân loại (`category`), danh sách nguồn (`filename`, `page`, `section`, `snippet`) và thống kê `supported_count` / `mentioned_only_count`.
- Giữ tab phụ **Lộ trình ôn tập (Legacy Roadmap)** (`POST /api/roadmap`) để bảo toàn tương thích ngược.

### Nhóm 6 — Tích hợp API & Quản lý Phiên học (API Integration & Session Management)
- Lớp HTTP Client tập trung (`api_client`) tự động gắn `Authorization: Bearer <token>`, đồng bộ timeout động từ `GET /health`, và xử lý tập trung các mã lỗi HTTP (`400`, `401`, `404`, `422`, `429`, `500`, `503`, `504`) và mã lỗi sinh văn bản (`generation_error`).
- Vòng đời phiên học (`POST /api/sessions`, `DELETE /api/sessions/current`): lưu `token`, `workspace_id`, `corpus_id`, `expires_at`; tự động phát hiện phiên hết hạn, xóa state cũ và tạo phiên mới kèm thông báo rõ cho người dùng.
- Chế độ **Mock API** (`USE_MOCK_API=true`) dùng fixture JSON đóng băng để lập trình viên Frontend phát triển toàn bộ UI mà không cần `GROQ_API_KEY` hay Qdrant đang chạy.

### Nhóm 7 — Kiểm thử Frontend & Bàn giao (Frontend Testing & Handover)
- Kiểm thử đơn vị & thành phần (Component/Unit tests): `api_client`, `build_bounded_history`, xử lý lỗi, hiển thị `Citation`, chấm điểm Quiz, lọc Study Topics.
- Kiểm thử tích hợp UI với Mock API (luồng tạo phiên -> upload -> chat đa lượt -> tạo & chấm Quiz -> xem Study Topics -> xóa phiên).
- Kiểm thử tích hợp thật với Backend cục bộ (chế độ không cần Groq cho `/health`, `/ready`, `/api/sessions`, `/api/upload`, `/api/documents`, `/api/study-topics`, negative controls; và 1 smoke test có kiểm soát nếu được cấp phép).
- Cập nhật tài liệu hướng dẫn chạy và danh sách kiểm tra nghiệm thu State 5.

---

## 4. Thành Phần Giao Diện Tái Sử Dụng Bắt Buộc

1. `SessionStatusBar`: hiển thị kết nối Backend, phiên hiện tại, tạo phiên mới / xóa phiên.
2. `CitationList` & `CitationBadge`: chuẩn hóa hiển thị `[label] filename · Trang X` + `section` + `snippet`.
3. `GenerationModeBanner`: hiển thị nhất quán `llm` / `extractive` / `abstained` và thông điệp `generation_error`.
4. `EvidenceStatusPill`: phân biệt `supported`, `mentioned_only`, `uncertain` trong Study Topics.
5. `EmptyState` & `ErrorBanner`: trạng thái hướng dẫn sinh viên tải tài liệu hoặc xử lý timeout/rate-limit thân thiện.

---

## 5. Tiêu Chí Nghiệm Thu Frontend (State 5 Acceptance Criteria)

1. Toàn bộ 4 màn hình chức năng (Tài liệu, Chat, Quiz, Study Topics + Legacy Roadmap) hoạt động đầy đủ trên cả Mock API và Backend cục bộ.
2. Lập trình viên có thể clone repo, cài đặt và chạy toàn bộ Frontend ở chế độ Mock API **không cần `GROQ_API_KEY`**.
3. Tuân thủ 100% hợp đồng API đóng băng (`Authorization: Bearer`, `ChatRequest.query <= 2000`, `history` giới hạn, `StudyTopicsRequest.topic_filter`, `QuizRequest` 1 chủ đề `1..5` câu).
4. Cô lập phiên tuyệt đối: chuyển/xóa phiên làm sạch toàn bộ lịch sử chat, kết quả quiz và cache UI cũ.
5. Hiển thị trung thực mọi trạng thái `extractive`, `abstained`, thiếu trích dẫn, lỗi HTTP `400/401/422/429/503/504` mà không làm sập ứng dụng.
6. Bộ kiểm thử Frontend (unit + integration) PASS `100%` và không làm hỏng bất kỳ bài test nào trong `562` bài test Backend hiện có.

---

## 6. Ranh Giới Nhánh & Hành Vi Bị Cấm Trên `feat/state-5-frontend`

- **Được phép sửa:** `frontend/` (hoặc thư mục frontend mới sau khi Project Owner duyệt công nghệ), `tests/` liên quan đến Frontend, và tài liệu State 5 trong `docs/`.
- **Cấm sửa trên nhánh State 5:**
  - Không sửa logic truy xuất, chunking, embedding, reranker, quiz solver, concept inventory trong `backend/`.
  - Không sửa `evaluation/`, `.local-qa/`, `fix/state-2-live-resolution`, `feat/state-3-rag-optimization`, hay `main`.
  - Không commit `.env`, `GROQ_API_KEY`, token phiên, tài liệu riêng tư, `.venv`, hay chỉ mục Qdrant.
  - Không triển khai tính năng State 6 (Docker production, cloud deploy, observability stack, multi-user auth).
