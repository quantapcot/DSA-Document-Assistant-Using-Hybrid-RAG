# STATE 3 — BÁO CÁO PHÂN TÍCH BASELINE OFFLINE (BASELINE ANALYSIS)

**Ngày lập:** 2026-12-03 (Asia/Saigon)  
**Nhánh làm việc:** `feat/state-3-rag-optimization`  
**Mốc Baseline kế thừa:** State 2 Frozen Checkpoint `13377120f7fe059acd267fc7e89d14d2c937c243` (Code SHA `55b0c046eabf66ab854d654e5f63e6ce2caba70e`, `520/520` tests PASS) + State 1 Evaluation (`evaluation/results/`)  
**Số live Groq calls mới thực hiện trong báo cáo này:** `0`

---

## 1. Tổng quan Baseline Hệ thống Hiện tại

- **Cấu hình mặc định (`configs/retrieval.mvp.yaml`):** Profile A (`recursive_512_100`), `hybrid_rerank` (BM25 + `paraphrase-multilingual-MiniLM-L12-v2` + RRF $k=60$ + `BAAI/bge-reranker-v2-m3` max_length=512), `candidate_top_k=10`, `final_top_k=5`, QdrantLocal.
- **LLM Production:** Groq OpenAI-compatible SDK, `openai/gpt-oss-120b`, hạn mức xác nhận: `30 RPM / 8,000 TPM / 1,000 RPD` (và thực tế có `200,000 TPD` trên gói free tier đã ghi nhận ở đợt live 2026-12-03).
- **Trạng thái kiểm thử:** `520 passed, 0 failed` (bao gồm B-03 two-mode validator + 5 negative tamper tests), `16/16` live-runner tests, `10/10` Windows reliability.

---

## 2. Số liệu Baseline Core RAG (Từ State 1 Evaluation)

### 2.1. Chunking & Token Truncation (`evaluation/results/chunking/chunking_metrics.csv`)

| Profile | Tổng chunks | Embedding Truncation Rate (MiniLM 128) | Overlap Redundancy | Nhận xét nút thắt cho State 3 |
|---|---:|---:|---:|---|
| **`recursive_512_100` (A — mặc định)** | `6,366` | **`43.20%`** | **`20.33%`** | Gần một nửa số chunk bị cắt đuôi ở ngưỡng 128 token của MiniLM; overlap 100 ký tự tạo 20.33% dư thừa |
| `structure_adaptive` (B) | `13,390` | `0.00%` | `1.06%` | Không bị cắt token nhưng 46.8% chunk `<100` ký tự -> làm loãng ngữ cảnh và giảm nDCG@5 (`0.5591` vs `0.7053`) |

**Hàm ý State 3:** Cần tối ưu kích thước/overlap chunk (ví dụ thử nghiệm Recursive 256–384 ký tự / token-aware chunking khớp trần 128–256 token hoặc nâng cấp embedding có max_length >= 256–512) để đồng thời giảm `43.20%` truncation mà không rơi vào phân mảnh cực đoan như Profile B.

### 2.2. Retrieval Quality & Evidence Coverage (`retrieval_metrics_summary.csv`, `evidence_metrics_summary.csv`)

| Tổ hợp | K | nDCG@K | MRR@K | Precision@K | Evidence Recall@K | Complete Evidence@K | Evidence Precision@K |
|---|---:|---:|---:|---:|---:|---:|---:|
| **A4 (`recursive_512_100` + `hybrid_rerank`)** | 5 | **`0.7053`** | `0.9875` | `0.7000` | `0.7208` | `0.5500` | `0.3550` |
| **A4** | 15 | — | — | — | **`0.9083`** | **`0.8000`** | `0.1683` |
| B4 (`structure_adaptive` + `hybrid_rerank`) | 5 | `0.5591` | `0.9008` | `0.6000` | `0.5125` | `0.3000` | `0.2850` |
| B4 | 15 | — | — | — | `0.7500` | `0.4750` | `0.1400` |

**Nút thắt rõ rệt:** Ở `K=5` (mặc định production hiện tại), A4 chỉ đạt `Complete Evidence = 55.0%` và `Evidence Recall = 72.1%`, trong khi ở `K=15` tăng lên `80.0%` và `90.8%` — chứng minh **thiếu ngữ cảnh (insufficient context)** tại `K=5` là nút thắt thực sự của Chat RAG!

### 2.3. Candidate Pool & Context Budget Sensitivity (`candidate_pool_sensitivity.csv`, `context_budget_sensitivity.csv`)

| Candidate Pool (A4, K=5) | nDCG@5 | Mean Retrieval Latency (ms) | Nhận xét |
|---:|---:|---:|---|
| `10` (mặc định hiện tại) | `0.6357` | `1,279.6` | Mất **`-0.0682` nDCG@5** so với pool=30! |
| **`30`** | **`0.7039`** | `1,627.7` | Gần đạt bão hòa của pool=120 (`0.7053`) với độ trễ chỉ tăng `+348 ms` |
| `60` | `0.7041` | `2,218.9` | Lợi ích biên gần bằng 0 (`+0.0002`), latency tăng mạnh |
| `120` | `0.7053` | `3,485.6` | Quá chậm cho production |

| Context Budget (A4, Controlled Subset n=10) | Correctness | Faithfulness | Completeness | Nhận xét |
|---:|---:|---:|---:|---|
| `1,024` tokens | `0.8250` | `1.0000` | `0.7667` | Quá chật -> thiếu ý (`Completeness 0.767`) |
| **`2,048` tokens** | **`0.9500`** | `0.9250` | **`0.9333`** | Cân bằng tốt nhất giữa độ đầy đủ và trung thực |
| `4,096` tokens | `0.9500` | `0.8250` | `0.9667` | Nhiễu ngữ cảnh làm giảm mạnh Faithfulness (`-0.100`) — khớp phát hiện `NS(I)` của Paper 02 (`RAGChecker`)! |

---

## 3. Số liệu Baseline Chức năng Sản phẩm (Từ State 2 Live Runs)

| Chức năng | State 1 Baseline | State 2 Live (`state2_final_live_20261203` + `state2_targeted_reval_20261203`) | Vấn đề còn tồn đọng cho State 3 |
|---|---|---|---|
| **Chat Config A (`pool=10`)** | `33/40` abstained, `7/40` grounded | `4/40` abstained, `34/40` grounded (`28` LLM + `6` ext), `Q032/Q033` spot-check hết 504 | Chưa hỗ trợ **hội thoại nhiều lượt (multi-turn)**; 1/3 paraphrase (`ROB_PARA_01`) vẫn bị từ chối; `K=5` & `pool=10` hạn chế Complete Evidence (`55%`) |
| **Chat Config B (`pool=30`)** | `33/40` abstained, `7/40` grounded | `3/40` abstained, `37/40` grounded (`29` LLM + `8` ext), `40/40` HTTP 200 | Cần semantic evidence filter tinh hơn & context budget ~2,048 tokens thay vì cứng 5 chunks |
| **Negative Controls & Edge** | `8/8` neg, `9/9` edge | **`8/8` negative controls** (`4/4` OOD + `4/4` Unanswerable sau Fix C), **`9/9` edge**, `3/3` injection | Phải bảo toàn `100%` trong mọi tối ưu State 3 |
| **Quiz (8 chuẩn hóa + raw `QZ_03`)** | `1/8` sạch `5/5`, `15/40` câu, `6`x 429 | Fix A xóa lỗi local TPM (`wait_ms=0.0`), `QZ_01` lên `4/5`; `QZ_02–08` bị chặn bởi Groq daily TPD | Chi phí token/câu vẫn cao do 3-pass draft/check/review lặp lại context thô + thiếu blueprint đa dạng + thiếu deterministic solver |
| **Learning Roadmap -> Study Topics** | `0/4` items (`abstained`) | Fix B giảm catalog từ `210–372` -> `12–36` sạch (`wait_ms=0.0`); bị chặn bởi Groq daily TPD | Giả định thứ tự tài liệu = prerequisite dễ sai; cần chuyển sang **Study Topics** (`ConceptRecord`, 0 LLM calls mặc định, tách `supported` vs `mentioned_only`) |

---

## 4. Ba vấn đề sản phẩm lớn & Nguyên nhân gốc

1. **Chatbot — Thiếu ngữ cảnh & thiếu hội thoại nhiều lượt:**
   - `/api/chat` chưa nhận lịch sử hội thoại (`history`/`conversation_id`), khiến câu hỏi nối tiếp (*"Tại sao nó phải xoay?"*) không phân giải được chủ thể.
   - `candidate_top_k=10` & `MAX_EVIDENCES=5` giới hạn Complete Evidence ở `55%` (so với `80%` ở `K=15`), trong khi `recursive_512_100` cắt đuôi `43.2%` chunks ở MiniLM 128 tokens.
   - Bộ lọc `_anchors` dựa nhiều vào khớp từ vựng (lexical hard gate) nên vẫn bỏ lọt paraphrase ngữ nghĩa (`ROB_PARA_01`).
2. **Quiz — Tiêu thụ token lớn & thiếu chủ động về đa dạng sư phạm:**
   - Đợt 1 tiêu tốn `~8,000–12,000` tokens/chủ đề (cả 3 stage draft -> checker -> explanation + refill lặp lại nhiều đoạn evidence thô).
   - Thiếu bước lập **Question Blueprint** (P04) nên dễ sinh câu hỏi lặp ý, dẫn tới bị `distinct=false` loại bỏ và phải chạy thêm pass refill tốn token.
   - Thiếu **deterministic DSA solvers** cho bài toán tính toán/trace, buộc phải dựa hoàn toàn vào LLM verifier.
3. **Learning Roadmap -> Study Topics — Sai lệch giữa bài toán sản phẩm & cấu trúc tài liệu:**
   - Slide/PDF sinh viên upload thường thiếu mục lục, rời rạc, không theo thứ tự tuyến tính — không thể suy diễn đồ thị prerequisite đáng tin cậy chỉ từ thứ tự trang/đoạn.
   - Phải gọi LLM để tóm tắt hàng chục chủ đề vừa tốn token/TPD vừa chậm (`30–60s`), trong khi nhu cầu thực tế của sản phẩm Final là **liệt kê nhanh, chính xác các kiến thức thực sự được giảng dạy kèm nguồn (file/trang)** với **0 LLM calls mặc định**, còn lộ trình cá nhân hóa chuyển sang State 6.
