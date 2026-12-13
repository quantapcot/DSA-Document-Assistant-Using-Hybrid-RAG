# State 6.5 — Báo cáo tổng kết

**Local MVP Python 3 & C++17 — PASS. Full Docker ứng dụng — PASS. Production readiness — CHƯA XÁC NHẬN (NOT CONFIRMED).** Branch `feat/state-6-coding-workspace`, HEAD `bf84a34`. Toàn bộ thay đổi State 6.5 đang nằm trong worktree để review trước khi commit/push.

| Phase | Kết quả và bằng chứng |
| --- | --- |
| [6.5.1 — Sandbox](STATE_6_5_1_IMPLEMENTATION_REPORT.md) | Judge0 CE 1.13.1 ở Ubuntu VM, cgroup v1, hai runtime, cấu hình host-only và cleanup. Chỉ Python 3 và C++17 được đưa vào MVP. |
| [6.5.2 — Schema và queue](STATE_6_5_2_IMPLEMENTATION_REPORT.md) | Migration bổ sung `6a04`, role separation, ownership, admission, phân trang, claim, lease, fencing, retention, dispatch intent và recovery. |
| [6.5.3 — Adapter và Worker](STATE_6_5_3_IMPLEMENTATION_REPORT.md) | Hai slots, heartbeat, token polling, timeout, cleanup và quarantine theo trạng thái PostgreSQL. C++17 dùng compiler flag cố định. |
| [6.5.4 — Judging Engine](STATE_6_5_4_IMPLEMENTATION_REPORT.md) | Run toàn bộ public cases. Submit public trước hidden, fail-fast. Pinned version, checker, verdict mapping, checkpoint và metrics công khai. |
| [6.5.5 — HTTP Execution APIs](STATE_6_5_5_IMPLEMENTATION_REPORT.md) | Account JWT, feature flag và Worker readiness, tạo Run/Submit, status/result và lịch sử Submit theo owner. |
| [6.5.6 — Coding Workspace](STATE_6_5_6_IMPLEMENTATION_REPORT.md) | Monaco Run/Submit, polling, trạng thái chấm, lịch sử và Tutor context đã lọc. |
| [6.5.7 — Nghiệm thu cuối](STATE_6_5_7_IMPLEMENTATION_REPORT.md) | 721 backend regression, 71 Vitest, TypeScript lint và build đạt. 18 Playwright mock, 7 live (gồm 1 Playwright stack thật), launcher start/stop, 176 submissions benchmark tổng hợp và ba vòng boot VM an toàn đều đạt. **Full Docker ứng dụng PASS** (`docker_smoke.py --full-backend --with-frontend`, 4m18s, project cô lập + xác minh `6a04`/`alembic check`/role grants trên Docker PostgreSQL 16). Tài liệu đã đồng bộ và audit bảo mật sạch. |

Chạy demo, cấu hình role database, khởi động Judge0 VM và tắt phiên bằng PowerShell theo [Local Runbook](STATE_6_5_LOCAL_RUNBOOK.md). Dùng database riêng khi thử. Không dùng private Golden data cho Judge0 cho đến khi có phê duyệt riêng. SQL migration và quyền chạy theo [Implementation Plan](STATE_6_5_IMPLEMENTATION_PLAN.md).

Phân biệt ba mốc sẵn sàng: (1) **Local MVP** (Workspace + FastAPI + PostgreSQL `6a04` + Worker + Judge0 CE 1.13.1 qua `start-local.ps1` và Ubuntu VM riêng) đã **PASS**; (2) **Full Docker ứng dụng** (`docker-compose.yml` gồm PostgreSQL `6a04`, Auth, Qdrant, Backend, Frontend/Nginx và Streamlit legacy — chưa gồm Execution Worker hay Judge0 VM) đã **PASS**; (3) **Production readiness** **chưa được xác nhận** — nếu triển khai production cần giải quyết Python 3.8.1 EOL, giới hạn tín hiệu MLE/OLE, chi phí biên dịch C++ theo từng testcase, độ ổn định dài hạn của VM, benchmark private Golden (chờ duyệt riêng) và kiểm thử vận hành Docker theo topology production có Execution Worker. Chủ dự án review diff và kiểm thử giao diện thủ công trước bất kỳ commit hoặc push nào.
