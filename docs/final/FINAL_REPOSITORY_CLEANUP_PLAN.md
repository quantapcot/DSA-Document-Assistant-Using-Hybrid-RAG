# FINAL REPOSITORY CLEANUP PLAN (PHASE 1 — AUDIT & PROPOSAL)

- **Audit Date:** `2026-12-16`
- **Audited Branch / HEAD:** `feat/state-9-final-product-polish @ e96f6bf03788dc8401807bce24e33cfffb3ab63b`
- **Base `main` / `origin/main`:** `8ac984b77a721a76c79bee3761b59b30e6624673` *(chưa merge State 9 + Judge0 hotfix)*
- **Trạng thái thực thi:** **CHƯA XÓA / CHƯA SỬA** bất kỳ file, branch hay worktree nào. Kế hoạch chờ Project Owner & Independent Reviewer duyệt trước khi thực hiện Phase 2.

---

## 1. Phân Loại Toàn Bộ Repository (9 Nhóm A–I)

Tổng số file đang được Git theo dõi tại thời điểm audit (`e96f6bf`): **1.003 tracked files** (`backend: 145`, `configs: 5`, `data: 21`, `docs: 209`, `evaluation: 353`, `frontend: 117`, `scripts: 16`, `tests: 120`, `.github: 1`, `.vscode: 2`, `<root>: 14`). Working tree hiện tại có **0 untracked non-ignored files** (ngoại trừ các báo cáo Phase 1/2 trong `docs/final/`).

| Nhóm | Ký hiệu | Phạm vi chính trong Repository | Hành động mặc định |
| :---: | :--- | :--- | :--- |
| **A** | `ACTIVE_RUNTIME` | `backend/app/{api,auth,core,document_processing,generation,learning,orchestration,practice,retrieval,schemas,tutor}/`, `backend/alembic/`, `frontend/web/src/`, `frontend/web/nginx/`, `configs/retrieval.mvp.yaml`, `data/corpus/system_dsa_v1/`, `docker-compose.yml`, `backend/Dockerfile`, `frontend/web/Dockerfile`, `start-local.ps1`, `stop-local.ps1`, `scripts/state65/{local-common.ps1,local-service.py,guest/*}` | **KEEP** |
| **B** | `ACTIVE_SUPPORT` | `tests/` (120 files), `frontend/web/{src/test,e2e,public/mockServiceWorker.js}`, `.github/workflows/ci-offline-regression.yml`, `requirements-test.txt`, `backend/requirements.txt`, `docker-compose.auth-dev.yml`, `docker-compose.qdrant-v1203.yml`, `configs/retrieval.example.yaml`, `.env.example`, `.gitignore`, `.gitattributes`, `scripts/{verify_execution_preflight.py,run_judge0_vm_qualification.ps1,ingest_judge0_qualification.py,run_preintegration_backend.py,run_live_eval_waves.py,score_state7_automated.py,import_state7_human_signoff.py,verify_final_reports_consistency.py}` | **KEEP** (đồng bộ nhẹ `.env.example` & CI branch filter ở Phase 2) |
| **C** | `RESEARCH_BASELINE` | `configs/retrieval.legacy-minilm.yaml`, `RetrievalEngine` (`bm25`/`dense`/`hybrid_rrf`), `vector_store.check_model_exhaustive`, `text_cleaner._HEADER_FOOTER_PATTERNS`, `chunker.chunk_text_token_aware`, `citations.{strip_markdown_code_for_citation_check,validate_sparse_citations}`, `ProviderBudget.snapshot` | **KEEP (BẮT BUỘC BẢO TOÀN)** |
| **D** | `RESEARCH_ARTIFACT` | `evaluation/` (datasets, qrels, `state4/`, `state7/`, `state7_semantic/`, `conversational/`, `state8_quiz/`, `stage03–05/`, `corpus/`, `artifacts/`, `results/`, `figures/`, `tables/`, `manifests/`), `data/corpus/dataset_clean/`, `docs/papers/final/` (5 PDFs), `docs/research/FINAL_PAPER_TO_CODE_MAPPING.md` | **KEEP (BẮT BUỘC BẢO TOÀN)** |
| **E** | `HISTORICAL_DOCUMENTATION` | `docs/states/state-01..09/`, `docs/final/`, `docs/reports/`, `docs/plans/`, `docs/architecture/`, `docs/features/`, `docs/setup/`, `docs/research/`, `BAO_CAO_CONG_VIEC_DA_THUC_HIEN.md` | **KEEP** (riêng `BAO_CAO_CONG_VIEC_DA_THUC_HIEN.md` ở root đề xuất **ARCHIVE** hoặc **DELETE**; cập nhật `docs/INDEX.md`) |
| **F** | `REDUNDANT` | Legacy Streamlit (`frontend/{app.py,api_client.py,Dockerfile,requirements.txt,screens/*,.streamlit/*,components/README.md}`), root `requirements.txt`, `.vscode/{launch.json,tasks.json}`, `backend/.env.example`, `POST /api/revision`, `evaluation/scripts/run_ablation.py`, `frontend/web/package.json` (`highlight.js`), 4 file README scaffold lỗi thời (`document_processing`, `orchestration`, `generation/prompts`, `configs`) | **REVIEW / DELETE có điều kiện** (xem bảng chi tiết §2) |
| **G** | `DEAD_CODE` | `generate_docs_pdf.py`, `configs/generation.example.yaml`, `evaluation/scripts/run_redteam.py`, `evaluation/metrics/{answer_metrics.py,safety_metrics.py}`, `frontend/web/package.json` (`@radix-ui/react-tooltip`), `backend/app/safety/*` *(có hook eval!)*, `GuardrailResult`, 9 hàm/prompt không caller trong `backend/app/`, `Settings.QDRANT_URL`, `scripts/state65/benchmark-synthetic.py` (hỏng do hardcode 8 bài) | **DELETE / REVIEW** (xem bảng chi tiết §2) |
| **H** | `GENERATED_JUNK` | **Tracked:** `TONG_QUAN_DU_AN_DSA_HYBRID_RAG.pdf`. **Untracked/Ignored trên disk local:** `data/runtime/pytest_all_tmp/` (123 files), `data/runtime/pytest_p0_tmp/`, `data/runtime/debug_chunks/`, `data/runtime/processed/smoke_50.jsonl`, `evaluation/results/k15/`, thư mục pytest tạm trong `.venv/*` (không đụng venv/worktree đang dùng), `pyrefly.toml` (giữ local excluded) | **DELETE** các file junk an toàn; **KEEP** `data/runtime/qdrant_local/`, `study_sessions.sqlite3`, `uploads/`, `accounts/`, model caches & volumes |
| **I** | `UNCERTAIN` | `get_loaded_quiz_embedder()` + `QUIZ_ENABLE_E5_DEDUP` (`request_flow.py:634`, đang là no-op ở runtime), `scripts/build_state7_autonomous_closure.py`, `data/corpus/run_pipeline.py`, `tests/smoke_{backend_integration,groq,reranker}.py`, `backup/poc-before-rebase` branch | **REVIEW** cùng Project Owner trước khi động vào |

---

## 2. Danh Sách Chi Tiết Các Ứng Viên Cleanup (Có Bằng Chứng & Đánh Giá Rủi Ro)

### 2.1. Nhóm Rủi Ro THẤP — Đề Xuất Xóa Sạch Ngay Ở Phase 2 (Tier 1)

| # | Đường dẫn chính xác | Nhóm | Mục đích ban đầu | Lý do không còn cần thiết | Bằng chứng kiểm tra references | Dependency & Ảnh hưởng | Hành động | Rủi ro |
| :-: | :--- | :---: | :--- | :--- | :--- | :--- | :---: | :---: |
| 1 | `generate_docs_pdf.py` | `G` | Script Tuần 4–5 dùng ReportLab xuất 2 PDF báo cáo cá nhân | Hardcode đường dẫn máy cá nhân sai (`d:\Project_AI_agent_learnDSA\...`), cần `reportlab` không có trong bất kỳ `requirements*.txt` nào | `git grep generate_docs_pdf` = **0** tham chiếu code/test/CI/Docker | Không có phụ thuộc runtime hay test | **DELETE** | **Rất thấp** |
| 2 | `TONG_QUAN_DU_AN_DSA_HYBRID_RAG.pdf` | `H` | File PDF nhị phân (90,6 KB) xuất từ `generate_docs_pdf.py` ở Tuần 4–5 | Nội dung hoàn toàn lỗi thời (mô tả kiến trúc PoC/Tuần 4), làm rối thư mục gốc | Chỉ xuất hiện trong `generate_docs_pdf.py` và `BAO_CAO_CONG_VIEC_DA_THUC_HIEN.md` | 0 phụ thuộc code/test/docs Final | **DELETE** | **Rất thấp** |
| 3 | `BAO_CAO_CONG_VIEC_DA_THUC_HIEN.md` | `E` | Nhật ký tóm tắt công việc cá nhân Tuần 5 (lúc B1 mới viết xong) | Không phải tài liệu hệ thống Final; nằm ngay thư mục gốc gây nhiễu | Chỉ được ghi nhận ở `evaluation/manifests/file_inventory_and_cleanup.json:5` (`preserved_unrelated_root_reports`) | 0 phụ thuộc code/test (nếu muốn giữ kỷ niệm lịch sử, chuyển vào `docs/reports/` thay vì xóa) | **DELETE** *(hoặc ARCHIVE)* | **Rất thấp** |
| 4 | `configs/generation.example.yaml` | `G` | File YAML mẫu 5 dòng thảo luận ở Tuần 4 | Chính file ghi `# Not loaded by the current application.`; cấu hình generation đi qua `.env`/`core/config.py` | `git grep generation.example.yaml` = **0** tham chiếu code/test/CI | 0 phụ thuộc runtime hay test | **DELETE** | **Rất thấp** |
| 5 | `evaluation/scripts/run_redteam.py` | `G` | Placeholder rỗng 0 byte từ khung ban đầu | Rỗng hoàn toàn, chưa từng cài đặt | `git grep run_redteam` = **0** tham chiếu toàn repo | 0 phụ thuộc | **DELETE** | **Rất thấp** |
| 6 | `evaluation/metrics/answer_metrics.py` & `evaluation/metrics/safety_metrics.py` | `G` | 2 file stub 1 dòng `"Not implemented."` / `"Scaffold only"` | Chưa từng triển khai; đánh giá thật nằm ở `evaluation/state7_semantic/` & `state4/` | **0** Python import toàn repo (chỉ nhắc trong `evaluation/metrics/README.md`) | Cập nhật 2 dòng mô tả trong `evaluation/metrics/README.md` nếu xóa | **DELETE** | **Rất thấp** |
| 7 | `evaluation/scripts/run_ablation.py` | `F` | Wrapper 4 dòng chỉ gọi lại `run_benchmark.main()` | Trùng lặp trực tiếp với `evaluation/scripts/run_benchmark.py` | **0** code/test/CI refs (chỉ nhắc trong kế hoạch cũ `docs/plans/04_RETRIEVAL_EVALUATION_PLAN.md`) | 0 ảnh hưởng tới `run_benchmark.py` hay tests | **DELETE** | **Rất thấp** |
| 8 | `frontend/web/package.json`: `@radix-ui/react-tooltip` & `highlight.js` | `G` / `F` | Dependency UI/syntax từng thêm sẵn | `@radix-ui/react-tooltip`: **0** import toàn `frontend/web/`; `highlight.js`: **0** import trực tiếp (`rehype-highlight` tự kéo transitive + `index.css` tự style `.hljs`) | Quét toàn bộ `frontend/web/src/` và config Vite/Tailwind = **0** import | Giảm gọn `package.json`/`package-lock.json`; chạy `npm test && npm run build` để xác nhận | **DELETE** | **Thấp** |
| 9 | Dead Python helpers & prompts trong `backend/app/` (`rag_engine.build_answer`, `request_flow.build_citations`, `citations.filter_actual_citations`, `query_rewriter._needs_resolution`, `document_parser._inspect_image_dimensions`, `ocr_engine.is_ocr_available`, `text_cleaner.clean_text`, `dsa_prompts.{QUIZ_SYSTEM_PROMPT,REVISION_SYSTEM_PROMPT}`, `schemas/contracts.py:GuardrailResult`, `Settings.QDRANT_URL`) | `G` | Hàm/prompt/schema từ giai đoạn scaffold & chuyển đổi markdown → structured JSON | Không còn đường gọi nào từ API, CLI, scripts, evaluation hay tests | Grep toàn bộ repo (`backend/`, `tests/`, `evaluation/`, `scripts/`) = **0** caller (riêng `clean_text` & `is_ocr_available` chỉ re-export trong `document_processing/__init__.py`) | **0** ảnh hưởng runtime; xác nhận lại bằng full CI offline regression | **DELETE** | **Thấp** |
| 10 | 4 file README scaffold lỗi thời (`backend/app/document_processing/README.md`, `backend/app/orchestration/README.md`, `backend/app/generation/prompts/README.md`, `configs/README.md`) + 2 docstring `"scaffold; implementation is pending"` (`retrieval/__init__.py`, `generation/__init__.py`) | `F` | Mô tả khung trống Tuần 4 | Mâu thuẫn trực tiếp với code thực tế (ghi "chưa triển khai", "YAML chưa được load") | 0 tham chiếu code/test | Cập nhật ngắn gọn phản ánh đúng runtime Final (hoặc xóa các README stub thừa) | **REVIEW / UPDATE** | **Rất thấp** |
| 11 | **Local disk ignored junk:** `data/runtime/pytest_all_tmp/` (123 files), `data/runtime/pytest_p0_tmp/` (2 files), `data/runtime/debug_chunks/` (1 file), `data/runtime/processed/smoke_50.jsonl`, `evaluation/results/k15/` (12 files), và các thư mục pytest temp cũ trong `.venv/` *(trừ worktrees & venv)* | `H` | Output tạm sinh ra từ các lần chạy `pytest --basetemp` và smoke test cũ | Tốn dung lượng và gây cảnh báo `Permission denied` / `Filename too long` khi chạy `git status --ignored` | Toàn bộ nằm trong `.gitignore`, không phải dữ liệu runtime hay benchmark được theo dõi | **Tuyệt đối KHÔNG chạm** `data/runtime/qdrant_local/`, `study_sessions.sqlite3`, `accounts/`, `uploads/`, Docker volumes, model cache | **DELETE (local only)** | **Rất thấp** |

### 2.2. Nhóm Cần Quyết Định Kiến Trúc Trước Khi Xử Lý (Tier 2 — REVIEW)

| # | Đường dẫn chính xác | Nhóm | Mục đích & Hiện trạng | Phụ thuộc phát hiện (Bằng chứng) | Phương án đề xuất | Rủi ro |
| :-: | :--- | :---: | :--- | :--- | :--- | :---: |
| 1 | `backend/app/safety/` (`__init__.py`, `guardrail.py`, `policies.py`, `README.md`) | `G` | Scaffold safety D2 rỗng (`0B` + 1 dòng stub); runtime safety thật nằm ở `abstention.py` + prompt rules + `is_prompt_injection` | **0** Python import runtime, **NHƯNG** `evaluation/stage04/generation_eval.py:297` gọi `(root / "backend/app/safety/guardrail.py").stat().st_size` | **KEEP** (để giữ bất biến script State 4) **HOẶC** chỉ xóa sau khi sửa dòng 297 trong `generation_eval.py` thành kiểm tra `.exists()` (nếu được phép sửa script State 4) | **Trung bình** |
| 2 | Legacy Streamlit UI (`frontend/app.py`, `frontend/api_client.py`, `frontend/screens/*`, `frontend/.streamlit/*`, `frontend/Dockerfile`, `frontend/requirements.txt`, `frontend/components/README.md`) + root `requirements.txt` | `F` | UI tham chiếu từ State 1–5; không hỗ trợ Auth, Coding Workspace, Learning Dashboard, OCR warnings mới hay Quiz 2 chế độ | Bị ràng buộc bởi `docker-compose.yml:169-186` (`profiles: [legacy]`), `requirements.txt:9`, `requirements-test.txt:6`, và **4 file pytest** (`test_document_lifecycle.py`, `test_study_quality_api.py`, `test_generation_fixes.py`, `test_phase1_runtime_config.py`) | **Option A (An toàn nhất — Khuyến nghị cho Defense):** **KEEP** nguyên profile `legacy` để 0 vỡ test cũ, chỉ cập nhật `.vscode/{launch,tasks}.json` sang `frontend/web` Vite. **Option B (Cắt sạch):** Xóa Streamlit + bỏ profile `legacy` + gỡ `streamlit` khỏi `requirements-test.txt` + bỏ/tách 4 test `AppTest` | **Cao** nếu xóa vội |
| 3 | `POST /api/revision` (`backend/app/api/routes/revision.py:12`) | `F` | Alias deprecated của `POST /api/roadmap` | 0 caller trong repo (chỉ khai báo trong `revision.py:12` và `observability.py:21`) | **KEEP** (giữ tương thích API) hoặc **DELETE** (xóa 1 dòng decorator + sửa `observability.py`) nếu PO xác nhận không còn client cũ | **Thấp** |
| 4 | `scripts/state65/benchmark-synthetic.py` | `G` | Script benchmark Judge0 synthetic từ State 6.5.7 | Hardcode `if len(profiles) != 8` (hỏng từ State 8.3 khi `golden.json` lên 18 bài); 0 code/test refs | **REVIEW:** Sửa 1 dòng hỗ trợ `>= 8` bài **HOẶC** **DELETE** vì đã thay bằng live acceptance matrix 18 bài | **Thấp** |
| 5 | `backend/app/orchestration/request_flow.py:634` (`get_loaded_quiz_embedder()` & `QUIZ_ENABLE_E5_DEDUP`) | `I` | Dự định tái sử dụng E5 embedder đã load để khử trùng lặp ngữ nghĩa câu hỏi Quiz | Tìm `engine._embedder`/`engine.embedder` (không tồn tại trên `RetrievalEngine`), nên luôn trả `None` ở runtime | **REVIEW:** Giữ nguyên để không đổi hành vi runtime đã nghiệm thu State 8.4, hoặc mở 1 bugfix nhỏ có test riêng ở Phase 2 | **Trung bình** |
| 6 | `.vscode/launch.json` & `.vscode/tasks.json` | `F` | Cấu hình chạy debug VS Code (tracked trong Git) | Đang cấu hình chạy Streamlit (`frontend/app.py`) thay vì React Vite (`frontend/web`) | **UPDATE** sang FastAPI + React Vite (`npm run dev`), hoặc **DELETE** khỏi Git nếu không dùng chung | **Thấp** |
| 7 | `.env.example` & `backend/.env.example` | `F` / `B` | Template biến môi trường | `.env.example` còn giá trị OCR cũ (`20/30/90` thay vì `100/200/300`) và thiếu `QUIZ_*`; `backend/.env.example` lỗi thời nhiều mục | **UPDATE** `.env.example` đồng bộ 100% `core/config.py`; thu gọn/đồng bộ `backend/.env.example` | **Thấp** |
| 8 | `scripts/build_state7_autonomous_closure.py`, `data/corpus/run_pipeline.py`, `tests/smoke_{backend_integration,groq,reranker}.py` | `I` / `D` | Script dựng dữ liệu/đánh giá một lần & smoke test thủ công | 0 tham chiếu tự động trong CI, nhưng là bằng chứng tái lập lịch sử Tuần 5 & State 7 | **KEEP** (để bảo toàn khả năng tái lập học thuật) | **Thấp** |

---

## 3. Kiểm Toán Git Toàn Diện & Kế Hoạch Dọn Branch / Worktree

### 3.1. Trạng Thái Hiện Tại (`2026-12-16`)
- **`main` vs `origin/main`:** Khớp nhau hoàn toàn tại `8ac984b77a721a76c79bee3761b59b30e6624673` (*Merge `feat/state-8-4-quiz-improvement`*).
- **Trạng thái State 9 + Judge0 hotfix:** Đang nằm trên branch **`feat/state-9-final-product-polish`** (`origin/feat/state-9-final-product-polish` @ `e96f6bf03788dc8401807bce24e33cfffb3ab63b`, gồm 2 commit chưa merge vào `main`: `bcffef7` State 9 OCR+UI/UX và `e96f6bf` Judge0 lifecycle fix, CI **SUCCESS**).
- **Working tree & Secrets scan:**
  - `git status --short`: sạch (trước khi tạo 3 báo cáo Phase 1 trong `docs/final/`).
  - **0 secrets thật bị track** trong Git (`.env`, `backend/.env` bị ignore; `.vscode/settings.json` và `pyrefly.toml` nằm trong `.git/info/exclude`).
  - **1 file nhị phân generated bị track nhầm ở root:** `TONG_QUAN_DU_AN_DSA_HYBRID_RAG.pdf` (xem mục 2.1 #2).
  - **Nhận xét `.gitignore`:** Đã bao phủ tốt `__pycache__/`, `.pytest_cache/`, `.venv/`, `.env*`, `data/runtime/**/*`, `evaluation/results/**/*`, `*.log`. Ở Phase 2 có thể cân nhắc bổ sung `artifacts/` (hiện chưa có trong `.gitignore` dù `CLEANUP_MANIFEST.md` ghi giữ local untracked) và `.github/workflows/ci-offline-regression.yml` bỏ tên branch cũ `integration/state-6-final`.

### 3.2. Kiểm Toán Tags (BẮT BUỘC GIỮ NGUYÊN 5/5)
1. `academic-final-v1` (`988ef58`) — Official Academic Final v1
2. `defense-final-v1` — Defense Final v1
3. `academic-rc-v1` (`f1e6468`) — Academic Baseline Release Candidate
4. `state-4-evaluation-closed-v1` (`b37e13c`) — State 4 Frozen Evaluation Closure
5. `state-1-5-unified-baseline-v1` (`c771b9c`) — Unified Baseline States 1–5

### 3.3. Danh Sách Local / Remote Branches Đề Xuất Dọn (An Toàn 100%)

| Nhóm Branch | Danh sách chính xác | Tình trạng merge vào `main` | Hành động đề xuất (Phase 2) |
|---|---|---|---|
| **Active chưa merge** (1 local + 1 remote) | `feat/state-9-final-product-polish`, `origin/feat/state-9-final-product-polish` (`e96f6bf`) | **CHƯA MERGE** (2 commits ahead) | **MERGE vào `main`** sau khi PO duyệt State 9 & Cleanup Phase 2, rồi mới xóa branch |
| **17 Local branches đã merge hoàn toàn vào `main`** | `backup/state-6-before-pr23-a8e9f4c`, `chore/qdrant-config`, `docs/parallel-workstream-plans`, `feat/generation-fixes`, `feat/mvp-v2-study-workspace`, `feat/retrieval-eval-k15`, `feat/retrieval-fixes`, `feat/retrieval-implementation`, `feat/state-6-authentication`, `feat/state-6-coding-practice` *(đang gắn worktree)*, `feat/state-6-coding-workspace` *(đang gắn worktree)*, `feat/state-8-1-ocr-integration`, `feat/state-8-2-conversational-rag`, `feat/state-8-4-quiz-improvement`, `feat/study-quality-improvements`, `fix/quiz-mvp`, `fix/state-2-backend` | **ĐÃ MERGE 100%** (`git branch --merged main`) | **DELETE AN TOÀN** bằng `git branch -d` *(sau khi gỡ 2 worktree tương ứng trước)* |
| **3 Remote branches đã merge hoàn toàn vào `main`** | `origin/feat/state-8-1-ocr-integration` (`11c5c74`), `origin/feat/state-8-2-conversational-rag` (`30024be`), `origin/feat/state-8-4-quiz-improvement` (`272f440`) | **ĐÃ MERGE 100%** (`git branch -r --merged main`) | **DELETE AN TOÀN** bằng `git push origin --delete <branch>` |
| **1 Local branch lịch sử CHƯA merge** | `backup/poc-before-rebase` (`63a971c`: *"feat: add Streamlit chat and PDF upload for PoC"*, 9 files từ Tuần 4) | **KHÔNG nằm trong `main`** | **REVIEW / KEEP** (hoặc gắn tag archive trước khi xóa nếu PO muốn giữ lịch sử PoC gốc — **tuyệt đối không tự ý `git branch -D`** khi chưa có lệnh) |

### 3.4. Kiểm Toán Extra Worktrees (3 worktrees trong `.venv/`) & Stashes (3 stashes)

| Tài nguyên Git | Đường dẫn / Ref | Commit & Ancestry | Trạng thái working tree | Hành động đề xuất |
|---|---|---|---|---|
| Worktree 1 | `.venv/state-6-coding-practice` | `03a5c5b` (`feat/state-6-coding-practice`, **đã merge `main`**) | **1 file modified:** `frontend/web/public/mockServiceWorker.js` (chỉ lệch CRLF/build cũ) | Kiểm tra diff `mockServiceWorker.js` rồi `git worktree remove` trước khi xóa branch |
| Worktree 2 | `.venv/state-6-coding-workspace` | `0f34b16` (`feat/state-6-coding-workspace`, **đã merge `main`**) | Sạch | **REMOVE AN TOÀN** (`git worktree remove`) |
| Worktree 3 | `.venv/state2-baseline-clean` | `0a0eefa` (detached HEAD, **ancestor của `main`**) | Sạch | **REMOVE AN TOÀN** (`git worktree remove`) — đồng thời tránh IDE nhận nhầm branch |
| `stash@{0}` | `feat/retrieval-eval-k15` (5 files `evaluation/`) | WIP cũ trước MVP V2 | Đã được thay thế bởi State 3–4 | **REVIEW** (`git stash show -p`) trước khi drop |
| `stash@{1}` | `feat/retrieval-implementation` (`frontend/app.py`, `upload_ui.py`) | WIP Streamlit cũ | Đã lạc hậu hoàn toàn | **REVIEW** rồi drop |
| `stash@{2}` | `main` (`074865e`, `README.md`) | WIP README cũ | Đã lạc hậu (sẽ viết Final README mới) | **REVIEW** rồi drop |

---

## 4. Thứ Tự Thực Thi Đề Xuất Cho Phase 2 (Sau Khi Được Duyệt)

1. **Bước 1 — Chốt quyết định PO cho các mục Tier 2 (REVIEW):**
   - Giữ hay xóa Legacy Streamlit UI (`Option A` vs `Option B`).
   - Giữ hay xóa `backend/app/safety/` (và `generation_eval.py:297`), `POST /api/revision`, `scripts/state65/benchmark-synthetic.py`, `backup/poc-before-rebase`.
   - Có sửa hay giữ nguyên `get_loaded_quiz_embedder()` (`QUIZ_ENABLE_E5_DEDUP`).
2. **Bước 2 — Thực thi Cleanup Tier 1 (+ các mục Tier 2 đã duyệt) trên nhánh `feat/state-9-final-product-polish`:**
   - Xóa file rác/dead code đã duyệt, cập nhật `.env.example`, `.vscode/{launch,tasks}.json`, `docs/INDEX.md` và 4 README stub.
   - Dọn các thư mục pytest temp ignored trên disk local (không đụng `qdrant_local/`, PostgreSQL, `uploads/`, `accounts/`, volumes).
3. **Bước 3 — Viết Final `README.md`** dựa trên [FINAL_README_FACTSHEET.md](FINAL_README_FACTSHEET.md).
4. **Bước 4 — Chạy Full Regression & CI Gate:**
   - Backend offline regression + `pip check` + Frontend `npm run lint`, `npm test`, `npm run build` + `docker compose config --quiet`.
5. **Bước 5 — Merge vào `main`, Push & Dọn Git Branches/Worktrees:**
   - Merge an toàn `feat/state-9-final-product-polish` vào `main`, xác minh GitHub Actions CI **SUCCESS** trên `main`.
   - Gỡ 3 extra worktrees đã xác nhận sạch, xóa 17 local branches + 3 remote branches đã merge (+ branch State 9 sau khi merge), giữ nguyên toàn bộ 5 academic tags.
