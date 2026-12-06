# B-02 — Live Preflight Checklist & Groq Configuration Template

**Trạng thái hiện tại:** `BLOCKED` *(chờ Project Owner cung cấp khóa API hợp lệ, hạn mức thực tế và ngân sách kiểm thử)*  
**Không chứa thông tin bí mật (credentials / API keys).**

---

## 1. Template cấu hình cục bộ (`backend/.env` — KHÔNG commit lên Git)

```dotenv
# Copy từ backend/.env.example thành backend/.env trên máy chạy live
GROQ_API_KEY=<OWNER_SUPPLIED_GROQ_API_KEY>
GROQ_BASE_URL=https://api.groq.com/openai/v1
GROQ_MODEL=openai/gpt-oss-120b

# BẮT BUỘC điền hạn mức thực tế đã xác minh từ Groq Console cho model trên
# (Không tự suy diễn hoặc mặc định 8.000 TPM lịch sử; D-11 fail-closed nếu TPM=0)
GROQ_REQUESTS_PER_MINUTE=<VERIFIED_RPM_GT_0>
GROQ_TOKENS_PER_MINUTE=<VERIFIED_TPM_GT_0>
GROQ_REQUESTS_PER_DAY=<VERIFIED_RPD_GT_0>

# BẮT BUỘC giữ false khi chạy live acceptance
GROQ_ALLOW_UNCONFIGURED_QUOTA=false
```

## 2. Xác nhận bắt buộc từ Project Owner trước khi chạy Live

| Hạng mục | Giá trị cần Owner xác nhận | Trạng thái |
|---|---|---|
| `GROQ_API_KEY` hợp lệ & được cấp phép dùng cho live acceptance | Cung cấp cục bộ trong `backend/.env` | **CHƯA CÓ** |
| Model đích | Xác nhận `openai/gpt-oss-120b` (hoặc ghi rõ nếu thay đổi) | Chờ xác nhận |
| `GROQ_REQUESTS_PER_MINUTE` | Hạn mức RPM thực tế của tài khoản | **CHƯA CÓ** |
| `GROQ_TOKENS_PER_MINUTE` | Hạn mức TPM thực tế của tài khoản *(bắt buộc > 0 theo D-11)* | **CHƯA CÓ** |
| `GROQ_REQUESTS_PER_DAY` | Hạn mức RPD thực tế của tài khoản | **CHƯA CÓ** |
| Ngân sách token tối đa được duyệt cho đợt live | Trần token / request cho 40×2 Chat + Q018 + 8 Quiz + raw QZ_03 + 4 Roadmap + 20 Robustness + 9 Edge | **CHƯA CÓ** |
| Cam kết single-worker & không chia sẻ key | Đảm bảo không chạy đồng thời workload khác trên cùng API key | Chờ xác nhận |

## 3. Trình tự Preflight bắt buộc (sau khi Owner điền `backend/.env`)

1. Xác nhận `backend/.env` nằm trong `.gitignore` (`git check-ignore backend/.env` trả exit `0`).
2. Xác nhận `GROQ_ALLOW_UNCONFIGURED_QUOTA=false` và `GROQ_TOKENS_PER_MINUTE > 0`.
3. Chạy `.\.venv\Scripts\python.exe -m pip check` → `No broken requirements found.` (`exit 0`).
4. Chạy `.\.venv\Scripts\python.exe tests/smoke_groq.py` → phải trả `exit 0` (không phải `77`).
5. Xác nhận B-01 (`qdrant_eval` cô lập đã được QA duyệt tương đương) trước khi chạy toàn bộ bộ live.
