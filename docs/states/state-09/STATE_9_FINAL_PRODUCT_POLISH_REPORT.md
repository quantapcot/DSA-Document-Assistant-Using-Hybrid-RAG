# STATE 9 — FINAL PRODUCT POLISH REPORT

- **Branch:** `feat/state-9-final-product-polish`
- **Base commit (`main`):** `8ac984b77a721a76c79bee3761b59b30e6624673`
- **Phạm vi:**
  - **9.1 — Real-world OCR Optimization** (thực nghiệm trên bộ slide DSA thực tế, lọc ảnh nhiễu thông minh, ưu tiên native text + full-page scan theo cơ chế 2-pass, đồng bộ timeout 3 tầng).
  - **9.2 — Global UI/UX Refinement** (audit & tối giản toàn bộ 11 màn hình React theo nguyên tắc Minimalism, Visual Hierarchy và Progressive Disclosure).
  - **9.3 — Final Verification & Visual Evidence** (chụp ảnh Before/After thực tế bằng Google Chrome ở 3 kích thước Desktop/Tablet/Mobile, chạy full Backend + Frontend regression và live E2E).
- **Trạng thái merge:** Chưa merge vào `main` (chờ independent review).

---

## 1. Phần 9.1 — Tối ưu hóa OCR trên tài liệu thực tế

### 1.1. Phân tích nguyên nhân gốc rễ (Root Cause Audit)

Kiểm tra thực tế trên **6 bộ slide bài giảng DSA thực tế (tổng cộng 425 trang)** tại máy phát triển cho thấy 3 nguyên nhân chính gây ra cảnh báo OCR một phần (*partial OCR*) ở cấu hình State 8.1 (`OCR_MAX_PAGES=20`, `OCR_MAX_IMAGES=30`, `OCR_TIMEOUT_SECONDS=90s`):

1. **Nhiễu ảnh nền/mask từ PDF xuất từ PowerPoint:** Trong tổng số 532 ảnh nhúng duy nhất trên 6 bộ slide, có tới **341 ảnh (64,1%)** có độ lệch chuẩn thang xám (*grayscale standard deviation*) `< 3.0` — thực chất là các lớp nền phẳng, alpha mask trắng/đen hoặc khung trang trí rỗng không chứa chữ. Trong khi đó, toàn bộ sơ đồ/biểu đồ có văn bản thực sự đều có `stddev >= 10.0` (phân bố hai đỉnh rõ rệt, 0 ảnh nằm trong khoảng `3.0–8.0`).
2. **Thứ tự xử lý 1-pass gây cạn ngân sách sớm:** Ở pipeline cũ, mỗi trang vừa trích xuất native text vừa OCR luôn toàn bộ ảnh nhúng theo thứ tự trang `1..N`. Khi gặp các slide đầu có hàng chục ảnh trang trí hoặc ảnh lặp lại không vượt ngưỡng lọc cũ (`>= 8` lần lặp), ngân sách 30 ảnh hoặc 90 giây bị tiêu tốn hết trước khi xử lý các trang scan ở phần sau tài liệu (ví dụ bộ `Recursion` bị bỏ qua 4 trang scan và 58 ảnh nhúng).
3. **Ngưỡng lọc ảnh lặp và giới hạn tài nguyên chưa phù hợp tài liệu giảng dạy dài:** Các bộ giáo trình/slide đại học dài 67–126 trang có số lượng sơ đồ thuật toán thực tế vượt ngưỡng 30 ảnh và thời gian xử lý CPU đôi khi vượt 90 giây.

### 1.2. Các thay đổi kỹ thuật đã triển khai

- **Kiến trúc 2-Pass ưu tiên nội dung cốt lõi** ([document_parser.py](../../../backend/app/document_processing/document_parser.py)):
  - **Pass 1:** Quét toàn bộ tài liệu từ trang `1..N` để trích xuất 100% **native text** và thực hiện **full-page OCR** cho mọi trang scan trước tiên. Không để ảnh nhúng ở đầu tài liệu làm cạn ngân sách của các trang scan phía sau.
  - **Pass 2:** Sử dụng phần ngân sách thời gian và số ảnh còn lại để chạy OCR cho các ảnh nhúng đã qua bộ lọc thông minh và khử trùng lặp theo SHA-256.
- **Bộ lọc ảnh nhúng thông minh bảo toàn sơ đồ có chữ** ([document_parser.py](../../../backend/app/document_processing/document_parser.py)):
  - Kiểm tra nhanh (`< 0.5 ms/ảnh`) trên ảnh thu nhỏ grayscale: lọc bỏ ảnh nền phẳng/trống có `stddev < 6.0` (`_MIN_EMBEDDED_IMAGE_STDDEV = 6.0`) và ảnh dải/banner trang trí có tỷ lệ khung hình cực đoan `aspect_ratio > 12.0` (`_MAX_EMBEDDED_IMAGE_ASPECT_RATIO = 12.0`). Áp dụng thống nhất cho cả PDF và DOCX.
  - Siết ngưỡng lọc template/logo lặp lại cho tài liệu nhiều trang (`>= 5` trang): `repeat_threshold = max(3, min(8, int(num_pages * 0.25)))`, đồng thời cache kết quả lọc theo `xref` và khử trùng lặp `digest` bị bỏ qua để cảnh báo chính xác.
  - Giữ nguyên giới hạn kích thước pixel (`OCR_MAX_IMAGE_PIXELS`), lọc ảnh quá nhỏ (`< 80x40px`), giới hạn bộ nhớ và bảo toàn provenance (`page_number`, `document_id`, `workspace_id`, `ocr_audit`).
- **Quyết định cấu hình mặc định dựa trên thực nghiệm** ([config.py](../../../backend/app/core/config.py)):
  - `OCR_MAX_PAGES`: `20 -> 100` (cho phép override tối đa `200`).
  - `OCR_MAX_IMAGES`: `30 -> 200` (cho phép override tối đa `500`).
  - `OCR_TIMEOUT_SECONDS`: `90.0 -> 300.0` giây (cho phép override tối đa `600.0` giây; vẫn là *soft deadline* kiểm tra giữa các lượt OCR).
- **Đồng bộ Upload Timeout 3 tầng (Frontend — Backend — Nginx):**
  - **Backend OCR budget:** `300s` (`OCR_TIMEOUT_SECONDS = 300.0`).
  - **Backend `/health` contract** ([health.py](../../../backend/app/api/routes/health.py)): xuất trường `upload_timeout_seconds = int(OCR_TIMEOUT_SECONDS) + 90 = 390` (cộng 90 giây dự phòng cho chunking, E5 embedding và upsert Qdrant).
  - **Frontend API Client** ([client.ts](../../../frontend/web/src/api/client.ts), [api.ts](../../../frontend/web/src/types/api.ts)): cập nhật `DEFAULT_TIMEOUTS_SECONDS.upload = 390` (và tự động đồng bộ từ `/health` + 10 giây margin HTTP = `400s`), tránh tình trạng client ngắt kết nối trong khi backend vẫn ghi dữ liệu.
  - **Nginx Reverse Proxy** ([backend-proxy.conf](../../../deploy/nginx/backend-proxy.conf)): đã có `proxy_read_timeout 910s`, đủ bao phủ `390s` upload timeout mà không cần nới thêm.
- **Kiểm tra tăng tốc GPU & OOM fallback** ([ocr_engine.py](../../../backend/app/document_processing/ocr_engine.py)):
  - Bổ sung `torch.cuda.empty_cache()` khi xảy ra GPU OOM trước khi fallback sang CPU và luôn ghi nhận trung thực `actual_device = "cpu"`.
  - **Ghi nhận thực tế môi trường GPU hiện tại:** Môi trường runtime chính (`dsa-rag`) cài PyTorch CPU (`cuda=False`); môi trường thử nghiệm GPU (`dsa-rag-gpu`, RTX 5060 Laptop 8 GB VRAM) có CUDA hoạt động nhưng chưa cài gói `easyocr`. Tuân thủ nguyên tắc không tự cài lại PyTorch/CUDA, `OCR_DEVICE="auto"` đã sẵn sàng tự động dùng CUDA nếu triển khai trên môi trường có EasyOCR + CUDA, còn mọi số liệu benchmark dưới đây đều đo trung thực trên **CPU (`actual_device = "cpu"`)**.

### 1.3. Kết quả thực nghiệm Before vs After trên 6 bộ slide DSA thực tế (425 trang)

Đo trực tiếp trên cùng một máy (`dsa-rag`, EasyOCR CPU, warm model) bằng cùng tập 6 file PDF bài giảng DSA thực tế:

| Tài liệu DSA (số trang) | Thời gian Trước → Sau | Trang OCR (Bỏ qua) Trước → Sau | Ảnh OCR (Bỏ qua limit / Lọc nhiễu) Trước → Sau | Ký tự OCR trích xuất Trước → Sau | Trạng thái Partial Trước → Sau |
|---|---:|---:|---:|---:|:---:|
| Introduction (5p) | 5,63s → **3,43s** (-39,1%) | 1 (0) → 1 (**0**) | 8 (0 / 6) → 0 (**0** / 15) | 15 → **15** (0%) | Không → **Không** |
| Abstract Data Type (73p) | 56,05s → 65,21s | 9 (0) → 9 (**0**) | 30 (67 / 126) → 29 (**0** / 214) | 3.279 → **4.516** (+37,7%) | **Có** → **Không** |
| Recursion (67p) | 89,08s → 107,47s | 20 (4) → 24 (**0**) | 30 (58 / 88) → 19 (**0** / 167) | 3.201 → **5.405** (+68,9%) | **Có** → **Không** |
| Analysis of Algorithms (87p) | 71,57s → 72,22s | 14 (0) → 14 (**0**) | 30 (83 / 173) → 22 (**0** / 300) | 2.122 → **3.143** (+48,1%) | **Có** → **Không** |
| Search Algorithms (67p) | 38,33s → 55,09s | 5 (0) → 5 (**0**) | 30 (79 / 122) → 43 (**0** / 200) | 890 → **2.079** (+133,6%) | **Có** → **Không** |
| Sort Algorithms (126p) | 36,20s → **30,09s** (-16,9%) | 6 (0) → 6 (**0**) | 30 (223 / 241) → 17 (**0** / 786) | 1.246 → **1.418** (+13,8%) | **Có** → **Không** |
| **Tổng cộng (6 bộ, 425 trang)** | **296,86s → 333,51s** (+12,3%) | **55 (4) → 59 (0)** | **158 (510 / 756) → 130 (0 / 1.682)** | **10.753 → 16.576 (+54,2%)** | **5/6 Partial → 0/6 Partial** |

**Nhận xét trung thực:**
- Số tài liệu bị cảnh báo OCR một phần giảm từ **5/6 (83,3%) xuống 0/6 (0%)**, không còn trang scan (`4 → 0`) hay ảnh nhúng (`510 → 0`) nào bị bỏ qua do giới hạn.
- Bộ lọc thông minh loại bỏ **1.682 ảnh nền/mask/template lặp** mà vẫn giữ lại toàn bộ sơ đồ chứa chữ, giúp số lượt OCR ảnh thực tế **giảm** (`158 → 130`) trong khi tổng lượng văn bản hữu ích trích xuất được **tăng +54,2%** (`10.753 → 16.576` ký tự) với độ tin cậy trung bình ổn định `0,81–0,90`.
- Thời gian tăng nhẹ ở `Recursion` và `Search Algorithms` là do hệ thống nay đã xử lý đầy đủ toàn bộ các trang scan và sơ đồ có chữ từng bị cắt ngang ở bản cũ; tất cả đều hoàn thành tốt trong ngân sách `300s` (cao nhất `107,47s`).
- **Thay thế tài liệu OCR một phần không sinh chunk trùng:** Đã bổ sung regression test chuyên biệt ([test_document_parser_ocr.py](../../../tests/unit/test_document_parser_ocr.py)) và kiểm chứng trực tiếp trên Chrome E2E (tải lại cùng file `DSA_01_Introduction.pdf` → giữ đúng 1 tài liệu, không trùng chunk).

---

## 2. Phần 9.2 — Tinh giản & Hoàn thiện UI/UX toàn bộ 11 màn hình

Toàn bộ React Frontend đã được audit và tinh giản theo 3 nguyên tắc: **Minimalism** (bỏ chữ thừa, bỏ thuật ngữ kỹ thuật nội bộ), **Visual Hierarchy** (nổi bật hành động chính và nội dung học tập) và **Progressive Disclosure** (đưa thông tin bổ trợ vào tooltip hoặc `<details>` có thể mở rộng), giữ nguyên hệ thống màu sắc, Light/Dark mode, responsive và toàn bộ nghiệp vụ State 8.

| # | Màn hình / Thành phần | File sửa đổi | Cải thiện UI/UX cụ thể |
|---|---|---|---|
| 1 | Sidebar & Branding | [AppShell.tsx](../../../frontend/web/src/components/shared/AppShell.tsx) | Loại bỏ subtitle kỹ thuật `"Hybrid RAG Workspace"` dưới tên ứng dụng, giữ nhận diện `DSA Study Assistant` gọn gàng. |
| 2 | Home Dashboard | [OverviewPage.tsx](../../../frontend/web/src/pages/OverviewPage.tsx) | Bỏ đoạn subtitle lặp lại tiêu đề; rút gọn chú thích KPI và empty state; bỏ đánh số `1.–4.` và nút dư thừa trên các thẻ điều hướng nhanh, biến toàn bộ thẻ thành vùng bấm `<Link>` với mũi tên gọn. |
| 3 | Documents & Upload | [DocumentsPage.tsx](../../../frontend/web/src/pages/DocumentsPage.tsx) | Vùng upload chỉ giữ lời kêu gọi thao tác, định dạng và giới hạn tệp (`PDF, DOCX, PNG, JPG · tối đa 15 MB/tệp · 10 tệp/lượt`); đưa hướng dẫn OCR vào mục mở rộng `? Hỗ trợ OCR`; gộp kết quả tải lên thành danh sách gọn; ẩn UUID/SHA-256 thô (đưa SHA-256 vào hover tooltip); gói cảnh báo OCR một phần trong `<details>` gọn nhưng vẫn nổi bật và giữ nguyên cảnh báo sau khi reload. |
| 4 | Study Topics | [StudyTopicsPage.tsx](../../../frontend/web/src/pages/StudyTopicsPage.tsx) | Bỏ subtitle lặp lại heading và card header dư thừa phía trên ô lọc; bỏ khung cảnh báo vàng trùng lặp với empty state khi chưa có tài liệu. |
| 5 | Study Roadmap | [StudyTopicsPage.tsx](../../../frontend/web/src/pages/StudyTopicsPage.tsx) | Rút gọn tiêu đề và mô tả tab Lộ trình ôn tập để ưu tiên danh sách bước học. |
| 6 | AI Chat | [ChatPage.tsx](../../../frontend/web/src/pages/ChatPage.tsx) | Bỏ subtitle lặp lại tiêu đề và empty state; loại bỏ badge kỹ thuật `"Gửi tối đa 6 tin gần nhất"` ở khung nhập liệu; rút gọn trạng thái loading/latency nhưng vẫn giữ nguyên trích dẫn và lưu ý độ liên quan. |
| 7 | Quiz | [QuizPage.tsx](../../../frontend/web/src/pages/QuizPage.tsx) | Rút gọn heading thành `Trắc nghiệm DSA`; bỏ subtitle dài lặp lại chức năng; rút gọn nhãn radio chế độ sinh câu hỏi (`Theo chủ đề` / `Bám sát tài liệu`) và chế độ làm bài (`Kiểm tra (ẩn đáp án)` / `Luyện tập (xem ngay)`) kèm tooltip giải thích. |
| 8 | Coding Workspace & Problem Catalog | [PracticeBankPage.tsx](../../../frontend/web/src/pages/PracticeBankPage.tsx) | Bỏ đoạn mô tả dài dưới tiêu đề `Luyện Code DSA`; bỏ heading phụ dư thừa trong khung tìm kiếm; thu gọn toàn bộ danh sách chip chủ đề thành **Topic Dropdown/Popover** (`Chủ đề v` kèm số lượng bài, đóng bằng Escape hoặc click ngoài), nâng số bài hiển thị ngay trên màn hình đầu tiên lên 6 bài. |
| 9 | AI Code Tutor | [TutorPanel.tsx](../../../frontend/web/src/components/practice/TutorPanel.tsx) | Đổi nhãn kỹ thuật `"Hybrid RAG"` sang `"Tài liệu DSA"`; loại bỏ tham chiếu nội bộ `"(State 6.5 / 6.6.2B)"` và `submission_id` khỏi thông báo hiển thị cho sinh viên. |
| 10 | Learning Dashboard | [DashboardPage.tsx](../../../frontend/web/src/pages/DashboardPage.tsx) | Loại bỏ các ghi chú nội bộ dành cho lập trình viên (`(không dùng dữ liệu giả)`, `(Rule-based)`, `(không gọi LLM)`, `(Tách biệt Mức độ tương tác & Đánh giá)`). |
| 11 | Login / Register / Account | [pages.tsx](../../../frontend/web/src/auth/pages.tsx) | Đã audit toàn diện: form gọn, rõ ràng, đáp ứng đầy đủ thông báo bảo mật xác thực nên giữ nguyên. |

---

## 3. Phần 9.3 — Kiểm chứng trực quan (Before / After Screenshots) & Nghiệm thu

### 3.1. Bằng chứng giao diện thực tế trên Google Chrome

Tất cả ảnh chụp được tạo bằng Google Chrome thực tế trên ứng dụng chạy thật (`http://127.0.0.1:5173` + FastAPI `127.0.0.1:8000` + PostgreSQL 16 + Qdrant):

| Màn hình & Viewport | Ảnh Before | Ảnh After |
|---|---|---|
| Home Dashboard (Desktop 1440×900) | [before/home_desktop.png](screenshots/before/home_desktop.png) | [after/home_desktop.png](screenshots/after/home_desktop.png) |
| Home Dashboard — Dark Mode (Desktop) | — | [after/home_dark_desktop.png](screenshots/after/home_dark_desktop.png) |
| Documents & Upload (Desktop) | [before/documents_desktop.png](screenshots/before/documents_desktop.png) | [after/documents_desktop.png](screenshots/after/documents_desktop.png) |
| Documents — Đã tải lên PDF OCR (Desktop) | — | [after/documents_uploaded_desktop.png](screenshots/after/documents_uploaded_desktop.png) |
| Study Topics & Roadmap (Desktop) | [before/study_topics_desktop.png](screenshots/before/study_topics_desktop.png) | [after/study_topics_desktop.png](screenshots/after/study_topics_desktop.png) |
| AI Chat (Desktop) | [before/chat_desktop.png](screenshots/before/chat_desktop.png) | [after/chat_desktop.png](screenshots/after/chat_desktop.png) |
| Quiz (Desktop) | [before/quiz_desktop.png](screenshots/before/quiz_desktop.png) | [after/quiz_desktop.png](screenshots/after/quiz_desktop.png) |
| Practice Catalog — Auth + Topic Popover (Desktop) | [before/practice_catalog_desktop.png](screenshots/before/practice_catalog_desktop.png) | [after/practice_catalog_auth_desktop.png](screenshots/after/practice_catalog_auth_desktop.png) · [Popover mở](screenshots/after/practice_catalog_popover_desktop.png) |
| Coding Workspace + AI Code Tutor (Desktop) | [before/practice_workspace_desktop.png](screenshots/before/practice_workspace_desktop.png) | [after/practice_workspace_auth_desktop.png](screenshots/after/practice_workspace_auth_desktop.png) |
| Learning Dashboard — Authenticated (Desktop) | [before/dashboard_desktop.png](screenshots/before/dashboard_desktop.png) | [after/dashboard_auth_desktop.png](screenshots/after/dashboard_auth_desktop.png) |
| Login (Desktop) | [before/login_desktop.png](screenshots/before/login_desktop.png) | [after/login_desktop.png](screenshots/after/login_desktop.png) |
| Home & Practice Catalog (Tablet 768×1024) | [before/home_tablet.png](screenshots/before/home_tablet.png) · [practice](screenshots/before/practice_catalog_tablet.png) | [after/home_tablet.png](screenshots/after/home_tablet.png) · [practice](screenshots/after/practice_catalog_tablet.png) |
| Documents & Quiz (Mobile 390×844) | [before/documents_mobile.png](screenshots/before/documents_mobile.png) · [quiz](screenshots/before/quiz_mobile.png) | [after/documents_mobile.png](screenshots/after/documents_mobile.png) · [quiz](screenshots/after/quiz_mobile.png) |

### 3.2. Kết quả kiểm thử Regression & Live E2E

| Hạng mục kiểm thử | Lệnh / Phạm vi | Kết quả |
|---|---|---|
| Backend OCR Unit & Integration Tests | `pytest tests/unit/test_document_parser_ocr.py` (gồm 3 test mới: 2-pass scan priority, flat/banner filter vs diagram, partial-OCR replace 0 duplicate chunks) | **20/20 PASS** |
| Backend Full Unit Suite | `pytest tests/unit -q` (+ 3 regression tests mới cho Judge0 lifecycle cleanup trong `test_local_launcher_regression.py`: **6/6 PASS**) | **649 passed, 1 skipped, 0 failed** |
| Backend Full Integration Suite | `pytest tests/integration -q` (+ chạy riêng `test_study_sessions.py` với host PG16 DSN khi `.env` trỏ `postgres:5432`) | **107/107 PASS** (tổng Backend: **756 passed, 1 skipped, 0 failed**) |
| Frontend Vitest Suite | `npm test -- --run` (12 test files) | **86/86 PASS** (16,81s) |
| Frontend TypeScript Check | `npm run lint` (`tsc --noEmit`) | **PASS (0 errors)** |
| Frontend Production Build | `npm run build` (`tsc -b && vite build`) | **PASS (13,29s)** |
| Live `/health` & `/ready` Verification | `GET /health` & `GET /ready` trên FastAPI thật | **PASS** (`upload_timeout_seconds: 390`, `learning_schema_version: 6c03`, `retrieval/qdrant/auth: ready`) |
| Live Chrome E2E (Auth + Practice + Dashboard + Upload/Replace OCR + Dark Mode) | Đăng ký & xác thực email qua Mailpit → đăng nhập `/login` → `/practice` (18 bài + Topic Popover) → `/practice/two-sum` + Tutor → `/dashboard` → upload & thay thế PDF thật (`DSA_01_Introduction.pdf`) → xóa tài liệu → Dark Mode | **PASS** (`ocr_partial: false`, `ocr_images_skipped_filter: 15`, `Tài liệu đã tải lên (1)` sau replace, 0 LLM calls bảo toàn quota Groq) |
| Judge0 VM Lifecycle & Live Execution | Khắc phục tận gốc lỗi `dsa-judge0-local.service` không dọn sạch 4 container `dsa-judge0-qualification` khi tắt VM ([dsa-judge0-local.service](../../../scripts/state65/guest/dsa-judge0-local.service): `KillMode=process`, `Before=shutdown.target reboot.target halt.target`, `Conflicts=shutdown.target`; [run-judge0.sh](../../../scripts/state65/guest/run-judge0.sh): tự dọn riêng container/network thuộc `dsa-judge0-qualification` nếu shutdown bất thường, giữ nguyên volumes và container ngoài project). Xác minh **3 chu kỳ `stop-local` / `start-local` liên tiếp** và thực thi Python thật trên Judge0 v1.13.1 với `max_file_size=2048` (2 MiB). | **PASS** (`status=3:Accepted`, `time=0.121s`, `memory=7916KB`, `max_max_file_size=2048`, `execution_enabled=True`) |

---

## 4. Hạn chế còn tồn tại (Báo cáo trung thực)

1. **OCR hiện chạy trên CPU ở môi trường `dsa-rag` mặc định:** Với các giáo trình rất dài có nhiều trang scan hoàn toàn (ví dụ > 80 trang ảnh scan), tổng thời gian OCR CPU có thể tiến gần ngưỡng `300s`. Chuyển runtime sang môi trường có PyTorch CUDA + EasyOCR (`OCR_DEVICE=auto`) sẽ rút ngắn thời gian đáng kể mà không cần sửa code.
2. **`OCR_TIMEOUT_SECONDS` vẫn là soft deadline:** Hệ thống kiểm tra deadline giữa các lượt OCR trang/ảnh chứ không ép hủy ngang một lời gọi EasyOCR đang thực thi.
3. **Giới hạn nhận diện nội dung phi văn bản:** OCR vẫn không thể hiểu đầy đủ công thức toán học phức tạp, mũi tên/quan hệ hình học trong sơ đồ thuật toán hoặc đồ thị thuần vector không có chữ. Các cảnh báo `ocr_partial` và độ tin cậy thấp vẫn được giữ lại rõ ràng để tránh gây hiểu nhầm cho sinh viên.
4. **Live Groq Chat/Quiz calls không chạy lại trong State 9** nhằm bảo toàn quota API cho buổi bảo vệ đồ án; luồng Chat và Quiz đã được giữ nguyên logic từ State 8.2 / 8.4 và kiểm chứng bằng toàn bộ test offline (Backend + Frontend).
