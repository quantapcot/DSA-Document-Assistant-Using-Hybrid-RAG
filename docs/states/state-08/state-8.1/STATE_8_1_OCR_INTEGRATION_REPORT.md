# STATE 8.1 — OCR INTEGRATION HANDOVER REPORT

- **Branch:** `feat/state-8-1-ocr-integration`
- **Base Commit (`main`):** `df61401de94c929030b318f61d7f4287790a4147`
- **Reference Source:** PR #14 (`data_preprocessing` @ `f4d94765d79287b4f813bb4334ea5a54232d7759`)
- **Date:** `2026-12-15`
- **Status:** `IMPLEMENTED & VERIFIED ON LOCAL BRANCH (PENDING USER REVIEW — NOT MERGED / NOT PUSHED)`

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
- [`tests/unit/test_document_parser_ocr.py`](../../../tests/unit/test_document_parser_ocr.py) *(14 unit & integration tests)*
- [`docs/states/state-08/state-8.1/STATE_8_1_OCR_INTEGRATION_REPORT.md`](STATE_8_1_OCR_INTEGRATION_REPORT.md) *(báo cáo này)*

---

## 5. Kết quả Kiểm thử & Thực nghiệm OCR Thật

### 5.1. Kiểm thử Tự động (Unit, Integration, Regression, Frontend)
| Bộ kiểm thử | Môi trường | Kết quả thực tế | Trạng thái |
| --- | --- | --- | :---: |
| OCR Unit + Document Lifecycle + Corpus Hygiene + Local Launcher (`38` tests) | Conda `dsa-rag` (`Python 3.11.18`, `easyocr 1.7.2`, `torch 2.15.0`) | **`38 passed in 31.58s`** (`14/14` OCR, `17/17` lifecycle, `4/4` hygiene, `3/3` launcher) | **PASS** |
| Full Offline Backend Regression (`tests/` theo cấu hình CI, cô lập `.env`) | Conda `dsa-rag` | **`865 passed, 8 skipped`** + `test_gateway_loaded_from_dotenv_and_secret_masked` chạy trực tiếp **`1 passed`** (**`866/866` PASS, 0 regression**) | **PASS** |
| Dependency Check (`python -m pip check`) | Conda `dsa-rag` | `No broken requirements found.` (`torch` giữ nguyên `2.15.0`) | **PASS** |
| Frontend TypeScript + Vitest + Vite Production Build | Node `v26.15.0` | `tsc` exit `0`, Vitest **`12 files / 81 passed`**, `vite build` exit `0` (`18.75s`) | **PASS** |
| Docker Compose Config Validation | Docker Compose v2 | `docker compose -f docker-compose.yml config --quiet` exit `0` | **PASS** |
| Local Stack Preservation (`http://127.0.0.1:8080/ready`) | Docker local hiện có | `status: ready`, `collection: dsa_chunks_v2_e5`, `embedding_model: intfloat/multilingual-e5-small`, `learning_schema_version: 6c02` | **PASS** |
| Docker Backend Image Rebuild & Live Browser Playwright Upload OCR | Chưa rebuild image đang chạy trước khi review | — | **NOT RUN** |
| GPU CUDA OCR Benchmark | `dsa-rag-gpu` chưa cài `easyocr`/`pymupdf` | Fallback GPU→CPU đã được kiểm thử bằng unit test mock | **NOT RUN** |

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

---

## 6. Hạn chế Còn Tồn Tại (Báo cáo Trung thực)

1. **Phạm vi hiểu nội dung hình ảnh:** OCR chỉ trích xuất văn bản hiển thị. Các biểu đồ đồ thị không có chữ, sơ đồ cây nhị phân thuần hình vẽ, hay công thức toán học nhiều tầng (phân số, tổng sigma, ký hiệu chỉ số dưới/trên phức tạp) vẫn có thể bị mất cấu trúc hoặc nhận diện sai ký tự.
2. **Chất lượng ảnh thực tế ngoài đời:** Các chỉ số CER/WER ở mục 5.2 đo trên ảnh render sạch độ phân giải cao. Ảnh chụp điện thoại bị nghiêng, mờ, ánh sáng yếu hoặc chữ viết tay sẽ có độ chính xác thấp hơn đáng kể (hệ thống gắn cờ `ocr_low_confidence=true` khi confidence trung bình `< 0.50` để cảnh báo người dùng).
3. **Độ trễ CPU & giới hạn số trang:** Trên CPU, cold-start EasyOCR mất ~12 giây và mỗi trang scan mất ~1.3–2.3 giây. Vì vậy mặc định giới hạn `OCR_MAX_PAGES=20`, `OCR_MAX_IMAGES=30`, `OCR_TIMEOUT_SECONDS=90`. Tài liệu scan dài hơn 20 trang sẽ bỏ qua OCR các trang sau kèm cảnh báo trong `ocr_audit.warnings`.
4. **Pytesseract fallback chưa cài binary trên máy local Windows:** EasyOCR là backend chính đã kiểm chứng thực tế; Pytesseract chỉ kích hoạt nếu môi trường host/container có cài `pytesseract` và `tesseract-ocr`.
5. **Chưa rebuild Docker image & chưa chạy live browser E2E với container OCR mới:** Cần chạy `docker compose up -d --build` sau khi bạn duyệt branch để kích hoạt OCR trong container `dsa_backend`.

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
