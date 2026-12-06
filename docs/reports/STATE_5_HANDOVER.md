# STATE 5 — TÀI LIỆU BÀN GIAO CHO LẬP TRÌNH VIÊN FRONTEND (STATE 5 HANDOVER)

**Ngày lập:** 2026-12-04 (Asia/Saigon)
**Kho mã nguồn GitHub:** `https://github.com/quantapcot/DSA-Document-Assistant-Using-Hybrid-RAG`
**Nhánh làm việc State 5:** `feat/state-5-frontend`
**Checkpoint nền (Frozen State 3):** `67b2c7872a47a4a1ab6d4f9b2f9148c21a283bd6`
**Kế hoạch triển khai chi tiết:** [STATE_5_FRONTEND_IMPLEMENTATION.md](../plans/STATE_5_FRONTEND_IMPLEMENTATION.md)
**Danh mục bảo toàn artifact:** [STATE_3_ARTIFACT_MANIFEST.md](STATE_3_ARTIFACT_MANIFEST.md)

---

## 1. Kiến Trúc Tổng Quan Liên Quan Đến Tích Hợp Frontend

- **Backend (`backend/app/`):** FastAPI (`app.main:app`, cổng mặc định `8000`), đã bật `CORSMiddleware` (`allow_origins=["*"]`) và `ObservabilityMiddleware` (trả header `X-Process-Time-MS`).
  - **Session & Scope:** `SessionRegistry` quản lý phiên học tạm ẩn danh (TTL mặc định `28,800s` = 8 giờ), cấp `token` (Bearer), `workspace_id`, `corpus_id = "study-sessions"`. Khi gửi `Authorization: Bearer <token>`, Backend tự giải `workspace_id` và `corpus_id` từ token (không cần truyền trong body/query).
  - **Retrieval & Storage:** Qdrant cục bộ hoặc server + BM25 + BGE Reranker (`BAAI/bge-reranker-v2-m3`).
  - **Concept Inventory:** Trích xuất khái niệm DSA hoàn toàn cục bộ (`0` LLM call), tự động invalidate cache khi upload/xóa tài liệu hoặc xóa phiên.
- **Frontend tham chiếu (`frontend/`):** Streamlit (`frontend/app.py`, cổng `8501`) với `api_client.py` và 4 màn hình `chat_ui.py`, `upload_ui.py`, `quiz_ui.py`, `revision_ui.py`.

---

## 2. Hợp Đồng API Đóng Băng (Frozen API Contracts)

| Method & Endpoint | Xác thực / Scope | Mục đích | Timeout mặc định |
|---|---|---|---|
| `GET /health` | Không | Kiểm tra server sống & đọc `study_request_timeouts` | `10s` |
| `GET /ready` | Không | Kiểm tra Qdrant & RetrievalEngine sẵn sàng (`200` / `503`) | `10s` |
| `POST /api/sessions` | Không | Tạo phiên học ẩn danh mới (`201`, `Cache-Control: no-store`) | `10s` |
| `DELETE /api/sessions/current` | `Bearer <token>` (bắt buộc) | Xóa phiên & tài liệu (`200` đã xóa / `202` đang dọn nền) | `30s` |
| `POST /api/upload` | `Bearer <token>` hoặc `workspace_id`+`corpus_id` | Tải lên & lập chỉ mục PDF/DOCX (`multipart/form-data`, field `file`) | `300s` |
| `GET /api/documents` | `Bearer <token>` hoặc query scope | Liệt kê tài liệu trong phiên hiện tại | `30s` |
| `DELETE /api/documents/{document_id}` | `Bearer <token>` hoặc query scope | Xóa tài liệu khỏi Qdrant & ổ đĩa + invalidate Study Topics cache | `30s` |
| `POST /api/chat` | `Bearer <token>` hoặc body scope | Hỏi đáp RAG có trích dẫn & hỗ trợ `history` hội thoại đa lượt | `90s` |
| `POST /api/quiz` | `Bearer <token>` hoặc body scope | Sinh bộ trắc nghiệm `1..5` câu cho 1 chủ đề DSA duy nhất | `240s` |
| `POST /api/study-topics` | `Bearer <token>` hoặc body scope | Trích xuất danh mục khái niệm DSA (`0` LLM call mặc định) | `240s` |
| `POST /api/roadmap` | `Bearer <token>` hoặc body scope | Lộ trình ôn tập kế thừa (Legacy Roadmap) | `240s` |

---

## 3. Ví Dụ Request / Response Đóng Băng

### 3.1. `POST /api/sessions` (`201 Created`)
```json
{
  "token": "<opaque-session-token>",
  "workspace_id": "session-a1b2c3d4",
  "corpus_id": "study-sessions",
  "expires_at": 1796420000.0
}
```

### 3.2. `POST /api/chat` (`200 OK`)
**Request:**
```json
{
  "query": "Nó có chạy đúng khi đồ thị có cạnh trọng số âm không?",
  "history": [
    {"role": "user", "content": "Thuật toán Dijkstra hoạt động như thế nào?"},
    {"role": "assistant", "content": "Dijkstra dùng hàng đợi ưu tiên để mở rộng đỉnh có khoảng cách nhỏ nhất."}
  ]
}
```
*(Ràng buộc schema: `query` tối đa `2000` ký tự; `history` tối đa `12` phần tử, khuyến nghị Frontend gửi tối đa `6` tin nhắn gần nhất, mỗi `content` tối đa `2000` ký tự, `role` thuộc `{"user", "assistant"}`.)*

**Response:**
```json
{
  "query": "Dijkstra có chạy đúng khi đồ thị có cạnh trọng số âm không?",
  "answer": "Tài liệu quy định thuật toán Dijkstra áp dụng cho đồ thị có trọng số cạnh không âm [1]...",
  "citations": [
    {
      "filename": "graph_shortest_path.pdf",
      "page": 40,
      "section": "Thuật toán Dijkstra",
      "snippet": "Trọng số của mỗi cạnh là không âm. Hãy xác định đường đi ngắn nhất...",
      "label": 1
    }
  ],
  "confidence_score": 0.89,
  "is_safe": true,
  "generation_mode": "llm",
  "generation_error": null
}
```

### 3.3. `POST /api/quiz` (`200 OK`)
**Request:**
```json
{
  "topic": "Binary Search Tree",
  "num_questions": 5
}
```
*(Ràng buộc: `topic` dài `1..150` ký tự, chỉ nhận 1 chủ đề hoặc nhóm kiến thức liên quan; `num_questions` từ `1..5`.)*

**Response:**
```json
{
  "query": "Binary Search Tree",
  "answer": "Đã tạo đủ 5/5 câu đạt kiểm tra.",
  "citations": [],
  "confidence_score": 0.91,
  "is_safe": true,
  "generation_mode": "llm",
  "generation_error": null,
  "requested_count": 5,
  "generated_count": 5,
  "questions": [
    {
      "topic": "Binary Search Tree",
      "question": "Chèn lần lượt các khóa [50, 30, 70, 20, 40, 60, 80] vào BST rỗng. Kết quả duyệt Inorder là gì?",
      "options": ["[50, 30, 20, 40, 70, 60, 80]", "[20, 30, 40, 50, 60, 70, 80]", "[20, 40, 30, 60, 80, 70, 50]", "[80, 70, 60, 50, 40, 30, 20]"],
      "correct_index": 1,
      "explanation": "Duyệt Inorder (LNR) trên BST luôn thu được dãy khóa tăng dần.",
      "sources": [1],
      "evidence": [
        {"filename": "bst.pdf", "page": 10, "section": "BST", "snippet": "...", "label": 1}
      ]
    }
  ]
}
```

### 3.4. `POST /api/study-topics` (`200 OK`, `0` LLM calls)
**Request (`extra="forbid"` — chú ý đúng tên trường `topic_filter`):**
```json
{
  "topic_filter": "Tree",
  "include_mentioned_only": true
}
```
**Response:**
```json
{
  "workspace_id": "session-a1b2c3d4",
  "corpus_id": "study-sessions",
  "topic_filter": "Tree",
  "topics": [
    {
      "canonical_id": "avl",
      "name": "AVL",
      "aliases": ["cây avl", "avl tree"],
      "category": "Trees & Heaps",
      "workspace_id": "session-a1b2c3d4",
      "corpus_id": "study-sessions",
      "document_id": "doc-hash",
      "filename": "avl.pdf",
      "sources": [
        {"chunk_id": "c1", "filename": "avl.pdf", "page": 12, "section": "4.2 Cây AVL", "snippet": "..."}
      ],
      "evidence_status": "supported",
      "extraction_method": "rule",
      "fingerprint": "a1b2c3d4e5f60718"
    }
  ],
  "total": 1,
  "supported_count": 1,
  "mentioned_only_count": 0,
  "uncertain_count": 0,
  "warnings": [],
  "extraction_version": "state3-v1",
  "llm_calls": 0,
  "cache_hit": false
}
```

---

## 4. Mã Lỗi & Quy Tắc Xử Lý Lỗi Trên Frontend

- **HTTP Status Codes:**
  - `400`: Truy vấn rỗng hoặc tệp tải lên không hợp lệ.
  - `401`: Token phiên không hợp lệ hoặc đã hết hạn -> Frontend tự động xóa phiên cũ, tạo phiên mới và thông báo cho người dùng.
  - `404`: Không tìm thấy `document_id` khi xóa.
  - `422`: Sai schema đầu vào (ví dụ: `query > 2000` ký tự, `QuizRequest.topic` chứa 2 chủ đề không cùng nhóm như `"Tree; Graph"`, gửi thừa trường lạ cho `StudyTopicsRequest`).
  - `503`: RetrievalEngine hoặc Qdrant chưa sẵn sàng (`/ready` hoặc `/api/*`).
  - `504`: Hết thời gian xử lý phía server (`{"detail": {"code": "timeout", "message": "..."}}`).
- **Mã `generation_error` trong body `200 OK` (khi `generation_mode` là `extractive` hoặc `unavailable`):**
  `timeout`, `quota_exceeded`, `rate_limit`, `authentication`, `not_configured`, `invalid_json`, `truncated_json`, `truncated_text`, `invalid_output`, `provider`. Frontend phải hiển thị thông điệp thân thiện tiếng Việt tương ứng (tham khảo `_GENERATION_MESSAGES` trong `frontend/api_client.py`).

---

## 5. Hướng Dẫn Cài Đặt, Cấu Hình & Khởi Chạy (Không Cần `GROQ_API_KEY`)

### 5.1. Clone & Checkout đúng nhánh State 5
```powershell
git clone https://github.com/quantapcot/DSA-Document-Assistant-Using-Hybrid-RAG.git
cd DSA-Document-Assistant-Using-Hybrid-RAG
git checkout feat/state-5-frontend
```

### 5.2. Tạo môi trường ảo & Cài đặt phụ thuộc
```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r backend/requirements.txt -r frontend/requirements.txt
```

### 5.3. Cấu hình môi trường mẫu (Sanitized — KHÔNG chứa thông tin xác thực)
Sao chép `.env.example` thành `.env` (chỉ lưu cục bộ, tuyệt đối không commit `.env`):
```env
APP_NAME="DSA Study Assistant AI Agent"
ENV=development
HOST=0.0.0.0
PORT=8000
BACKEND_URL=http://127.0.0.1:8000
GROQ_API_KEY=
GROQ_BASE_URL=https://api.groq.com/openai/v1
GROQ_MODEL=openai/gpt-oss-120b
SESSION_TTL_SECONDS=28800
SESSION_CLEANUP_SECONDS=300
EXPORT_DEBUG_CHUNKS=false
QDRANT_URL=http://localhost:6333
```

### 5.4. Chiến lược Phát triển Frontend Với Mock API (Không cần `GROQ_API_KEY`)
1. **Cách 1 — Chạy Backend cục bộ không có `GROQ_API_KEY`:**
   - Khởi chạy Backend: `cd backend; uvicorn app.main:app --host 127.0.0.1 --port 8000 --reload`
   - Các endpoint hoạt động **100% không cần Groq:** `/health`, `/ready`, `/api/sessions`, `/api/upload`, `/api/documents`, `/api/study-topics` (`0` LLM calls), và `/api/chat` (tự động fallback sang chế độ `extractive` có trích dẫn hoặc `abstained` khi chưa cấu hình `GROQ_API_KEY`).
   - Khởi chạy Frontend tham chiếu: `cd frontend; streamlit run app.py --server.port 8501`
2. **Cách 2 — Chế độ Mock API thuần túy (MSW / FastAPI mock server / fixture JSON):**
   - Dùng các payload JSON mẫu ở mục 3 để mock đầy đủ mọi trạng thái (`llm`, `extractive`, `abstained`, `422`, `504`, `supported` vs `mentioned_only`, Quiz `5/5` & partial `3/5`) giúp phát triển UI độc lập hoàn toàn với phần cứng ML và hạn mức Groq.

---

## 6. Hạn Chế Backend Hiện Biết & Các Vấn Đề Nghiệm Thu Đang Tạm Hoãn

Lập trình viên State 5 cần nắm rõ các giới hạn hiện tại của Backend (được đóng băng ở State 2 & State 3, **không** tự ý sửa Backend trên nhánh State 5):
1. **State 2 & State 3 đang `FROZEN — PENDING LIVE ACCEPTANCE & HUMAN QA`:**
   - State 2 còn 13 ca Quiz/Roadmap live đang tạm dừng trên `fix/state-2-live-resolution`.
   - State 3 đã hoàn tất Hybrid Deterministic + LLM Quiz và sửa quy tắc điều kiện `MT-HO06` offline (`562/562` tests PASS), nhưng còn chờ chạy Targeted Live Pilot (Ngày 3), chấm Human QA 04 tệp CSV và phê duyệt trade-off truy xuất (`Graded nDCG@5 0.6780` / `Packed-2048 65%`).
2. **Độ trễ Reranker trên CPU-only:** `BAAI/bge-reranker-v2-m3` (`pool=20`, `ml=256`) có `p50 ~ 6s` trên máy không có GPU -> Frontend **bắt buộc** hiển thị trạng thái loading/skeleton rõ ràng cho Chat và Quiz.
3. **Không khớp tên trường tạm thời trong Streamlit reference:** `frontend/api_client.py::get_study_topics()` hiện truyền `"topic"` thay vì `"topic_filter"` theo `StudyTopicsRequest` -> cần sửa phía Frontend trong State 5.
4. **Hạn mức Groq Free/On-Demand:** `TPM = 8,000`, `TPD = 100k–200k` -> mọi thao tác phát triển UI hàng ngày phải dùng Mock API hoặc Backend không có `GROQ_API_KEY`.
