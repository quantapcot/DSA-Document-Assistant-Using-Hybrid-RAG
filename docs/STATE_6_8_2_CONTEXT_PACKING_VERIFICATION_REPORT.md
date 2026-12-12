# STATE 6.8.2 — CONTEXT PACKING VERIFICATION REPORT (`P0-02`)

**Ngày lập:** `2026-12-12` (UTC+7)  
**Mục tiêu:** Khắc phục nút thắt `P0-02` (`G4-06`: Q40 Packed Complete Evidence Recall từ `60.0%` lên `>= 70.0%`) trên `benchmark_40_v3.jsonl` sử dụng đúng kết quả truy xuất đóng băng `S3_FROZEN_CANDIDATE` và evaluator `recalc_task3_and_task6_confirmed.py` (`0` thay đổi `qrels`, `0` tuning `HO20`, `0` live LLM calls).

---

## 1. Root Cause của Mất Bằng chứng Khi Packing (`60.0%` vs `77.5%`)
Đối chiếu trên `31` câu Q40 đạt `CER@15 = 1` ở `S3_FROZEN_CANDIDATE` nhưng rớt `7` câu khi packing (`Q015`, `Q016`, `Q017`, `Q018`, `Q036`, `Q039`, `Q040`):
1. **Lọc trùng lặp bất đối xứng (`_near_duplicate` cũ):** Dùng `inter / min(len(w1), len(w2)) >= 0.80` nên một đoạn dài bổ trợ có chứa từ vựng của đoạn ngắn bị loại nhầm (`Q016` rank 8, `Q017` rank 5).
2. **Giới hạn số đoạn & ngân sách cứng:** Runtime `chat_retrieval.py` mặc định `max_passages = 5` (`MAX_EVIDENCES`), còn cấu hình State 4 `_score_pack` giới hạn `max_passages = 10` / `2048` tokens nên cắt mất các chunk `jointly_necessary` ở hạng `11–14` (`Q015` rank 12, `Q036` rank 11, `Q039` rank 14, `Q040` rank 13).
3. **Cắt ngầm ở prompt formatter (`citations.py`):** `format_evidence_for_prompt()` mặc định `max_chunks = 5`, dù `build_chat_response` cắt `10` đoạn.

---

## 2. Thay đổi Triển khai (`backend/app/orchestration/chat_retrieval.py` & `rag_engine.py`)
- `_near_duplicate()`: Chuyển sang **Jaccard đối xứng** (`inter / union >= 0.75`, chuẩn hóa `casefold()`) để giữ lại đoạn bổ trợ dài hơn trong khi vẫn loại đoạn trùng lặp/soi gương.
- `_pack()`: Cập nhật mặc định `max_context_tokens = 2560`, `max_passages = 15`, tôn trọng `max_passages` do caller chỉ định, không bỏ qua token cap đối với đoạn đầu tiên (`C50`), và đo chính xác trên toàn bộ chuỗi formatted candidate context (`format_evidence_for_prompt(candidate_selected, max_chunks=len(candidate_selected))`) bao gồm citation labels thực tế và separators (`C55`).
- `build_chat_response()`: Truyền `evidence = evidences[:15]` và `format_evidence_for_prompt(evidence, max_chunks=len(evidence))`.
- **Giữ nguyên 100% cấu hình retrieval:** `Recursive 512/100`, `intfloat/multilingual-e5-small`, `BAAI/bge-reranker-v2-m3`, `pre_rrf_top_k = 60`, `rrf_k = 60`, `candidate_top_k = 20`, `final_top_k = 5`, `reranker_max_length = 256`.

---

## 3. So sánh Before / After trên Q40 (`S3_FROZEN_CANDIDATE`, `0` Live Calls)

| Cấu hình Packing | Q40 Packed CER | Số câu đạt | Avg Tokens Packed | Max Tokens Packed | Kết quả Gate `G4-06` (`>= 70%`) |
|---|---:|---:|---:|---:|---|
| Baseline State 4 (`max_tok=2048`, `max_p=10`, containment `0.80`) | `60.00%` | `24 / 40` | — | `<= 2048` | **FAIL** |
| Jaccard `0.80` (`max_tok=2048`, `max_p=10..15`) | `65.00%` | `26 / 40` | `1,824–1,981` | `2,047` | Chưa đạt (`-5.0 pp`) |
| Candidate State 6.8.2 (`C50` per-item estimate) | `75.00%` | `30 / 40` | `2,405` | `2,571` *(vượt `11` tok)* | Đạt CER nhưng overshoot cap |
| **Candidate State 6.8.2 (`C55` exact full-formatted check `<= 2560`, `max_p=15`, Jaccard `0.75`)** | **`75.00%`** | **`30 / 40`** | **`2,399.7`** | **`2,560`** *(chặt `<= 2,560`)* | **PASS (`+15.0 pp`, `0` overshoot)** |
