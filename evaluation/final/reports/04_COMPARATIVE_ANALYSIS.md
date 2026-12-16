# 04 — PHÂN TÍCH SO SÁNH, TÁC ĐỘNG KIẾN TRÚC VÀ GIẢI QUYẾT CÂU HỎI NGHIÊN CỨU

Tài liệu này đối chiếu trực diện **Baseline vs Phiên bản Cải tiến** qua toàn bộ vòng đời dự án, chứng minh bằng chứng Evaluation đã định hình từng quyết định kiến trúc như thế nào, và tổng kết trạng thái giải quyết của **RQ1–RQ8** cùng mục tiêu nghiên cứu **R4-01**.

---

## 1. Bảng So Sánh Tổng Thể: Baseline Ban Đầu vs Phiên Bản Final

*(Lưu ý: Mọi phép so sánh dưới đây đều giữ đúng giao thức tương đương — không trộn kết quả offline với live hay khác bộ dữ liệu.)*

| Hạng mục / Chức năng | Chỉ số đại diện | Baseline (Giai đoạn cũ) | Phiên bản Final (Cải tiến) | Mức cải thiện | Giao thức & Nguồn |
|---|---|---:|---:|---|---|
| **Embedding & Truncation** | Tỷ lệ cắt cụt (`6.366` chunks) | `43,20%` (MiniLM-128) | **`0,00%`** (E5-small-512) | **`-43,20 pp`** (`G4-03 PASS`) | Offline Tokenizer (`VERIFIED_RAW` / `REPORT_ONLY`) |
| **Standalone Dense Retrieval** | `nDCG@5` (Q40 v3 / HO20 v2) | `0,4285` / `0,5226` (MiniLM) | **`0,5814` / `0,6048`** (E5) | **`+0,1529` / `+0,0822`** | Offline PO-confirmed (`REPORT_ONLY`) |
| **Hybrid Rerank Recall** | `Recall@15 (g>=2)` Q40 / HO20 | `0,6948` / `0,8032` (S2) | **`0,7657` / `0,8711`** (S3/6.8.1) | **`+0,0709` / `+0,0679`** | Offline PO-confirmed (`REPORT_ONLY`) |
| **Runtime Retrieval Parity** | Q40 `CER@15` & Top-15 Order | `70,0%` (`12,25/15`, pool=20) | **`77,5%` (`40/40` exact, pre_rrf=60)** | **`+7,5 pp` & 100% Parity** | Offline Q40 v3 (`REPORT_ONLY`) |
| **Context Packing** | Q40 `Packed CER` (`G4-06`) | `45,0%` (S2) → `60,0%` (S4) | **`75,0%`** (S6.8.2 C55 `<=2560`) | **`+15,0 pp`** (`FAIL → PASS`) | Offline Q40 v3 (`REPORT_ONLY`) |
| **Chat Live (HO20)** | PASS / False Abst. / Citation | `40,0%` / `10,0%` / `100%` (S4) | **`95,0%` / `0,0%` / `100%`** (v9/v13) | **`+55,0 pp` PASS, `-10 pp` FA** | Live Groq (`REPORT_ONLY`, `human_verified=false`) |
| **Quiz Doc-Grounded (Core-8)** | Joint Semantic PASS (`G4-13`) | `27,5%` (S4 S2) / `32,5%` (S4 S3) | **`80,0%` (`32/40`, v13 Run 1)** | **`+47,5 pp`** (`G4-13 MET`) | Live Groq (`REPORT_ONLY`, `human_verified=false`) |
| **Quiz Token Efficiency (`R4-01`)** | Tokens / Verified Question | `4.887,5` (v8.1 matched `QZ01-06`) | **`2.788,5`** (v13 matched) | **`-42,9%`** (`R4-01 MET`) | Live Groq (`REPORT_ONLY`) |
| **Quiz Topic-Based (S8.4 Live)** | Calls / Tok/Q / Latency / Cross-Dup | `5,33` / `1.472` / `62,9s` / `60%` | **`2,00` / `589` / `22,6s` / `20%`** | **`-62,5%` / `-60,0%` / `-64,1%` / `-40pp`** | Live Groq `n=3` (`VERIFIED_RAW`, `human_verified=false`) |
| **Study Topics (`0` LLM calls)** | Recall (`G4-15`) & `prim_root` FP | `71,25%` (`57/80`), `1` FP (S4) | **`97,50%` (`78/80`), `0` FP** (S6.8.4) | **`+26,25 pp`** (`FAIL → PASS`) | Offline GT v2 (`REPORT_ONLY`) |
| **Concept Inventory Speed** | Full `6.366` chunks CPU time | `~18.000–23.000 ms` (S6.8.6) | **`3.286,3 ms`** (Pre-compiled) | **`5,5–7,0x` nhanh hơn** | Offline CPU (`REPORT_ONLY`) |
| **Learning Roadmap** | Semantic PASS (`RM_02`, `RM_03`) | `0/4` (AC-04) / `0/2` (S4) | **`2/2` AI-judged PASS** (v9.1/v13) | **`0% → 100%`** (`0` unsup. quote) | Live Groq (`REPORT_ONLY`, `human_verified=false`) |
| **Conversational RAG (S8.2)** | Follow-up / Turn Pass / Ret Calls | `58,0%` / `68,8%` / `143` calls | **`100%` / `98,2%` / `116` calls** | **`+42pp` / `+29,5pp` / `-18,9%`** | Offline 112 turns (`VERIFIED_RAW`) |
| **Real-World OCR (6 Decks)** | Partial OCR / Skipped Imgs / Chars | `5/6` (`83,3%`) / `510` / `10.753` | **`0/6` (`0%`) / `0` / `16.576`** | **`-83,3pp` Partial, `+54,2%` chars** | Real EasyOCR CPU 425p (`REPORT_ONLY`) |
| **Coding Workspace & Judge0** | Catalog / Output Cap / Live Matrix | `8` bài / `64 KiB` / `DEFERRED` (S7) | **`18` bài / `2 MiB` / `36/36 PASS`** | **`+10` bài, `32x` output cap** | Real Judge0 VM (`REPORT_ONLY`) |

---

## 2. Evaluation Đã Tác Động Đến Quyết Định Kiến Trúc Như Thế Nào?

Một giá trị cốt lõi của đồ án này là **mọi thay đổi kiến trúc lớn đều xuất phát trực tiếp từ bằng chứng đo đạc (Evidence-Driven Engineering)**, không dựa trên cảm tính:

1. **Giữ `Recursive 512/100` thay vì chuyển sang `Structure-Adaptive` hay `Token-Aware`, nhưng nâng cấp Embedding lên `multilingual-e5-small`:**
   - Stage 04 và State 3 chứng minh `Structure-Adaptive` (`-0,1461` nDCG@5, `p_holm=0,001`) và `Token-Aware 112/20` (`CER@5` tụt `0,525 → 0,400`) đều làm vỡ đơn vị kiến thức DSA do ép chunk quá ngắn theo trần `128` token của MiniLM. Thay vì cắt nhỏ chunk, hệ thống đổi Dense model sang `E5-small` (`512` tokens) để đồng thời đạt **`0%` cắt cụt** và giữ trọn ngữ cảnh.
2. **Tách tường minh `pre_rrf_top_k = 60` khỏi `candidate_top_k = 20`:**
   - Kiểm toán parity State 6.8.1 truy vết chính xác 3 câu bị regression (`Q002`, `Q015`, `Q018`) vì bị cắt trước RRF. Khôi phục `pre_rrf_top_k = 60` khôi phục `100%` parity `40/40` mà **không tăng thêm dù chỉ 1 lượt rerank** (`candidate_top_k = 20` giữ nguyên).
3. **Chuyển bộ lọc Context Packing sang Jaccard đối xứng (`0,75`) + đo chặt `<= 2.560` tokens (`C55`):**
   - Phân tích State 4 chỉ ra độ rơi `17,5 pp` từ `CER@15 (77,5%)` xuống `Packed CER (60,0%)` là do lọc trùng bất đối xứng xóa nhầm đoạn bổ trợ dài hơn. Sửa trực tiếp nút thắt này nâng `Packed CER` lên `75,0%` (`G4-06 PASS`).
4. **Chuyển mặc định Quiz sang kiến trúc lai `topic_based` (`<= 2` calls + 17 Python Solvers + 10 Verified Bug Templates):**
   - Thực nghiệm State 4 & State 7 chỉ ra rằng chạy Hybrid RAG + vòng lặp refill 4–9 calls trên free-tier `8.000 TPM` là nguyên nhân gốc của độ trễ `62,9s`, lỗi 429 và `G4-12 FAIL`. Chuyển sang `topic_based` mặc định (vẫn giữ `document_grounded` cho nhu cầu trích dẫn) cắt giảm `62,5%` calls và `60,0%` tokens/câu, đồng thời bổ sung bộ kiểm định rủi ro P0 loại bỏ toàn bộ `3/12` lỗi ngữ nghĩa AI trên tập mẫu đại diện.
5. **Triển khai 3-Tier Hybrid Query Resolution + `scope_revision` cho Conversational RAG (State 8.2):**
   - Ablation chứng minh `Contextual Rewriting` đóng góp `+92 pp` Follow-up accuracy, `Selective History` tiết kiệm `-8.226` tokens và `Adaptive Retrieval` cắt `-18,9%` retrieval calls; bản sửa P0.2 bổ sung `scope_revision` ngăn triệt để race condition khi tài liệu thay đổi.
6. **Chuyển OCR từ 1-Pass sang 2-Pass Priority + Bộ lọc ảnh nền `stddev < 6.0` (State 9.1):**
   - Phân tích 532 ảnh nhúng trên 6 bộ slide thật phát hiện **64,1% là ảnh nền phẳng/mask không có chữ** gây cạn ngân sách 30 ảnh trước khi chạm tới trang scan. Kiến trúc 2-Pass + lọc nhiễu xóa sạch cảnh báo partial (`5/6 → 0/6`).

---

## 3. Tổng Kết Trạng Thái Giải Quyết Câu Hỏi Nghiên Cứu (`RQ1`–`RQ8` & `R4-01`)

| Mã | Câu hỏi nghiên cứu / Mục tiêu | Kết luận dựa trên bằng chứng | Trạng thái |
|---|---|---|---|
| **RQ1** | Chiến lược chunking nào tối ưu cho tài liệu DSA song ngữ? | `Recursive 512/100` vượt trội về `nDCG@5` và `Complete Evidence`; kết hợp `E5-small (512)` loại bỏ hoàn toàn cắt cụt (`0%`). | **ĐÃ GIẢI QUYẾT** |
| **RQ2** | Hybrid Retrieval + Cross-Encoder Reranker mang lại cải thiện có ý nghĩa thống kê không? | Có: Reranker tăng `+0,2016` nDCG@5 (`p_holm=0,001`, `36W/2L`); E5+Hybrid+Rerank đạt `G4-04 PASS` và `40/40` parity. | **ĐÃ GIẢI QUYẾT** |
| **RQ3** | Làm sao tối ưu Evidence Coverage và Context Packing trong ngân sách token? | `pre_rrf_top_k=60` (`CER@15=77,5%`) + Jaccard `0,75` & `C55 <=2.560` tok (`Packed CER=75,0%`, `0` overshoot). | **ĐÃ GIẢI QUYẾT** |
| **RQ4** | Đánh đổi chất lượng–độ trễ và cấu hình tối ưu trên đường biên Pareto? | `BGE Rerank` chiếm `72%` độ trễ; `pool=30` giữ `99,8%` nDCG@5; Prod `pool=10` P95 `1,23s`; tối ưu regex nội bộ tăng tốc `5,5–7x`. | **ĐÃ GIẢI QUYẾT** |
| **RQ5** | Hệ thống có duy trì chất lượng sinh, trích dẫn và giảm từ chối sai trên Live LLM không? | Đạt mạnh trên HO20 (`95% PASS`, `0%` FA, `100%` citation) và phần đã chạy Q40 (`20/23 = 87%`); nhưng còn `17/40` Q40 & `G4-10 (3/12)` bị chặn bởi Groq TPD. | **GIẢI QUYẾT MỘT PHẦN** |
| **RQ6 & R4-01** | Có thể vừa nâng chất lượng Quiz vừa giảm `>= 30%` token/câu? | `R4-01` **ĐẠT** (`-42,9%` ở v13, `-60,0%` ở S8.4 Topic); `G4-13` đạt `32/40 (80%)`; nhưng `G4-12` (`2/8 < 6/8` bộ sạch `5/5` ở Doc-grounded) **CHƯA ĐẠT**. | **ĐẠT MỘT PHẦN (`R4-01` MET, `G4-12` FAIL)** |
| **RQ7** | Study Topics (0 LLM) và Learning Roadmap có đạt độ phủ và tính sư phạm? | Study Topics đạt `P=92,86%`, `R=97,50%` (`0` LLM calls); Roadmap đạt `2/2` AI-judged PASS với DAG hợp lệ & `0` `unsupported_excerpt`. | **ĐÃ GIẢI QUYẾT** |
| **RQ8** | Conversational RAG, OCR song ngữ và Coding Workspace/Judge0 có hoạt động tin cậy E2E? | Conversational đạt `98,21%` (`-18,9%` ret calls, Live `18/18`); OCR `0/6` partial (`+54,2%` ký tự); Judge0 `36/36` Accepted trên 18 bài DSA. | **ĐÃ GIẢI QUYẾT** |
