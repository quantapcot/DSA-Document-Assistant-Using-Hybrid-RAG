# STATE 8.1 — OCR INTEGRATION HANDOVER REPORT

- **Branch:** `feat/state-8-1-ocr-integration`
- **Base Commit (`main`):** `df61401de94c929030b318f61d7f4287790a4147`
- **Initial OCR Commit Reviewed:** `1e758546a4175bcd83c6ca452ad2f3224661dc71`
- **Reference Source:** PR #14 (`data_preprocessing` @ `f4d94765d79287b4f813bb4334ea5a54232d7759`)
- **Date:** `2026-12-15`
- **Status:** `VERIFIED & READY FOR MAIN INTEGRATION (INDEPENDENT REVIEW FIXES + LIVE DOCKER/BROWSER E2E PASSED)`

---

## 1. Ghi nhận Đóng góp từ PR #14

Triển khai OCR trong State 8.1 tái sử dụng trực tiếp nền tảng kỹ thuật và thiết kế từ **PR #14** (*"feat(b1): implement adaptive chunking and OCR document ingestion"*, commit `f4d94765d79287b4f813bb4334ea5a54232d7759`) do thành viên **DanhHocCode** đóng góp:
- Thiết kế kiến trúc **EasyOCR** hỗ trợ song ngữ Việt–Anh (`vi`, `en`) kết hợp tùy chọn fallback **Pytesseract**.
- Chiến lược **native-first extraction** (ưu tiên PyMuPDF & python-docx, chỉ kích hoạt OCR khi trang là bản scan hoặc có ảnh nhúng).
- Cơ chế lọc ảnh logo/watermark lặp lại trên PDF (`_count_xref_pages`), chuẩn hóa RGBA→RGB nền trắng, giới hạn cạnh ảnh tối đa (`OCR_MAX_IMAGE_SIDE`), cache OCR theo SHA-1 của ảnh và gom bounding box theo thứ tự đọc tự nhiên (`_sort_and_join_boxes`).
- Các thành phần Adaptive Chunking và corpus rebuild trong PR #14 **cố tình KHÔNG tích hợp** trong State 8.1 nhằm bảo toàn nguyên vẹn chunking profile (`512/100`), embedding `intfloat/multilingual-e5-small`, BGE Reranker và benchmark corpus hiện tại.

---

## 2. Audit Implementation OCR Cũ (PR #14) & Các Lỗi Đã Khắc Phục

| Hạng mục / Lỗi ở PR #14 (`f4d94765`) | Tác động | Cách khắc phục trong State 8.1 |
| --- | --- | --- |
| **1. Mất thứ tự bảng biểu trong DOCX** (`doc.paragraphs` duyệt hết rồi mới nối `doc.tables` ở cuối trang ảo cuối cùng) | Làm lệch ngữ cảnh và sai thứ tự câu văn ↔ bảng so sánh độ phức tạp DSA | Duyệt trực tiếp con của `doc.element.body` (`CT_P` và `CT_Tbl`) theo đúng thứ tự XML gốc, giữ nguyên vị trí bảng và ảnh nhúng (kể cả ảnh nằm trong ô bảng) theo từng phần Heading 1. |
| **2. Không có ngân sách tài nguyên & thời gian OCR** | PDF scan 50–100 trang hoặc chứa hàng trăm ảnh có thể treo threadpool upload / OOM | Bổ sung `OCR_MAX_PAGES=20`, `OCR_MAX_IMAGES=30`, `OCR_TIMEOUT_SECONDS=90.0` và giới hạn chống decompression bomb `OCR_MAX_IMAGE_PIXELS=25_000_000`. |
| **3. Thiếu khóa luồng khi lazy-load EasyOCR Reader** | Hai request upload đồng thời có thể race khi tải/khởi tạo model | Bảo vệ `_load_cached_easyocr_reader` bằng `threading.Lock()` (`_READER_LOAD_LOCK`) tương đồng với `embeddings.py` và `reranker.py`. |
| **4. Nuốt lỗi thầm lặng & thiếu provenance OCR** (`extract_text_from_image` trả về `""` cho mọi trường hợp: tắt OCR, ảnh hỏng, thiếu backend, hay không có chữ) | Không phân biệt được lỗi hạ tầng vs ảnh rỗng; không biết chunk nào đến từ OCR hay có độ tin cậy thấp | Bổ sung `OCRResult(text, status, avg_confidence, low_confidence, backend, device, ...)` và `OCRParseStats`; trả HTTP `503` (`OCRUnavailableError`) khi thiếu OCR backend, HTTP `400` khi ảnh hỏng/không có chữ; gắn `extraction_source` (`native`/`ocr`/`hybrid_ocr`), `ocr_used`, `ocr_avg_confidence`, `ocr_low_confidence`, `ocr_backend` vào metadata chunk & response API. |
| **5. Thiếu lọc kích thước & logo lặp cho ảnh nhúng trong DOCX** | Ảnh icon nhỏ 30×30 hoặc logo header lặp lại trong DOCX vẫn bị gửi sang OCR | Áp dụng cùng bộ lọc kích thước tối thiểu (`OCR_MIN_IMAGE_WIDTH=120`, `OCR_MIN_IMAGE_HEIGHT=50`, diện tích `>= 8,000 px²`) và lọc ảnh lặp (`>= 3` lần) cho DOCX. |
| **6. Chỉ cập nhật Streamlit cũ, chưa có React Frontend & chưa chặn magic bytes ảnh** | Người dùng React không tải được PNG/JPG; file giả mạo đuôi `.png` không bị chặn sớm | Cập nhật React `DocumentsPage`, `validation.ts`, `types/api.ts` chấp nhận `.pdf, .docx, .png, .jpg, .jpeg` (chỉ giới hạn PNG/JPG/JPEG theo phạm vi State 8.1); kiểm tra magic bytes + `PIL.Image.verify()` trước khi OCR. |
| **7. Nguy cơ Dockerfile kéo PyTorch CUDA khi cài `easyocr`** | `easyocr` kéo `torchvision` từ PyPI làm kéo theo CUDA `torch` và phá `assert torch.version.cuda is None` | Cập nhật `backend/Dockerfile` cài `torch==2.12.1 torchvision --index-url https://download.pytorch.org/whl/cpu` trước `requirements.txt` và bổ sung named volume `ocr_models` trong `docker-compose.yml`. |

### 2.1. Các Bản Sửa Từ Independent Code Review (`1e758546`)
| Vấn đề Review | Giải pháp đã triển khai | File cập nhật |
| --- | --- | --- |
| **R1. Chưa hiển thị `ocr_audit.warnings` trên React Frontend** | Hiển thị danh sách cảnh báo (`data-testid="upload-ocr-warnings-*"`) ngay tại kết quả upload batch kèm nhãn `OCR một phần` khi có trang/ảnh bị bỏ qua, quá hạn hoặc lỗi OCR. | [`frontend/web/src/pages/DocumentsPage.tsx`](../../../frontend/web/src/pages/DocumentsPage.tsx), [`frontend/web/src/types/api.ts`](../../../frontend/web/src/types/api.ts) |
| **R2. Cảnh báo OCR một phần bị mất sau khi tải lại trang** | Lưu bền vững `ocr_partial` và `ocr_warnings` vào metadata chunk Qdrant (`ingestion_flow.py`), tổng hợp lại trong `GET /api/documents` (`documents.py`) và hiển thị badge `OCR một phần` + danh sách cảnh báo (`data-testid="document-ocr-warnings-*"`) trên từng thẻ tài liệu. | [`backend/app/orchestration/ingestion_flow.py`](../../../backend/app/orchestration/ingestion_flow.py), [`backend/app/api/routes/documents.py`](../../../backend/app/api/routes/documents.py), [`frontend/web/src/pages/DocumentsPage.tsx`](../../../frontend/web/src/pages/DocumentsPage.tsx) |
| **R3. Kiểm tra giới hạn pixel sau khi đã cấp phát `page.get_pixmap()`** | Tính `projected_w * projected_h` từ `page.rect` và hệ số `zoom = ocr_dpi / 72.0` **trước** khi gọi `page.get_pixmap()`, bỏ qua cấp phát bitmap nếu vượt `OCR_MAX_IMAGE_PIXELS`, ghi nhận `ocr_pages_skipped_oversize` và cảnh báo rõ ràng. | [`backend/app/document_processing/document_parser.py`](../../../backend/app/document_processing/document_parser.py) |
| **R4. Chưa phân biệt lỗi runtime OCR engine với ảnh không có chữ** | Ghi nhận `ocr_error_count` khi `OCRResult.status == "error"`, ném `OCREngineError` trong `ingestion_flow.py` và ánh xạ sang HTTP `500` trong `upload.py` (tách biệt với HTTP `400` ảnh hỏng/rỗng và HTTP `503` thiếu OCR backend). | [`backend/app/document_processing/document_parser.py`](../../../backend/app/document_processing/document_parser.py), [`backend/app/orchestration/ingestion_flow.py`](../../../backend/app/orchestration/ingestion_flow.py), [`backend/app/api/routes/upload.py`](../../../backend/app/api/routes/upload.py) |
| **R5. Làm rõ ngữ nghĩa `OCR_TIMEOUT_SECONDS`** | Tài liệu hóa rõ trong `config.py`, `document_parser.py` và `.env.example` rằng `OCR_TIMEOUT_SECONDS` là **soft deadline** kiểm tra giữa các lượt OCR trang/ảnh (dừng xử lý các lượt tiếp theo, không cưỡng bức ngắt lượt EasyOCR đang chạy). | [`backend/app/core/config.py`](../../../backend/app/core/config.py), [`backend/app/document_processing/document_parser.py`](../../../backend/app/document_processing/document_parser.py), [`.env.example`](../../../.env.example) |

---

## 3. Kiến trúc OCR Sau Tích Hợp

```text
[React DocumentsPage (.pdf/.docx/.png/.jpg/.jpeg, <= 15 MiB)]
         │  POST /api/upload (X-Study-Session-Token / Account JWT)
         ▼
[backend/app/api/routes/upload.py]
  ├── Validate scope & filename & extension (SUPPORTED_UPLOAD_EXTENSIONS)
  └── _save_and_index() (scope_mutation_lock, atomic physical file save)
         │
         ▼
[backend/app/orchestration/ingestion_flow.py]
  ├── Magic-byte guard (%PDF-, ZIP/DOCX, PNG \x89PNG, JPEG \xff\xd8\xff)
  ├── parse_document_with_stats()  [backend/app/document_processing/document_parser.py]
  │     ├── PDF: PyMuPDF native text trước
  │     │     ├── Native text đủ (>= 30 chars): KHÔNG gọi OCR trang; chỉ OCR ảnh nhúng hợp lệ
  │     │     └── Trang scan (< 30 chars + có ảnh/hình vẽ): render 150 DPI -> OCR (giới hạn 20 trang, 90s)
  │     ├── DOCX: duyệt XML body theo đúng thứ tự (Paragraph -> Table -> Inline Image -> Fallback rels)
  │     └── PNG/JPG/JPEG: xác thực PIL format + pixel bomb -> OCR
  │           └── [ocr_engine.py]: EasyOCR (vi,en; thread-safe LRU cache; auto/cpu/cuda)
  │                                -> optional Pytesseract fallback -> OCRResult(status, avg_confidence, low_confidence)
  ├── Fail-closed: OCR unavailable -> HTTP 503 | Corrupt / Blank -> HTTP 400
  ├── clean_pages_with_audit() (giữ nguyên provenance OCR & chuẩn hóa NFC tiếng Việt)
  ├── chunk_text(512/100) [GIỮ NGUYÊN] -> gắn metadata extraction_source, ocr_used, ocr_avg_confidence, ocr_low_confidence
  └── build_index() -> intfloat/multilingual-e5-small [GIỮ NGUYÊN] -> Qdrant (isolated workspace/corpus)
```

---

## 4. Danh sách File Thay Đổi

### Backend & Infrastructure
- [`backend/app/document_processing/ocr_engine.py`](../../../backend/app/document_processing/ocr_engine.py) *(tạo mới — kế thừa & gia cố từ PR #14)*
- [`backend/app/document_processing/document_parser.py`](../../../backend/app/document_processing/document_parser.py) *(cập nhật)*
- [`backend/app/document_processing/text_cleaner.py`](../../../backend/app/document_processing/text_cleaner.py) *(bảo toàn OCR metadata khi clean pages)*
- [`backend/app/document_processing/__init__.py`](../../../backend/app/document_processing/__init__.py) *(export OCR APIs)*
- [`backend/app/core/config.py`](../../../backend/app/core/config.py) *(thêm 15 biến `OCR_*` có default an toàn)*
- [`backend/app/orchestration/ingestion_flow.py`](../../../backend/app/orchestration/ingestion_flow.py) *(magic bytes ảnh, `OCRUnavailableError`, `ocr_audit`, chunk provenance)*
- [`backend/app/api/routes/upload.py`](../../../backend/app/api/routes/upload.py) *(hỗ trợ PNG/JPG/JPEG, `physical_upload`, trả HTTP 503 khi OCR unavailable)*
- [`backend/app/api/routes/documents.py`](../../../backend/app/api/routes/documents.py) *(tổng hợp `ocr_used`, `ocr_low_confidence`, `extraction_source`)*
- [`backend/requirements.txt`](../../../backend/requirements.txt) *(thêm `pillow>=10.0.0`, `easyocr>=1.7.0`)*
- [`backend/Dockerfile`](../../../backend/Dockerfile) *(thêm CPU `torchvision` cùng `torch==2.12.1` và thư mục `ocr_models`)*
- [`docker-compose.yml`](../../../docker-compose.yml) *(thêm `OCR_MODEL_DIR` và named volume `ocr_models`)*
- [`.env.example`](../../../.env.example) *(tài liệu hóa cấu hình `OCR_*`)*

### React Frontend
- [`frontend/web/src/api/validation.ts`](../../../frontend/web/src/api/validation.ts)
- [`frontend/web/src/types/api.ts`](../../../frontend/web/src/types/api.ts)
- [`frontend/web/src/pages/DocumentsPage.tsx`](../../../frontend/web/src/pages/DocumentsPage.tsx)
- [`frontend/web/src/mocks/handlers.ts`](../../../frontend/web/src/mocks/handlers.ts)
- [`frontend/web/src/test/validation.test.ts`](../../../frontend/web/src/test/validation.test.ts)
- [`frontend/web/src/test/documents-and-session.test.tsx`](../../../frontend/web/src/test/documents-and-session.test.tsx)

### Tests & Documentation
- [`tests/unit/test_document_parser_ocr.py`](../../../tests/unit/test_document_parser_ocr.py) *(17 unit & integration tests, gồm regression cho 5 mục review)*
- [`docs/states/state-08/state-8.1/STATE_8_1_OCR_INTEGRATION_REPORT.md`](STATE_8_1_OCR_INTEGRATION_REPORT.md) *(báo cáo này)*

---

## 5. Kết quả Kiểm thử & Nghiệm thu Thực tế

### 5.1. Kiểm thử Tự động (Unit, Integration, Regression, Frontend, Docker & Launcher)
| Bộ kiểm thử | Môi trường | Kết quả thực tế | Trạng thái |
| --- | --- | --- | :---: |
| OCR Unit/Integration + Local Launcher (`tests/unit/test_document_parser_ocr.py` + `tests/unit/test_local_launcher_regression.py`) | Conda `dsa-rag` (`Python 3.11.18`, `easyocr 1.7.2`, `torch 2.15.0`) | **`20 passed in 13.47s`** (`17/17` OCR, `3/3` launcher) | **PASS** |
| Full Offline Backend Regression (`tests/`, cô lập `.env` Docker hostname) | Conda `dsa-rag` | **`907 passed, 91 skipped`** (`174.12s`) + `test_gateway_loaded_from_dotenv_and_secret_masked` chạy trực tiếp **`1 passed`** (**`908/908` PASS, 0 regression**) | **PASS** |
| Dependency Check (`python -m pip check`) | Host `dsa-rag` & Container `dsa_backend` | `No broken requirements found.` ở cả hai môi trường | **PASS** |
| Frontend TypeScript + Vitest + Vite Production Build | Node `v26.15.0` | `tsc` exit `0`, Vitest **`12 files / 82 passed`** (có test cảnh báo OCR một phần + reload), `vite build` exit `0` (`14.33s`) | **PASS** |
| Native Local Launcher PowerShell Syntax | PowerShell 5.1 | `SYNTAX OK`: `start-local.ps1`, `stop-local.ps1`, `scripts/state65/local-common.ps1` | **PASS** |
| Docker Compose Config + Safe Rebuild (`docker compose up -d --build`) | Docker Desktop + Compose v2 | Build thành công (không dùng `-v`); trong `dsa_backend`: `torch 2.12.1+cpu`, `torchvision 0.27.1+cpu`, `cv2 5.1.0`, `easyocr 1.7.2`, `cuda: None` | **PASS** |
| Docker `/ready`, EasyOCR Volume Persistence & Qdrant Preservation | Live Docker stack (`http://127.0.0.1:8080`) | `/ready` HTTP `200` (`collection: dsa_chunks_v2_e5`, `embedding_model: intfloat/multilingual-e5-small`, `learning_schema_version: 6c02`); EasyOCR nạp trong `9.49s` tại `/root/.EasyOCR/model` (`craft_mlt_25k.pth`, `latin_g2.pth`); `dsa_chunks_v1` bảo toàn `6,352` points | **PASS** |
| Live Browser React E2E (Playwright + Chrome thật trên `http://127.0.0.1:8080`) | Phiên học ẩn danh cô lập | **PASS toàn bộ 5 giai đoạn** (xem bảng 5.3 bên dưới, `0` page errors) | **PASS** |
| GPU CUDA OCR Benchmark | `dsa-rag-gpu` chưa cài `easyocr`/`pymupdf` | Fallback GPU→CPU OOM đã kiểm thử bằng unit test mock | **NOT RUN** |
| Native Local Launcher full-stack live boot + Ubuntu VM Judge0 execution | Không dừng Docker stack đang chạy & không tác động VM | Đã kiểm tra syntax + `3/3` regression tests | **NOT RUN** |

### 5.2. Thực nghiệm OCR Thật (EasyOCR 1.7.2 CPU + `intfloat/multilingual-e5-small` + Qdrant `:memory:`)
Chạy thực tế trên mẫu dữ liệu tổng hợp song ngữ Việt–Anh có ground truth (trong Qdrant in-memory cô lập hoàn toàn, không chạm vào corpus `dsa_chunks_v2_e5` hiện có):

| Mẫu thử nghiệm | Định dạng | Cold / Warm | Thời gian (ms) | Avg Conf | CER | WER | Ghi chú kết quả |
| --- | --- | :---: | ---: | ---: | ---: | ---: | --- |
| `avl_vietnamese.png` (4 dòng tiếng Việt có dấu) | PNG | **Cold** (gồm nạp EasyOCR) | `12,316.5` | `0.8285` | **`0.0000`** (`0.00%`) | **`0.0000`** (`0.00%`) | Khớp nguyên văn 100% dấu tiếng Việt & `O(log n)` |
| `dijkstra_english.jpg` (4 dòng tiếng Anh) | JPEG | **Warm** | `1,285.5` | `0.8255` | **`0.0043`** (`0.43%`) | **`0.0270`** (`2.70%`) | Chỉ sót 1 dấu chấm cuối dòng 3 |
| `avl_scanned_vi.pdf` (PDF scan 150 DPI, không text layer) | PDF scan | **Warm** | `2,266.0` | `0.8318` | **`0.0093`** (`0.93%`) | **`0.0408`** (`4.08%`) | `extraction_source="ocr"`, `ocr_pages_processed=1` |
| `hybrid_graph.pdf` (Native BFS + ảnh nhúng Dijkstra) | PDF hybrid | **Warm** | `1,334.7` | `0.8255` | — | — | `extraction_source="hybrid_ocr"`, giữ cả native text + `[OCR Image]` |
| `sorting_notes.docx` (Paragraph + Table + ảnh nhúng) | DOCX | **Warm** | `1,218.9` | `0.8255` | — | — | `extraction_source="hybrid_ocr"`, `table_before_image=true` |
| `native_only.pdf` (PDF text bình thường) | PDF native | **Warm** | **`12.0`** | `—` | `—` | `—` | **`ocr_used=false`**, không gọi OCR, không tăng độ trễ |
| `blank.png` (Ảnh trắng không có chữ) | PNG | **Warm** | `281.0` | `—` | `—` | `—` | Trả `0` trang, `ingestion_flow` từ chối bằng `InvalidDocumentError` (HTTP 400) |

- **RAM tiêu thụ thực đo (Windows Working Set trên `dsa-rag` CPU):**
  - Trước khi nạp EasyOCR: `46.5 MB`
  - Sau khi nạp EasyOCR (`vi,en`, CPU) & OCR xong: `510.7 MB` (**tăng `+464.2 MB`**, chỉ phát sinh khi có tài liệu cần OCR nhờ lazy-load).
- **Kết quả End-to-End Retrieval & Isolation trên Qdrant cô lập (`intfloat/multilingual-e5-small` + Hybrid RRF):**
  - Số chunk tạo ra: `avl_scanned_vi.pdf` (`1` chunk), `dijkstra_english.jpg` (`1` chunk), `sorting_notes.docx` (`1` chunk).
  - Truy vấn tiếng Việt (*"Hệ số cân bằng của cây AVL và phép quay trái phải là gì?"*) → **Top-1:** `avl_scanned_vi.pdf` (page `1`, RRF score `0.03279`, `ocr_used=true`).
  - Truy vấn tiếng Anh (*"What is the time complexity of Dijkstra algorithm with a binary heap?"*) → **Top-1:** `dijkstra_english.jpg` (page `1`, RRF score `0.03279`, `ocr_used=true`).
  - Truy vấn trên workspace khác (`other-isolated-ws`): **`0` kết quả** (cô lập workspace tuyệt đối).
  - Kiểm thử Chat trích dẫn (`test_upload_api_ocr_lifecycle_isolation_and_chat_citation`): `POST /api/chat` truy xuất và trích dẫn đúng `filename` + `page=1` từ nội dung OCR.

### 5.3. Nghiệm thu Live Browser E2E trên Docker Stack (`http://127.0.0.1:8080`, Playwright + Chrome)
Chạy trong phiên học ẩn danh cô lập (`study-sessions`), không tác động corpus benchmark hay dữ liệu tài khoản:

| Kịch bản kiểm thử thực tế | Kết quả quan sát trên UI React | Trạng thái |
| --- | --- | :---: |
| Upload batch 5 tệp (`vi_scan_avl.pdf`, `en_dijkstra.png`, `en_mergesort.jpg`, `native_hashtable.pdf`, `hybrid_bfs_embed.pdf`) | Hoàn tất lập chỉ mục trong `9,292 ms` (`5 tài liệu sẵn sàng`). 4 tệp OCR có badge `OCR`; `native_hashtable.pdf` hiển thị `PDF` và **không** kích hoạt OCR. | **PASS** |
| Upload PDF OCR một phần (`partial_oversize_scan.pdf`: trang 1 scan tiếng Việt, trang 2 vượt giới hạn pixel) + **Reload trang** | Hiển thị ngay cảnh báo `Đã bỏ qua OCR cho 1 trang do kích thước render dự kiến vượt giới hạn 25,000,000 pixel.` tại bảng kết quả upload và trên thẻ tài liệu. Sau `page.reload()`, badge `OCR một phần` và nội dung cảnh báo **vẫn được bảo toàn**. | **PASS** |
| Chat truy xuất & trích dẫn PDF scan tiếng Việt (`vi_scan_avl.pdf`) | Trả lời đúng nội dung cây AVL (`AVL-8192`), trích dẫn `[1] vi_scan_avl.pdf · Trang 1`, điểm hỗ trợ nguồn `0.98/1` (`5,077 ms`). | **PASS** |
| Chat truy xuất & trích dẫn ảnh PNG (`en_dijkstra.png`) | Trả lời đúng độ phức tạp Dijkstra với binary min-heap (`PNG-404`), trích dẫn `[1] en_dijkstra.png · Trang 1`, điểm hỗ trợ nguồn `0.98/1` (`4,721 ms`). | **PASS** |
| Chat truy xuất & trích dẫn ảnh nhúng trong PDF hybrid (`hybrid_bfs_embed.pdf`) | Trích dẫn đúng đoạn `[OCR Image] BFS EMBEDDED DIAGRAM (CODE BFS-771)` tại `[1] hybrid_bfs_embed.pdf · Trang 1`, điểm hỗ trợ nguồn `0.92/1` (`5,037 ms`). | **PASS** |
| Replace tài liệu cùng tên (`vi_scan_avl.pdf`) | Hiển thị `Đã cập nhật bản mới`, tổng số tài liệu giữ nguyên `6 tài liệu sẵn sàng` (không nhân bản). | **PASS** |
| Delete tài liệu (`en_mergesort.jpg`) | Xóa sạch khỏi giao diện và chỉ mục, tổng số tài liệu giảm `6 -> 5 tài liệu sẵn sàng`. | **PASS** |
| Cô lập workspace & dọn dẹp phiên thử nghiệm | Bấm `Xóa phiên hiện tại` và `Bắt đầu phiên học mới` -> `Chưa có tài liệu trong phiên`, không rò rỉ tài liệu phiên cũ; `0` lỗi JavaScript console/page errors. | **PASS** |

---

## 6. Hạn chế Còn Tồn Tại (Báo cáo Trung thực)

1. **Phạm vi hiểu nội dung hình ảnh:** OCR chỉ trích xuất văn bản hiển thị. Các biểu đồ đồ thị không có chữ, sơ đồ cây nhị phân thuần hình vẽ, hay công thức toán học nhiều tầng (phân số, tổng sigma, ký hiệu chỉ số dưới/trên phức tạp) vẫn có thể bị mất cấu trúc hoặc nhận diện sai ký tự.
2. **Chất lượng ảnh thực tế ngoài đời:** Các chỉ số CER/WER ở mục 5.2 đo trên ảnh render sạch độ phân giải cao. Ảnh chụp điện thoại bị nghiêng, mờ, ánh sáng yếu hoặc chữ viết tay sẽ có độ chính xác thấp hơn đáng kể (hệ thống gắn cờ `ocr_low_confidence=true` khi confidence trung bình `< 0.50` để cảnh báo người dùng).
3. **Độ trễ CPU & ngữ nghĩa Soft Deadline:** Trên CPU, cold-start EasyOCR mất ~9.5–12 giây và mỗi trang scan mất ~1.3–2.3 giây. Các giới hạn mặc định `OCR_MAX_PAGES=20`, `OCR_MAX_IMAGES=30`, `OCR_TIMEOUT_SECONDS=90` (là **soft deadline** kiểm tra giữa các lượt gọi OCR, không ngắt cưỡng bức lượt EasyOCR đang chạy) bảo vệ thời gian phản hồi; khi tài liệu chỉ được OCR một phần, cảnh báo được lưu bền vững trong metadata tài liệu và hiển thị lại sau khi tải lại trang.
4. **Pytesseract fallback chưa cài binary trên máy local Windows / Docker slim:** EasyOCR là backend chính đã kiểm chứng thực tế trên cả host lẫn Docker; Pytesseract chỉ kích hoạt nếu môi trường có cài thêm `pytesseract` và binary `tesseract-ocr`.
5. **GPU CUDA OCR thực tế chưa benchmark:** Đã kiểm chứng luồng fallback GPU→CPU OOM bằng unit test mock; cần cài bổ sung `easyocr`/`pymupdf` vào `dsa-rag-gpu` nếu muốn đo tốc độ CUDA thực tế sau này.

---

## 7. Hướng dẫn Chạy OCR trên Local

### Native Local (`dsa-rag` / `start-local.ps1`)
1. Đảm bảo môi trường Python đã cài `easyocr>=1.7.0` và `pillow>=10.0.0` (đã cài trên `dsa-rag` mà không đổi PyTorch; weights `craft_mlt_25k.pth` và `latin_g2.pth` đã có sẵn tại `%USERPROFILE%\.EasyOCR\model`).
2. Các biến tùy chọn trong `.env` (mặc định đã bật an toàn):
   - `OCR_ENABLED=true`, `OCR_LANGUAGES=vi,en`, `OCR_DEVICE=auto`, `OCR_DPI=150`, `OCR_MAX_PAGES=20`, `OCR_MAX_IMAGES=30`, `OCR_TIMEOUT_SECONDS=90`.
3. Chạy kiểm thử OCR:
   ```powershell
   $env:PYTHONPATH=".;backend"
   & C:\Users\<user>\miniconda3\envs\dsa-rag\python.exe -m pytest tests/unit/test_document_parser_ocr.py -v
   ```

### Docker Local (`docker-compose.yml`)
1. Sau khi review branch, build lại `backend` và `frontend` (không dùng `-v` để giữ toàn bộ volume PostgreSQL/Qdrant/HF cache hiện có):
   ```powershell
   docker compose up -d --build
   ```
2. Weights EasyOCR sẽ được lưu bền vững trong named volume `ocr_models` (`/root/.EasyOCR/model`).
3. Trên giao diện React (`http://127.0.0.1:8080/documents`), kéo thả PDF scan, DOCX có bảng/ảnh, hoặc ảnh `.png`/`.jpg`/`.jpeg` để kiểm chứng trực tiếp.
