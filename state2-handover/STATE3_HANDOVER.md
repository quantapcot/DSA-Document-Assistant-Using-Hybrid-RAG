# Handoff cho State3 — chưa mở gate

**Accepted SHA: chưa có. Không bắt đầu State 3 từ working tree này như đã được nghiệm thu.** Baseline/HEAD hiện tại `0a0eefa3a721fd0ca7b48f58d0644244f6a96bb5`; thay đổi chưa commit. Cần giải quyết blocker State 2 và QA ký cả 6 mục/10 gates.

Setup hiện có:

```powershell
.venv/state2/Scripts/python.exe -m pip check
.venv/state2/Scripts/python.exe -m pytest tests -q --basetemp=.venv/state2-review-fresh
.venv/state2/Scripts/python.exe state2-handover/probe.py state2-handover/evidence/post_fix/review_probe.json
```

Môi trường hiện tại: Python 3.13.13/Windows 11; QA cần kiểm tra lại trên baseline Python 3.11. Không ghi đè basetemp chứa dữ liệu cần giữ. Dependency versions ở `evidence/baseline/dependencies.txt`. Chỉ chạy live với output/runtime mới, bản sao index đã xác minh và giới hạn calls/tokens định trước. Không dùng runner AC-04 mặc định để viết đè kết quả State 1; CLI help được lưu trong baseline. `probe.py` hoàn toàn deterministic, không gọi provider/index.

Retrieval, chunking, corpus, ground truth và defaults không đổi; 372 checksum trước/sau khớp nhau. Giữ pool 10/top-k 5, MiniLM/BGE, RRF 60 và chunk 512/100. Không mở hay chỉnh Qdrant gốc. Index Evaluation và backup còn thiếu, cần nhận từ Evaluation owner.

Các thay đổi cần hiểu khi tối ưu sau này: alias theo khái niệm và plan có giới hạn; score/anchor gate có trace; thiếu complexity vẫn trả phần định nghĩa có nguồn. Quiz giữ draft → giải độc lập → kiểm tra giải thích, cùng số lượt refill hữu hạn. Roadmap dùng cùng matcher tại inventory/catalog và dependencies có căn cứ. Admission dùng chung một process; số reservation khác token usage thực, cần phân biệt khi phân tích hiệu năng.

Các việc hoãn sang State 3: candidate pool/top-k/context tuning; so sánh embedding/chunking/ranker; tối ưu prompt/context/latency. State 4 xử lý human validation, held-out và đánh giá chính thức. Không dùng metric trên fixture hoặc smoke để công bố cải thiện của nghiên cứu.

Trước khi nhận việc: đọc `SUMMARY`, `FIX_REGISTER`, `API_CONTRACT_CHANGES`, `KNOWN_LIMITATIONS`; lấy accepted commit do QA ký cùng snapshot config/index/dataset. Hồ sơ này chưa phải quyết định GO.

## Cập nhật follow-up

Branch hiện tại `fix/state-2-backend`, chưa commit hoặc QA accepted SHA. Truncated_text và Quiz cùng nhóm đã được duyệt/triển khai; đọc API_CONTRACT_CHANGES.md trước khi tích hợp. Năm failure không phải regression State2: đã tái hiện trên clean baseline cùngHEAD. Không tự xem chúng là PASS; G2-09 và các gate live vẫn chặn GO State3. Không thay ngưỡng/dataset/mẫu số.
