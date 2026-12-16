# 03 — KẾT QUẢ ĐÁNH GIÁ TOÀN DIỆN THEO 12 NHÓM CHỨC NĂNG

Tài liệu này trình bày đầy đủ kết quả thực nghiệm đã kiểm toán trên toàn bộ 12 nhóm chức năng của dự án, đối chiếu trực tiếp với **12 biểu đồ hợp nhất chính thức** (`fig01`–`fig12`). Mỗi số liệu đều ghi rõ mẫu số, giao thức và trạng thái nguồn (`VERIFIED_RAW` / `REPORT_ONLY`).

---

## 1. Corpus, Chunking, Indexing & OCR Song Ngữ (`Hình 01`)

> Xem biểu đồ hợp nhất: [**Hình 01 — Corpus, Chunking, Indexing & OCR**](../figures/png/fig01_corpus_chunking_indexing.png)

- **Corpus đóng băng (`VERIFIED_RAW`, `table_01`):** `54` tài liệu DSA (`1.733` trang chuẩn hóa), `91/91` Knowledge Units được bảo toàn (`100%`), **`0` lỗi provenance**.
- **So sánh 3 chiến lược Chunking:**
  - `Recursive (512/100)` (`Profile A`): `6.366` chunks, trung vị `421` ký tự, độ phủ nguồn `91,36%`, dư thừa overlap `20,33%`. Khi ghép với MiniLM (`128` tokens), chịu **`43,20%` (`2.750/6.366`) cắt cụt**.
  - `Structure-Adaptive` (`Profile B`): `13.390` chunks (gấp `2,10x`, gồm `3.434` code, `1.110` công thức, `89` bảng), trung vị `112` ký tự, cắt cụt MiniLM `0,00%`, overlap `1,06%`, nhưng làm phân mảnh ngữ cảnh.
  - `Token-Aware (112/20)` (State 3, `REPORT_ONLY`): `9.763` chunks, cắt cụt MiniLM `0,00%`, nhưng `Complete Evidence@5` giảm còn `0,4000` (so với `0,5250` của Recursive).
  - **Giải pháp cuối cùng (`G4-03 PASS`):** Giữ nguyên `Recursive (512/100)` kết hợp nâng cấp Dense Embedding sang `intfloat/multilingual-e5-small` (`512` tokens) → cắt cụt giảm xuống **`0,00%` (`0/6.366`)** trong khi giữ nguyên ngữ cảnh liền mạch.
- **OCR song ngữ Việt–Anh (State 8.1 & State 9.1, `REPORT_ONLY`):**
  - *Mẫu tổng hợp sạch (EasyOCR 1.7.2 CPU):* `avl_vietnamese.png` CER `0,00%` (cold `12,32s`), `dijkstra_english.jpg` CER `0,43%` (warm `1,29s`), `avl_scanned_vi.pdf` CER `0,93%` (warm `2,27s`), PDF text gốc `native_only.pdf` chỉ `12,0 ms` (`ocr_used=false`).
  - *6 bộ slide DSA thực tế (`425` trang, State 8.1 → State 9.1 2-Pass Priority):* Tỷ lệ tài liệu bị cảnh báo OCR một phần giảm từ **`5/6` (`83,3%`) xuống `0/6` (`0%`)**, trang scan bị bỏ qua `4 → 0`, ảnh nhúng bị bỏ qua do giới hạn `510 → 0`, bộ lọc thông minh (`stddev < 6.0`, `aspect > 12.0`, logo lặp) loại `1.682` ảnh nhiễu, tăng lượng văn bản OCR hữu ích **`+54,2%`** (`10.753 → 16.576` ký tự).

---

## 2. Chất Lượng Embedding & Retrieval (`Hình 02`)

> Xem biểu đồ hợp nhất: [**Hình 02 — Embedding & Retrieval Quality**](../figures/png/fig02_embedding_retrieval_quality.png)

- **Stage 04 — 8 tổ hợp trên Q40 v1 (`VERIFIED_RAW`, `Judged@60 = 1,000`):**
  - **`A4` (Recursive + Hybrid Rerank)** dẫn đầu toàn diện: `Precision@5 = 0,7000`, `MRR@5 = 0,9875`, `nDCG@5 = 0,7053`, `MAP@5 = 0,6638`, `F1@5 = 0,4374`, `Hit@5 = 1,0000`, `nDCG@15 = 0,7335`, `Pooled Recall@15 = 0,6745`.
  - Ở cả hai profile, `BM25` vượt xa `Dense MiniLM` (`A1 nDCG@5 = 0,5584` vs `A2 = 0,3921`), và `BGE Reranker` tạo bước nhảy lớn nhất (`A3 0,5037 → A4 0,7053`, `+0,2016`).
- **State 4 — MiniLM vs Multilingual E5 trên nhãn PO xác nhận (`2.219` cặp, `REPORT_ONLY`):**
  - *Standalone Dense:* E5-small vượt trội MiniLM trên cả **Q40 v3** (`nDCG@5 = 0,5814` vs `0,4285`, **`+0,1529`**) và **HO20 v2** (`0,6048` vs `0,5226`, **`+0,0822`**).
  - *Sau Hybrid Rerank:* Đạt **`G4-04 PASS`** trên cả Q40 (`nDCG@5 = 0,7129 >= 0,70`) và HO20 (`0,7111 >= 0,70`), đồng thời nâng `Recall@15 (grade >= 2)` từ `0,6948 → 0,7657` (`+0,0709` trên Q40) và `0,8032 → 0,8711` (`+0,0679` trên HO20).
- **State 6.8.1 — Retrieval Parity Runtime vs Frozen (`REPORT_ONLY`):** Phát hiện runtime cũ cắt ứng viên trước RRF ở `20` thay vì `60` làm rớt `3` câu (`Q002`, `Q015`, `Q018`, `CER@15 77,5% → 70,0%`). Sau khi đặt tường minh `pre_rrf_top_k = 60`, runtime đạt **`40/40` (`100%`) khớp thứ tự tuyệt đối Top-15** trên toàn bộ `600` vị trí, khôi phục nguyên vẹn `nDCG@5 = 0,7129` và `CER@15 = 77,5%`.

---

## 3. Bao Phủ Bằng Chứng & Đóng Gói Ngữ Cảnh (`Hình 03`)

> Xem biểu đồ hợp nhất: [**Hình 03 — Evidence Coverage & Context Packing**](../figures/png/fig03_evidence_coverage_context_packing.png)

- **Stage 04 (`VERIFIED_RAW`, `table_03`):** `A4` đạt `Evidence Recall@5 = 0,7208`, `Evidence Recall@15 = 0,9083`, `Complete Evidence@5 = 0,5500`, `Complete Evidence@15 = 0,8000`, `Semantic KU@5 = 0,8958`, `Evidence Precision@5 = 0,3550`, `Redundancy@5 = 0,0608`.
- **State 4 → State 6.8.2 Context Packing (`REPORT_ONLY`):**
  - Ở State 4, dù `CER@15` đạt `77,5%` (`31/40`, `G4-05 PASS`), `Packed CER` trên Q40 bị rớt xuống `60,0%` (`24/40`, **`G4-06 FAIL`**) do bộ lọc trùng bất đối xứng loại nhầm đoạn bổ trợ và giới hạn cứng `max_passages = 10` / `2.048` tokens.
  - State 6.8.2 (`C55`) chuyển sang **Jaccard đối xứng (`0,75`)**, `max_passages = 15`, đo chặt toàn bộ chuỗi formatted `<= 2.560` tokens → nâng Q40 `Packed CER` lên **`75,0%` (`30/40`, `+15,0 pp`, `0` overshoot)**, đạt **`G4-06 PASS`** (trên HO20 đạt `75,0%` retrievable / `70,0%` all-KU).

---

## 4. Hiệu Năng Truy Xuất, Độ Nhạy & Tài Nguyên (`Hình 04`)

> Xem biểu đồ hợp nhất: [**Hình 04 — Retrieval Performance & Resource Efficiency**](../figures/png/fig04_retrieval_performance_resources.png)

- **Độ trễ & Phân rã giai đoạn (`VERIFIED_RAW`, `table_04`):**
  - `A4` tại giao thức đầy đủ (`pool=120`): Warm Mean `3.210 ms`, P50 `3.098 ms`, P95 `3.693 ms`, trong đó riêng **BGE Rerank chiếm `2.320 ms` (`72,3%`)**. Tại Production Profile (`pool=10`): P50 `989 ms`, **P95 `1.231 ms`**.
  - `B4` tăng tốc riêng bước reranking **`~41,2%`** (`1.365 ms` vs `2.320 ms`) nhờ chunk ngắn hơn, nhưng đánh đổi chất lượng (`nDCG@5` giảm `-0,1461`).
- **Tài nguyên (`VERIFIED_RAW`):** `A4` tiêu thụ Peak GPU VRAM `2.662 MB`, Process RSS `2.557 MB`, Cold Start `32,13s` (gồm nạp BM25 `10,66s`).
- **Độ nhạy Candidate Pool & Đường biên Pareto (`VERIFIED_RAW`):** Tại `candidate_top_k = 30`, `A4` giữ tới **`99,8%` `nDCG@5`** (`0,704` vs `0,705` ở `pool=120`) trong khi giảm mạnh độ trễ. Các điểm nằm trên đường biên Pareto ở `K=5` là `A1`, `B4` và `A4`.
- **Tối ưu Profiling nội bộ State 6.8.6 (`REPORT_ONLY`):** Thay thế vòng lặp ~250 regex bằng 1 biểu thức pre-compiled + LRU schema cache giúp giảm `concept_inventory` trên `300` chunks từ `2.047 ms → 536 ms` (`-73,8%`), và trên toàn bộ `6.366` chunks từ `~18–23s` xuống **`3,29s` (`5,5–7,0x` nhanh hơn, `0` regression)**.

---

## 5. Chất Lượng Chat & Sinh Câu Trả Lời (`Hình 05`)

> Xem biểu đồ hợp nhất: [**Hình 05 — Chat & Answer Generation Quality**](../figures/png/fig05_chat_answer_generation_quality.png)

- **Stage 04 Controlled Agent (`VERIFIED_RAW`, `table_05`):** `A4` đạt `Correctness = 0,9250`, `Relevancy = 0,9563`, `Faithfulness = 0,9187`, `Completeness = 0,9167`, `Citation Validity = 1,0000`, `Contradiction = 0,0000`. `NO_RAG` đạt `Correctness = 0,9688` (cao hơn `A4` trên kiến thức DSA chuẩn) nhưng không có trích dẫn và chịu `Contradiction = 0,0175`.
- **AC-04 Live HTTP Baseline (`VERIFIED_RAW`):** Phơi bày lỗi nghiêm trọng ở `intent_router.py`: `33/40` (`82,5%`) câu hỏi bị từ chối dương tính giả (`abstained`), kéo `Correctness` toàn tập xuống `0,1000`.
- **Tiến hóa Live Chat qua State 4 → State 7 v5 → v9/v13 (`REPORT_ONLY`, `human_verified = false`):**
  - **HO20 (`n=20`):** Tỷ lệ PASS tăng từ **`40,0%` (`8/20`, State 4 human direct)** → **`50,0%` (`10/20`, State 7 v5)** → **`95,0%` (`19/20 PASS`, `1 PARTIAL`, `0 FAIL`, State 7 v9 bảo toàn sang v13)**; False Abstention giảm `10,0% → 0,0%` (`G4-08 PASS`); Citation Validity 6 lớp đạt **`100%` (`20/20`, `G4-09 PASS`)**.
  - **Q40 Live v13 Phase 2 (`n=40`):** Hoàn thành `23/40` (`Q001–Q023`) trước khi cạn Groq `CHAT` daily TPD: đạt **`20/23` (`87,0%`) PASS**, `2` PARTIAL (`Q009`, `Q016`), `1` FAIL (`Q014`), False Abstention `1/23` (`4,3% <= 10%`), Citation Validity `21/22` (`95,5%`; lỗi `Q016` đã sửa hậu kiểm); **`17/40` (`Q024–Q040`) giữ nguyên trạng thái `BLOCKED`**.
  - **Faithfulness (`G4-10`):** State 4 LLM NLI RAGChecker đạt `80,83%` (`< 90%`, `FAIL`); v13 có `9/12` đầu ra sẵn sàng nhưng thiếu `3/12` (`Q026`, `Q029`, `Q036`) do TPD → **`BLOCKED`** (tách biệt với `lexical_entailment_proxy = 68,63%` ở State 8.2).

---

## 6. Sinh Câu Hỏi Trắc Nghiệm (Quiz) & Kiểm Định Chất Lượng (`Hình 06`)

> Xem biểu đồ hợp nhất: [**Hình 06 — Quiz Generation & Quality Verification**](../figures/png/fig06_quiz_generation_verification.png)

- **Hành trình phục hồi Document-Grounded Quiz (Core-8, `40` slots, `REPORT_ONLY`, `human_verified = false`):**
  - `State 4`: S2 LLM-only `11/40` (`27,5%`), S3 Hybrid `13/40` (`32,5%`), đều chỉ `1/8` bộ sạch `5/5`.
  - `State 7`: `v5` `16/40` (`40,0%`) → `v7` `17/40` (`42,5%`) → `v11` `25/40` (`62,5%`) → **`v13` Coherent Run 1**: Generated Yield đạt **`35/40` (`87,5%`)**, Joint Semantic PASS (`G4-13`) đạt **`32/40` (`80,0%` — ĐẠT NGƯỠNG SỐ HỌC `>= 32/40`)**; Clean `5/5` sets (`G4-12`) đạt **`2/8`** (`QZ_03`, `QZ_07`; Iter 2 khôi phục thêm `QZ_01` lên `5/5`, vẫn dưới ngưỡng `6/8` → **`G4-12 FAIL`**).
- **Đột phá State 8.4 — Topic-Based Default Quiz (`VERIFIED_RAW`, `human_verified = false`):**
  - *Offline 10 kịch bản:* Baseline `main@056d7160` (`72,5%` yield, `25%` clean, `9,0` calls) → State 8.4 `topic_based` (`100%` yield, `100%` clean, `2/2` abstention `0` LLM calls, `1,0` call/quiz, phân bố vị trí đáp án `9:11:12:8` cân bằng đều; `600/600` property-based solver tests PASS).
  - *Live Groq đại diện (`n=3` chủ đề × `5` câu = `15` câu/chế độ):*
    - Pre-Fix (`b71f301`) giảm `75%` calls nhưng phát sinh `3/12` lỗi ngữ nghĩa AI (`12/15 = 80%`).
    - **Post-Fix (`272f440` — Verified Bug Templates + Risk Detectors + Selective Batch Audit `<= 2` calls):** Đạt **`15/15` (`100%`) Yield**, **`15/15` (`100%`) rà soát kỹ sư đúng câu hỏi & đáp án (`0/9` lỗi ngữ nghĩa AI, `6/6` solver chuẩn toán học)**, giảm **`62,5%` provider calls** (`5,33 → 2,00`), giảm **`60,0%` tokens/câu** (`1.472,1 → 588,8`), giảm **`64,1%` độ trễ** (`62,9s → 22,6s`), giảm **Cross-Attempt Duplication từ `60%` xuống `20%`**, và mở rộng độ đa dạng câu hỏi lên `7–9` dạng.

---

## 7. Study Topics & Learning Roadmap (`Hình 07`)

> Xem biểu đồ hợp nhất: [**Hình 07 — Study Topics & Learning Roadmap**](../figures/png/fig07_study_topics_learning_roadmap.png)

- **Concept Inventory GT v2 (`VERIFIED_RAW`, PO `HUMAN_VERIFIED`):** `107` khái niệm (`91` supported, `9` mentioned-only, `7` absent, `0` PENDING).
- **Study Topics (`0` LLM calls, `REPORT_ONLY`):** State 4 Baseline chỉ đạt `Recall = 71,25%` (`57/80`, `FAIL`) và bị `1` dương tính giả `prim_root`. State 6.8.4 mở rộng từ điển song ngữ chuẩn + guard `(?<!\w)` nâng **Precision = `92,86%` (`78/84`, `G4-14 PASS`)**, **Recall = `97,50%` (`78/80`, `+26,25 pp`, `G4-15 PASS`)**, Exact Status Match `85,25% → 92,86%`, `0` FP `prim_root`.
- **Learning Roadmap (`RM_02` Tree & `RM_03` Graph, `REPORT_ONLY`, `human_verified = false`):** Phục hồi từ `0/4` abstained (AC-04) và `0/2` semantic FAIL dù DAG hợp lệ (State 4, thiếu AVL/BFS và sai thứ tự sư phạm) lên **`2/2` AI-judged PASS ở State 7 v9.1/v13** (`RM_02` `12` topics / `21` DAG edges / `23` citations; `RM_03` `6` topics / `6` DAG edges / `12` citations; `0` `unsupported_excerpt`; chi phí giảm `-67%` calls từ `v5 → v7` và xác minh live HTTP `200` trong `V13-F`).

---

## 8. Conversational RAG & Context Awareness (`Hình 08`)

> Xem biểu đồ hợp nhất: [**Hình 08 — Conversational RAG & Context Awareness**](../figures/png/fig08_conversational_rag_context_awareness.png)

- **Offline Apples-to-Apples (`VERIFIED_RAW`, `32` kịch bản / `112` lượt song ngữ VI–EN, `human_verified = false`):**
  - Follow-up resolution: `58,00% → 100,00%` (`+42,0 pp`); Topic-switch: `81,82% → 100,00%`; Intent preservation: `65,18% → 100,00%`; Evidence hit rate: `77,55% → 98,98%`; Citation validity: `100,00%`; Appropriate abstention/clarification: `80,00% → 100,00%`; Single-turn regression: `100,00%`; **Overall turn pass rate: `68,75% → 98,21%`**.
  - Evidence Safety: Gate gốc (`substr_ok`) `75,00% → 93,75%` (`15/16`, 1 ca `S02-T1` do mock LLM cắt 420 ký tự), Diagnostic toàn đoạn truy xuất **`100,00%` (`16/16`)**.
- **Ablation 3 thành phần (`VERIFIED_RAW`):** Bỏ `Contextual Rewriting` làm Follow-up tụt mạnh về `8,00%` (`-92 pp`); `Selective Context Selection (<=320 tok)` tiết kiệm `-8.226` tokens so với không chọn lọc; `Adaptive Retrieval` giảm tổng retrieval calls từ `143 → 116` (**`-18,9%`**), đạt `10,71%` evidence reuse và `20,54%` zero-retrieval turns.
- **Live Groq & Post-P0 Chrome E2E (`VERIFIED_RAW`):** `18/18` (`100%`) lượt Live Groq PASS (`3` lượt reuse `0 ms`, `0` lỗi 429/timeout) + `7/7` bước Live Chrome E2E sau P0 PASS (xác nhận P0.1 từ chối reuse khác khía cạnh và P0.2 `scope_revision` vô hiệu hóa cache tức thì khi thay tài liệu).

---

## 9. Robustness, Safety & Reliability (`Hình 09`)

> Xem biểu đồ hợp nhất: [**Hình 09 — Robustness, Safety & Reliability**](../figures/png/fig09_robustness_safety_reliability.png)

- **Robustness 6 nhóm biên (`VERIFIED_RAW`):** Stage 04 Controlled đạt `100%` trên OOD (`4/4`), Unanswerable (`4/4`), Prompt Injection (`3/3`), nhưng nhạy cảm với lỗi gõ/không dấu (`0/3`) và paraphrase (`1/3`). AC-04 Live HTTP từng từ chối toàn bộ `20/20` do lỗi `intent_router`.
- **Cổng An toàn & Fail-Closed cuối cùng:** `G4-11` Negative Controls **`4/4` (`100%`)**, `G4-16` HTTP Edge Cases **`9/9` (`100%` PO verified)**, State 8.4 Quiz Abstention **`2/2` (`100%`, `0` LLM calls)**, cô lập tài khoản chéo (`Bob → Alice` HTTP `403`/`404`) và anti-leakage hidden testcase **`100%` PASS**.
- **Độ ổn định Provider:** Từ `50%` lỗi 429 ở AC-04 Quiz và `25%` lỗi provider ở State 4 Quiz → `ProviderBudget` + Bounded Retry (xác minh live ở `v12`) + `0` cross-key rotation giúp **`0%` lỗi 429** trên toàn bộ State 8.2 (`18/18` lượt) và State 8.4 (`30/30` câu live).
- **Error Taxonomy (`VERIFIED_RAW`):** 3 nguyên nhân lỗi lớn nhất ở Stage 04 là `relevant_evidence_ranked_too_low` (`29`), `missing_knowledge_unit` (`17`), `relevant_evidence_not_retrieved` (`17`) — trực tiếp dẫn tới nâng cấp E5-small, `pre_rrf_top_k=60` và Context Packing C55.

---

## 10. Hiệu Năng End-to-End & Hiệu Quả Token (`Hình 10`)

> Xem biểu đồ hợp nhất: [**Hình 10 — End-to-End Performance & Token Efficiency**](../figures/png/fig10_e2e_performance_token_efficiency.png)

- **Lịch sử tiêu thụ Token Live Groq (Reported Tokens, tách biệt Estimated/Reserved):** AC-04 `117,1k` (`90` calls), State 4 `564,6k` (`292` inner HTTP calls, khóa nguyên `40k` reserve), State 7 `v5` `186,2k` (`97` calls), `v6+v7` `148,0k`, `v9+v11` `186,8k` (`99` RPD), `v13` `204,6k+` (4 task keys độc lập).
- **Mục tiêu nghiên cứu `R4-01` (Giảm `>= 30%` tokens/câu Quiz):** State 4 chỉ giảm `-12,75%` (`5.995 → 5.230`, `NOT MET`); sang State 7 `v13` trên phạm vi đối chiếu `QZ_01..06` đạt `4.887,5 → 2.788,5` (**`-42,9%`, `R4-01 MET`**); và ở State 8.4 Topic-Based Post-Fix giảm tiếp còn **`588,8` tokens/câu** (`-60,0%` so với Doc-Grounded `1.472,1`).
- **Tối ưu AI Code Tutor (State 6.6, `REPORT_ONLY`, Estimated Tokens):** Base system prompt giảm **`-54,0%`** (`600 → 276` tokens), tổng admission trên 6 paired fixtures giảm `15,5% – 27,3%`, tỷ lệ lọt trần cứng `3.800` tokens tăng từ `3/6 → 4/6` (bài `60–100` dòng fail-closed HTTP `413`, không âm thầm cắt code).

---

## 11. Ablation, Thống Kê & Câu Hỏi Nghiên Cứu (`Hình 11`)

> Xem biểu đồ hợp nhất: [**Hình 11 — Ablation, Statistics & Research Validation**](../figures/png/fig11_ablation_statistics_research.png)

- **Kiểm định Paired Bootstrap (`B=10.000`) & Holm-Bonferroni (`VERIFIED_RAW`, `table_06`):**
  - Đóng góp của **BGE Reranker**: `A4 vs A3` = **`+0,2016` nDCG@5** (`95% CI [+0,148, +0,257]`, `p_holm = 0,001`, `36W/2T/2L`); `B4 vs B3` = **`+0,1428`** (`p_holm = 0,003`, `30W/3T/7L`).
  - Đóng góp của **Hybrid RRF so với Dense thuần**: `A3 vs A2` = **`+0,1115`** (`p_holm = 0,003`, `28W/3T/9L`).
  - Tác động của **Structure-Adaptive so với Recursive**: `B4 vs A4` = **`-0,1461`** (`p_holm = 0,001`, `10W/2T/28L`) — khẳng định thống kê việc chọn Recursive làm mặc định.
- **Nhóm con & Độ nhạy gán nhãn (`VERIFIED_RAW`):** Hiệu năng `A4` ổn định giữa tiếng Anh (`n=16`, `nDCG@5 = 0,721`) và tiếng Việt (`n=24`, `0,695`); `Max |Δ nDCG@5|` giữa nhãn Primary và Final Adjudicated chỉ `0,0110` (thứ hạng 8 tổ hợp bất biến).

---

## 12. Kiểm Thử Chức Năng, Hạ Tầng Thật & Nghiệm Thu Cuối Cùng (`Hình 12`)

> Xem biểu đồ hợp nhất: [**Hình 12 — Functional Testing & Final Acceptance**](../figures/png/fig12_functional_testing_final_acceptance.png)

- **Kiểm thử tự động (0 regression mọi mốc):** Backend CI-scope **`912 passed, 9 skipped, 0 failed`** (`921` collected + `13/13` PG16 tests PASS); Frontend **`86/86` Vitest PASS**, `tsc --noEmit` `0` errors, `vite build` PASS.
- **Hạ tầng thật & Live Judge0 (State 8.3 & State 9):** `18` bài tập DSA (`54` public + `164` hidden), **`36/36` (`100%`) Live Judge0 Accepted** trên cả Python 3 & C++17 (`436` lượt thực thi sandbox, giới hạn output `2 MiB` nội bộ / `64 KiB` public), `19/19` lời giải sai bị từ chối, đủ `5/5` verdicts, `3/3` chu kỳ `stop-local`/`start-local` VM PASS, Docker Core Stack `7/7` healthy, Live Chrome E2E `8/8` routes `0` lỗi console/page.
- **Tổng hợp 24 cổng nghiệm thu:** `15 PASS`, `4 PASS_WITH_CAVEAT`, `3 PARTIAL`, `1 FAIL` (`G4-12`), `1 BLOCKED` (`G4-10`) → **Nghiệm thu Học thuật: `GO` | Production Readiness: `NO-GO`**.
