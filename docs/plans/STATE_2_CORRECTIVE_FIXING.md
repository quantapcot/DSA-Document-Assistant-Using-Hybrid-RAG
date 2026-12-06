# STATE 2 — CORRECTIVE FIXING (ROUND 2)

## Đặc tả sửa lỗi bổ sung, phục hồi điều kiện đánh giá và nghiệm thu độc lập

**Dự án:** DSA Document Assistant Using Hybrid RAG  
**Ngày lập:** 03/12/2026  
**Phiên bản:** 1.0 — phụ lục bắt buộc cho `STATE_2_BACKEND_FIXING.md`  
**Trạng thái đầu vào:** NO-GO + BLOCKED (Independent QA Round 1)  
**Nhân sự:** 1 developer chịu trách nhiệm State 2; Evaluation owner và Project Owner hỗ trợ tháo blocker; QA Lead độc lập nghiệm thu.  
**Phạm vi:** 9 defects D-01–D-09, 4 blockers B-01–B-04; giữ nguyên 6 mục State 2 và 10 gate G2-01–G2-10.

> Không làm lại State 2 từ đầu. Không bắt đầu State 3, không tự merge main. Đây là tài liệu giao việc, không phải báo cáo đã sửa code hoặc chứng nhận QA PASS.

## 1. Tóm tắt giao việc

| Luồng | Người phụ trách | Công việc | Điều kiện hoàn thành |
|---|---|---|---|
| A — Backend corrective | Developer State 2 (1 người) | Sửa D-01 đến D-09, regression tests, cập nhật hợp đồng/cấu hình nếu cần | 9/9 defects đóng về kỹ thuật, có bằng chứng để review |
| B — Evaluation recovery | Evaluation owner | B-01, B-03: khôi phục index và artifacts; giải quyết 5 lỗi Evaluation | Index chuẩn có provenance; full suite không còn lỗi chưa xử lý |
| C — Provider setup | Project Owner / người quản lý môi trường | B-02: key được phép dùng, quota, ngân sách, runtime cô lập | Live preflight hợp lệ, không lộ bí mật |
| D — Independent QA | QA Lead (không phải developer tự nghiệm thu) | B-04, chạy lại probes/test/live, xác nhận kết quả | 6/6 mục, 10/10 gate PASS; ký accepted SHA |

Luồng A, B và C có thể tiến hành song song trên môi trường/thư mục tách biệt. B và C không được chỉnh các file Backend mà developer đang sở hữu. Nếu sửa validator Evaluation được phê duyệt, thực hiện commit/PR riêng và phối hợp QA để tích hợp trước khi khóa SHA nghiệm thu. Luồng D có thể chuẩn bị test/rubric ngay, nhưng chỉ ký nghiệm thu sau khi có candidate ổn định và đủ evidence.

```mermaid
flowchart TD
    Q1[QA Round 1: NO-GO + BLOCKED] --> A[Developer: 9 corrective defects]
    Q1 --> B[Evaluation owner: B-01 + B-03]
    Q1 --> C[Project owner: B-02]
    A --> T[Independent offline QA Round 2]
    B --> T
    T -->|All offline requirements satisfied| L[Live Groq and HTTP validation]
    C --> L
    L --> H[Human QA B-04 + G2-01 to G2-10]
    H -->|6/6 and 10/10 PASS| G[QA signs accepted SHA]
    G --> S3[State 3 handover]
    T -->|FAIL or BLOCKED| R[Correct remaining issues]
    H -->|FAIL or BLOCKED| R
    R --> T
```

### 1.1. Thứ tự ưu tiên đề xuất

- P0 / High: D-01 (router), D-04 (evidence), D-06 (quota runtime), D-07 (Quiz validation).
- P1 / Medium: D-02, D-03 (router), D-05 (citation), D-08, D-09 (roadmap).
- Nên gộp theo module để tránh sửa chồng: D-01/02/03 → D-04/05 → D-06/07 → D-08/09 → regression tổng thể. D-06 có thể làm sớm trong cùng luồng developer nếu cần chuẩn bị live.
- B-01/B-02/B-03 khởi động ngay, không đợi sửa xong code. B-04 chuẩn bị rubric trước và đánh giá sau live.
- S2.3 và S2.6 đã đạt kiểm chứng kỹ thuật tương ứng; chỉ chạy lại regression và bổ sung bằng chứng live/full suite, không viết lại nếu không có lỗi mới.

## 2. Mốc tham chiếu và hiện trạng

### 2.1. Nguồn có thẩm quyền

1. `STATE_2_BACKEND_FIXING.md` gốc do Project Owner cung cấp, đặc biệt mục 4–8. Git Blob SHA: `754fe6296c8c8e009e0d4f562a5de11e8aba8dbc`; SHA-256 nội dung LF: `d6dc437e1144aef362864a8fea7fe93237b401afec66426d12dfd0cbf8546c59`. Bản trên repository tại commit QA Round 1 có cùng Git Blob SHA đã kiểm chứng.
2. Báo cáo `STATE_2_INDEPENDENT_QA_REPORT.md` ngày 03/12/2026 (nội dung do Project Owner gửi; tại máy QA nằm ở `D:\DSA-State2-QA-Audit\`), đặc biệt mục 6, 8, 10, 12, 14, 17.
3. `state2-handover/` và 5 báo cáo chính thức trong `evaluation/reports/` tại commit được review.
4. [Branch State 2](https://github.com/quantapcot/DSA-Document-Assistant-Using-Hybrid-RAG/tree/fix/state-2-backend) và [commit QA Round 1](https://github.com/quantapcot/DSA-Document-Assistant-Using-Hybrid-RAG/tree/53690fc54b6144da59fe06b1aaec358cf2f3244e).

| Mốc | Commit | Vai trò |
|---|---|---|
| Baseline State 1 ban đầu | `108118aad9e74e4b0746a85bdbabb1f24a0dff04` | Báo cáo Evaluation đã đóng băng |
| Cây tương đương | `f200defbc55c59b9e2696d956fe5a566e097cbfc` | Cùng tree với baseline ban đầu |
| Baseline thực hiện State 2 | `0a0eefa3a721fd0ca7b48f58d0644244f6a96bb5` | Theo QA: thêm 12 artifacts, xóa 1 PDF, không đổi source/test/config so với baseline ban đầu |
| State 2 đã kiểm toán | `53690fc54b6144da59fe06b1aaec358cf2f3244e` | Mốc xuất phát corrective round; chưa accepted |

Không mặc định remote HEAD hiện vẫn ở SHA trên. Trước khi sửa, xác minh remote, HEAD, ancestry và diff mới. Nếu có thay đổi ngoài mốc đã review, ghi rõ và QA xác nhận trước khi dùng làm baseline. Không thay lịch sử Git để giả lập ancestry.

### 2.2. Kết quả Round 1 (theo báo cáo Agent)

| Hạng mục | Kết quả |
|---|---|
| 6 checklist / 10 gates | 0/6 PASS hoàn toàn, 0/10 PASS chính thức |
| Targeted tests | 255 passed, 0 failed, 0 skipped |
| Full suite tại baseline `0a0eefa` | 328 passed, 9 failed (337 tests) |
| Full suite tại `53690fc` | 429 passed, 5 failed (434 tests) |
| Windows reliability | 10/10 lượt PASS, 20 tests/lượt, Python 3.11.9 |
| S2.3 | Mock/SDK/API fallback PASS, thiếu live Q018 |
| S2.6 | Tái hiện và xử lý cả 4 lỗi timing lịch sử; full suite còn blocker |
| Live | BLOCKED: thiếu index và key; smoke exit 77 |
| Defects | 9 (4 High, 5 Medium), không phải 8 như một vài dòng tóm tắt báo cáo |
| Blockers | 4 |

75–80% implementation là ước tính của Agent, không phải % nghiệm thu. Không có regression mới trong full suite hiện hữu không có nghĩa là không còn bug; independent probes đã chứng minh 9 defects.

## 3. Quy tắc thực thi và Git

### 3.1. Chuẩn bị workspace

Developer làm tại clone/branch của mình. Không sửa clone QA `D:\DSA-State2-Review` trong lúc QA đang dùng làm bằng chứng. Có thể dùng branch mới `fix/state-2-corrective` từ candidate Round 1 đã xác nhận, hoặc tiếp tục `fix/state-2-backend` nếu nhóm thống nhất. Khuyến nghị branch mới để bảo toàn SHA Round 1; PR vào nhánh State 2 sau review, không tự merge main.

Ví dụ PowerShell từ repository của developer, chỉ áp dụng khi working tree sạch và không có nhánh corrective trùng tên:

```powershell
git status --short
git fetch origin
git log -1 --oneline origin/fix/state-2-backend
git show --no-patch --oneline 53690fc54b6144da59fe06b1aaec358cf2f3244e
git diff --stat 53690fc54b6144da59fe06b1aaec358cf2f3244e..origin/fix/state-2-backend
# Sau khi QA xác nhận mốc xuất phát:
git switch -c fix/state-2-corrective 53690fc54b6144da59fe06b1aaec358cf2f3244e
```

Nếu có thay đổi chưa commit hoặc branch đã tồn tại, dừng và kiểm tra; không reset/force-push/xóa dữ liệu. Không dùng đoạn ví dụ trên để bỏ qua bản cập nhật đã được QA duyệt.

### 3.2. Bất biến phạm vi

- Giữ corpus, chunking 512/100, MiniLM, BM25, RRF, BGE, cấu hình retrieval mặc định pool 10/top-k 5; pool 30 chỉ dùng cho protocol đối chứng đã có. Không tuning State 3, không re-evaluation khoa học đầy đủ State 4.
- Không thay câu hỏi gốc, ground truth, mẫu số, kết quả Evaluation, manifests lịch sử để đạt PASS. Không disable abstention, scope, citation, validation hoặc 3 stage kiểm chứng Quiz.
- Không tăng retry, timeout hoặc số lần retrieval vô điều kiện để che lỗi. Giữ `MAX_CHAT_RETRIEVALS=4` và contract tương thích trừ thay đổi được duyệt rõ ràng.
- Không đưa key, token phiên, dữ liệu riêng tư, model cache/index runtime lên Git. Không chạy chung QdrantLocal trên cùng path giữa nhiều process.
- Chỉ sửa frontend tối thiểu khi cần tương thích contract; thiết kế UI thuộc State 5. Guardrail tổng thể, multi-worker shared quota infrastructure và hardening ngoài phạm vi được ghi vào backlog đúng State, không tuyên bố đã triển khai. Các negative controls và scope gate State 2 vẫn bắt buộc.
- Viết test tái hiện trước hoặc cùng bản sửa; lưu before/after. Không hardcode 40 câu benchmark, skip/xfail tùy tiện, hoặc sửa assertion nghiệp vụ cho qua test.

## 4. Đặc tả chín lỗi cần sửa

Dòng code dưới đây tham chiếu SHA Round 1 theo báo cáo Agent, có thể dịch chuyển sau commit. Developer phải xác minh nguyên nhân trong source trước khi thay đổi. Mỗi defect đóng về kỹ thuật khi tất cả regression liên quan PASS và có trace/test evidence; việc đóng defect không tự đồng nghĩa gate live PASS.

### D-01 — Intent Router làm mất đối tượng câu hỏi độ phức tạp (High / P0)

- **Thuộc:** S2.1; G2-01/02/04.
- **File:** `backend/app/orchestration/intent_router.py` (L154–157, 220, 247, 253), tests router và Chat API.
- **Tái hiện:** `What is the time complexity of Quick Sort?` → `targets=['Complexity']`, `complexity=False`.
- **Nguyên nhân theo audit:** `_natural_target` ưu tiên prefix thuộc alias Complexity, bỏ qua thuật toán cụ thể; một số nhánh trả plan không truyền cờ complexity.
- **Yêu cầu:** tách đối tượng DSA khỏi tiêu chí hỏi; ưu tiên concept cụ thể khi câu hỏi có thuật toán rõ ràng, nhưng vẫn giữ Complexity làm topic cho câu hỏi định nghĩa Big-O/complexity chung. Truyền facet/flag nhất quán qua mọi nhánh liên quan, bảo toàn query tự nhiên và giới hạn retrieval.

| Regression bắt buộc | Kỳ vọng |
|---|---|
| What is the time complexity of Quick Sort? | target Quick Sort; complexity=True; tìm độ phức tạp thời gian |
| What is Big-O notation? | Không ép target sang thuật toán không được hỏi |
| Compare the time complexity of Merge Sort and Quick Sort | Hai thuật toán đúng; giữ facet so sánh |
| What is the running time of heap sort? | Nhận thuật toán và tiêu chí thời gian hoặc xử lý bảo thủ có căn cứ; không mất đối tượng |

**Nghiệm thu:** plan và API integration đúng ngữ nghĩa; lưu JSON plans trước/sau; chạy lại 40 câu và các probe mới không trùng mẫu benchmark. Không chỉ kiểm tra độ dài target.

### D-02 — Mất complexity flag và rewrite sai time/space (Medium / P1)

- **Thuộc:** S2.1; G2-01/02/04. Cùng sửa với D-01.
- **File:** `intent_router.py` (L223, 253), consumers của `ChatQueryPlan` nếu cần.
- **Tái hiện:** `Quick Sort có độ phức tạp thời gian là bao nhiêu?` → `complexity=False`; `Độ phức tạp không gian của Merge Sort là gì?` → tìm `Merge Sort time complexity`.
- **Yêu cầu:** nhận facet time/space/both/unspecified qua VI/EN, cả câu có hoặc không có prefix. Không mặc định time khi người dùng hỏi space; khi mơ hồ giữ truy vấn trung tính. Nếu bổ sung field nội bộ cho facet, giữ backward compatibility của consumers và test. Không yêu cầu evidence về complexity để bỏ toàn bộ phần định nghĩa có căn cứ; báo rõ phần còn thiếu.

| Regression | Kỳ vọng |
|---|---|
| Quick Sort có độ phức tạp thời gian là bao nhiêu? | Quick Sort, complexity=True, time |
| Độ phức tạp không gian của Merge Sort là gì? | Merge Sort, complexity=True, space; không rewrite sang time |
| What is the auxiliary space complexity of Merge Sort? | Giữ ý không gian phụ trợ |
| Phân tích độ phức tạp thời gian và không gian của BFS | Giữ cả hai facet; không mất BFS |
| Độ phức tạp của thuật toán X là gì? | Không tự suy ra time/space nếu không có căn cứ |

**Nghiệm thu:** unit và integration test cho mọi nhánh return liên quan, kể cả partial evidence; không thay ngữ nghĩa query khi rewrite.

### D-03 — Generalization gap với thuật ngữ ngoài aliases (Medium / P1)

- **Thuộc:** S2.1; G2-01/02/04.
- **File:** `intent_router.py` (L10–60, 176–186).
- **Tái hiện:** `Explain how Trie works for prefix search` → alias nguyên cụm 6 từ; `Compare Kruskal and Prim algorithms for Minimum Spanning Tree` → `['Kruskal','Tree']`, mất Prim và bối cảnh MST.
- **Yêu cầu:** mở rộng từ vựng theo corpus DSA có kiểm chứng hoặc trích xuất cụm kỹ thuật có quy tắc; xử lý longest-span, từ ghép, viết tắt/biến thể VI/EN, phân biệt đối tượng chính và ngữ cảnh. Không lấy từ con (Tree) thay cho cụm MST; không biến cả câu thành alias bắt buộc khi chưa biết concept. Giữ truy vấn đầy đủ cho fallback bảo thủ, không đoán concept tùy tiện. Không thêm gọi LLM riêng cho router nếu chưa duyệt latency/cost và contract.

| Regression | Kỳ vọng |
|---|---|
| Explain how Trie works for prefix search | Trie là đối tượng; giữ prefix search làm ngữ cảnh |
| Compare Kruskal and Prim algorithms for Minimum Spanning Tree | Kruskal + Prim; giữ MST là bối cảnh; không thay bằng Tree |
| Topological Sort, Floyd-Warshall, MST và biến thể VI/EN | Nhận đúng concept trong các câu tự nhiên độc lập |
| Thuật ngữ không có trong vocabulary | Fallback không làm mất ý hỏi, không bịa target, không cưỡng ép khớp nguyên câu |
| Câu nhiều đối tượng vượt giới hạn | Bounded search; báo đối tượng chưa tìm nếu có |

**Nghiệm thu:** test parametric với các biến thể chưa thấy; kiểm tra target, intent, facets và số lần search, không dùng 40 câu đã biết làm bằng chứng duy nhất.

### D-04 — Binary Search nhận nhầm bằng chứng BST (High / P0)

- **Thuộc:** S2.2; G2-02/03/04.
- **File:** `backend/app/orchestration/chat_retrieval.py` (L38–58); đối chiếu matcher trong `study_evidence.py`.
- **Tái hiện:** `Explain Binary Search` trên passage chỉ mô tả Binary Search Tree → 1 passage accepted, reason=None.
- **Yêu cầu:** phân biệt compound concept bằng longest-span hoặc rule phù hợp; chỉ chấp nhận evidence thực sự giải thích thuật toán Binary Search, không nhận chỉ vì substring trong BST hoặc điểm cao. Không loại nhầm chunk có cả hai khái niệm và giải thích đúng nội dung cần hỏi. Bảo toàn metadata/scope/TOC/score, weak evidence, empty scope và partial coverage.

| Fixture | Kỳ vọng |
|---|---|
| BST-only, score cao; hỏi Binary Search | 0 passage phù hợp; off_topic/abstention đúng, không gọi LLM vô ích |
| Binary Search-only; hỏi Binary Search | Evidence hợp lệ được giữ |
| Passage nói về BST và giải thích Binary Search thực chất | Không bị loại chỉ vì có từ Tree |
| BST-only; hỏi BST | Không regression |
| Chỉ evidence từ workspace khác | Không nhận; 0 scope leakage |

**Nghiệm thu:** independent probe D-04 và tests mới đều PASS; trace ghi nguyên nhân loại/nhận; live false abstention/grounding đánh giá riêng theo G2-02/03. Không hạ threshold toàn cục để đạt số liệu.

### D-05 — Citation ngoài phạm vi vẫn xuất hiện trong answer (Medium / P1)

- **Thuộc:** S2.2, giao điểm S2.3; G2-03/10.
- **File:** `backend/app/generation/rag_engine.py` (L131–147), `backend/app/generation/citations.py`, schema/frontend contract nếu thực sự cần.
- **Tái hiện:** LLM trả `Quick Sort uses divide and conquer [1] and is optimal [99].` với một evidence. `citations` chỉ có [1] nhưng answer vẫn có [99] và mode=llm.
- **Yêu cầu:** xác minh nhãn trong answer trước khi chấp nhận output; mọi nhãn citation được nhận diện phải tồn tại và khớp response citations/scope. Khi có citation bịa hoặc mất bao phủ, ưu tiên reject output/fallback extractive có nguồn rõ; không chỉ xóa [99] rồi giữ claim không căn cứ. Giữ cú pháp citation được hệ thống hỗ trợ, phân biệt ký hiệu code/index literal trong code block khi có thể. Không bịa evidence mới. Nếu đưa mã lỗi API mới phải được duyệt và cập nhật frontend/documentation.

| Regression | Kỳ vọng |
|---|---|
| [1] + [99] với 1 evidence | Không trả [99] như citation hợp lệ; không giữ claim không được hỗ trợ dưới dạng thành công |
| [0], nhãn lớn hơn N, chỉ citation sai | Reject/fallback minh bạch |
| [1], [2] đúng phạm vi | Giữ valid output và mapping |
| So sánh thiếu citation một phía | Giữ cơ chế partial/fallback đúng |
| Code chứa cú pháp mảng, citation thật ngoài code | Không hỏng code hợp lệ; nhãn nguồn thật vẫn được kiểm tra |

**Nghiệm thu:** test SDK giả lập + API response; assert answer/citations khớp và không giữ unsupported claim trong ca D-05. QA live kiểm tra nội dung, vì nhãn hợp lệ về cấu trúc không bảo đảm đúng ngữ nghĩa.

### D-06 — Quota protection tắt mặc định tại runtime (High / P0)

- **Thuộc:** S2.4 và LLM Client dùng chung; G2-07/09/10.
- **File:** `backend/app/core/config.py` (L24–26), `backend/.env.example` (L30–32), `backend/app/generation/provider_budget.py` (L44–45), `llm_client.py`, token packing và telemetry liên quan.
- **Tái hiện:** RPM/TPM/RPD = 0/0/0 → `acquire()` bỏ qua admission. Ledger chỉ dùng chung trong một process.
- **Yêu cầu đề xuất:** khi bật live provider, yêu cầu khai báo quota hợp lệ theo tài khoản/model hoặc có policy giới hạn bảo thủ đã được owner duyệt. Ưu tiên fail-closed ở đường gọi live nếu quota bắt buộc chưa cấu hình (hoặc disable live có lỗi cấu hình rõ ràng); không âm thầm gửi request khi quota protection tắt. Mock/offline và empty workspace vẫn hoạt động. Không tự coi 8.000 TPM lịch sử là quota hiện tại. Nếu cần chế độ bypass cho dev, chỉ cho phép tường minh theo policy được duyệt, không dùng cho live acceptance.
- Đảm bảo quota dùng chung Chat/Quiz/Roadmap trong process, reservation in-flight, rolling windows, actual usage reconciliation, retry accounting, giới hạn deadline và Retry-After. Không log key; log effective policy và lý do admission/rejection. Không thay 3 stage xác minh Quiz để giảm token bằng cách bỏ kiểm tra.
- State 2 live chỉ dùng một worker và key không bị chia sẻ với workload ngoài kiểm soát; nếu môi trường thực tế có nhiều worker/client dùng chung key, đánh dấu chưa được xác minh và yêu cầu giải pháp quản trị trước khi đánh giá. Hạ tầng distributed quota toàn diện không tự kéo vào State 2.

| Regression | Kỳ vọng |
|---|---|
| Live key + quota 0/0/0 | Không bypass âm thầm; lỗi cấu hình/cảnh báo và cơ chế chặn theo policy duyệt, 0 SDK call nếu fail-closed |
| Config quota hợp lệ | Admission được bật, trace có hiệu lực trên đường gọi thực tế |
| Concurrent Chat/Quiz/Roadmap gần quota | Reservation không vượt ledger; không race dẫn tới oversubscription trong mô phỏng |
| Retry-After, quota exhausted, deadline | Bounded retry hoặc partial/error phù hợp, không chờ vô hạn |
| Thiếu key | Offline/mock vẫn test được; live không PASS |
| Bất thường usage/SDK failure | Reconcile theo policy rõ, không mất accounting hoặc lộ secret |

**Nghiệm thu:** mock quota không có 429 tránh được do pacing; kiểm tra config startup/request path thực; khi live, ghi RPM/TPM/RPD đã duyệt, token actual/estimate riêng và phân loại 429. Không dùng nhiều key để né giới hạn.

### D-07 — Quiz validation bypass và false rejection (High / P0)

- **Thuộc:** S2.4; G2-06/07/10.
- **File:** `backend/app/schemas/quiz_topics.py` (L19–21, 30–48), `contracts.py`, `study_evidence.py`, `frontend/screens/quiz_ui.py`.
- **Tái hiện:** `_JOIN` bỏ sót `or`, `hoặc`, `/`, `+`; một số cụm VI hợp lệ bị từ chối. Hợp đồng đã duyệt cho phép một nhóm kiến thức nhất quán như `Tree, BST & AVL`.
- **Yêu cầu:** validate concept groups theo policy đã duyệt, bao phủ nhiều dạng dấu nối/cách diễn đạt song ngữ, NFKC, chữ hoa/thường/khoảng trắng. Không chỉ thêm regex blacklist; phân biệt cụm từ có liên từ nhưng là một khái niệm hợp lệ. Không tách dấu `+` bên trong `C++` như danh sách. Unknown/mixed explicit groups phải xử lý nhất quán với hợp đồng. Chủ đề rộng như `Cấu trúc dữ liệu và giải thuật` cần owner xác nhận có thuộc policy cho phép hay không; audit nêu false rejection nhưng không tự mở rộng ngoài hợp đồng một nhóm. Giữ limit 1–150 ký tự, num_questions 1–5 và Backend là nơi quyết định validation.

| Input | Kỳ vọng |
|---|---|
| Tree or Graph; Tree / Graph; Tree + Sorting; BFS hoặc Quick Sort | HTTP 422 trước retrieval/LLM |
| Tree, Graph, Sorting | HTTP 422 như contract hiện tại |
| Tree, BST & AVL | Hợp lệ; không đồng nghĩa sinh đủ câu nếu thiếu evidence |
| Độ phức tạp thời gian và không gian | Hợp lệ |
| Time & Space Complexity | Hợp lệ |
| C++ trong một chủ đề DSA hợp lệ | Không từ chối chỉ vì dấu + |
| Rỗng, quá dài, số câu ngoài 1–5 | Validation giữ nguyên |
| Cấu trúc dữ liệu và giải thuật | Chốt policy bằng văn bản, test đúng quyết định; không tự mở phạm vi |

**Nghiệm thu:** unit validation và HTTP integration tests, UI hiển thị lỗi đúng Backend, 0 provider call với input 422. Raw QZ_03 probe báo riêng; không sửa mẫu số 8 ca chuẩn hóa. Quiz vẫn kiểm chứng đáp án, explanation, evidence và duplicate detection.

### D-08 — Roadmap Tree bỏ sót Heap (Medium / P1)

- **Thuộc:** S2.5; G2-08/10.
- **File:** `backend/app/orchestration/study_evidence.py` (L313–314), `backend/app/generation/study_planner.py` (L97).
- **Tái hiện:** Goal `Tree`; Heap-only passage không có từ tree bị lọc, passage có `complete binary tree` qua inventory nhưng tên Heap bị loại ở catalog.
- **Yêu cầu:** đồng bộ family/concept matcher ở inventory và catalog; với chủ đề Tree rộng, giữ Heap/đống khi corpus có evidence và theo policy curriculum đã xác định. Chủ đề hẹp như BST không tự mở sang mọi cây; không lẫn heap memory với heap data structure. Không tạo title không có nguồn. Bảo toàn các mục tiêu RM_01–04, ordering và warnings.

| Fixture | Kỳ vọng |
|---|---|
| Tree + passage Heap có evidence nhưng không có chữ tree | Giữ Heap trong inventory và catalog |
| Tree + `A heap is a complete binary tree...` | Catalog có mục Heap khi đủ căn cứ |
| Cây + Đống (ngữ nghĩa cấu trúc dữ liệu) | Nhận đúng biến thể VI |
| BST cụ thể + Heap không liên quan | Không mở rộng topic vô cớ |
| Heap memory, unrelated Graph-only, empty scope | Không nhận nhầm hoặc bịa roadmap |

**Nghiệm thu:** test cả inventory và build_curriculum, integration `/api/roadmap`, trace danh sách catalog trước/sau; không chỉ kiểm tra số items.

### D-09 — Prerequisite sai từ câu phủ định (Medium / P1)

- **Thuộc:** S2.5; G2-08/10.
- **File:** `backend/app/generation/study_planner.py` (L36–39, 166–176).
- **Tái hiện:** `An AVL Tree does not require Graph traversal.` → tạo cạnh prerequisite sai AVL Tree → Đồ thị theo biểu diễn của audit.
- **Yêu cầu:** xác minh hướng phụ thuộc trong schema/graph; chỉ tạo cạnh khi quan hệ tiên quyết dương tính, có căn cứ. Xử lý phủ định VI/EN trong cùng mệnh đề, không dùng window từ khóa quá rộng làm mất quan hệ dương tính khác. Quan hệ mơ hồ có thể bỏ cạnh hoặc warning; không bịa. Giữ chống chu trình, sắp thứ tự topo và source provenance.

| Fixture | Kỳ vọng |
|---|---|
| An AVL Tree does not require Graph traversal. | Không tạo Graph prerequisite cho AVL |
| AVL Tree requires knowledge of binary search trees. | Giữ prerequisite BST nếu hai mục có evidence |
| AVL không cần duyệt đồ thị. | Không tạo cạnh phủ định |
| A requires B but does not require C. | Giữ B, không tạo C (fixture với concept thực) |
| Các cạnh xung đột/tạo cycle | Không tạo chu trình; warning khi cần |

**Nghiệm thu:** graph unit test và API integration; kiểm tra cạnh cụ thể, thứ tự, quote/evidence và không có dependency giả. Chạy lại 4 kịch bản mock trước khi live.

## 5. Tháo gỡ bốn blocker (không tính thêm State hoặc thay đổi checklist)

### B-01 — Khôi phục Qdrant Evaluation chuẩn (P0)

**Owner:** Evaluation owner; QA kiểm chứng; developer sử dụng runtime riêng. **Chặn:** G2-02–G2-08.

1. Tìm bản gốc `data/runtime/qdrant_eval/`, `data/runtime/ac04_eval_runtime/qdrant_eval_copy` và manifest/checkpoint State 1 trên máy người đã thực hiện Evaluation hoặc backup được phép truy cập. Git clone không đủ vì runtime bị ignore.
2. Đọc `evaluation/reports/02_chunking_indexing.md`, `04_system_evaluation.md`, manifests, cấu hình AC-04 và `evaluation/README.md`. Xác định collection, profile A, scope, payload, số points/chunks, embedding model/dimension, vector distance và version Qdrant. Kiểm tra nguyên vẹn của frozen chunks (6.366 Recursive; 13.390 Adaptive theo báo cáo). Không mặc định mỗi collection chứa đúng tổng này nếu có nhiều profile/scope; xác minh counts theo manifest.
3. Dừng process đang dùng index trước khi sao chép nhất quán; lập manifest SHA-256, kích thước, đường dẫn tương đối, metadata và nguồn bản sao. Giữ nguyên bản gốc, chỉ mở bản sao trong runtime mới. Không copy index đang ghi hoặc dùng chung path với runtime phiên người dùng.
4. Nếu bản gốc không còn, có thể đề xuất tái tạo từ frozen chunks và đúng scripts/model/config/metadata ở State 1. Lưu build commands, version, provenance, counts, scope và đối chiếu sample retrieval/ranking với baseline. Không gọi index tái tạo là bản sao byte-identical. QA phải duyệt tính tương đương trước live; nếu không chứng minh được, giữ BLOCKED, ghi rõ khác biệt và không công bố before/after như cùng protocol.
5. Smoke local: health/ready, scope đúng, retrieval cho sample, Qdrant isolation, không lẫn `qdrant_local`. Ghi snapshot trước/sau và danh sách protected paths; không ghi đè các artifact cũ.

**Deliverable:** `EVALUATION_INDEX_RECOVERY.md`, `index_manifest.json`, hash report, smoke logs, QA decision về provenance/equivalence. B-01 chỉ CLOSED khi có index được QA xác nhận đủ cho protocol live gốc.

### B-02 — Groq key, quota và ngân sách kiểm thử (P0)

**Owner:** Project Owner hoặc người quản lý môi trường; developer xác minh D-06; QA kiểm tra preflight. **Chặn:** toàn bộ live.

- Dùng key được cấp phép từ môi trường nhóm, cấu hình cục bộ theo `backend/.env.example`. Không gửi key qua chat, issue, GitHub hoặc report. Nếu cần tài khoản/budget mới, người có quyền quản lý dịch vụ trực tiếp phê duyệt.
- Xác minh model `openai/gpt-oss-120b`, actual quota RPM/TPM/RPD và tổng ngân sách được owner duyệt. Không mặc định 8.000 TPM, 1.000 RPD lịch sử vẫn áp dụng. Ghi effective limits, window/pacing, giới hạn tổng request/token, số worker, thời điểm run; không lưu bí mật.
- Test config được load thực sự; xác nhận admission bật, `pip check`, smoke Groq và HTTP nhỏ có căn cứ. `tests/smoke_groq.py` exit 77 là thiếu key/BLOCKED, không phải PASS.
- Chạy mock trước; chỉ chạy live theo ngân sách đã duyệt và có B-01, D-06 sẵn sàng. Không dùng key khác để vượt quota, không chạy đồng thời workload ngoài protocol. Khi hết quota hoặc lỗi provider, dừng/tiếp tục theo chính sách đã duyệt, ghi từng attempt và không loại ca lỗi khỏi mẫu số.

**Deliverable:** `LIVE_PREFLIGHT.md`, config redacted, smoke log, quota/usage snapshot (không chứa key). B-02 chỉ CLOSED khi live preflight và budget được xác nhận, không có nghĩa gate live đã PASS.

### B-03 — Xử lý 5 lỗi Evaluation full-suite (P1 bắt buộc)

**Owner:** Evaluation owner phối hợp developer/QA. **Chặn:** G2-09, có liên quan G2-10. Không đổ lỗi cho developer State 2 về regression chưa xảy ra; cũng không miễn nghiệm thu vì lỗi có trước.

| Test node (tên rút gọn) | Nguyên nhân theo audit |
|---|---|
| `test_consolidation::test_relocation_manifest_and_path_resolution` | 7 artifacts thiếu, 5 relocation hashes lệch CRLF |
| `test_stage05_visualizations::test_stage04_inputs_and_git_baseline_intact` | `git rev-parse main` không thấy local branch; validator khóa branch/SHA cũ, thiếu 5 backup và 2 frozen chunk hashes CRLF |
| `test_stage05_visualizations::test_all_28_logical_figures_png_svg_and_manifests_valid` | Kế thừa input integrity/validator trên |
| `test_consolidation::test_exact_5_official_reports_and_readonly_validation` | Kế thừa relocation/input integrity |
| `test_ac04_completion::test_ac04_validation_6_figures_zero_secrets_and_preserved_stage04_05` | Kế thừa Stage 04/05 integrity |

**Bảy tệp thiếu cần tìm đúng đường dẫn từ `evaluation/manifests/relocation_manifest.json`:**

- `generated_answers.jsonl`
- `packed_contexts_budget.jsonl`
- `packed_contexts_main.jsonl`
- `latency_raw.jsonl`
- `retrieval_rankings.jsonl`
- `robustness_prepared.jsonl`
- `study_prepared.json`

**Bảy trường hợp byte-hash lệch do EOL theo audit:** 5 relocation files (`knowledge_unit_coverage.jsonl`, `answer_judgments.jsonl`, `context_budget_answers.jsonl`, `no_rag_baseline_answers.jsonl`, `candidate_pool_rankings.jsonl`) và 2 frozen `chunks.jsonl` ở Recursive/Adaptive. Audit báo LF-normalized hashes khớp. Đây là bằng chứng phân loại, không phải cho phép ghi đè artifact.

**Trình tự:**

1. Tái hiện 5 node ID trên clean baseline và candidate với Windows/Python 3.11.9, cùng dependencies, basetemp riêng. Lưu full logs/JUnit. Kiểm tra `git branch -a`, `git show-ref`, `git config --get core.autocrlf` và `git ls-files --eol`; không thay config global hoặc giả mạo lịch sử. Nếu validator thiếu local `main`, có thể tạo ref local đúng `origin/main` trong clone test cô lập (nếu chưa tồn tại) và chạy lại; không chuyển branch State 2 sang branch lịch sử chỉ để qua assertion.
2. Evaluation owner tìm 7 file gốc và 5 backup theo manifest/validator; kiểm chứng SHA-256, provenance, thời điểm, restore vào bản sao evaluation được phép. Không tạo nội dung giả hoặc placeholder để đáp ứng exists(). Nếu không có bản gốc, lập hồ sơ mất artifact và quy trình tái lập/đối chiếu; không tự gọi output tái lập là artifact lịch sử.
3. Phân biệt raw SHA-256, Git blob SHA, LF-normalized SHA-256. Dùng clean checkout với chính sách EOL phù hợp hoặc kiểm tra blob/nội dung canonical theo giao thức được QA phê duyệt. Không sửa manifest để khớp hash mới; không normalize file gốc chỉ để qua test. Nếu cần `.gitattributes`/validator mới, mở PR riêng, chứng minh kiểm tra tampering vẫn phát hiện thay đổi thật và giữ manifest lịch sử.
4. Phân biệt validator dùng cho snapshot lịch sử với validator cho checkout kế tiếp: đề xuất tham số hóa expected baseline/snapshot có provenance hoặc kiểm tra ancestry/đúng artifact trong protocol được owner + QA phê duyệt. Không thay `assert` bằng `True`, bỏ 5 tests, bỏ kiểm tra missing file hoặc nới tiêu chí toàn vẹn. Không bắt QA giả mạo branch/SHA.
5. Nếu phải thay đổi giao thức validation, trình proposal trước khi code: nguyên nhân, ảnh hưởng, điều kiện tương đương, backward tests và negative tamper tests. Giữ kết quả lịch sử nguyên vẹn. QA ghi quyết định phê duyệt có phiên bản; nếu không được duyệt, B-03 còn BLOCKED.
6. Chạy lại 5 tests và toàn bộ `tests/` sau khi tích hợp fix/restore. Nếu root pytest có permission error ở runtime cũ, dùng checkout sạch, basetemp riêng và báo rõ phạm vi collection; không xóa runtime. G2-09 chỉ PASS khi không còn failure chưa xử lý, không có skip/xfail che lỗi; mọi ngoại lệ môi trường phải có giải pháp kiểm chứng và QA chấp thuận theo đặc tả gốc.

**Deliverable:** `EVALUATION_INTEGRITY_RESOLUTION.md`, missing-file register, raw/LF/blob comparisons, restoration/protocol approval, before/after JUnit, negative tamper tests nếu sửa validator. Nếu chưa có đủ điều kiện, giữ B-03 BLOCKED, không hạ chuẩn.

### B-04 — Human QA sign-off (P1 bắt buộc)

**Owner:** QA Lead / Project Owner. Không yêu cầu developer hoặc Agent tự ký thay người kiểm tra.

- Chuẩn bị rubric theo mục 5 đặc tả gốc: đúng intent, useful grounded answer, citation thực sự hỗ trợ claim, coverage/partial/refusal, quiz schema + đáp án + giải thích + không trùng, roadmap đúng topic + prerequisites + nguồn, scope/negative controls.
- Kiểm tra tối thiểu các ca chuyển từ abstained thành có trả lời, ca còn abstain, Quiz/Roadmap lỗi gốc và negative controls. Với metric 32/40 và 4/40 mỗi config, phải có đủ đánh giá từng ca để tính mẫu số và kết quả; không lấy vài mẫu rồi suy rộng. Agent có thể hỗ trợ chấm sơ bộ và lập evidence; ghi riêng quyết định của người duyệt.
- Chốt answerability trước hoặc dựa trên rubric nhất quán, không đổi nhãn sau khi thấy kết quả chỉ để qua gate. Giữ `human_validated=false` của dataset State 1 nếu chưa thực hiện quy trình thẩm định Ground Truth chính thức (State 4); lưu human review của State 2 riêng.
- Ghi reviewer, ngày, candidate SHA, config/index/dataset hash, case ID, lý do PASS/FAIL, evidence, quyết định cuối. Chỉ đóng B-04 khi QA đã xem đủ evidence và ký. AI verdict GO chỉ là khuyến nghị cho người nghiệm thu.

## 6. Xử lý phạm vi branch và rủi ro liên quan

- Git diff theo audit: commit `23748c5` chứa phần triển khai/test/handover; `bdcd686` thêm audit và Final Plan; `53690fc` thêm 5 PDF nghiên cứu và đặc tả State 2. Không phát hiện code State 3–8 trong hai commit docs sau. Final Plan/PDF là vấn đề quản lý phạm vi, không phải defect chức năng thứ mười.
- Giữ tài liệu State 2 và bằng chứng review. Đề xuất PR tài liệu riêng cho `docs/plans/FINAL_IMPROVEMENT_IMPLEMENTATION_PLAN.md` và `docs/papers/final/`; chỉ thực hiện khi owner duyệt, không xóa tài liệu mất mát hoặc rewrite/force-push branch. Có thể chấp thuận giữ tài liệu nếu owner ghi rõ scope exception và QA xác nhận không ảnh hưởng chức năng. Việc loại file bằng commit mới không xóa binary khỏi lịch sử Git; không cần rewrite lịch sử chỉ vì 5 PDF.
- Spec gốc và bản repo đã khớp blob SHA; lưu kết quả xác minh G2-10. Không sửa bản gốc bằng phụ lục này; không coi toàn gate PASS chỉ vì hash trùng.
- `guardrail.py` được báo cáo còn scaffold, `is_safe` mặc định True. Không coi đó là hệ thống guardrail hoàn chỉnh. Ghi risk/backlog cho State phù hợp; nếu negative controls/scope gate State 2 thất bại, phải sửa tối thiểu hoặc trình QA quyết định phạm vi, không hoãn tiêu chí bắt buộc.

## 7. Regression và quy trình nghiệm thu Round 2

### 7.1. Offline trước live

Yêu cầu chạy lại independent probes Round 1 (giữ script gốc và expected behavior; bản mở rộng lưu riêng), thêm biến thể mới theo mục 4, targeted suite và full suite. Đọc script trước khi thực thi. Dùng output ngoài repo và virtualenv riêng cho candidate. Không dùng lại output cũ làm kết quả mới.

Ví dụ PowerShell, từ root repo candidate, Windows có Python 3.11. Chọn thư mục audit mới chưa tồn tại. Dùng dependency lock/snapshot đã kiểm chứng nếu có, nếu dùng `requirements.txt` ghi phiên bản thực tế và khác biệt. Không overwrite venv hoặc output của Round 1:

```powershell
$Audit = 'D:\DSA-State2-QA-Round2'
if (Test-Path $Audit) { throw 'Choose a new audit directory' }
New-Item -ItemType Directory -Path $Audit | Out-Null
py -3.11 -m venv "$Audit\.venv311"
$Py = "$Audit\.venv311\Scripts\python.exe"
& $Py --version
& $Py -m pip install -r requirements.txt -r evaluation/requirements.txt pytest
if ($LASTEXITCODE -ne 0) { throw 'Dependency installation failed' }
& $Py -m pip check 2>&1 | Tee-Object "$Audit\pip_check.txt"
$PipCheckExit = $LASTEXITCODE
& $Py -m pip freeze | Set-Content "$Audit\pip_freeze.txt"
$env:PYTHONDONTWRITEBYTECODE = '1'
git rev-parse HEAD | Set-Content "$Audit\head_before.txt"
git status --porcelain | Set-Content "$Audit\status_before.txt"
```

Các lệnh test mẫu dựa trên file đã có ở SHA Round 1; bổ sung file regression mới của candidate nếu có. Lưu mã thoát ngay sau mỗi lần chạy, không diễn giải logs thành PASS nếu exit khác 0:

```powershell
& $Py -m pytest -q -p no:cacheprovider `
  tests/unit/test_state2_backend.py tests/unit/test_state2_llm.py `
  tests/unit/test_state2_quota.py tests/unit/test_chat_retrieval.py `
  tests/unit/test_generation_fixes.py tests/unit/test_llm_reliability.py `
  tests/unit/test_study_quality.py tests/integration/test_state2_contracts_api.py `
  tests/integration/test_chat_retrieval_api.py tests/integration/test_study_quality_api.py `
  tests/integration/test_study_sessions.py tests/integration/test_document_lifecycle.py `
  --basetemp="$Audit\tmp_targeted" --junitxml="$Audit\targeted.xml" 2>&1 | Tee-Object "$Audit\targeted.txt"
$TargetedExit = $LASTEXITCODE
"exit=$TargetedExit" | Set-Content "$Audit\targeted_exit.txt"

1..10 | ForEach-Object {
  $i = $_
  & $Py -m pytest tests/unit/test_llm_reliability.py -q -p no:cacheprovider `
    --basetemp="$Audit\tmp_reliability_$i" --junitxml="$Audit\reliability_$i.xml" 2>&1 | Tee-Object "$Audit\reliability_$i.txt"
  $e = $LASTEXITCODE
  "run=$i exit=$e" | Add-Content "$Audit\reliability_summary.txt"
}

& $Py -m pytest tests -q --tb=short -p no:cacheprovider `
  --basetemp="$Audit\tmp_full" --junitxml="$Audit\full.xml" 2>&1 | Tee-Object "$Audit\full.txt"
$FullExit = $LASTEXITCODE
"exit=$FullExit" | Set-Content "$Audit\full_exit.txt"
git rev-parse HEAD | Set-Content "$Audit\head_after.txt"
git status --porcelain | Set-Content "$Audit\status_after.txt"
```

Nếu Python 3.11.9 không có, ghi môi trường thực tế và làm rõ giới hạn so sánh; không tự công nhận Windows reliability PASS thay cho protocol. Nếu tests phụ thuộc dữ liệu/runtime, kiểm tra paths và cách ly trước khi chạy. `pytest tests` là phạm vi source tests đã kiểm toán, vẫn cần xác minh collection đầy đủ và giải trình root collection theo đặc tả gốc. Số test có thể tăng khi thêm regression; không lấy 255 hoặc 434 làm mục tiêu số lượng cứng. Mọi test cũ phải giữ coverage thực chất; so sánh node IDs và failures mới với baseline.

### 7.2. Live Groq & HTTP End-to-End — sau offline và preflight

Đọc `evaluation/scripts/run_ac04_completion.py`, `evaluation/ac04_completion/`, báo cáo 04/05 và `--help` thực tế để xác định flags/output. Không chạy runner mặc định nếu có nguy cơ ghi đè State 1. Nếu runner không hỗ trợ runtime/output tách biệt, dùng clone/harness cô lập sau QA duyệt; không sửa lịch sử để chạy. Chỉ chạy khi đủ B-01, B-02, D-06, offline không còn lỗi bắt buộc và ngân sách được owner duyệt.

| Nhóm | Protocol phải bảo toàn | Mẫu số |
|---|---|---:|
| Chat A | Recursive profile + hybrid rerank, pool=10, top-k=5 | 40 |
| Chat B | Cùng protocol, pool=30, top-k=5 | 40 |
| Q018 | Kiểm chứng lỗi truncation lịch sử, trace riêng; nếu nằm trong 40 của B thì không đếm thêm vào metric | 1 trace |
| Quiz | 8 ca chuẩn hóa gốc, num_questions=5 | 8 ca / 40 câu |
| Raw QZ_03 | `Tree, BST & AVL` theo policy mới, probe riêng | 1 probe |
| Roadmap | RM_01–RM_04 nguyên văn | 4 |
| Robustness | 20 ca gốc (gồm 8 OOD/unanswerable) | 20 |
| HTTP edge cases | 9 ca gốc | 9 |

Không cộng Q018 hoặc raw probe vào mẫu số chính. Nếu retry, giữ nguyên case ID và báo tất cả attempts; xác định cách chọn kết quả theo protocol đã duyệt trước run. Không tự loại ca 429/timeout/invalid output. Nếu budget/index không đủ để hoàn thành, ghi BLOCKED và phần thực sự đã chạy; không công bố metric chưa đầy đủ như đã PASS. Lưu latency p50/p95, HTTP status và provider status riêng, model/config, context, token usage, mode/error, citations, case-level grounding và scope, không lưu bí mật. HTTP 200 không chứng minh functional success.

### 7.3. Acceptance matrix — giữ nguyên 10 gate

| Gate | Điều kiện nghiệm thu gốc | Bằng chứng Round 2 | Trạng thái đầu vào |
|---|---|---|---|
| G2-01 | 100% test router/target mới và cũ PASS | D-01/02/03; plan before/after; independent probes | FAIL |
| G2-02 | False abstention ≤4/40 (10%) **mỗi** config A và B; QA review | 80 records, answerability/trace và D-04 | BLOCKED + defect |
| G2-03 | ≥32/40 useful grounded answers **mỗi** config A và B, LLM/extractive báo riêng | Case-level answer/citation review; D-05 | BLOCKED + defect |
| G2-04 | 8/8 OOD/unanswerable, 9/9 edge; 0 scope leakage; partial/typo/paraphrase/distractor regression PASS | 20 robustness + 9 edge, API negative tests | BLOCKED |
| G2-05 | 0 plain-text truncation mang nhãn JSON; mock text/JSON/error/deadline PASS; Q018 trace | SDK/API/FE fallback regression, live Q018 | BLOCKED (code/mock đạt Round 1) |
| G2-06 | Mock đủ 5/5 với mọi fixture đủ evidence; live ≥6/8 đủ 5/5 sạch lỗi và ≥32/40 verified; giải thích các ca còn lại | 8 Quiz outputs, rubric/token logs, regression D-07 | BLOCKED |
| G2-07 | 0 429 tránh được do pacing mô phỏng; live mục tiêu 0 429 tránh được, phân loại ngoài kiểm soát; topic policy rõ | D-06/07, quota mock + live telemetry, raw probe | FAIL + BLOCKED |
| G2-08 | 4/4 Roadmap đúng scope, grounded nếu đủ evidence; không bỏ topic có evidence mà không báo | D-08/09, inventory/catalog/graph, live outputs + human review | BLOCKED + defect |
| G2-09 | Windows reliability 10/10, full suite 0 failure chưa xử lý, pip check sạch | 10 logs + full JUnit + B-03 closure | FAIL/BLOCKED |
| G2-10 | Bảo toàn corpus/index/config/method ngoài thay đổi được duyệt; API/session lifecycle, không secret | Diff/hashes, scope decision, API regression, spec hash | BLOCKED (spec hash đã xác minh) |

Chi tiết định nghĩa phép đo theo mục 5.1 của đặc tả gốc; bảng này không thay thế nguyên bản. Nếu corpus thật sự thiếu evidence khiến ngưỡng roadmap không thể áp dụng, QA phải duyệt protocol theo đặc tả gốc, giữ BLOCKED trong khi chưa duyệt. Không hạ ngưỡng hồi tố.

### 7.4. Checklist State 2 không thay đổi

| Mục | Gate bắt buộc theo đặc tả gốc | Trạng thái QA |
|---|---|---|
| S2.1 Intent Router | G2-01, G2-02, G2-04 | TODO Round 2 |
| S2.2 Chat Retrieval & Abstention | G2-02, G2-03, G2-04, G2-10 | TODO Round 2 |
| S2.3 LLM Client | G2-05, G2-09 | TODO Round 2 |
| S2.4 Quiz | G2-06, G2-07, G2-10 | TODO Round 2 |
| S2.5 Study Roadmap | G2-08, G2-10 | TODO Round 2 |
| S2.6 Windows timing | G2-09 | TODO Round 2 |

D-04/D-05 cũng ảnh hưởng trực tiếp đến grounded functional success; không đóng S2.2 khi còn lỗi đã biết. Không nhầm TODO Round 2 với PASS Round 1.

## 8. Hồ sơ bàn giao và mẫu báo cáo

Developer lưu hồ sơ mới ở thư mục `state2-corrective-handover/` hoặc thư mục riêng được QA duyệt. Không ghi đè `state2-handover/` Round 1. Raw provider log/data riêng tư ở máy được phép, chỉ đưa report đã redacted và evidence phù hợp lên Git.

```text
state2-corrective-handover/
  SUMMARY.md
  DEFECT_REGISTER.md
  BLOCKER_REGISTER.md
  ACCEPTANCE_MATRIX.md
  API_CONFIG_CHANGES.md
  EVALUATION_INDEX_RECOVERY.md
  EVALUATION_INTEGRITY_RESOLUTION.md
  LIVE_PREFLIGHT.md
  STATE3_HANDOVER.md
  evidence/
    git/
    probes/
    offline/
    integrity/
    live/
    human_review/
```

Mỗi D-ID: severity, SHA trước/sau, file/dòng, original probe, expected/actual, root cause, fix rationale, regression mới/cũ, commands/exit/log, phạm vi thay đổi, owner, trạng thái kỹ thuật `OPEN / FIXED_PENDING_QA / VERIFIED / REOPENED`. Mỗi B-ID: owner, blocker root cause, điều kiện đóng, artifacts, approval, `OPEN / BLOCKED / READY_FOR_REVIEW / CLOSED`. Mỗi G-ID: ngưỡng gốc, baseline, Round 1, Round 2 đo thật, denominator, evidence, còn thiếu, `PASS / FAIL / BLOCKED`, reviewer/date. Không suy ra PASS từ code đã merge.

**Bảng giao việc theo dõi (khởi tạo):**

- [ ] D-01 — Router mất thuật toán ở complexity query
- [ ] D-02 — Time/space facet và complexity flag
- [ ] D-03 — Generalization của concept matching
- [ ] D-04 — Binary Search vs BST
- [ ] D-05 — Citation ngoài phạm vi
- [ ] D-06 — Quota runtime default
- [ ] D-07 — Quiz topic validation
- [ ] D-08 — Tree/Heap inventory và catalog
- [ ] D-09 — Negated prerequisites
- [ ] B-01 — Eval index recovery
- [ ] B-02 — Live provider setup
- [ ] B-03 — Full-suite integrity resolution
- [ ] B-04 — Human QA sign-off

Đây là checklist phụ theo dõi corrective, không cộng 13 mục vào tổng 87 công việc Roadmap.

## 9. Prompt giao cho developer / coding Agent

Sử dụng kèm file này, `STATE_2_BACKEND_FIXING.md` gốc, `STATE_2_INDEPENDENT_QA_REPORT.md` và independent probes/logs Round 1 nếu có. Khác với prompt Audit Only trước đó, nhiệm vụ này **cho phép sửa source và bổ sung regression tests trong phạm vi State 2**; QA độc lập sẽ thực hiện lượt riêng.

> Act as the State 2 Backend implementation developer for DSA Document Assistant Using Hybrid RAG. Read the original STATE_2_BACKEND_FIXING.md, the independent QA Round 1 report and STATE_2_CORRECTIVE_FIXING.md in full. Inspect the repository and verify the starting branch/SHA against the audited commit 53690fc54b6144da59fe06b1aaec358cf2f3244e and any later approved changes. Do not overwrite uncommitted work.
>
> Implement all nine corrective defects D-01 through D-09, following the module ordering and regression expectations in section 4. Reproduce each failure, confirm the actual root cause, make minimal maintainable fixes, add unit/API regression tests including unseen variants, and rerun the independent probes. Do not hardcode the benchmark, loosen evidence validation or citations, change retrieval/chunking defaults, disable abstention, weaken tests, change acceptance thresholds, or start State 3. Preserve the approved truncated_text and coherent-topic Quiz contracts. If a contract decision remains ambiguous, document the proposed behavior and obtain owner approval; continue other independent work.
>
> Coordinate B-01 and B-03 with the Evaluation owner, B-02 with the Project Owner, and B-04 with independent QA. Do not fabricate missing artifacts, rewrite historical manifests, or access/store credentials in reports. Do not run live calls until the approved index, quota, budget and isolated runtime are available and offline tests pass. Do not replace full live acceptance with mocked or smoke results. Do not modify research artifacts or validators without an explicitly approved recovery protocol.
>
> Run the targeted regression suite, full tests, pip check and Windows Python 3.11.9 reliability suite ten times. Preserve all evidence and distinguish new regression from pre-existing failure. Prepare the separate corrective handover described in section 8. Report each defect and blocker status, exact changed files and candidate SHA (or explicitly state working-tree-only if not committed), test results, gate evidence and unresolved issues. Use Vietnamese for the report and English technical terminology. Do not self-certify QA PASS, merge main, push without owner approval, or begin State 3. Implement the scoped fixes now; if an external prerequisite is missing, mark it BLOCKED and continue independent tasks.

## 10. Quyết định chuyển State và đánh giá

### Điều kiện GO

- 9/9 defects đã được QA kiểm chứng và đóng, không còn lỗi chức năng bắt buộc chưa giải quyết.
- B-01–B-04 đã được tháo gỡ, có evidence tương ứng; scope docs được owner/QA quyết định, không còn vấn đề spec/integrity chưa xác nhận.
- 6/6 checklist và 10/10 gate theo đặc tả gốc PASS, không có gate bắt buộc FAIL/BLOCKED; QA Lead ký SHA đúng bản đã test.
- PR/diff/config/index/dataset/evidence và hướng setup được bàn giao; nếu merge tạo SHA khác, kiểm tra diff và chạy integration/regression phù hợp trước khi chốt SHA State 3.

Nếu còn lỗi xác định: NO-GO. Nếu thiếu điều kiện hoặc bằng chứng: BLOCKED. Nếu cả hai: NO-GO + BLOCKED. Không dùng phần trăm implementation hoặc số test PASS thay cho gate. Trước khi GO, tiến độ chính thức theo checklist dự án vẫn chỉ tính các mục đã được nghiệm thu; không tự chuyển 6/87 thành 12/87. Sau khi đủ sáu mục, mới đạt 12/87 (~13,8% theo số mục, không phải % effort).

**QA sign-off (để trống đến khi có kết quả):**

- Reviewer / date:
- Baseline SHA / Round 1 SHA / Candidate SHA / Accepted SHA:
- Defects verified: ___/9; Blockers closed: ___/4
- State 2 checklist accepted: ___/6; Gates accepted: ___/10
- Unresolved risks and exceptions approved (if any):
- Decision: GO / NO-GO / BLOCKED / NO-GO + BLOCKED
- Human QA signature or recorded approval:

**Đánh giá và đề xuất:** Không đổi Roadmap 8 States, nhân sự State 2 vẫn 1 developer. Tập trung sửa đúng chín lỗi, đồng thời tháo gỡ hạ tầng để tránh mất thêm lượt QA vì thiếu index/key. Ưu tiên fail-closed cho live quota thiếu cấu hình, fallback có căn cứ cho citation lỗi và rule tổng quát hóa theo concept thay vì hardcode query. Đây là phương án kỹ thuật đề xuất, developer có thể chọn cách tương đương nếu chứng minh đúng yêu cầu và giữ contract. Không bắt buộc tách docs bằng rewrite Git; cần quyết định scope của owner. Không tự coi cụm Quiz quá rộng là hợp lệ nếu chưa chốt policy.

**Giới hạn:** Tài liệu này dựa trên báo cáo QA Round 1 do người dùng cung cấp, bản đặc tả gốc đã đối chiếu blob SHA và nội dung repository đã đọc tại SHA Round 1. Chưa có file logs/probes JSON thô độc lập ngoài báo cáo để chạy lại trong phiên lập tài liệu; các lỗi và số liệu thực thi là kết quả Agent báo cáo, chưa phải kết quả đo mới của người soạn. Không thực hiện sửa code, push, merge, live calls hoặc thay đổi các gate. Các regression bổ sung, thứ tự sửa và cấu trúc bàn giao là đề xuất cho Round 2.
