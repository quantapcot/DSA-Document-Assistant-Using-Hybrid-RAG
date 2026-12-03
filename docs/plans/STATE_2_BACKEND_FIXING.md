# STATE 2 — BACKEND FIXING

## Đặc tả nhiệm vụ, kế hoạch sửa lỗi và tiêu chuẩn nghiệm thu

**Dự án:** DSA Document Assistant Using Hybrid RAG  
**Ngày lập:** 29/11/2026  
**Phiên bản đặc tả:** 1.0 — đề xuất giao việc và nghiệm thu  
**Nhân sự:** 01 Backend Developer; 01 QA Lead độc lập kiểm tra (không tính vào nhân sự thực hiện State 2)  
**Trạng thái theo Roadmap:** Chưa nghiệm thu — 0/6 đầu công việc  
**Phụ thuộc:** State 1 — Evaluation hoàn thành quy trình đánh giá  
**Bàn giao tiếp theo:** State 3 — RAG Optimization

> **Nhiệm vụ cốt lõi:** Sửa các lỗi khiến sản phẩm không khai thác được năng lực của RAG đã đo ở State 1. Không thay đổi phương pháp nghiên cứu hay phát triển tính năng mới. Chỉ chuyển State khi có bằng chứng kiểm thử độc lập.
>
> **Phạm vi kiểm tra của tài liệu:** Đã truy cập GitHub, kiểm kê toàn bộ cây repository (481 file, 565 mục gồm cả thư mục), đối chiếu cây của `main` với `feat/final-readiness`, rà soát các báo cáo Evaluation, cấu hình, hợp đồng dữ liệu, luồng mã nguồn và test liên quan trực tiếp đến State 2. Đây là rà soát tĩnh theo phạm vi trọng yếu, **không phải đã đọc từng dòng của tất cả 481 file**, không chạy được backend/pytest/Groq hay xác minh dữ liệu runtime trên máy nhóm trong phiên lập tài liệu. Các ngưỡng nghiệm thu mới là đề xuất cần được QA Lead duyệt trước khi thực hiện; chưa phải kết quả đạt được.

---

## 1. Tóm tắt giao nhiệm vụ

| ID | Đầu công việc theo Roadmap | Ưu tiên | Phụ thuộc thực hiện |
|---|---|---|---|
| S2.1 | Sửa Intent Router — 82,5% từ chối sai | P0 | Baseline đã khóa |
| S2.2 | Sửa Chat Retrieval và cơ chế Abstention | P0 | S2.1 (kiểm thử phối hợp) |
| S2.3 | Sửa LLM Client — `truncated_json` | P0 | Baseline đã khóa |
| S2.4 | Sửa Quiz — Rate Limit, Token Budget, Topic Validation | P0 | S2.3 |
| S2.5 | Sửa Study Roadmap — lỗi Catalog Filtering | P0 | S2.3 khi sinh JSON |
| S2.6 | Xử lý 4 lỗi timing trong Windows Test | P1, bắt buộc nghiệm thu | Có thể tái hiện sớm; kiểm tra lại sau S2.3–S2.5 |

P0: lỗi chặn tính năng chính; P1: lỗi độ tin cậy và khả năng kiểm thử. Tất cả sáu mục đều bắt buộc, không có mục optional. Các bước chuẩn bị, regression và bàn giao là điều kiện hoàn thành của sáu mục, không làm tăng số đầu việc Roadmap.

**Trình tự khuyến nghị:** khóa baseline → S2.6 (tái hiện, xác lập clock-test) → S2.3 → S2.1 → S2.2 → S2.4 → S2.5 → S2.6 (kiểm tra cuối) → regression + QA → State 3. Một người chịu trách nhiệm xuyên suốt để tránh sửa chồng các module dùng chung.

```mermaid
flowchart LR
    E[State 1 - Evaluation] --> B[Khoá baseline]
    B --> L[S2.3 LLM Client]
    B --> T[S2.6 Tái hiện timing]
    L --> I[S2.1 Intent Router]
    I --> C[S2.2 Chat Retrieval]
    C --> Q[S2.4 Quiz]
    Q --> R[S2.5 Roadmap]
    R --> G[Regression + QA Gate]
    T --> G
    G -->|PASS| S[State 3 - RAG Optimization]
    G -->|FAIL| F[Sửa mục chưa đạt]
    F --> G
```

Sơ đồ là thứ tự đề xuất cho một người thực hiện, không hàm ý các mục có thể phát triển song song độc lập tuyệt đối.

## 2. Hiện trạng dự án được đối chiếu từ GitHub

### 2.1. Mốc mã nguồn

- Repository: [quantapcot/DSA-Document-Assistant-Using-Hybrid-RAG](https://github.com/quantapcot/DSA-Document-Assistant-Using-Hybrid-RAG).
- `main`: [`108118aad9e74e4b0746a85bdbabb1f24a0dff04`](https://github.com/quantapcot/DSA-Document-Assistant-Using-Hybrid-RAG/tree/108118aad9e74e4b0746a85bdbabb1f24a0dff04).
- `feat/final-readiness`: [`f200defbc55c59b9e2696d956fe5a566e097cbfc`](https://github.com/quantapcot/DSA-Document-Assistant-Using-Hybrid-RAG/tree/f200defbc55c59b9e2696d956fe5a566e097cbfc).
- Đối chiếu API cây Git recursive tại hai commit: đều có 481 blob; toàn bộ đường dẫn và blob SHA trùng nhau. Commit khác nhau nhưng nội dung file theo cây giống nhau tại thời điểm tra cứu. Vì vậy đề xuất lấy `main` ở SHA nêu trên làm baseline State 2. Không giả định mọi nhánh cũ đều đã merge hoặc còn cần merge.
- API GitHub trả về 17 nhánh, gồm các nhánh triển khai retrieval, generation, MVP V2, quiz, study quality, final readiness và các kế hoạch workstream. Không cherry-pick hàng loạt từ nhánh cũ: phải xem diff nếu cần lấy lại sửa đổi.

**Lưu ý tài liệu cũ:** `docs/architecture.md` còn mô tả FastAPI ở mức skeleton/mock. Điều này không còn phản ánh đúng code hiện tại: `backend/app/main.py` đã đăng ký health, chat, quiz, revision, upload, documents, sessions; `README.md` và `docs/data_contracts.md` mô tả MVP V2 thực tế. Ưu tiên source code và hợp đồng hiện hành thay vì dựa vào mô tả tuần đầu.

### 2.2. Kiến trúc và chức năng hiện có

| Tầng | Hiện trạng / điểm tích hợp |
|---|---|
| Frontend | Streamlit, các màn hình upload, chat, quiz, revision/roadmap; gọi API qua `frontend/api_client.py`. Không làm lại giao diện trong State 2. |
| API | FastAPI; `/api/chat`, `/api/quiz`, `/api/roadmap`, alias `/api/revision` deprecated; upload, quản lý tài liệu, phiên tạm; `/health`, `/ready`. |
| Session & workspace | Phiên an danh, token Bearer, workspace/corpus, TTL mặc định 8 giờ; dọn dữ liệu hết hạn mỗi 300 giây. Không phải hệ thống tài khoản đăng nhập State 6. |
| Ingestion | Parser PDF/DOCX, làm sạch, chunking, metadata, indexing. Có xuất debug chunk qua `EXPORT_DEBUG_CHUNKS=true`. |
| Retrieval | Qdrant, BM25, dense MiniLM, RRF, BGE reranker; lọc theo workspace/corpus. `configs/retrieval.mvp.yaml`: candidate pool 10, final top-k 5, RRF k=60, reranker max length 512, Qdrant local. |
| Chat | Query plan → retrieval nhiều truy vấn có giới hạn → kiểm tra anchor/score → pack evidence → LLM hoặc extractive/abstention. |
| Quiz | Lọc evidence theo topic → draft → kiểm tra đáp án → review giải thích → refill slot thiếu → chỉ trả câu đã kiểm chứng. |
| Study Roadmap | Đọc inventory trong scope → lọc topic → build curriculum → dependencies/order → draft/review theo batch → trả items và citation. |
| LLM | Groq qua OpenAI-compatible SDK; mặc định `openai/gpt-oss-120b`; deadline và retry cấp ứng dụng. |
| Evaluation | 5 báo cáo, 10 biểu đồ hợp nhất, 34 biểu đồ gốc, datasets, manifests, kết quả controlled và live HTTP. |

```mermaid
flowchart TD
    UI[Streamlit] --> API[FastAPI + session scope + deadline]
    API --> CH[Chat: plan / retrieve / anchors]
    API --> QZ[Quiz: retrieve / topic filter]
    API --> RM[Roadmap: inventory / catalog filter]
    CH --> DB[Qdrant + hybrid retrieval]
    QZ --> DB
    RM --> DB
    CH --> GEN[Grounded generation / fallback]
    QZ --> VER[Draft / verify / review]
    RM --> PL[Curriculum / prerequisites / review]
    GEN --> LLM[Groq LLM client]
    VER --> LLM
    PL --> LLM
    API --> ING[Upload / ingestion / indexing]
    ING --> DB
```

### 2.3. State 1 đã hoàn thành điều gì?

Theo `evaluation/README.md` và năm báo cáo tại commit baseline:

- Corpus đánh giá: 54 tài liệu, 1.733 trang; Profile A recursive 6.366 chunks; Profile B adaptive 13.390 chunks. 40 câu hỏi (24 VI, 16 EN), 91 Knowledge Units, 107 bằng chứng nguồn, 9.068 nhãn ground truth.
- Tám tổ hợp A1–A4/B1–B4 và 9 mốc K đã được đánh giá. A4 có `nDCG@5 = 0,7053`, `Evidence Recall@15 = 0,9083`, `Complete Evidence@15 = 80%`.
- Controlled A4 Correctness = 0,9250; NO_RAG = 0,9688. Không kết luận A4 thắng mọi thước đo. Khuyến nghị pool 30 và context 2.048 tokens chỉ mang tính thăm dò. HTTP baseline chưa hỗ trợ context budget 2.048 hoặc top-k >5.
- Live Groq/HTTP AC-04: 166 yêu cầu HTTP/API theo cách đếm của báo cáo; 90 lệnh gọi provider, 84 thành công, 6 lỗi 429; 117.091 tokens. Các gate đánh giá PASS nghĩa là **đã hoàn thành đo lường**, không đồng nghĩa chức năng PASS.
- Ground truth vẫn `human_validated=false`, `human_approval_status=DRAFT`; chưa có held-out độc lập. State 4 xử lý thẩm định và đánh giá chính thức sau tối ưu.
- Báo cáo kết luận sản phẩm **NOT PRODUCTION-READY**.

### 2.4. Baseline lỗi phải khắc phục

| Chỉ số / lỗi | Baseline đã công bố | Nguồn |
|---|---|---|
| Chat Config A (pool 10) | 40/40 HTTP 200; 33/40 abstained sai; 4/40 live LLM; 3/40 extractive; Correctness 0,1000 | E04 §5.4, §8 |
| Chat Config B (pool 30) | 40/40 HTTP 200; 33/40 abstained sai; 4/40 live LLM; 3/40 extractive; Correctness 0,0938 | E04 §5.4, §8 |
| Plain-text truncation | Config B Q018, `finish_reason=length`, fallback extractive, error `truncated_json` | Dữ liệu HTTP Config B, E04 §8 |
| Quiz | 8/8 HTTP 200 chuẩn hóa; 5/8 có output, tổng 15 câu; chỉ 1/8 đủ 5/5 sạch lỗi; 3/8 rate limit, 6 lượt provider 429 | E04 §5.4, raw quiz CSV/JSONL |
| Quiz topic | QZ_03 gốc có dấu phẩy trả 422; bản chuẩn hóa vẫn abstained | `http_quiz.jsonl` |
| Roadmap | 4/4 HTTP 200 nhưng 0/4 có items; mỗi ca đọc inventory một lần và không gọi Groq | `http_roadmap.jsonl` |
| Robustness | OOD 4/4, unanswerable 4/4 xử lý đúng; paraphrase 0/3, typo 0/3, distractor 0/3 xử lý đúng | `robustness_summary_live.csv` |
| Edge cases | 9/9 PASS (health, ready, empty, invalid input, client timeout, server 504) | `edge_cases_summary.csv` |
| Windows tests | 4 lỗi timing trong `tests/unit/test_llm_reliability.py`; báo cáo không liệt kê chính xác 4 node ID | E01 §6, E04 §6, E05 §6 |

**Đánh giá:** Nút thắt đã có bằng chứng nằm ở tầng orchestration/generation và chức năng học tập. Không thể suy ra rằng toàn bộ phương pháp retrieval/chunking hoàn hảo hoặc toàn bộ lỗi do Backend. Nghiệm thu State 2 phải chứng minh chức năng được sửa trên cấu hình đã khóa, không đánh đồng với chất lượng RAG tối ưu ở State 3–4.

---

## 3. Chuẩn bị trước khi sửa (bắt buộc, không tính thêm đầu việc)

### 3.1. Clone và khóa baseline trên Windows (PowerShell)

```powershell
Set-Location D:\
git clone https://github.com/quantapcot/DSA-Document-Assistant-Using-Hybrid-RAG.git
Set-Location DSA-Document-Assistant-Using-Hybrid-RAG
git fetch --all --prune
git status --short
git log -1 --oneline origin/main
git show --no-patch --oneline 108118aad9e74e4b0746a85bdbabb1f24a0dff04
# Nếu main đã tiến lên, QA quyết định SHA mới hay giữ baseline sau khi xem diff.
git switch -c fix/state-2-backend 108118aad9e74e4b0746a85bdbabb1f24a0dff04
```

Nếu đã clone, bỏ qua lệnh `git clone`; bảo đảm working tree sạch trước khi chuyển nhánh. Tên branch là đề xuất, kiểm tra chưa tồn tại. Không reset/force-push nhánh của thành viên khác.

```powershell
py -3.11 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe -m pip install pytest -r evaluation/requirements.txt
.\.venv\Scripts\python.exe -m pip check
if (-not (Test-Path backend/.env)) {
    Copy-Item backend/.env.example backend/.env
}
```

Điền key Groq hợp lệ trên máy thực hiện (không gửi key lên GitHub/log/báo cáo). Chạy backend và UI ở hai terminal riêng theo README. Không cần UI để kiểm tra API.

```powershell
.\.venv\Scripts\python.exe -m uvicorn app.main:app --app-dir backend --host 127.0.0.1 --port 8000
```

Terminal kiểm thử khác:

```powershell
Invoke-RestMethod http://127.0.0.1:8000/health
Invoke-RestMethod http://127.0.0.1:8000/ready
.\.venv\Scripts\python.exe -m pytest tests/unit/test_llm_reliability.py -vv --tb=short
.\.venv\Scripts\python.exe -m pytest -q
```

Các lệnh dựa trên README và tên test đã kiểm tra trong GitHub, chưa thực thi trong phiên lập đặc tả. Có thể cần cài CUDA/torch/model đúng môi trường nhóm; ghi phiên bản thực tế, không thay package tùy tiện để che lỗi.

### 3.2. Chốt baseline và môi trường đánh giá

- Ghi SHA, Python, OS, dependency versions, model, device, cấu hình retrieval, timeout, session scope, đường dẫn index và checksum của corpus/index/dataset. Chạy `git status`, lưu logs trước khi sửa.
- Lưu 5 báo cáo/10 biểu đồ cũ bất biến. Không sửa ground truth, dữ liệu baseline, manifests hay file kết quả để đạt chỉ tiêu.
- Dùng bản sao Qdrant eval như quy trình AC-04: không ghi đè `data/runtime/qdrant_eval/`, không lẫn `qdrant_local` hoặc dữ liệu phiên thật. Báo cáo gốc dùng `data/runtime/ac04_eval_runtime/qdrant_eval_copy`; các file runtime có thể không đi cùng clone, cần lấy bản sao từ người làm Evaluation hoặc tái tạo theo manifest.
- Đọc `evaluation/README.md`, `evaluation/scripts/run_ac04_completion.py`, `evaluation/ac04_completion/{server_runner,http_experiments,judging}.py`; xem CLI `--help` trước khi chạy. Chỉ chạy chế độ/đường dẫn output mới, tránh ghi đè kết quả State 1; kiểm tra yêu cầu tiền xử lý và API quota.
- Chạy lại fixture/mocked tests trước; thực hiện smoke live nhỏ để kiểm tra key/model; phân biệt lỗi provider hiện tại với lỗi phần mềm.
- Tạo bảng tái hiện sáu mục với case ID, request đã ẩn bí mật, expected/actual, mode/error, file và giả thuyết. Nếu baseline không tái hiện: ghi rõ điều kiện khác biệt, vẫn thêm regression cho hành vi cũ và cần QA xác nhận.

---

## 4. Đặc tả chi tiết sáu đầu công việc

### S2.1 — Sửa Intent Router — 82,5% từ chối sai

**Mục tiêu:** Nhận diện chủ đề, ý định và đối tượng cần truy xuất từ câu hỏi DSA tự nhiên, dài, song ngữ hoặc có nhiều khái niệm. Không biến router thành cơ chế chấp nhận mọi câu hỏi.

**Căn cứ và vị trí:**

- `backend/app/orchestration/intent_router.py` (L60–164): `match_text`, `_target`, `_natural_target`, `_comparison`, `plan_chat_query`. `_target` chỉ nhận alias khớp chính xác, `_natural_target` bổ sung khớp tiền tố; ngoài ra có thể giữ cả cụm dài làm alias. Đây là cơ chế dễ làm mất anchor khi cụm dài không xuất hiện nguyên văn trong chunk.
- `backend/app/orchestration/request_flow.py` (L70–89) truyền `plan_chat_query(query)` cho `retrieve_chat_evidence`; router không tự mình trả 82,5% từ chối. S2.1 và S2.2 cùng chịu trách nhiệm lỗi end-to-end.
- Mẫu baseline Config B: Q001 (Dynamic Array diễn đạt dài bằng VI), Q004 (so sánh danh sách liên kết EN), Q006 (Deque) bị abstained. Q002 có LLM output là ca đối chứng không được làm hỏng.

**Yêu cầu triển khai:**

1. Trích xuất khái niệm DSA thực chất thay vì dùng nguyên cả câu làm tên/alias; chuẩn hóa Unicode, dấu tiếng Việt, ký tự nối, viết tắt và song ngữ; giữ câu hỏi gốc cho semantic search.
2. Tách intent (giải thích, định nghĩa, so sánh, độ phức tạp, tổng quan, trường hợp ứng dụng) và đối tượng/phạm vi; không nhầm từ nối hay ràng buộc vào khái niệm.
3. Hỗ trợ thuật ngữ phổ biến từ corpus và biến thể thực tế; alias phải có căn cứ, không hardcode câu hỏi/ID benchmark. Dùng truy vấn thay thế có giới hạn cho ý định mơ hồ; xử lý rõ đối tượng chưa tìm được.
4. Giữ `ChatQueryPlan`/`SearchTarget` tương thích hoặc mô tả migration nếu thật sự cần. Bảo toàn `MAX_CHAT_RETRIEVALS=4` trong State 2 trừ khi QA phê duyệt sửa lỗi có căn cứ; không tăng số lần tìm kiếm vô hạn.
5. Bổ sung unit tests cho VI/EN, câu dài, so sánh nhiều đối tượng, acronym, typo, từ ngoài phạm vi; kiểm tra mục tiêu được chọn thay vì chỉ so sánh chuỗi câu trả lời.

**Test hiện có:** `tests/unit/test_chat_retrieval.py`, `tests/integration/test_chat_retrieval_api.py` (intent/targets, bilingual graph, search bound, partial comparison).

**Nghiệm thu:** Các ca router đã tái hiện có expected target/intent và test PASS; không regression các ca hiện có; cùng S2.2 đạt ngưỡng false abstention trong mục 5. Không nghiệm thu chỉ vì log cho thấy tìm thấy topic.

**Bàn giao:** Diff router, bảng query → intent/target trước–sau, test mới và log có thể tái lập.

### S2.2 — Sửa Chat Retrieval và cơ chế Abstention

**Mục tiêu:** Evidence phù hợp phải đi tới tầng generation; từ chối đúng khi thiếu căn cứ. Nếu chỉ có bằng chứng cho một phần, trả lời phần đó và báo phần thiếu. Không đánh đổi false rejection lấy câu trả lời bịa đặt.

**Căn cứ và vị trí:**

- `backend/app/orchestration/chat_retrieval.py` L36–162: `_contains`, `_matches_body`, `_anchors`, `_confirmed`, `_pack`, `retrieve_chat_evidence`. `_anchors` loại chunk thiếu alias nguyên cụm/điều kiện graph/complexity; `_confirmed` chỉ xét sau anchor. `best_score` cao không giúp passage bị loại tại anchor. `off_topic` xuất hiện nếu có hits nhưng không có anchor; `weak_evidence` nếu có anchor nhưng không đủ điều kiện; `no_results` nếu không có hits.
- `backend/app/generation/abstention.py` có ngưỡng riêng theo method (hybrid_rerank 0,25; hybrid_rrf 0,015; dense 0,40; bm25 5,0). Không áp cùng một ngưỡng cho mọi score, không coi điểm là xác suất đúng.
- `backend/app/generation/rag_engine.py` L93–144: nếu coverage không có evidence thì abstain; nếu model không trả hoặc citation thiếu thì fallback extractive; lưu `generation_error`. `build_chat_response` và `citations.py` có giới hạn `MAX_EVIDENCES` hiện tại là 5 theo E04.
- `backend/app/api/routes/chat.py`, `request_flow.py`, `schemas/contracts.py`: luồng API, scope và deadline.

**Yêu cầu triển khai:**

1. Instrument theo từng bước: số hits ban đầu, số hits đúng scope, lý do bị loại (anchor, metadata, score, duplicate), số passage cuối, đối tượng được bao phủ, mode/error. Không ghi raw tài liệu hoặc token bí mật mặc định.
2. Làm mềm điều kiện anchor một cách có kiểm chứng: hỗ trợ biến thể ngữ nghĩa, alias, các đoạn định nghĩa/thao tác/độ phức tạp và bằng chứng không chứa nguyên cụm dài. Không bypass scope/nguồn hoặc chỉ dùng high score để chấp nhận.
3. Phân biệt rỗng workspace, no results, off topic, weak evidence, partial coverage, provider failure. Không gắn nhãn off_topic cho lỗi hệ thống. Không trả lời tự do không nguồn khi nhiệm vụ yêu cầu grounded.
4. Bảo toàn citation 1-based khớp evidence thực tế; so sánh nhiều khái niệm cần nguồn tương ứng, không dùng một đoạn mơ hồ để suy diễn cả hai. Giữ fallback có dẫn nguồn và mode đúng.
5. Xác minh không truy xuất ngoài workspace/corpus, không đưa chunk đã xóa; giữ các điều kiện phiên tạm, guardrail và giới hạn deadline. Phân biệt truy vấn chứa hướng dẫn không liên quan với câu hỏi có ích cần trả lời trong phạm vi tài liệu.
6. Không thay embedding, BM25/RRF/reranker, chunk size/overlap hoặc mặc định pool/top-k để nâng metric. Chạy cùng pool 10 và pool 30 như baseline để cô lập tác động; nếu phát hiện lỗi implementation của retrieval, ghi diff và yêu cầu QA duyệt sửa tối thiểu, thông báo State 3.

**Test hiện có:** `tests/unit/test_chat_retrieval.py`, `tests/unit/test_generation_fixes.py`, `tests/integration/test_chat_retrieval_api.py`, `tests/integration/test_study_sessions.py`, `tests/integration/test_document_lifecycle.py`.

**Nghiệm thu:** Cùng S2.1 đạt gate ở mục 5; 100% case thiếu bằng chứng/empty trong bộ regression trả đúng trạng thái; không mất citation, không rò scope; đánh giá cả ca paraphrase/typo/distractor và partial comparison. Không tính extractive là live LLM success.

**Bàn giao:** Bảng trace theo query, test positive/negative, before–after cho hai cấu hình HTTP, giải thích các ca còn từ chối có căn cứ.

### S2.3 — Sửa LLM Client — `truncated_json`

**Mục tiêu:** Phân biệt phản hồi văn bản bị cắt với JSON bị cắt, lỗi schema, lỗi quota/rate limit và timeout; đảm bảo các chức năng đều xử lý đúng lỗi provider.

**Căn cứ và vị trí:**

- `backend/app/generation/llm_client.py` L33–49: `_call_groq` ném `LLMError("truncated_json")` khi `finish_reason == "length"` bất kể `response_format`. Chat gọi `generate_answer` mặc định `max_tokens=1024`, không yêu cầu JSON. Đây là lỗi phân loại được xác nhận trực tiếp từ code.
- Q018 của Config B: `finish_reason=length`, `generation_mode=extractive`, `generation_error=truncated_json`.
- `llm_client.py` L52–151: `classify_error`, `_remaining`, `_retry_after`, `generate_answer`. SDK `max_retries=0`; retry ứng dụng có kiểm soát, không retry nếu delay >5 giây hoặc deadline thiếu.
- `rag_engine.py`: `build_chat_response`, `generate_study_json`, `structured_rows`; quiz và revision có xử lý recoverable JSON riêng. Không làm mất `truncated_json` đối với JSON thật.
- `core/config.py`: timeout LLM theo task mặc định 30/90/40/45 giây (chat/quiz generation/quiz verification/revision); HTTP request 90/240/240 giây (chat/quiz/revision). `STUDY_OUTPUT_LIMIT=8000` là giới hạn completion nội bộ, không phải quota TPM.

**Yêu cầu triển khai:**

1. Phân biệt response plain text và structured output dựa trên contract, không suy diễn từ task name đơn thuần. Đề xuất error `truncated_text` cho text; cập nhật bảng thông báo, caller, tests và tài liệu API tương ứng. JSON truncation vẫn `truncated_json`; JSON không hợp lệ `invalid_json`; schema lỗi `invalid_output` theo chính sách hiện tại.
2. Với text bị cắt: dùng fallback extractive có nguồn hoặc retry rút gọn có giới hạn nếu còn deadline/quota; không trả partial không kiểm chứng như câu hoàn chỉnh. Không tăng max token vô điều kiện.
3. Với JSON: validate trước khi dùng; chỉ retry/batch nhỏ theo policy, không ép JSON dở thành dữ liệu hợp lệ. Duy trì strict schema, citation và các kiểm tra đáp án/roadmap.
4. Giữ phân biệt 401/403 provider authentication, quota cứng, 429 tạm thời, 5xx và timeout; không retry lỗi vĩnh viễn; tuân thủ `Retry-After` nếu có và giới hạn thời gian còn lại. Không tạo vòng lặp retry giữa SDK, client và module generation.
5. Giữ telemetry số lần gọi/retry/latency, lỗi; bổ sung finish_reason/usage đã lọc bí mật nếu cần. Mọi thay đổi response field/error enum phải tương thích frontend hiện tại hoặc có contract note được duyệt.

**Test hiện có:** `tests/unit/test_llm_reliability.py` (provider truncation, strict schema, backoff, quota, deadline), `tests/unit/test_study_quality.py`, `tests/unit/test_generation_fixes.py`; `tests/smoke_groq.py` cho smoke live.

**Nghiệm thu:** Mock SDK cho text `length` không trả `truncated_json`; JSON `length` vẫn đúng code; JSON hỏng không lọt schema; retry và timeout đúng giới hạn; Q018 chạy lại không bị gắn nhãn JSON sai, có trả lời grounded hoặc fallback rõ ràng khi thật sự bị giới hạn. Không đòi provider luôn sinh thành công trong mọi điều kiện.

**Bàn giao:** Bảng error contract cũ–mới, regression cho cả text/JSON, trace Q018 và ảnh hưởng API/frontend nếu có.

### S2.4 — Sửa Quiz — Rate Limit, Token Budget, Topic Validation

**Mục tiêu:** Quiz tạo đủ số câu yêu cầu khi tài liệu có đủ căn cứ và provider khả dụng; không mất các bước xác minh đáp án, không vượt ngân sách gọi API do thiết kế và không tạo câu hỏi giả để lấp số lượng.

**Căn cứ và vị trí:**

- `backend/app/api/routes/quiz.py` L15–26: endpoint dùng `study_request_budget("quiz")`, retrieve rồi chuyển generation sang threadpool.
- `backend/app/orchestration/request_flow.py` L90–115: tìm evidence top-k 8, lọc topic, chỉ tìm bổ sung khi đã có diverse evidence nhưng số lượng ít. Nếu lần đầu trả rỗng thì không tìm bổ sung. Cần xác minh đây có phải nguyên nhân trong từng ca abstained hay không.
- `backend/app/orchestration/study_evidence.py` L245–264: `quiz_topic_filter` dùng alias, regex fullmatch; fallback đòi toàn bộ từ khóa xuất hiện trong chunk. Có nguy cơ lọc sai chủ đề kết hợp.
- `backend/app/generation/quiz_generator.py` L225–339: draft → `_check_answers` → `_review_explanations` → refill tối đa 3 passes; budget evidence hiện tại 6.500 ký tự, mỗi excerpt tối đa 950 ký tự. Đây không phải token budget. Draft đặt `max_tokens=1000 + 425 * len(pending)`; nhiều cuộc gọi xác minh/refill góp phần làm tăng mức sử dụng trong một cửa sổ quota.
- `backend/app/schemas/contracts.py` L51–67: `QuizRequest` cho phép 1–5 câu, `topic` tối đa 150 ký tự và cấm dấu phẩy/chấm phẩy để giữ hợp đồng một chủ đề. Không phải mọi 422 đều là lỗi; cần thống nhất ngữ nghĩa một chủ đề trước khi sửa validator.
- `llm_client.py`, `rag_engine.py`, `core/config.py`: quota, deadline, output JSON và lỗi chung.

**Đối chiếu tám ca live gốc:**

| Ca | Chủ đề | Số câu / 5 | Kết quả cũ |
|---|---|---:|---|
| QZ_01 | Array & Linked List | 2 | invalid_output |
| QZ_02 | Stack & Queue | 2 | rate_limit |
| QZ_03 | Tree, BST & AVL | 0 | Raw 422; bản chuẩn hóa Tree and BST & AVL abstained |
| QZ_04 | Graph Algorithms | 3 | rate_limit |
| QZ_05 | Searching & Sorting | 0 | abstained |
| QZ_06 | Time & Space Complexity | 5 | llm, không lỗi |
| QZ_07 | Hashing | 3 | rate_limit |
| QZ_08 | Algorithm Design Techniques | 0 | abstained |

**Yêu cầu triển khai:**

1. Đo token input/output theo từng stage, số gọi provider và thời gian; dùng usage thật khi có, kết hợp ước lượng bảo thủ trước khi gọi (bao gồm system prompt, evidence, schema, instructions, completion/reasoning reservation). Không dùng số ký tự làm token chính xác.
2. Định nghĩa ngân sách cấu hình được theo model, RPM/TPM/RPD và deadline. Baseline quan sát 8.000 TPM không phải giới hạn cố định cho mọi tài khoản/model; xác minh quota tại môi trường triển khai. Pacing phải xét cửa sổ thời gian của mọi cuộc gọi liên quan cùng key, cả Chat/Roadmap nếu dùng chung; không chỉ giới hạn mỗi request riêng lẻ.
3. Giảm context trùng lặp, chọn excerpt theo evidence và chia batch phù hợp; giữ nội dung cần để kiểm tra đáp án và citation. Khi quota không đủ, trì hoãn trong deadline hoặc trả partial/unavailable có lý do; không retry dồn dập, không thay key để né quota.
4. Giữ strict schema, 4 phương án phân biệt, đúng 1 đáp án, correct_index 0-based, giải thích và evidence xác thực, không trùng câu hỏi. Không bỏ answer verification/review chỉ để giảm số gọi. Nếu giảm số lượt LLM bằng hợp nhất stage, phải chứng minh không làm suy yếu kiểm tra độc lập.
5. Thống nhất một chủ đề nghĩa là một nhóm kiến thức liên quan (ví dụ Tree/BST/AVL) hay đúng một khái niệm. Đề xuất giữ policy một nhóm nhất quán, cho phép danh sách biến thể thuộc cùng nhóm khi parser nhận diện được, từ chối tổ hợp không liên quan bằng 422 rõ ràng. Nếu QA quyết định giữ contract một khái niệm, tách ca QZ_03 thành các request hợp lệ và ghi đây là thay đổi protocol, không báo 422 dự kiến như lỗi runtime.
6. Sửa topic filter đối với nhóm chủ đề hợp lệ, alias song ngữ, tên thuật toán và biến thể; có đường tìm bổ sung hữu hạn nếu lần đầu rỗng nhưng scope có tài liệu, kiểm tra lại sự phù hợp. Không xóa predicate hoặc trộn tài liệu của phiên khác.
7. `generated_count` phải bằng `len(questions)` và không vượt `requested_count`. Partial 2/5 không phải full success; mode/error phải phân biệt thiếu evidence với provider rate limit hoặc invalid output. Giữ endpoint và schema tương thích.

**Test hiện có:** `tests/unit/test_study_quality.py` (refill slot, verified questions, duplicate, topic gate, schema), `tests/unit/test_llm_reliability.py`, `tests/integration/test_study_quality_api.py`, `tests/integration/test_study_sessions.py`.

**Nghiệm thu:** Tất cả ca lỗi gốc có regression; các ca hợp lệ đủ evidence tạo đủ câu trong mock; chạy live đủ 8 ca chuẩn hóa và probe raw QZ_03 theo policy đã chốt; đạt gate mục 5. Test mô phỏng quota cạn, 429/Retry-After, concurrent request, timeout, partial, empty scope và schema invalid đều PASS. Không coi HTTP 200 là tạo quiz thành công.

**Bàn giao:** Bảng token/call/time theo stage trước–sau, bảng topic policy, kết quả QZ_01–08, regression logs, các cấu hình mới (nếu có) trong `.env.example` không chứa key.

### S2.5 — Sửa Study Roadmap — lỗi Catalog Filtering

**Mục tiêu:** Tạo lộ trình ôn tập có căn cứ cho mục tiêu học diễn đạt tự nhiên, không chỉ từ khóa ngắn. Giữ phạm vi roadmap học dựa vào tài liệu hiện có, không mở rộng sang cá nhân hóa tiến độ State 6.

**Căn cứ và vị trí:**

- `backend/app/api/routes/revision.py` L11–17: `/api/roadmap` và alias `/api/revision` dùng `RoadmapRequest`.
- `backend/app/orchestration/request_flow.py` L117–129: `inventory_for_roadmap` gọi `curriculum_inventory` trong scope.
- `backend/app/orchestration/study_evidence.py` L98–140: đọc Qdrant theo scope từng trang kết quả, áp `roadmap_topic_filter` lên body. L273–292: family matcher dùng fullmatch; fallback yêu cầu tất cả từ còn lại sau stopwords cùng có trong văn bản. Mục tiêu dài chứa vai trò, mục đích ôn tập, nhiều thuật ngữ dễ không có chung trong một chunk.
- `backend/app/generation/study_planner.py` L83–125: `_titles`, `build_curriculum` lọc lần nữa bằng cùng `roadmap_topic_filter`; cần sửa đồng bộ ở inventory lẫn catalog, không chỉ ở một tầng.
- `backend/app/generation/revision_generator.py` L153 trở đi: trả abstained nếu không có evidence/catalog, sau đó sinh và xác minh từng batch. Bốn ca baseline đều inventory_reads=1, provider_call_count=0. Bằng chứng định vị lỗi trước generation; không đủ để kết luận từng bộ lọc riêng lẻ đã loại chính xác bao nhiêu chunk.

| Ca | Ý định chính trong mục tiêu gốc | Baseline |
|---|---|---|
| RM_01 | Ôn cấu trúc tuyến tính: mảng, linked list, stack, queue | 0 items |
| RM_02 | Ôn cây: binary tree, BST, AVL, heap | 0 items |
| RM_03 | Ôn đồ thị: biểu diễn, BFS, DFS, đường đi ngắn nhất | 0 items |
| RM_04 | Ôn sắp xếp, độ phức tạp và quy hoạch động | 0 items |

Request thực tế đầy đủ nằm trong trường `goal` của `evaluation/results/study_features/live_http/http_roadmap.jsonl`; dùng nguyên văn khi regression, không đổi thành từ khóa ngắn để báo đã sửa.

**Yêu cầu triển khai:**

1. Tách cụm từ mục đích (ôn thi, sinh viên năm nhất, từ cơ bản đến nâng cao) khỏi khái niệm DSA; nhận diện nhóm chủ đề, chủ đề con, tên song ngữ và danh sách trong ngoặc.
2. Dùng matcher theo từng chủ đề có căn cứ thay vì đòi tất cả từ của mục tiêu cùng xuất hiện trong mỗi chunk. Không lọc kiểu OR mọi từ chung chung. Chuẩn hóa stopwords và aliases thống nhất, kiểm thử khái niệm dễ nhầm (binary search vs BST).
3. Dùng cùng topic plan/filter tại `curriculum_inventory`, `build_curriculum`, `_titles`; giữ scope, chống trùng và giới hạn nguồn/chủ đề (`ROADMAP_MAX_TOPICS`, `ROADMAP_SOURCE_BUDGET`). Đo số chunks scoped/matched, catalog topics, lý do không có kết quả.
4. Giữ `curriculum_dependencies`/`order_topics`: sắp xếp nền tảng trước nâng cao, prerequisite có ID tồn tại, không chu trình, không trùng mục, không suy diễn quan hệ ngoài căn cứ. Dùng LLM qua JSON được validate; preserve partial steps hợp lệ và báo `uncovered_topics`/`warnings` đúng.
5. Trường item theo API contract: `id`, `title`, `objective`, `key_knowledge`, `prerequisites`, `sources`, `support_quote`; citation gắn đúng tài liệu/trang. Không tạo nội dung học tập từ nguồn của người khác hoặc ngoài phạm vi chỉ để có lộ trình.
6. Giữ hành vi từ chối rõ ràng với scope rỗng, mục tiêu không có evidence, input dài quá 150 ký tự hoặc không đúng schema. Nếu cần hỗ trợ mục tiêu vượt giới hạn, phải xin QA duyệt thay đổi contract, không bỏ validation vô điều kiện.

**Test hiện có:** `tests/unit/test_study_quality.py` (roadmap headings, prerequisite, deduplication, partial, unsupported content), `tests/integration/test_study_quality_api.py` (roadmap chỉ đúng chủ đề, loại chương không liên quan), `tests/integration/test_study_sessions.py`.

**Nghiệm thu:** 4/4 ca gốc có catalog và items hợp lệ nếu corpus đủ bằng chứng, đạt gate mục 5; mọi phần thiếu được giải thích và QA xác minh bằng tài liệu; không có chu trình hoặc citation bịa; các ca ngắn cũ, rỗng và ngoài scope vẫn PASS.

**Bàn giao:** Trace goal → topic plan → inventory → catalog → items; kết quả RM_01–04, test matcher/ordering/citations và lý do phần còn thiếu.

### S2.6 — Xử lý 4 lỗi timing trong Windows Test

**Mục tiêu:** Bộ test về timeout, retry, deadline đáng tin cậy trên Windows, không phụ thuộc scheduling hoặc độ chính xác clock thực; không che lỗi runtime.

**Căn cứ và vị trí:**

- E01 §6, §8; E04 §6; E05 §6 ghi 4 lỗi timing có sẵn ở `tests/unit/test_llm_reliability.py`. Không có log pytest chi tiết xác định bốn node ID trong những báo cáo đã đọc.
- `tests/unit/test_llm_reliability.py` L32–47 có `test_timeout_per_task_and_remaining_budget` parametrized 4 task; tạo deadline bằng `time.monotonic() + 0.8`, assert timeout `0 < t <= 0.8`. Đây là điểm nghi vấn có thể giải thích bốn ca, chưa được xác nhận là đúng bốn lỗi bằng chạy thực tế.
- Cùng file L57–79, L123–172 có backoff, expired deadline, Retry-After, HTTP deadline, frontend timeout; `llm_client.py` L84–151 và `request_flow.py` L30–46 điều phối deadline.

**Yêu cầu triển khai:**

1. Chạy test file `-vv --tb=long` trên Windows ở baseline; ghi đủ node ID, trace, expected/actual, clock resolution, phiên bản Python và môi trường. Phân loại flaky test, sai kỳ vọng số thực, sai clock, hoặc lỗi runtime thực.
2. Nếu lỗi test: dùng fake/injectable clock và mock sleep thích hợp; chỉ assert hành vi nghiệp vụ, sử dụng tolerance có căn cứ nếu kiểm tra số thực. Không tăng timeout thật vô cớ. Mock đúng namespace được import, tránh patch global time gây tác động test khác.
3. Nếu lỗi runtime: dùng monotonic clock nhất quán; deadline absolute, remaining time không âm, không gọi provider khi deadline hết, không retry nếu delay lớn hơn thời gian còn lại. Kiểm tra contextvar reset và threadpool/cancellation semantics; không tuyên bố HTTP cancel luôn dừng được SDK in-flight nếu thực tế chỉ abandon caller.
4. Kiểm thử biên: deadline đã hết, remaining rất nhỏ, retry-after dài, quota cứng, provider timeout, HTTP 504. Giữ ràng buộc timeout per task và `health`/frontend contract.
5. Không bỏ test, không đánh dấu skip/xfail chỉ để lấy PASS, không giảm assertion bảo vệ hành vi.

**Lệnh xác minh đề xuất (Windows):**

```powershell
.\.venv\Scripts\python.exe -m pytest tests/unit/test_llm_reliability.py -vv --tb=long
1..10 | ForEach-Object {
    .\.venv\Scripts\python.exe -m pytest tests/unit/test_llm_reliability.py -q
    if ($LASTEXITCODE -ne 0) { throw "Timing suite failed on run $_" }
}
.\.venv\Scripts\python.exe -m pytest -q
```

**Nghiệm thu:** Xác định đúng 4 lỗi baseline hoặc giải thích và cung cấp bằng chứng nếu môi trường không tái hiện; 10/10 lượt test reliability PASS trên Windows; toàn suite không có failure chưa giải quyết. Ghi rõ số pass/skip/xfail; skip phụ thuộc môi trường chỉ chấp nhận nếu có lý do và kiểm chứng thay thế, QA duyệt. Ưu tiên chạy thêm Linux/Docker nếu sẵn môi trường, không thay cho Windows.

**Bàn giao:** Logs trước–sau, node IDs, lý do sửa test/runtime, báo cáo 10 lượt và full suite.

---

## 5. Acceptance Criteria — QA Gate cho State 2

### 5.1. Nguyên tắc chấm

Các số liệu Before lấy từ State 1; cột mục tiêu dưới đây là **ngưỡng kỹ thuật đề xuất**, không phải cam kết thống kê hoặc ngưỡng được chứng minh bởi source. QA Lead cần phê duyệt trước khi sửa, đặc biệt là ngưỡng live và định nghĩa thế nào là đủ evidence. Kiểm thử mock/deterministic là điều kiện bắt buộc; live chịu quota/model nên phải lưu thời điểm, cấu hình, dữ liệu và lý do lỗi. Không loại các ca thất bại ra khỏi mẫu số sau khi đo.

| ID Gate | Tiêu chí | Baseline | Mục tiêu đề xuất | Bằng chứng bắt buộc |
|---|---|---|---|---|
| G2-01 | Intent/target regression | Lỗi router/anchor trong 33/40 từ chối sai | 100% test mới và cũ PASS | Query plan before/after, pytest |
| G2-02 | False abstention, Chat A và B riêng biệt | 33/40 mỗi cấu hình | ≤4/40 (10%) mỗi cấu hình trên bộ 40; QA xác minh các ca thiếu evidence riêng | 40 records/config, trace, human review |
| G2-03 | Chat grounded functional success | 4 live + 3 extractive/40, chưa đồng nghĩa mọi output đúng | ≥32/40 trả lời có căn cứ phù hợp (LLM hoặc extractive); report riêng hai mode và độ bao phủ | Answer/citation + kiểm tra thực chất, không chỉ mode |
| G2-04 | Bảo toàn OOD/unanswerable và scope | 4/4 + 4/4 đúng; edge 9/9 PASS | Giữ 8/8, 9/9; 0 rò scope; regression partial/typo/paraphrase/distractor PASS | Negative controls, API tests |
| G2-05 | LLM truncation/error | Q018 bị nhãn JSON sai | 0 ca text bị nhãn truncated_json; mock text/JSON/error/deadline PASS | Trace Q018, test SDK |
| G2-06 | Quiz chức năng | 1/8 full success; 15/40 câu | Mock: đủ 5/5 trên mọi fixture đủ evidence; live ≥6/8 ca đủ 5/5 sạch lỗi, ≥32/40 câu đã xác minh; tất cả ca còn lại có nguyên nhân | JSONL từng ca, quality review, token log |
| G2-07 | Quiz quota & validation | 6 provider 429 / 3 chủ đề; QZ_03 raw 422 | 0 lỗi 429 do thiết kế pacing trong test quota mô phỏng; live mục tiêu 0 lỗi 429 tránh được, phân loại 429 ngoài kiểm soát; policy topic có test rõ | Mock fake quota, live provider telemetry, policy note |
| G2-08 | Study Roadmap | 0/4 có items | 4/4 có items đúng phạm vi, có căn cứ nếu corpus đủ; không thiếu chủ đề có evidence mà không báo | Raw RM_01–04, inventory/catalog trace, review |
| G2-09 | Timing & regression | 4 timing failures được ghi nhận | Reliability 10/10 lượt PASS trên Windows; full suite 0 failure chưa xử lý; pip check sạch | Baseline và post-fix logs |
| G2-10 | Integrity & contract | Baseline đã lưu | Không đổi corpus/index/method mặc định ngoài thay đổi được duyệt; không mất API/session lifecycle; không ghi secret | Git diff, hashes, API regression |

**Diễn giải phép đo:**

- False abstention count: đếm các request hợp lệ, được xác minh có bằng chứng đủ để trả lời toàn bộ hoặc một phần có ích, nhưng bị từ chối sai. Giữ bộ 40 và báo số tuyệt đối trên mẫu số 40 để so với báo cáo gốc; đồng thời báo tỷ lệ trên tập được QA xác nhận answerable. Không tự sửa nhãn benchmark để giảm tỷ lệ.
- Grounded functional success: có nội dung trả lời được câu hỏi hoặc phần có bằng chứng, citation đúng nguồn và không có khẳng định thiếu căn cứ nghiêm trọng. Không tính câu trả lời chung chung chỉ để tránh abstention; extractive cần đánh giá mức hữu ích. Báo tỷ lệ live LLM, extractive, abstained, error riêng; không yêu cầu mọi câu phải dùng LLM.
- Quiz full success: generated_count=requested_count=5, đúng schema, không lỗi, các câu khác nhau và đáp án/giải thích có căn cứ. Partial được ghi riêng, không bù vào full success. Nếu policy QZ_03 thay đổi, chạy raw probe và 8 ca hợp lệ đã thống nhất; ghi rõ trường hợp không so sánh trực tiếp được.
- Roadmap functional success: items >0 chưa đủ; phải đúng topic, đủ các mục tiêu có evidence, nội dung grounded, prerequisite hợp lệ, scope đúng. Trường hợp thiếu evidence thực sự phải có bằng chứng QA; nếu ngưỡng 4/4 không thể áp dụng thì coi gate BLOCKED cho tới khi QA duyệt sửa protocol, không tự đánh dấu PASS.
- Báo thêm HTTP status, p50/p95, provider calls, tokens, 429, timeout, generation mode/error. Không dùng latency của State 1 làm SLA cứng khi môi trường khác; không tăng timeout để che regression. State 3 tối ưu latency và State 4 đánh giá lại chính thức.
- Vì baseline ground truth chưa human-validated, QA thực hiện xác minh thủ công tối thiểu các ca được đổi từ abstained thành trả lời, ca còn abstain, quiz/roadmap lỗi gốc và negative controls; lưu rubric, kết luận và evidence. Đây là nghiệm thu sửa lỗi, không thay thế State 4.

### 5.2. Bộ test tối thiểu chạy trước khi bàn giao

```powershell
.\.venv\Scripts\python.exe -m pytest `
  tests/unit/test_chat_retrieval.py `
  tests/unit/test_generation_fixes.py `
  tests/unit/test_llm_reliability.py `
  tests/unit/test_study_quality.py `
  tests/integration/test_chat_retrieval_api.py `
  tests/integration/test_study_quality_api.py `
  tests/integration/test_study_sessions.py `
  tests/integration/test_document_lifecycle.py -q

.\.venv\Scripts\python.exe -m pytest -q
.\.venv\Scripts\python.exe -m pip check
.\.venv\Scripts\python.exe tests/smoke_groq.py
```

Smoke Groq trả mã 77 khi thiếu key theo README; không coi đó là PASS của live gate. Dừng và ghi BLOCKED nếu quota hoặc hạ tầng không đáp ứng. Chỉ chạy live sau khi mock regression PASS; dùng kế hoạch pacing hợp lệ, tránh chạy đồng thời nhiều benchmark trên cùng key. Không ghi đè dữ liệu Evaluation gốc.

### 5.3. Ma trận nghiệm thu theo checklist 6 mục

| Checklist | Gate bắt buộc | Người xác nhận | Trạng thái |
|---|---|---|---|
| S2.1 Intent Router | G2-01, G2-02, G2-04 | QA Lead | TODO |
| S2.2 Chat Retrieval & Abstention | G2-02, G2-03, G2-04, G2-10 | QA Lead | TODO |
| S2.3 LLM Client | G2-05, G2-09 | QA Lead | TODO |
| S2.4 Quiz | G2-06, G2-07, G2-10 | QA Lead | TODO |
| S2.5 Study Roadmap | G2-08, G2-10 | QA Lead | TODO |
| S2.6 Windows timing | G2-09 | QA Lead | TODO |

Trạng thái mỗi gate: `TODO` → `IN_PROGRESS` → `READY_FOR_REVIEW` → `PASS` / `FAIL` / `BLOCKED`. Chỉ QA đánh dấu PASS sau khi đối chiếu evidence; developer tự báo hoàn thành không đủ. Nếu phải đổi ngưỡng, ghi lý do, người phê duyệt, thời điểm và ảnh hưởng so sánh; không điều chỉnh ngưỡng hồi tố để làm đẹp kết quả.

---

## 6. Quản lý thay đổi và phạm vi

### Trong State 2

- Sửa router, evidence orchestration, abstention, LLM error/deadline/quota, quiz/roadmap filters, các test cần thiết và tài liệu contract liên quan.
- Chỉ sửa prompt, budget hoặc retrieval integration ở mức cần khắc phục lỗi tái hiện; ghi lý do, biến đã thay đổi. Không làm optimization sweep hoặc công bố cấu hình tối ưu.
- Bảo toàn session scope, metadata/citation, upload/delete/lifecycle, API response và các test nghiệp vụ đang đúng.

### Ngoài State 2

| Nội dung | Chuyển sang |
|---|---|
| Đánh giá Recursive 512–100, overlap, truncation của embedding | State 3 |
| So sánh BM25/Dense/RRF/BGE, tối ưu candidate pool, top-k, context/prompt/latency | State 3 |
| Human validation ground truth, held-out, re-evaluation toàn diện, thống kê và biểu đồ chính thức | State 4 |
| Thiết kế UI/UX và tích hợp giao diện toàn bộ | State 5 |
| Tài khoản, coding practice, dashboard, personalized roadmap, admin | State 6 |
| Security toàn hệ thống, deployment/final release | State 7 |
| Final documentation/presentation | State 8 |

Nếu phát hiện lỗi mới chặn chức năng State 2 hoặc làm mất dữ liệu/cách ly, ghi issue, đề xuất phạm vi sửa tối thiểu để QA quyết định. Không tự biến State 2 thành refactor toàn hệ thống.

### Git workflow và bảo toàn baseline

- Branch đề xuất `fix/state-2-backend` từ SHA đã khóa; commit nhỏ theo S2.x. Ví dụ `fix(chat): preserve grounded evidence for natural DSA queries`.
- Không push trực tiếp main hoặc force-push; PR nhắm nhánh tích hợp mà nhóm đã thống nhất (nếu dùng `develop`, tạo/chọn nhánh từ baseline theo quyết định QA). Chưa xác minh quyền bảo vệ nhánh; QA quản lý bằng review/branch protection nếu khả dụng.
- Giữ baseline và artifact nghiên cứu bất biến, lưu kết quả mới ở thư mục riêng. Không commit index runtime lớn, model cache, `.env`, API keys, token phiên hoặc log chứa tài liệu riêng tư.
- QA review diff, chạy test trên checkout sạch, kiểm tra code changes đúng phạm vi, xác nhận snapshot bàn giao. State 3 lấy đúng commit đã được duyệt, không lấy branch đang sửa dở.

---

## 7. Deliverables — Hồ sơ bàn giao bắt buộc

Các đường dẫn bên dưới là **cấu trúc đề xuất để người nhận nhiệm vụ tạo**, không phải khẳng định file hiện đã tồn tại trong repo. Có thể chỉnh theo cấu trúc nhóm với điều kiện đầy đủ evidence.

```text
state2-handover/
  SUMMARY.md
  BASELINE.md
  FIX_REGISTER.md
  API_CONTRACT_CHANGES.md
  ACCEPTANCE_MATRIX.md
  KNOWN_LIMITATIONS.md
  STATE3_HANDOVER.md
  evidence/
    baseline/
    post_fix/
    pytest_windows/
    live_chat/
    live_quiz/
    live_roadmap/
    integrity/
```

| Hồ sơ | Nội dung tối thiểu |
|---|---|
| SUMMARY | SHA trước/sau, 6 mục trạng thái, kết luận, PR, môi trường |
| BASELINE | Phiên bản/cấu hình, dữ liệu/index hashes, cách tái hiện, kết quả trước sửa |
| FIX_REGISTER | S2 ID, root cause có evidence, file/symbol, giải pháp, commit, tests, kết quả |
| API_CONTRACT_CHANGES | Error codes, schema, validation, timeout/budget config thay đổi và tương thích |
| ACCEPTANCE_MATRIX | G2-01–10, metric trước/sau, PASS/FAIL/BLOCKED, evidence paths, QA sign-off |
| KNOWN_LIMITATIONS | Lỗi còn lại, mức nghiêm trọng, nguyên nhân, tác động, người phụ trách và State xử lý |
| STATE3_HANDOVER | SHA đã nghiệm thu, setup, runtime/index, cấu hình RAG không đổi/đã đổi, hướng tối ưu được hoãn |
| evidence | Logs/test outputs/JSONL/CSV đã loại secret, bảng kiểm tra grounded outputs, checksums |

### Mẫu báo cáo theo từng lỗi (điền cho S2.1–S2.6)

```markdown
### S2.x — Tên nhiệm vụ
- Owner:
- Baseline SHA / fix SHA:
- Case ID và điều kiện tái hiện:
- Expected / actual trước sửa:
- Root cause và bằng chứng:
- Files / symbols đã thay đổi:
- Giải pháp và lý do chọn:
- Test mới + regression:
- Before / after (giữ mẫu số):
- Hạn chế còn lại / tác động:
- Evidence path / PR:
- QA decision: TODO / PASS / FAIL / BLOCKED
```

### Mẫu bảng kiểm tra từng ca live

| Case ID | Config | Expected | Mode trước/sau | Error trước/sau | Citation/grounding | Tokens/calls | QA verdict | Evidence path |
|---|---|---|---|---|---|---|---|---|
| Qxxx / QZ_xx / RM_xx | A/B/feature | Điền | Điền | Điền | Điền | Điền | TODO | Điền |

---

## 8. Checklist cuối và quyết định chuyển State

### Checklist Roadmap (giữ nguyên 6 đầu công việc)

- [ ] S2.1 — Sửa Intent Router — 82,5% từ chối sai.
- [ ] S2.2 — Sửa Chat Retrieval và cơ chế Abstention.
- [ ] S2.3 — Sửa LLM Client — `truncated_json`.
- [ ] S2.4 — Sửa Quiz — Rate Limit, Token Budget, Topic Validation.
- [ ] S2.5 — Sửa Study Roadmap — lỗi Catalog Filtering.
- [ ] S2.6 — Xử lý 4 lỗi timing trong Windows Test.

**Điều kiện chung của Definition of Done:**

- Baseline đã khóa; toàn bộ lỗi gốc được tái hiện hoặc có giải trình/kiểm chứng thay thế QA duyệt.
- 6/6 mục và các gate G2-01–10 được QA xác nhận PASS; không có gate bắt buộc FAIL/BLOCKED. Nếu phát sinh ngoại lệ, cần phê duyệt thay đổi đặc tả trước khi nghiệm thu; không tự tính là PASS.
- Unit/integration/full suite và smoke live có logs; các ca 40 câu Chat A/B, 8 Quiz và raw probe, 4 Roadmap, 20 robustness, 9 edge cases được kiểm tra lại theo protocol phù hợp hoặc giải trình minh bạch về điểm khác biệt.
- Không tạo regression nghiêm trọng, không rò dữ liệu phiên, không thay đổi phương pháp nghiên cứu không được duyệt. Không lộ bí mật.
- PR được review; SHA bàn giao, config, môi trường và hồ sơ tái lập sẵn sàng cho người làm State 3.

**Quy tắc tiến độ:** số mục được QA nghiệm thu / 6. Nếu cả sáu PASS, tiến độ theo checklist tổng dự án từ 6/87 lên 12/87 (~13,8%). Không diễn giải đây là % thời gian hay chất lượng sản phẩm.

| Quyết định | Điều kiện |
|---|---|
| GO — Chuyển State 3 | Đạt toàn bộ Definition of Done và QA ký xác nhận |
| NO-GO — Tiếp tục State 2 | Còn lỗi chặn chức năng, regression, thiếu evidence hoặc gate FAIL |
| BLOCKED — Chưa nghiệm thu | Thiếu runtime/dataset/index/quota hoặc không thể tái lập; ghi điều kiện tháo gỡ, không chuyển State như đã hoàn thành |

**Mẫu ký nghiệm thu**

- Developer: ....................................
- QA Lead: ....................................
- Ngày nghiệm thu: ....................................
- Baseline SHA: ....................................
- Fix/accepted SHA: ....................................
- Checklist: .... / 6
- Gates: .... / 10
- PR / evidence: ....................................
- Quyết định: GO / NO-GO / BLOCKED
- Hạn chế và cam kết bàn giao State 3: ....................................

---

## 9. Đánh giá và đề xuất chỉnh sửa Roadmap

**Không thay đổi 8 States, số nhân sự hay tổng 87 đầu công việc đã chốt.** Chỉ đề xuất làm rõ nội dung State 2:

1. S2.1 và S2.2 cần có gate chung cho lỗi từ chối sai 82,5%, không quy toàn bộ nguyên nhân cho Intent Router. Router chọn target còn Chat Retrieval loại evidence; hai tầng phải được test cùng nhau.
2. S2.3 nên thực hiện sớm trước Quiz/Roadmap vì đây là LLM client dùng chung. Cần phân biệt text truncation và JSON truncation; không chỉ tăng max_tokens.
3. S2.4 cần thống nhất nghĩa "một chủ đề". QZ_03 raw 422 là hành vi có chủ đích của validator hiện tại; chính sách sản phẩm cần được phê duyệt, không sửa bằng cách bỏ validation. Rate limit cần giải quyết ở mức ngân sách và pacing dùng chung, không chỉ tăng retry.
4. S2.5 cần sửa matcher đồng bộ tại inventory và catalog; bốn ca gốc chưa đi đến provider, vì vậy không ưu tiên thay prompt để sửa lỗi lọc.
5. S2.6 cần xác định bốn node ID và nguyên nhân bằng test thật; không suy luận từ số lượng parameterized cases. Tái hiện sớm, nghiệm thu cuối sau sửa LLM.
6. Bổ sung Quality Gate, before–after có evidence và bản giao việc cho QA vào sáu mục hiện có. Không chờ đến State 4 mới kiểm chứng lỗi đã sửa, nhưng không chạy lại toàn bộ nghiên cứu A1–B4 tại State 2. Re-evaluation chính thức vẫn ở State 4.
7. Đề xuất cập nhật phần tài liệu architecture lỗi thời ở mức mô tả chính xác các đường gọi bị thay đổi, không yêu cầu viết lại toàn bộ documentation.

**Kết luận:** State 2 là bước sửa tính đúng đắn và độ tin cậy của ứng dụng. Khi nghiệm thu xong, người làm State 3 có thể tối ưu RAG trên nền hệ thống hoạt động đúng, từ đó tránh đánh giá nhầm lỗi orchestration thành lỗi phương pháp. State 2 không chứng minh sản phẩm production-ready, cũng không chứng minh cấu hình A4 là tối ưu cuối cùng.

## 10. Danh mục nguồn đã đối chiếu

Tất cả đường dẫn GitHub dưới đây cố định theo commit `108118aad9e74e4b0746a85bdbabb1f24a0dff04` trừ nơi chỉ rõ. Có thể mở theo đường dẫn repo tương đối bằng cách ghép với [cây baseline](https://github.com/quantapcot/DSA-Document-Assistant-Using-Hybrid-RAG/tree/108118aad9e74e4b0746a85bdbabb1f24a0dff04).

**Tài liệu và kết quả gốc:**

- `ROADMAP_TO_FINAL.md` — bản trong cuộc hội thoại đã được thống nhất, mục State 2 và State 3–4.
- [README.md](https://github.com/quantapcot/DSA-Document-Assistant-Using-Hybrid-RAG/blob/108118aad9e74e4b0746a85bdbabb1f24a0dff04/README.md), `docs/architecture.md`, `docs/data_contracts.md`.
- [Evaluation README](https://github.com/quantapcot/DSA-Document-Assistant-Using-Hybrid-RAG/blob/108118aad9e74e4b0746a85bdbabb1f24a0dff04/evaluation/README.md).
- E01: `evaluation/reports/01_environment.md`, E02: `02_chunking_indexing.md`, E03: `03_dataset_ground_truth.md`, [E04: 04_system_evaluation.md](https://github.com/quantapcot/DSA-Document-Assistant-Using-Hybrid-RAG/blob/108118aad9e74e4b0746a85bdbabb1f24a0dff04/evaluation/reports/04_system_evaluation.md), [E05: 05_final_evaluation.md](https://github.com/quantapcot/DSA-Document-Assistant-Using-Hybrid-RAG/blob/108118aad9e74e4b0746a85bdbabb1f24a0dff04/evaluation/reports/05_final_evaluation.md).
- `evaluation/manifests/ac04_gates_assessment.json`, `evaluation/results/http_e2e/http_chat_config_b.jsonl`, `evaluation/results/http_e2e/edge_cases_summary.csv`, `evaluation/results/study_features/live_http/{http_quiz.jsonl,http_roadmap.jsonl,study_features_summary_live.csv}`, `evaluation/results/robustness/live_http/robustness_summary_live.csv`.

**Source/test đã rà soát nội dung hoặc các đoạn trọng yếu:**

- `backend/app/main.py`, `core/config.py`, `schemas/contracts.py`, `api/routes/{chat,quiz,revision}.py` (đường dẫn từ `backend/app/`).
- `backend/app/orchestration/{intent_router,chat_retrieval,request_flow,study_evidence}.py`.
- `backend/app/generation/{abstention,llm_client,rag_engine,quiz_generator,study_planner,revision_generator}.py`.
- `configs/retrieval.mvp.yaml`.
- `tests/unit/{test_chat_retrieval,test_llm_reliability,test_study_quality}.py`, `tests/integration/{test_chat_retrieval_api,test_study_quality_api}.py`, các file test khác được định vị qua cây và đề xuất chạy ở mục 5.

**Giới hạn kiểm chứng:** Các kết quả thực nghiệm nêu trên là kết quả đã lưu trong repo, không phải số đo mới. Không đọc toàn bộ corpus gốc, tất cả chunks, hình ảnh, tất cả branches hoặc từng file source/test. Không clone/chạy thực tế trong môi trường hiện tại vì container không truy cập được GitHub qua Git; đã dùng kết nối GitHub API để đọc cây và nội dung. Chưa kiểm tra các thay đổi chưa push trên máy thành viên. Người nhận nhiệm vụ phải hoàn thành mục 3 để xác nhận baseline thực thi trước khi sửa. Tài liệu không thay đổi bất cứ file nào trong GitHub repository.
