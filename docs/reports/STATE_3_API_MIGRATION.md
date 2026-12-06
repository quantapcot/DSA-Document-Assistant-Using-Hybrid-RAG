# STATE 3 — HƯỚNG DẪN TƯƠNG THÍCH & MIGRATION API (API MIGRATION GUIDE)

**Ngày lập:** 2026-12-03 (Asia/Saigon)  
**Nhánh làm việc:** `feat/state-3-rag-optimization`  
**Nguyên tắc:** 100% tương thích ngược với tất cả client đang gọi API State 1/2.

---

## 1. `POST /api/chat` — Mở rộng tương thích ngược với `history`

- **Payload cũ (vẫn hoạt động 100%):**
  ```json
  { "query": "Cây AVL là gì?", "workspace_id": "ws1", "corpus_id": "cor1" }
  ```
- **Payload mới (hội thoại nhiều lượt, tùy chọn):**
  ```json
  {
    "query": "Còn độ phức tạp của nó thì sao?",
    "workspace_id": "ws1",
    "corpus_id": "cor1",
    "history": [
      { "role": "user", "content": "Cây AVL là gì?" },
      { "role": "assistant", "content": "Cây AVL là cây BST tự cân bằng [1]." }
    ]
  }
  ```
- **Ràng buộc bảo mật:** `role` chỉ nhận `"user"` hoặc `"assistant"` (từ chối `"system"` bằng 422); tối đa `12` lượt, mỗi lượt `<= 2000` ký tự; `history` **chỉ** dùng để phân giải truy vấn, **không** bao giờ là bằng chứng tài liệu.

---

## 2. `POST /api/study-topics` (Mới) vs `POST /api/roadmap` & `POST /api/revision` (Legacy)

- **Endpoint chính cho UI Final (State 5):** `POST /api/study-topics`
  - **Request (`StudyTopicsRequest`):**
    ```json
    { "topic_filter": "Tree", "workspace_id": "ws1", "corpus_id": "cor1", "include_mentioned_only": true }
    ```
  - **Response (`StudyTopicsResponse`):** trả danh sách `ConceptRecord` (`canonical_id`, `name`, `aliases`, `category`, `evidence_status: supported | mentioned_only | uncertain`, `sources[]`, `fingerprint`), kèm `total`, `supported_count`, `mentioned_only_count`, `llm_calls: 0`, `cache_hit`.
  - **Không suy diễn prerequisite từ thứ tự slide.** Lộ trình cá nhân hóa thuộc **State 6**.
- **Tương thích ngược Legacy:** `POST /api/roadmap` và `POST /api/revision` được **giữ nguyên hoạt động** (không phá vỡ client hay integration test cũ), chỉ đánh dấu là legacy cho tới khi Frontend State 5 hoàn tất chuyển đổi sang Study Topics.

---

## 3. `POST /api/quiz` — Giữ nguyên Contract, siết Topic Gate A02

- Request/Response schema (`QuizRequest`, `QuizResponse`) giữ nguyên 100% tương thích ngược.
- **Cập nhật Topic Gate:** Từ chối bằng `HTTP 422` các đầu vào chứa nối mơ hồ/rỗng như `"Tree or Graph"`, `"Tree / Graph / Sorting"`, `"Tree &"`, `"& Stack"`, đồng thời vẫn chấp nhận nhóm cùng họ như `"Tree, BST & AVL"` và chuỗi kỹ thuật như `"Triển khai Stack trong C++"`.
