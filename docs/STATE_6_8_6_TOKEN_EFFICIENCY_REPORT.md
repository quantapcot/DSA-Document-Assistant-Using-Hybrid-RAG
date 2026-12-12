# STATE 6.8.6 — TOKEN EFFICIENCY REPORT

**Ngày lập:** `2026-12-12` (UTC+7)  
**Trạng thái:** `VERIFIED (OFFLINE ESTIMATION SCOPE)` — `0` live LLM calls  

---

## 1. Phân tách Ngân sách Token theo Luồng (Offline Structural/Tiktoken Estimation)

*Lưu ý minh bạch:* Các số liệu dưới đây là **token estimation** từ `provider_budget.estimate_tokens()` (gồm `1.15x` safety margin, framing và JSON Schema); **không phải** `usage.total_tokens` đo trực tiếp từ Groq API.

| Luồng LLM | System / Schema Tokens | User + Evidence (`10` chunks) | Prompt Admission Estimate (`1.15x`) | Completion Reservation | Tổng Admission Estimate | Cap Cứng |
|---|---:|---:|---:|---:|---:|---:|
| **Chat** (`explanation`, `10` chunks) | `397` tok | `800` tok | `1,414` tok | `1,024` tok | `2,438` tok | Formatted context `<= 2,560` tok (`C55`) |
| **Quiz** (`Candidate` strict schema) | Schema `285` tok | `~790` tok | `1,238` tok | `1,000` tok | `2,238` tok | `GROQ_TOKENS_PER_MINUTE` |
| **Roadmap** (`RoadmapDraft` strict schema) | Schema `262` tok | `~790` tok | `1,211` tok | `1,200` tok | `2,411` tok | `ROADMAP_SOURCE_BUDGET <= 4200B` |
| **AI Code Tutor** (`9/9` modes) | Compact prompt + schema | Code + Problem + Optional RAG | `<= 2,520–3,288` tok | `512–1,280` tok (mode-specific) | **`<= 3,800` tok** | **`TUTOR_MAX_ADMISSION_TOKENS = 3,800`** |

## 2. Cơ chế Bảo toàn Chất lượng khi Kiểm soát Token
- Không âm thầm cắt source code của người dùng (Tutor fail-closed khi vượt `3,800` tokens).
- Không âm thầm cắt evidence vượt `2,560` tokens trong Chat (`_pack()` đo trên toàn bộ chuỗi đã format theo `C55`).
- Giữ nguyên instruction chống spoiler, điều kiện tiên quyết thuật toán, abstention và citation provenance.
- Đối chiếu actual usage: `llm_client._call_groq()` gọi `provider_budget.finish(reservation, counts.get("total_tokens"))` để điều chỉnh reservation theo `usage.total_tokens` thực tế khi chạy live.
