<div align="center">

# Intelligent Document Workspace
### DSA Study Assistant — Hybrid RAG Learning Platform

**Nền tảng trợ lý học tập thống nhất cho môn Cấu trúc Dữ liệu & Giải thuật (DSA), kết hợp Hybrid RAG có trích dẫn nguồn, OCR song ngữ, hội thoại theo ngữ cảnh, trắc nghiệm kiểm chứng thuật toán, luyện lập trình trên Judge0 sandbox và AI Code Tutor.**

<p>
  <a href="https://github.com/quantapcot/DSA-Document-Assistant-Using-Hybrid-RAG/actions/workflows/ci-offline-regression.yml">
    <img src="https://github.com/quantapcot/DSA-Document-Assistant-Using-Hybrid-RAG/actions/workflows/ci-offline-regression.yml/badge.svg?branch=main" alt="Offline Regression CI" />
  </a>
  <img src="https://img.shields.io/badge/Python-3.11+-3776AB?logo=python&logoColor=white" alt="Python 3.11+" />
  <img src="https://img.shields.io/badge/FastAPI-Backend-009688?logo=fastapi&logoColor=white" alt="FastAPI" />
  <img src="https://img.shields.io/badge/React-19%20%2B%20Vite%206-61DAFB?logo=react&logoColor=black" alt="React 19 + Vite 6" />
  <img src="https://img.shields.io/badge/Qdrant-v1.20.3-DC244C" alt="Qdrant v1.20.3" />
  <img src="https://img.shields.io/badge/PostgreSQL-16-4169E1?logo=postgresql&logoColor=white" alt="PostgreSQL 16" />
  <img src="https://img.shields.io/badge/Judge0-CE%20v1.13.1-2D3748" alt="Judge0 CE" />
</p>

<p>
  <a href="#problem-statement--solution">Problem &amp; Solution</a> ·
  <a href="#product-showcase">Showcase</a> ·
  <a href="#key-features">Features</a> ·
  <a href="#system-architecture--pipelines">Architecture</a> ·
  <a href="#research-foundation">Research</a> ·
  <a href="#experimental-evaluation">Evaluation</a> ·
  <a href="#getting-started">Getting Started</a> ·
  <a href="#testing--reproducibility">Testing</a>
</p>

</div>

---

## Problem Statement & Solution

Sinh viên học môn **Cấu trúc Dữ liệu & Giải thuật (DSA)** thường phải xoay xở rời rạc giữa slide bài giảng nhiều định dạng, chatbot AI dễ ảo giác, ngân hàng bài tập lập trình tách biệt và việc tự tổng hợp lộ trình ôn thi. **Intelligent Document Workspace** hợp nhất toàn bộ quy trình học tập DSA vào một không gian làm việc duy nhất:

| Vấn đề thực tế của sinh viên DSA | Giải pháp của Intelligent Document Workspace |
| :--- | :--- |
| **Tài liệu phân tán, nhiều slide scan/ảnh sơ đồ** | Quản lý tài liệu theo phiên/tài khoản, hỗ trợ PDF, DOCX và ảnh PNG/JPG với **OCR song ngữ Việt–Anh** (ưu tiên native text, lọc nhiễu ảnh nền). |
| **AI truyền thống trả lời thiếu căn cứ, dễ ảo giác** | **Hybrid RAG** (BM25 + Dense E5 + RRF + BGE Reranker) kèm trích dẫn nguồn `[1]`, `[2]` có kiểm định và từ chối trả lời (*abstention*) khi thiếu bằng chứng. |
| **Khó hỏi đáp nối tiếp theo ngữ cảnh bài giảng** | **Conversational RAG** phân giải câu hỏi follow-up 3 tầng, chọn lọc lịch sử gọn (`<= 320` tokens) và tái sử dụng bằng chứng thích ứng có kiểm tra thay đổi tài liệu. |
| **Khó xác định trọng tâm và thứ tự ôn tập** | **Study Topics** trích xuất khái niệm DSA (**0 LLM calls**) tách rõ mức độ bằng chứng, kết hợp **Study Roadmap** lập lộ trình tiên quyết dạng đồ thị DAG. |
| **Thiếu công cụ tự kiểm tra chính xác & tiết kiệm** | **Dual-mode Quiz** (chế độ mặc định *Topic-based* kết hợp 17 bộ giải Python tất định + chế độ *Document-grounded* bám tài liệu), chấm điểm server-side và chế độ Exam chống lộ đáp án. |
| **Luyện lập trình tách rời với lý thuyết môn học** | **Coding Workspace** tích hợp 18 bài tập DSA (Python 3 & C++17), Monaco Editor lưu nháp tự động và thực thi cô lập qua **Judge0 CE VM**. |
| **Khó phát hiện và tự sửa lỗi thuật toán** | **AI Code Tutor** gồm 9 chế độ học lập trình (gợi ý chống lộ lời giải L1–L3, phân tích độ phức tạp, debug gắn kết quả chấm xác thực, tra cứu System DSA KB). |
| **Khó theo dõi tiến độ ôn thi cá nhân** | **Personal Learning Dashboard** lưu bền vững lịch sử Quiz, Roadmap, Hội thoại, Tutor và tiến độ giải bài tập theo tài khoản trên PostgreSQL 16. |

---

## Team & Contributions

Dự án được thực hiện bởi nhóm **8 thành viên** theo cơ cấu phân tách trách nhiệm giữa Backend, Frontend, Document Processing, Retrieval, Generation, Infrastructure và Evaluation:

| # | Họ và tên | MSSV | Vai trò chính | Đóng góp chính (xác minh từ Git & tài liệu) | GitHub |
| :-: | :--- | :---: | :--- | :--- | :--- |
| 1 | **Minh Quân** *(cần bổ sung họ đầy đủ)* | `[Cần bổ sung]` | Tech Lead · Retrieval & Full-Stack Integration | Triển khai & tối ưu Hybrid Retrieval/BGE Reranker, OCR State 8.1/9.1, Conversational RAG, Dual-mode Quiz, 18 bài DSA + Judge0 2 MiB & lifecycle fix, UI/UX Polish State 9. | [@quantapcot](https://github.com/quantapcot) |
| 2 | **Nguyễn Minh Cường** | `[Cần bổ sung]` | Project Owner · Platform Architecture & Evaluation | Thiết kế & triển khai Auth/PostgreSQL 16, Practice Catalog & Execution Queue, AI Code Tutor, Learning Dashboard, State 4/7 Ground Truth Sign-off & Academic Closure. | [@NguyenMinhCuong](https://github.com/NguyenMinhCuong) |
| 3 | **DanhHocCode** *(cần bổ sung họ tên)* | `[Cần bổ sung]` | Document Processing & OCR Foundation (B1) | Xây dựng bộ dữ liệu DSA song ngữ Việt–Anh, pipeline tiền xử lý tài liệu B1 và nền tảng tích hợp EasyOCR song ngữ (PR #14). | [@DanhHocCode](https://github.com/DanhHocCode) |
| 4 | **Bao Dang** *(cần bổ sung họ tên đầy đủ)* | `[Cần bổ sung]` | Frontend Engineering | Xây dựng giao diện Problem Bank luyện code và tinh gọn UI/từ ngữ Frontend (PR #24). | [@baodang11](https://github.com/baodang11) |
| 5 | **phutrong666777-oss** *(cần bổ sung họ tên)* | `[Cần bổ sung]` | Backend Generation & Infrastructure (A2/A3/C2) | Khởi tạo hạ tầng dự án, tích hợp Generation C2, Document Management API, Docker giai đoạn đầu và hướng dẫn chạy VS Code. | [@phutrong666777-oss](https://github.com/phutrong666777-oss) |
| 6 | **Kiến Quốc** *(cần bổ sung họ đầy đủ)* | `[Cần bổ sung]` | Study Feature Quality & Guardrails | Cải thiện tỷ lệ sinh đủ 5 câu Quiz và cơ chế từ chối chủ đề không có trong tài liệu tải lên. | `[Cần bổ sung]` |
| 7 | **Van An** *(cần bổ sung họ đầy đủ)* | `[Cần bổ sung]` | React/Vite Frontend Foundation (State 5) | Khởi tạo và bàn giao ứng dụng React + Vite + TypeScript dưới `frontend/web/` cùng nhật ký kiểm thử State 5. | `[Cần bổ sung]` |
| 8 | **restinsofa** *(cần bổ sung họ tên)* | `[Cần bổ sung]` | Docker & Runtime Infrastructure | Cấu hình và tích hợp môi trường Docker Compose (PR #23). | [@restinsofa](https://github.com/restinsofa) |

---

## Product Showcase

Giao diện React chính thức (`frontend/web/`) sau đợt tinh giản UI/UX toàn hệ thống (State 9), chụp trực tiếp trên Google Chrome với dữ liệu thực tế:

<table>
  <tr>
    <td width="50%" align="center">
      <img src="docs/states/state-09/screenshots/after/home_desktop.png" alt="Home Dashboard" />
      <br /><sub><strong>Home Dashboard</strong> — Tổng quan phiên học và lối tắt 4 luồng học tập chính (hỗ trợ Sáng/Tối).</sub>
    </td>
    <td width="50%" align="center">
      <img src="docs/states/state-09/screenshots/after/dashboard_desktop.png" alt="Personal Learning Dashboard" />
      <br /><sub><strong>Personal Learning Dashboard</strong> — Theo dõi tiến độ Quiz, Roadmap và luyện code theo tài khoản.</sub>
    </td>
  </tr>
  <tr>
    <td width="50%" align="center">
      <img src="docs/states/state-09/screenshots/after/documents_uploaded_desktop.png" alt="Documents Workspace and OCR" />
      <br /><sub><strong>Document Workspace &amp; OCR</strong> — Upload PDF/DOCX/ảnh kèm trạng thái OCR gọn và cảnh báo chi tiết.</sub>
    </td>
    <td width="50%" align="center">
      <img src="docs/states/state-09/screenshots/after/study_topics_desktop.png" alt="Study Topics and Roadmap" />
      <br /><sub><strong>Study Topics &amp; Roadmap</strong> — Trích xuất khái niệm 0-LLM và tab Lộ trình ôn tập DAG.</sub>
    </td>
  </tr>
  <tr>
    <td width="50%" align="center">
      <img src="docs/states/state-09/screenshots/after/chat_desktop.png" alt="Conversational AI Chat" />
      <br /><sub><strong>Conversational AI Chat</strong> — Hỏi đáp theo ngữ cảnh hội thoại có trích dẫn nguồn <code>[1]</code>, <code>[2]</code>.</sub>
    </td>
    <td width="50%" align="center">
      <img src="docs/states/state-09/screenshots/after/quiz_desktop.png" alt="Dual-mode Quiz" />
      <br /><sub><strong>Dual-mode Quiz</strong> — Chọn chế độ <em>Theo chủ đề</em> (mặc định) hoặc <em>Bám sát tài liệu</em>, Practice/Exam.</sub>
    </td>
  </tr>
  <tr>
    <td width="50%" align="center">
      <img src="docs/states/state-09/screenshots/after/practice_catalog_popover_desktop.png" alt="Coding Problem Bank with Topic Popover" />
      <br /><sub><strong>Coding Problem Bank (18 bài DSA)</strong> — Lọc tìm kiếm, độ khó và Topic Dropdown/Popover gọn gàng.</sub>
    </td>
    <td width="50%" align="center">
      <img src="docs/states/state-09/screenshots/after/practice_workspace_auth_desktop.png" alt="Coding Workspace and AI Code Tutor" />
      <br /><sub><strong>Coding Workspace &amp; AI Code Tutor</strong> — Đề bài chuẩn hóa, Monaco Editor (Python 3/C++17) và AI Tutor 9 chế độ.</sub>
    </td>
  </tr>
</table>

---

## Key Features

1. **Document Management & Bilingual OCR:** Tải lên, thay thế nguyên tử (không trùng chunk) và xóa tài liệu **PDF, DOCX, PNG, JPG, JPEG** (`<= 15 MiB/tệp`, `10 tệp/lượt`). Hỗ trợ OCR song ngữ Việt–Anh 2-Pass (ưu tiên native text và full-page scan trước ảnh nhúng), lọc ảnh nền/mask phẳng và logo lặp, bảo toàn cảnh báo `ocr_partial` sau khi tải lại trang.
2. **Hybrid RAG with Citations:** Kết hợp **BM25 (`rank-bm25` + `PyVi`)** và **Dense Search (`intfloat/multilingual-e5-small` trên Qdrant `v1.20.3`)** qua **Reciprocal Rank Fusion (`k=60`)** và **Cross-Encoder Reranker (`BAAI/bge-reranker-v2-m3`)**, kèm trích dẫn nguồn xác thực và từ chối trả lời khi thiếu bằng chứng.
3. **Conversational RAG:** Lưu ngữ cảnh hội thoại có cô lập theo workspace/phiên, phân giải câu hỏi follow-up 3 tầng (rule-based → `topic_stack` → conditional 1-call LLM rewrite), chọn lọc lịch sử gọn (`<= 320` tokens), tái sử dụng bằng chứng thích ứng có kiểm tra `scope_revision` + fingerprint và chống prompt injection.
4. **Study Topics (0 LLM calls):** Tự động trích xuất khái niệm DSA song ngữ từ tài liệu đã tải lên, phân tách rõ *Đầy đủ bằng chứng* (`supported`), *Chỉ nhắc qua* (`mentioned_only`) và *Chưa chắc chắn* (`uncertain`) để sinh viên biết ngay tài liệu bao phủ kiến thức nào.
5. **Study Roadmap (DAG):** Xây dựng lộ trình ôn tập theo thứ tự tiên quyết không chu trình (DAG), bám sát tài liệu người dùng và hỗ trợ lưu/đánh dấu tiến độ hoàn thành từng bước theo tài khoản.
6. **Dual-mode Quiz (Topic-based & Document-grounded):**
   - **Topic-based (Mặc định):** Không cần chạy Hybrid Retrieval mỗi lượt; sinh 1–5 câu hỏi đa dạng (9 dạng câu hỏi) trong `<= 2` logical LLM calls, kết hợp 17 bộ giải Python tất định (không `eval`/`exec`) và 10 mẫu phát hiện lỗi code đã kiểm chứng; không giả tạo citation.
   - **Document-grounded:** Truy xuất Hybrid RAG trực tiếp từ tài liệu người dùng và gắn trích dẫn xác thực cho từng câu.
   - Hỗ trợ **Practice Mode** (phản hồi ngay) và **Exam Mode** (ẩn đáp án trước khi nộp, chấm điểm tất định phía server).
7. **Coding Workspace (18 bài DSA):** Ngân hàng 18 bài tập DSA bao phủ Array, Linked List, Stack/Queue, Sorting, Heap, Sliding Window, Tree, Graph và Dynamic Programming; hỗ trợ **Python 3** và **C++17**, lưu nháp tự động và chấm điểm thực tế trên **Judge0 CE VM** (`54` public + `164` private hidden testcases, giới hạn chấm nội bộ `2 MiB` / hiển thị public `64 KiB`).
8. **AI Code Tutor (9 chế độ):** Giải thích code, hỏi đáp theo ngữ cảnh, debug tĩnh hoặc gắn kết quả chấm Judge xác thực, code review, gợi ý 3 cấp độ L1–L3 chống lộ lời giải, giải thích thuật toán, phân tích độ phức tạp, tối ưu hóa và tra cứu tùy chọn trên **System DSA Knowledge Base v1.1.0**.
9. **Authentication & Workspace Isolation:** Đăng ký/xác minh email qua Mailpit/SMTP, JWT + HttpOnly refresh cookie rotation, bảo vệ CSRF; tách biệt tuyệt đối phiên học ẩn danh (`session-*` trên SQLite TTL) với không gian tài khoản bền vững (`acct-*`).
10. **Personal Learning Dashboard:** Theo dõi lịch sử làm Quiz, tiến độ Roadmap đã lưu, hội thoại gần đây, lịch sử AI Code Tutor và thống kê giải bài Coding Practice trên PostgreSQL 16 (schema `6c03`).

---

## Technology Stack

| Nhóm | Công nghệ & Phiên bản xác minh từ mã nguồn |
| :--- | :--- |
| **Frontend (Chính thức)** | React `19.1`, TypeScript `5.8`, Vite `6.4`, Tailwind CSS `v4`, TanStack Query `v5`, React Router `v7`, Radix UI, Monaco Editor `0.58`, KaTeX, `rehype-highlight` |
| **Backend** | Python `3.11+`, FastAPI, Pydantic v2, SQLAlchemy 2, Alembic (`6a04`), Learning Schema CLI (`6c03`), psycopg 3 |
| **Retrieval & Ranking** | Qdrant `v1.20.3` (`dsa_chunks_v2_e5`), `intfloat/multilingual-e5-small` (384-d), `BAAI/bge-reranker-v2-m3`, `rank-bm25`, `pyvi` (`ViTokenizer`) |
| **LLM & AI** | Groq OpenAI-compatible API — `openai/gpt-oss-120b` (hỗ trợ 4 task keys `CHAT`/`QUIZ`/`ROADMAP`/`TUTOR`, kiểm soát hạn mức bởi `ProviderBudget`) |
| **Document Processing & OCR** | `PyMuPDF`, `python-docx`, `Pillow >= 10.0`, `EasyOCR >= 1.7.0` (`vi,en`, primary), `pytesseract` (optional fallback) |
| **Databases** | PostgreSQL `16` (`postgres:16-alpine`), Qdrant `v1.20.3`, SQLite (anonymous study session leases) |
| **Infrastructure** | Docker Compose v2, Nginx `1.30-alpine`, Windows Native Launcher (`start-local.ps1` / `stop-local.ps1`), VirtualBox Ubuntu 22.04 VM + Judge0 CE `v1.13.1` (SSH tunnel loopback) |
| **Authentication & Mail** | JWT (`PyJWT`), Argon2/PBKDF2 password hashing, Fernet-encrypted email outbox worker, Mailpit `v1.34.1` |
| **Testing & CI/CD** | `pytest`, `pytest-asyncio`, Vitest `3.2`, MSW v2, Playwright, GitHub Actions (`ci-offline-regression.yml`) |
| **Legacy Compatibility UI** | Streamlit (`frontend/app.py`, Docker `profiles: [legacy]` `:8501`) — *chỉ giữ để tương thích ngược và bảo toàn 4 bộ test `AppTest`, không phải UI chính thức*. |

---

## System Architecture & Pipelines

### Overall System Architecture

Hệ thống hỗ trợ hai chế độ triển khai local: **Core Docker Stack** (không cần VM Judge0, tắt live execution mặc định) và **Native Full Stack** (dùng `start-local.ps1` nối thêm Execution Worker + Judge0 CE VM qua SSH tunnel loopback).

```mermaid
flowchart TB
    User["User Browser"]

    subgraph UI["Frontend Layer"]
        Web["React 19 + Vite SPA<br/>Docker Nginx :8080 | Native Vite :5173"]
    end

    subgraph API["FastAPI Backend (:8000)"]
        Auth["Auth & Workspace Isolation<br/>JWT · Refresh Cookie · SessionRegistry"]
        Ingest["Document Ingestion & 2-Pass OCR<br/>PyMuPDF · python-docx · EasyOCR"]
        RAG["Hybrid Retrieval & Conversational RAG<br/>BM25 · E5 · RRF · BGE · QueryRewriter"]
        Study["Study Topics (0-LLM) · Dual-mode Quiz<br/>Study Roadmap (DAG)"]
        Learn["Learning Services & Grading<br/>History · Progress · Dashboard"]
        Practice["Practice Catalog · Execution API<br/>AI Code Tutor (9 Modes)"]
    end

    subgraph Data["Core Storage & External AI"]
        PG[("PostgreSQL 16<br/>Alembic 6a04 + Learning 6c03")]
        Qdrant[("Qdrant v1.20.3<br/>dsa_chunks_v2_e5")]
        SQLite[("SQLite<br/>Anonymous Session Leases")]
        Mail["Auth Email Worker + Mailpit"]
        Groq["Groq API<br/>openai/gpt-oss-120b + ProviderBudget"]
    end

    subgraph Exec["Native Full Stack Only (Optional Judge0 VM)"]
        Worker["Practice Execution Worker<br/>PG Queue Consumer"]
        VM["Ubuntu 22.04 VM (Host-only)<br/>Judge0 CE v1.13.1 via SSH :12358"]
    end

    User --> Web
    Web -->|"REST /api/*, /ready, /health"| API
    Auth --> PG
    Auth --> SQLite
    PG --> Mail
    Ingest --> Qdrant
    RAG --> Qdrant
    RAG --> Groq
    Study --> Qdrant
    Study --> Groq
    Learn --> PG
    Practice --> PG
    Practice --> Groq
    Practice -.->|"Optional System KB RAG"| Qdrant
    PG -.->|"6a04 Execution Queue"| Worker
    Worker -.->|"Loopback SSH Tunnel"| VM
```

### Core Subsystem Pipelines

#### 1. Document Ingestion & 2-Pass OCR
```mermaid
flowchart LR
    File["PDF / DOCX / PNG / JPG<br/>(<= 15 MiB)"] --> Magic["Magic-byte & Scope Guard"]
    Magic --> P1["Pass 1: Native Text +<br/>Full-page Scanned OCR (150 DPI)"]
    P1 --> P2["Pass 2: Smart Filter (stddev>=6, aspect<=12,<br/>dedup) + Embedded Image OCR"]
    P2 --> Clean["Unicode NFC Clean &<br/>Header/Footer Strip"]
    Clean --> Chunk["Recursive Chunker<br/>(512 chars / 100 overlap)"]
    Chunk --> Index["E5-small Embedding + Atomic Staging<br/>Qdrant Upsert & Cache Invalidation"]
```

#### 2. Hybrid Retrieval
```mermaid
flowchart LR
    Q["Retrieval Query<br/>(Scoped workspace/corpus)"] --> BM25["BM25 (rank-bm25 + PyVi)<br/>LRU/TTL Cache · top 60"]
    Q --> Dense["Dense Search (E5-small)<br/>Qdrant COSINE · top 60"]
    BM25 --> RRF["Reciprocal Rank Fusion<br/>(k = 60 → top 20)"]
    Dense --> RRF
    RRF --> Rerank["BGE Reranker v2-m3<br/>(top 5 · fallback RRF on error)"]
    Rerank --> Ev["Ranked Evidence Passages"]
```

#### 3. Conversational RAG
```mermaid
flowchart LR
    Turn["User Turn + History"] --> Guard["Prompt-Injection Guard"]
    Guard --> Rewrite["3-Tier Query Resolution<br/>Rule → topic_stack → Conditional LLM"]
    Rewrite --> Hist["Selective History<br/>(<= 320 tokens)"]
    Rewrite --> Adapt{"Adaptive Evidence Gate<br/>(scope_revision + fingerprint)"}
    Adapt -->|"Sufficient"| Reuse["Reuse Cached Evidence (0 retrieval)"]
    Adapt -->|"Need Fresh"| Fetch["Bounded Multi-target Retrieval<br/>+ Fresh-first Merge & Citation Remap"]
    Reuse --> Gen["Groq Chat Generation<br/>+ Citation Check / Abstention"]
    Fetch --> Gen
```

#### 4. Dual-Mode Quiz Generation
```mermaid
flowchart LR
    Req["Quiz Request (1–5 Qs)"] --> Mode{"quiz_generation_mode"}
    Mode -->|"topic_based (Default)"| Scope["Scope & Domain Check via Study Topics<br/>(0 LLM · 0 Hybrid Retrieval)"]
    Scope --> Solv["17 Python Solvers + 10 Verified Bug Templates"]
    Solv --> Batch["Single-Batch JSON + Quality Gate<br/>+ Selective Risk Audit (<= 2 LLM calls)"]
    Mode -->|"document_grounded"| Ret["Hybrid Retrieval from Uploaded Docs"]
    Ret --> Ground["Draft → Independent Verification →<br/>Explanation Check (with Citations)"]
    Batch --> Grade["Practice / Exam Response<br/>(PG16 6c03 Server-side Grading)"]
    Ground --> Grade
```

#### 5. Concept Extraction & Study Roadmap
```mermaid
flowchart LR
    Docs["Scoped Qdrant Payloads"] --> CI["Concept Inventory (0 LLM)<br/>Bilingual Aliases + Evidence Status"]
    CI --> Topics["Study Topics API<br/>(supported / mentioned_only / uncertain)"]
    Docs --> Curr["Curriculum Inventory + Study Planner<br/>(Prerequisite DAG + Topological Sort)"]
    Curr --> Draft["Batched JSON Draft & Review (Groq)"]
    Draft --> Save["Study Roadmap + PG16 Progress Tracking"]
```

#### 6. Coding Execution & AI Code Tutor
```mermaid
flowchart LR
    Code["Editor Code (Python 3 / C++17)"] -->|"Run / Submit"| Queue["PostgreSQL 6a04 Queue<br/>(Idempotent)"]
    Queue --> Worker["Practice Worker"]
    Worker --> Judge0["Judge0 CE VM (:12358)<br/>2 MiB Internal / 64 KiB Public Cap"]
    Judge0 --> Verdict["Verified Submission Verdict"]
    Code -->|"Tutor Assist (9 Modes)"| Tutor["AI Code Tutor Service<br/>(PG Rate Limit + Groq)"]
    Verdict -.->|"Verified submission_id"| Tutor
    KB[("System DSA KB v1.1.0")] -.->|"Optional TUTOR_RAG_ENABLED"| Tutor
```

> *Lưu ý kiến trúc:* `backend/app/safety/` được giữ nguyên chỉ để bảo toàn khả năng tái lập thực nghiệm State 4 (`evaluation/stage04/generation_eval.py`), không phải guardrail runtime. An toàn runtime thực tế nằm tại `abstention.py`, `conversation_context.is_prompt_injection` và các bộ kiểm duyệt structured output.

---

## Research Foundation

Hệ thống tham khảo và điều chỉnh kỹ thuật (*Engineering Adaptation*) từ **5 công trình khoa học** lưu trữ đầy đủ trong [`docs/papers/final/`](docs/papers/final/) (chi tiết tại [`FINAL_PAPER_TO_CODE_MAPPING.md`](docs/research/FINAL_PAPER_TO_CODE_MAPPING.md)):

| ID | Bài báo & Hội nghị | Ý tưởng nghiên cứu chính | Cách nhóm điều chỉnh & áp dụng | Module tương ứng |
| :---: | :--- | :--- | :--- | :--- |
| **P01** | [*Query Rewriting for Retrieval-Augmented Large Language Models*](docs/papers/final/01_Query_Rewriting_RAG.pdf) — Ma et al. (EMNLP 2023) | Chèn bước `Rewrite–Retrieve–Read` (có thể trả `None` cho truy vấn đã rõ) trước retriever. | **Adaptation** (không huấn luyện T5-PPO): thiết kế phân giải 3 tầng (rule-based + `topic_stack` + conditional 1-call LLM rewrite) giữ nguyên `original_query` cho bước sinh câu trả lời. | `backend/app/orchestration/query_rewriter.py`, `intent_router.py`, `request_flow.py` |
| **P02** | [*RAGChecker: A Fine-grained Framework for Diagnosing RAG*](docs/papers/final/02_RAGChecker.pdf) — Ru et al. (NeurIPS 2024) | Chẩn đoán lỗi cấp claim tách biệt Retriever vs Generator, phân tích nhiễu `NS(I)`/`NS(II)` và kích thước chunk/top-k. | **Adaptation** (offline diagnostic, không chạy online hot path): xây dựng adapter chẩn đoán lỗi Retriever vs Filter vs Generator, kết hợp hướng dẫn chống nhiễu vào prompt Chat. | `evaluation/diagnostics/ragchecker_adapter.py`, `backend/app/generation/prompts/dsa_prompts.py`, `rag_engine.py` |
| **P03** | [*ConQuer: A Framework for Concept-Based Quiz Generation*](docs/papers/final/03_ConQuer.pdf) — Fu et al. (NAACL 2025 SRW) | Pipeline theo khái niệm (`Concept Extraction → Retrieval → Summary → MCQ`) và rubric 5 chiều. | **Adaptation**: thay Wikipedia bằng Scoped DSA Concept Inventory, dùng compact evidence digest, bổ sung solver kiểm chứng độc lập & xáo trộn vị trí đáp án. | `backend/app/generation/quiz_generator.py`, `quiz_blueprint.py`, `orchestration/study_evidence.py` |
| **P04** | [*Planning First, Question Second*](docs/papers/final/04_Planning_First_Question_Second.pdf) — Li & Zhang (Findings of ACL 2024) | Lập kế hoạch câu hỏi theo thuộc tính & độ khó trước khi sinh câu hỏi để tăng độ kiểm soát và đa dạng. | **Adaptation** (không fine-tune BART/T5): sinh JSON Question Blueprint cục bộ (0 LLM calls) cho 1–5 câu hỏi theo 9 dạng câu DSA và Bloom's taxonomy. | `backend/app/generation/quiz_blueprint.py`, `quiz_solvers.py`, `quiz_generator.py` |
| **P05** | [*Automatic Concept Extraction for Learning Domain Modeling*](docs/papers/final/05_Concept_Extraction.pdf) — De Kuthy et al. (BEA 2025) | Trích xuất khái niệm miền học tập không dùng LLM sinh qua cụm từ nổi bật và hạt giống miền. | **Adaptation**: mở rộng sang cụm đa từ song ngữ Việt–Anh kết hợp cấu trúc heading/metadata và phân loại trạng thái bằng chứng `supported` / `mentioned_only` / `uncertain` (0 LLM calls). | `backend/app/orchestration/concept_inventory.py`, `backend/app/api/routes/study_topics.py` |

---

## Experimental Evaluation

> **Nguyên tắc báo cáo trung thực:** Mọi đánh giá ngữ nghĩa do AI hoặc kỹ sư rà soát đều mang nhãn **`human_verified = false`** (chưa có hội đồng chấm mù độc lập). Các mốc đánh giá lịch sử (*State 4 / State 7 Academic Final*) được tách bạch rõ với kết quả thực nghiệm của phiên bản Final (*State 8 – State 9*).

### 1. Retrieval Benchmark (Frozen Q40 — 40 câu hỏi DSA)

<div align="center">
  <img src="evaluation/figures/consolidated/png/fig02_chat_luong_retrieval.png" alt="Retrieval Quality Comparison across BM25, Dense, RRF, and BGE Reranker" width="92%" />
  <br /><sub><em>So sánh chất lượng Retrieval trên 8 tổ hợp thực nghiệm (Recursive 512/100 <code>A1–A4</code> vs Adaptive <code>B1–B4</code>, <code>Judged@60 = 1.000</code> — State 4 Frozen Baseline).</em></sub>
</div>

| Cấu hình Retrieval | Điều kiện thực nghiệm | nDCG@5 | P@5 | MRR@5 | Rec@15 / CER@15 | Báo cáo gốc |
| :--- | :--- | :---: | :---: | :---: | :---: | :--- |
| **A1 — BM25** | State 4 Frozen Q40 (Recursive 512/100) | `0.5584` | `0.600` | `0.9104` | Rec@15 `0.523` | [`STATE_4_FINAL_REPORT.md`](docs/reports/STATE_4_FINAL_REPORT.md) |
| **A2 — Dense (MiniLM)** | State 4 Frozen Q40 (Recursive 512/100) | `0.3921` | `0.470` | `0.7079` | Rec@15 `0.424` | [`STATE_4_FINAL_REPORT.md`](docs/reports/STATE_4_FINAL_REPORT.md) |
| **A3 — Hybrid RRF** | State 4 Frozen Q40 (Recursive 512/100) | `0.5037` | `0.570` | `0.8467` | Rec@15 `0.516` | [`STATE_4_FINAL_REPORT.md`](docs/reports/STATE_4_FINAL_REPORT.md) |
| **A4 — Hybrid Rerank (MiniLM + BGE)** | State 4 Frozen Q40 (Recursive 512/100) | `0.7053` | `0.700` | `0.9875` | Rec@15 `0.674` | [`STATE_4_FINAL_REPORT.md`](docs/reports/STATE_4_FINAL_REPORT.md) |
| **Final — Hybrid Rerank (E5-small + BGE)** | State 6.8.1 Parity (`dsa_chunks_v2_e5`, `6,518` pts, `0%` truncation) | **`0.7129`** | — | — | **CER@15 `77.5%`** | [`FINAL_EVALUATION_CLOSURE_REPORT.md`](docs/final/FINAL_EVALUATION_CLOSURE_REPORT.md) |

### 2. Study Topics, Conversational RAG, Quiz, OCR & Coding Workspace (Final Runtime)

| Phân hệ | Phạm vi & Baseline thực nghiệm | Kết quả Before → After | Ghi chú trung thực & Báo cáo gốc |
| :--- | :--- | :--- | :--- |
| **Study Topics** | Offline Benchmark khái niệm song ngữ | Precision **`92.86%`** · Recall **`97.50%`** (`0` LLM calls) | [`FINAL_EVALUATION_CLOSURE_REPORT.md`](docs/final/FINAL_EVALUATION_CLOSURE_REPORT.md) |
| **Conversational RAG** | `112` turns / `32` hội thoại (Baseline `b5727b87` vs State 8.2) | Overall turn pass: `68.75%` → **`98.21%`** · Single-turn: **`100%`** · Retrieval calls: `143` → **`116` (`-18.9%`)** · Tổng tokens: `164,870` → `227,888` (**`+38.2%`** vs baseline do baseline bỏ qua ngữ cảnh và `abstained` không gọi LLM) · Safety gate gốc: **`15/16` (`93.75%`)** · Diagnostic: **`16/16` (`100%`)** | `human_verified=false`; selective context selection giảm `-8,226` tokens so với ablation `No Context Selection` (không phải so với baseline) ([`STATE_8_2_EVALUATION_REPORT.md`](docs/states/state-08/state-8.2/STATE_8_2_EVALUATION_REPORT.md)) |
| **Topic-based Quiz** | Tập live đại diện nhỏ (`n=3` chủ đề × `5` câu = `15` câu, Groq `openai/gpt-oss-120b`, Post-Fix vs `document_grounded`) | Provider calls/quiz: `5.33` → **`2.00` (`-62.5%`)** · Tokens/Q: `1,472.1` → **`588.8` (`-60.0%`)** · Avg latency: `62.9s` → **`22.6s` (`-64.1%`)** · Yield: **`15/15`** | `human_verified=false`; chỉ đo trên tập mẫu nhỏ 3 chủ đề/15 câu (không khẳng định 100% mọi trường hợp); `QUIZ_ENABLE_E5_DEDUP` hiện là runtime no-op ([`STATE_8_4_EVALUATION_REPORT.md`](docs/states/state-08/state-8.4/STATE_8_4_EVALUATION_REPORT.md)) |
| **Real-World OCR** | `6` bộ slide DSA thực tế (`425` trang), EasyOCR CPU (`20p/30img/90s` → `100p/200img/300s` + 2-Pass + Smart Filter) | Partial docs: `5/6` → **`0/6`** · Skipped pages/imgs: `4 / 510` → **`0 / 0`** · OCR chars: `10,753` → **`16,576` (`+54.2%`)** · Tổng thời gian CPU: `296.9s` → `333.5s` (`+12.3%`) | Thời gian tăng nhẹ do xử lý đủ trang/sơ đồ từng bị cắt ngang; không xử lý hoàn chỉnh mọi công thức toán/sơ đồ thuần vector ([`STATE_9_FINAL_PRODUCT_POLISH_REPORT.md`](docs/states/state-09/STATE_9_FINAL_PRODUCT_POLISH_REPORT.md)) |
| **Coding Workspace & Judge0** | `18` bài DSA (`54` public + `164` hidden = `218` testcases), Judge0 CE `v1.13.1` VM, `2 MiB` internal cap | **`36/36` Accepted** (18 bài × Python 3 & C++17) · **`19/19`** wrong-solution rejected · **`3/3`** chu kỳ `stop-local`/`start-local` PASS | Mốc lịch sử `academic-final-v1` từng ghi `Judge0 DEFERRED` trên máy không VM; live acceptance hoàn tất ở State 8.3 & State 9 ([`STATE_8_3_PRACTICE_CONTENT_REPORT.md`](docs/states/state-08/state-8.3/STATE_8_3_PRACTICE_CONTENT_REPORT.md)) |

### 3. Automated Regression Testing (Post-Cleanup Final `main @ 233e5d5`)

| Bộ kiểm thử | Kết quả đã xác minh |
| :--- | :--- |
| **GitHub Actions CI (`Offline Regression CI`)** | **SUCCESS** (Run `49816593129` trên `main @ 233e5d5` — cả 2 jobs `Backend Offline Regression` & `Frontend Lint, Unit Tests & Production Build` đạt `success`) |
| **Backend Offline Suite (`tests/`, 16 ignores như CI)** | **`921` collected** — GitHub Actions CI `SUCCESS`; lần chạy local cùng lệnh thu được **`911` passed, `9` skipped, `1` failed** (chỉ do `.env` local trỏ `postgres:5432` ở `test_study_sessions.py`); khi truyền host PG16 DSN riêng, `test_study_sessions.py` + `test_state67_postgres.py` + `test_tutor_postgres.py` đạt **`13` passed, `0` skipped, `0` failed** |
| **Backend Targeted Suites** | `test_document_parser_ocr.py`: **`20/20 PASS`** · `test_local_launcher_regression.py`: **`6/6 PASS`** · `pip check`: `No broken requirements found.` |
| **Frontend (`frontend/web/`)** | `npm ci` **PASS** · `npm run lint` (`tsc --noEmit`) **0 errors** · Vitest **`86/86 PASS`** · `npm run build` **PASS** · Live Chrome Smoke **`8/8` routes / `0` errors** |

*(Xem thêm kết quả đánh giá lịch sử State 7 `v13` — `HO20`, `Q40`, `RM_02/03`, `G4-11` — tại [`V13_OFFICIAL_ACADEMIC_FINAL_ACCEPTANCE_REPORT.md`](docs/states/state-07/V13_OFFICIAL_ACADEMIC_FINAL_ACCEPTANCE_REPORT.md).)*

---

## Repository Structure

```text
.
├── backend/                     # [Runtime] FastAPI app, Ingestion/OCR, Hybrid RAG, Conversational Chat,
│   ├── alembic/                 #           Quiz, Roadmap, Auth, Practice, Execution Worker, Tutor, Learning (6a04/6c03)
│   ├── app/                     #           (backend/app/safety/ được giữ nguyên cho historical State 4 eval)
│   ├── Dockerfile               #           Backend container image (CPU PyTorch + EasyOCR)
│   └── requirements.txt         #           Production runtime Python dependencies
├── frontend/
│   ├── web/                     # [Runtime] Primary React 19 + Vite 6 + TypeScript SPA, Nginx gateway & Vitest/Playwright
│   └── app.py, screens/         # [Legacy Compatibility] Optional Streamlit UI (Docker profile `legacy`)
├── configs/                     # [Runtime & Baseline] retrieval.mvp.yaml (active), retrieval.example.yaml, retrieval.legacy-minilm.yaml
├── data/
│   ├── corpus/system_dsa_v1/    # [Runtime] Approved System DSA Knowledge Base v1.1.0 (SHA-256 verified)
│   ├── corpus/dataset_clean/    # [Research] Historical clean bilingual DSA corpus (5,941 chunks)
│   └── runtime/                 # [Local Runtime — gitignored] Qdrant local data, SQLite sessions, uploads
├── evaluation/                  # [Research Artifacts] Frozen State 4/7/8 datasets, qrels, runners, metrics, results & figures
├── scripts/
│   ├── state65/                 # [Runtime & Guest VM] Native launcher helpers + Judge0 systemd/compose/tunnel scripts
│   └── *.py, *.ps1              # [Support & Evaluation] Preflight, Judge0 qualification, State 7 scoring & consistency checks
├── tests/                       # [Testing] Backend unit, integration, auth, practice, tutor, learning & State 4 tests
├── docs/                        # [Documentation] docs/INDEX.md, docs/final/, docs/papers/final/, docs/setup/, docs/states/
├── docker-compose.yml           # [Infra] Core Learning Stack (PG16, Qdrant v1.20.3, Mailpit, FastAPI, Nginx/React)
├── docker-compose.auth-dev.yml  # [Infra] Local dev PostgreSQL (:55432) + Mailpit for Native Launcher & tests
├── start-local.ps1 / stop-local.ps1 # [Infra] Windows Native Full Stack Launcher (API + Vite + Worker + Judge0 VM)
└── .github/workflows/           # [CI/CD] ci-offline-regression.yml
```

---

## Getting Started

### A. Prerequisites

- **Git**, **Python `3.11+`**, **Node.js `22+` / npm**
- **Docker Desktop** (hoặc Docker Engine) + **Docker Compose v2**
- **Groq API Key** (đăng ký tại [console.groq.com](https://console.groq.com) để chạy các tính năng sinh AI live)
- **Phần cứng & mạng:** RAM tối thiểu `8 GB` (khuyến nghị `16 GB` khi chạy đồng thời E5, BGE Reranker và EasyOCR trên CPU); cần kết nối Internet ở lần khởi chạy đầu để tải model Hugging Face và EasyOCR vào cache volume.
- **Chỉ dành cho Full Local Stack có Live Judge0:** Windows + **VirtualBox** + Ubuntu 22.04 VM cài Judge0 CE (xem [Judge0 Setup Runbook](docs/setup/STATE_6_5_JUDGE0_SETUP.md)) và **private golden testcase bundle** (`golden-private.json` không lưu trên Git).

### B. Clone Repository

```bash
git clone https://github.com/quantapcot/DSA-Document-Assistant-Using-Hybrid-RAG.git
cd DSA-Document-Assistant-Using-Hybrid-RAG
```

### C. Environment Configuration

Tạo file `.env` ở thư mục gốc từ mẫu đã đồng bộ (tuyệt đối không commit `.env`):

```powershell
Copy-Item .env.example .env
```

Điền các biến quan trọng trong `.env`:

| Nhóm biến | Mức độ | Mô tả & cách tạo |
| :--- | :---: | :--- |
| `AUTH_POSTGRES_PASSWORD` | **Bắt buộc** | Mật khẩu PostgreSQL cho Docker Compose (tự sinh chuỗi mạnh). |
| `AUTH_DATABASE_URL` | **Bắt buộc** | DSN PostgreSQL (`postgresql+psycopg://dsa_auth:<url-encoded-pw>@postgres:5432/dsa_auth` trong Docker; `127.0.0.1:55432` khi chạy native). |
| `AUTH_SECRET_KEY` | **Bắt buộc** | Chuỗi 64 hex ký JWT: `python -c "import secrets; print(secrets.token_hex(32))"`. |
| `AUTH_EMAIL_OUTBOX_KEY` | **Bắt buộc** | Khóa Fernet mã hóa outbox: `python -c "import base64,secrets; print(base64.urlsafe_b64encode(secrets.token_bytes(32)).decode())"`. |
| `GROQ_API_KEY` *(hoặc 4 task keys `GROQ_API_KEY_{CHAT,QUIZ,ROADMAP,TUTOR}`)* | **Bắt buộc cho AI live** | API key từ Groq (model mặc định `openai/gpt-oss-120b`). |
| `GROQ_TOKENS_PER_MINUTE` | **Bắt buộc cho AI live** | Đặt > 0 theo hạn mức tài khoản (hệ thống **fail-closed** nếu bằng `0`, trừ khi bật `GROQ_ALLOW_UNCONFIGURED_QUOTA=true` cho test local). |
| `OCR_MAX_PAGES`, `OCR_MAX_IMAGES`, `OCR_TIMEOUT_SECONDS` | Mặc định | Mặc định `100` / `200` / `300` (soft deadline; `/health` xuất `upload_timeout_seconds=390`). |
| `QUIZ_DEFAULT_GENERATION_MODE` | Mặc định | Mặc định `topic_based` (chế độ `document_grounded` vẫn bật song song trên UI). |
| `TUTOR_RAG_ENABLED` | Tùy chọn | Mặc định `false`. Chỉ đặt `true` sau khi nạp System KB (`python -m app.tutor.rag_adapter`). |
| `PRACTICE_EXECUTION_ENABLED` | Tùy chọn | Mặc định `false` (chỉ bật ở Full Local Stack có Judge0 VM). |

### D. Core Learning Stack (Khuyến nghị — Docker Compose)

Chế độ này khởi chạy đầy đủ PostgreSQL 16, migration tự động (`alembic upgrade head && python -m app.learning.schema upgrade` lên `6a04` + `6c03`), Auth Email Worker, Mailpit, Qdrant `v1.20.3`, FastAPI Backend (tự tải & cache model E5/BGE/EasyOCR) và React SPA qua Nginx. **Lưu ý:** Chế độ Core Stack tắt live code execution mặc định (vẫn hỗ trợ xem đề bài, viết code và AI Code Tutor tĩnh).

```powershell
docker compose up -d --build
```

- **React Web UI:** `http://127.0.0.1:8080`
- **Readiness Check** (xác nhận Qdrant, Auth DB và Learning Schema `6c03`): `http://127.0.0.1:8080/ready`
- **Liveness Check:** `http://127.0.0.1:8080/health` và `http://127.0.0.1:8080/nginx-health`
- **Mailpit UI** (xem email xác thực tài khoản local): `http://127.0.0.1:8025`
- **Nạp tùy chọn System DSA KB cho AI Code Tutor** (chỉ cần chạy một lần sau khi bật `TUTOR_RAG_ENABLED=true` trong `.env` và restart `backend`):
  ```powershell
  docker compose exec backend python -m app.tutor.rag_adapter
  ```
- **Dừng an toàn (bảo toàn toàn bộ dữ liệu & model volumes):**
  ```powershell
  docker compose down
  ```

*(Lưu ý minh bạch: Quy trình Docker Compose và Native Launcher đã được kiểm thử thực tế trên máy phát triển có sẵn Docker/VM; quy trình clean-clone từ đầu trên máy trắng hoàn toàn chưa được chạy kiểm chứng độc lập và phụ thuộc vào việc cấu hình đúng `.env`, kết nối mạng tải model, cũng như VM/private bundle đối với Judge0.)*

### E. Full Local Stack with Judge0 (Windows Native Launcher)

> **Lưu ý quan trọng:** Chỉ clone repository **chưa** thể chạy ngay live Judge0 execution. Chế độ này yêu cầu đã cài đặt Ubuntu 22.04 Judge0 CE VM theo [`STATE_6_5_JUDGE0_SETUP.md`](docs/setup/STATE_6_5_JUDGE0_SETUP.md) và nhận file **private golden testcase bundle** (`golden-private.json`) từ nhóm để seed đủ 18 bài tập có hidden testcases.

1. **Cài đặt môi trường Python 3.11+ & Frontend:**
   ```powershell
   python -m venv .venv
   .\.venv\Scripts\python.exe -m pip install -r backend/requirements.txt -r requirements-test.txt
   Push-Location frontend\web; npm ci; Pop-Location
   ```
2. **Khởi động PostgreSQL dev (`:55432`) & Mailpit:**
   ```powershell
   docker compose -p dsa-auth-dev -f docker-compose.auth-dev.yml up -d --wait
   ```
3. **Chạy database migrations (`6a04` + `6c03`), phân quyền DB và seed 18 bài DSA từ private bundle:**
   ```powershell
   $env:PYTHONPATH=".;backend"
   Push-Location backend
   ..\.venv\Scripts\python.exe -m alembic upgrade head
   ..\.venv\Scripts\python.exe -m app.learning.schema upgrade
   # Sau khi cấp quyền các role PostgreSQL theo runbook, đặt AUTH_MIGRATION_DATABASE_URL và nhận golden-private.json ngoài repo:
   ..\.venv\Scripts\python.exe -m app.practice.seed --private-bundle <đường_dẫn_tới_golden-private.json> --apply
   Pop-Location
   ```
   *(Chi tiết cấp quyền role PostgreSQL, tạo profile `%LOCALAPPDATA%\DSA\state65-local\secrets\settings.json` và đồng bộ private bundle xem [`STATE_6_5_LOCAL_RUNBOOK.md`](docs/setup/STATE_6_5_LOCAL_RUNBOOK.md) và [`STATE_8_3_PRACTICE_CONTENT_REPORT.md`](docs/states/state-08/state-8.3/STATE_8_3_PRACTICE_CONTENT_REPORT.md). Nếu bật `TUTOR_RAG_ENABLED=true`, nạp thêm System KB bằng `python -m app.tutor.rag_adapter`.)*
4. **Kiểm tra preflight & khởi động toàn bộ stack** (VM Judge0 + SSH tunnel `:12358` + Execution Worker + FastAPI `:8000` + Vite `:5173`):
   ```powershell
   .\.venv\Scripts\python.exe scripts\verify_execution_preflight.py --json
   .\start-local.ps1 -Python .\.venv\Scripts\python.exe
   ```
5. **Xác minh & sử dụng:**
   - Mở giao diện web tại `http://127.0.0.1:5173`.
   - Kiểm tra `http://127.0.0.1:8000/ready` (`execution_enabled: true`, `learning_schema_version: "6c03"`).
6. **Dừng sạch toàn bộ dịch vụ & tắt VM an toàn (tự khôi phục management NAT):**
   ```powershell
   .\stop-local.ps1
   ```

### F. Troubleshooting

| Sự cố thường gặp | Nguyên nhân & Cách xử lý |
| :--- | :--- |
| **Docker chưa chạy** | Khởi động Docker Desktop và xác nhận `docker info` trả về bình thường trước khi chạy `docker compose` hoặc `start-local.ps1`. |
| **Xung đột cổng (`8080`, `8000`, `5173`, `55432`, `8025`)** | Đổi `WEB_PORT`, `AUTH_POSTGRES_DEV_PORT` hoặc `AUTH_MAILPIT_UI_PORT` trong `.env`, hoặc dừng tiến trình đang chiếm cổng. |
| **Sai Python environment / thiếu thư viện** | Truyền rõ `-Python <đường_dẫn_python_3.11>` cho `start-local.ps1` và kiểm tra `python -m pip check`. |
| **Lỗi Groq credentials hoặc `429` / Quota** | Kiểm tra `GROQ_API_KEY` (hoặc 4 task keys) và đặt `GROQ_TOKENS_PER_MINUTE > 0` đúng hạn mức tài khoản; chờ rolling window phục hồi nếu vượt TPM/TPD. |
| **Qdrant chưa ready hoặc tải model lần đầu lâu** | Lần khởi chạy đầu cần tải E5-small, BGE Reranker (~2.2 GB) và EasyOCR models vào volume (`hf_cache`, `ocr_models`); chờ `/ready` chuyển `200`. |
| **Không nhận được email xác thực tài khoản** | Kiểm tra container `mailpit` và `auth-email-worker` đang chạy, sau đó mở Mailpit UI (`http://127.0.0.1:8025` hoặc cổng `AUTH_MAILPIT_UI_PORT`). |
| **Judge0 VM chưa ready khi chạy `start-local.ps1`** | Đảm bảo dừng VM trước đó bằng `.\stop-local.ps1` (khôi phục `nic1=nat`); kiểm tra `systemctl status dsa-judge0-local.service` trên VM theo [`STATE_6_5_LOCAL_RUNBOOK.md`](docs/setup/STATE_6_5_LOCAL_RUNBOOK.md). |
| **Upload PDF có nhiều trang scan bị chậm** | EasyOCR mặc định chạy trên CPU (`300s` soft deadline, `390s` upload timeout); trên máy có PyTorch CUDA + EasyOCR, `OCR_DEVICE=auto` sẽ tự tận dụng GPU. |

---

## Testing & Reproducibility

### 1. Offline Regression Suites (0 Live LLM Calls)

```powershell
# Backend offline regression (khớp cấu hình GitHub Actions CI)
$env:PYTHONPATH=".;backend"
$env:GROQ_API_KEY=""; $env:PRACTICE_EXECUTION_ENABLED="false"; $env:TUTOR_RAG_ENABLED="false"; $env:AUTH_TEST_POSTGRES_URL=""
python -m pytest tests/ --ignore=tests/auth/test_practice_migrations.py --ignore=tests/auth/test_execution_queue.py --ignore=tests/auth/test_execution_worker.py --ignore=tests/auth/test_judging_engine.py --ignore=tests/auth/test_execution_api.py --ignore=tests/auth/test_migrations.py --ignore=tests/auth/test_outbox.py --ignore=tests/auth/test_practice_seed.py --ignore=tests/auth/test_practice_catalog.py --ignore=tests/auth/test_api.py --ignore=tests/auth/test_core.py --ignore=tests/auth/test_study_compatibility.py --ignore=tests/auth/test_workspace_browser.py --ignore=tests/auth/test_local_launcher.py --ignore=tests/learning/test_state67_postgres.py --ignore=tests/tutor/test_tutor_postgres.py -q

# Frontend TypeScript check, Vitest unit tests & production build
Push-Location frontend\web; npm run lint; npm test -- --run; npm run build; Pop-Location
```

### 2. PostgreSQL Integration Tests

> **Cảnh báo bảo vệ dữ liệu:** Luôn sử dụng một **PostgreSQL test database riêng biệt** (tách hoàn toàn khỏi database chứa dữ liệu người dùng thật) khi chạy integration tests.

```powershell
$env:PYTHONPATH=".;backend"
$env:AUTH_DATABASE_URL="postgresql+psycopg://<test_user>:<test_pw>@127.0.0.1:55432/<test_db>"
$env:AUTH_TEST_POSTGRES_URL=$env:AUTH_DATABASE_URL
$env:PRACTICE_API_DATABASE_URL="postgresql+psycopg://<practice_ro_user>:<pw>@127.0.0.1:55432/<test_db>"
python -m pytest tests/integration/test_study_sessions.py tests/learning/test_state67_postgres.py tests/tutor/test_tutor_postgres.py -q
```

### 3. Evaluation Runners & Academic Checkpoints

- **Retrieval benchmark (offline):** `python evaluation/scripts/run_benchmark.py --help` (hỗ trợ đối chứng `bm25`, `dense`, `hybrid_rrf`, `hybrid_rerank` và rollback `configs/retrieval.legacy-minilm.yaml`).
- **Conversational RAG & Quiz offline evaluation:** `evaluation/conversational/run_conversational_eval.py` và `evaluation/state8_quiz/runner.py`. *Khuyến nghị không chạy lại các live Groq benchmark trừ khi thật sự cần thiết để bảo toàn hạn mức API.*
- **Lưu ý về `scripts/verify_final_reports_consistency.py --strict`:** Trên một bản `git clone` sạch không có thư mục untracked local `artifacts/state7_*`, phần kiểm tra tài liệu (`docs_consistency`) vẫn đạt `true`, nhưng chế độ `--strict` sẽ báo thiếu các file checkpoint local ngoài Git.
- **Frozen Academic Tags được bảo toàn:** `state-1-5-unified-baseline-v1`, `state-4-evaluation-closed-v1`, `academic-rc-v1`, `academic-final-v1`, `defense-final-v1`.

---

## Limitations

Hệ thống đạt trạng thái **`GO` cho phạm vi Local / Academic Defense Demo**, nhưng **`NO-GO` cho phát hành Public Production** do các giới hạn đã được đánh giá trung thực sau:

- **Phụ thuộc Groq API free-tier:** Giới hạn TPM/RPD/TPD có thể gây trễ chờ cửa sổ quota hoặc tạm chặn yêu cầu khi nhiều người dùng đồng thời.
- **Giới hạn OCR:** Mặc định chạy CPU nên giáo trình dài nhiều trang scan cần thời gian xử lý (`OCR_TIMEOUT_SECONDS=300` là *soft deadline* giữa các lượt gọi); OCR chưa hiểu trọn vẹn công thức toán học phức tạp hoặc sơ đồ thuật toán thuần vector không có chữ.
- **Trạng thái hội thoại in-memory:** `ConversationContextStore` và `ProviderBudget` lưu trong bộ nhớ tiến trình đơn (không đồng bộ đa worker).
- **Đánh giá ngữ nghĩa chưa có kiểm định con người toàn diện:** Các chỉ số đánh giá chất lượng câu trả lời và Quiz live mang nhãn `human_verified = false`.
- **Quiz E5 semantic dedup (`QUIZ_ENABLE_E5_DEDUP`):** Hiện là runtime no-op (được giữ nguyên để bảo toàn hành vi State 8.4 đã nghiệm thu).
- **Quy mô Coding Workspace & yêu cầu Judge0:** Ngân hàng bài tập hiện gồm 18 bài DSA; live execution đòi hỏi VirtualBox Ubuntu 22.04 VM và private bundle `golden-private.json` riêng ngoài Git.
- **Tính năng ngoài phạm vi Final:** Admin UI (`C08`) và triển khai Public Cloud Production.

---

## Future Work

- **Adaptive OCR & GPU Acceleration:** Tích hợp tăng tốc GPU mặc định cho EasyOCR/PaddleOCR và nhận diện cấu trúc bảng/công thức chuyên sâu.
- **Multimodal Document Understanding:** Kết hợp Vision-Language Models để hiểu trực tiếp sơ đồ cây, đồ thị và bảng truy vết trong slide bài giảng.
- **Mở rộng DSA Problem Bank:** Bổ sung thêm bài tập mức Medium/Hard (Segment Tree, Fenwick Tree, Trie, Backtracking, Advanced DP).
- **Persistent Conversation Context:** Di trú bộ nhớ hội thoại từ in-memory sang PostgreSQL/Redis để hỗ trợ đa worker và phục hồi ngữ cảnh xuyên phiên.
- **Human Evaluation quy mô lớn:** Thực hiện chấm mù hai chuyên gia độc lập (`human_verified = true`) trên tập Chat và Topic-based Quiz mở rộng.
- **Production Deployment & Scalability:** Hoàn thiện quản lý secret, rate-limiting phân tán, observability và worker autoscaling cho môi trường triển khai công khai.

---

## References, Acknowledgements & License

- **Tài liệu nghiên cứu gốc (`docs/papers/final/`):**
  1. Ma et al. (2023) — [*Query Rewriting for Retrieval-Augmented Large Language Models*](docs/papers/final/01_Query_Rewriting_RAG.pdf) (EMNLP 2023)
  2. Ru et al. (2024) — [*RAGChecker: A Fine-grained Framework for Diagnosing Retrieval-Augmented Generation*](docs/papers/final/02_RAGChecker.pdf) (NeurIPS 2024)
  3. Fu et al. (2025) — [*ConQuer: A Framework for Concept-Based Quiz Generation*](docs/papers/final/03_ConQuer.pdf) (NAACL 2025 SRW)
  4. Li & Zhang (2024) — [*Planning First, Question Second: An LLM-Guided Method for Controllable Question Generation*](docs/papers/final/04_Planning_First_Question_Second.pdf) (Findings of ACL 2024)
  5. De Kuthy et al. (2025) — [*Automatic concept extraction for learning domain modeling*](docs/papers/final/05_Concept_Extraction.pdf) (BEA 2025)
- **Mục lục tài liệu đầy đủ:** Xem [`docs/INDEX.md`](docs/INDEX.md) (bao gồm các báo cáo Final Audit, Runbooks, Architecture, Evaluation và State 1–9).
- **Ghi nhận công nghệ mã nguồn mở:** Xin cảm ơn cộng đồng phát triển FastAPI, React, Vite, Qdrant, PostgreSQL, Sentence Transformers, Hugging Face (`intfloat/multilingual-e5-small`, `BAAI/bge-reranker-v2-m3`), `rank-bm25`, PyVi, PyMuPDF, EasyOCR, Monaco Editor, Judge0 CE và Mailpit.
- **License:** Repository hiện **chưa công bố file `LICENSE` mã nguồn mở chính thức**; toàn bộ mã nguồn và tài liệu phục vụ mục đích nghiên cứu, giảng dạy và bảo vệ đồ án học thuật của nhóm.
