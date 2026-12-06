# State 2 Corrective Blocker Register (B-01–B-04)

| ID | Owner | Mức độ | Trạng thái | Nguyên nhân & Phần còn thiếu | Điều kiện đóng |
|---|---|---|---|---|---|
| **B-01** | Evaluation owner | P0 | `BLOCKED` | Không có `data/runtime/qdrant_eval/` và `data/runtime/ac04_eval_runtime/qdrant_eval_copy` trong workspace hiện tại. | Cung cấp bản sao có SHA-256 manifest (hoặc bản tái tạo được QA xác nhận tương đương theo mục 5 B-01). |
| **B-02** | Project Owner | P0 | `BLOCKED` | Không có `GROQ_API_KEY` cục bộ (`tests/smoke_groq.py` exit `77`), chưa có quota RPM/TPM/RPD xác minh và ngân sách token kiểm thử. | Cấu hình cục bộ `backend/.env` với key hợp lệ + ngưỡng quota thực (>0 để qua fail-closed D-06) + ngân sách live được duyệt. |
| **B-03** | Evaluation owner + QA Lead | P1 | `BLOCKED` | 5 lỗi Evaluation full-suite (`469 passed, 5 failed`) có trước State 2: thiếu 7 artifacts trong `relocation_manifest.json`, 7 file lệch raw SHA-256 do CRLF, validator khóa branch `feat/final-readiness`, `main == b84f0945...`, đòi local `git rev-parse main` và 5 backup cục bộ. | Khôi phục artifacts gốc hoặc duyệt giao thức validation chính thức (không sửa manifest/nới assertion tùy tiện). |
| **B-04** | QA Lead / Project Owner | P1 | `BLOCKED` | Chưa có dữ liệu live sau sửa và chưa có thẩm định thủ công của con người theo rubric. | QA Lead hoàn tất chấm mẫu live outputs (40×2 Chat, Q018, 8 Quiz + raw QZ_03, 4 Roadmap, 20 Robustness, 9 Edge) và ký Accepted SHA. |
