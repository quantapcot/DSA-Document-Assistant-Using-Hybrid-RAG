"""Build corrected versioned State 4 datasets (benchmark_40_v3, heldout_20_v2, robustness_v3).

Preserves ALL historical datasets (questions_40.jsonl, benchmark_40_v2.jsonl, heldout_20_v1.jsonl,
robustness_v2.jsonl) untouched and creates new versioned files addressing all 12 Owner-requested
academic corrections, complete verbatim chunk evidence-to-KU mappings (alternative vs jointly_necessary),
explicit source-document-error & unsupported-claim flags, and audited robustness fixtures.
"""
from __future__ import annotations

import json
import sys
from collections import defaultdict
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

REPO = Path(r"D:\DSA-State2-Review")
sys.path.insert(0, str(REPO))
sys.path.insert(0, str(REPO / ".local-qa" / "live"))

from evaluation.stage03.dataset_schema import chunk_matches_evidence
from evaluation.state4.run_manifest import compute_file_sha256

ORIG_Q40_PATH = REPO / "evaluation" / "datasets" / "questions_40.jsonl"
ORIG_EVIDENCE_PATH = REPO / "evaluation" / "datasets" / "source_evidence.jsonl"
CHUNKS_PATH = REPO / "evaluation" / "artifacts" / "recursive_512_100" / "chunks.jsonl"
HO20_V1_PATH = REPO / "evaluation" / "state4" / "datasets" / "heldout_20_v1.jsonl"
OUT_DIR = REPO / "evaluation" / "state4" / "datasets"


Q40_V3_CORRECTIONS: dict[str, dict[str, Any]] = {
    "Q001": {
        "source_document_error_flag": False,
        "unsupported_claim_flags": ["Gấp đôi dung lượng là một chiến lược phổ biến trong giáo trình (không bắt buộc cho mọi triển khai); std::vector C++ có kiểu phần tử cố định."],
        "audit_note": "Đáp án tham chiếu hợp lệ; làm rõ hệ số mở rộng (vd 2x hoặc 1.5x) tùy cài đặt.",
    },
    "Q002": {
        "source_document_error_flag": False,
        "unsupported_claim_flags": ["Tài liệu sơ cấp thường rút gọn 'xóa trong Linked List là O(1)' nhưng bỏ qua điều kiện tiền đề về con trỏ nút trước."],
        "audit_note": "Đã bổ sung điều kiện tiền đề xóa ở Singly Linked List và phân biệt xóa cuối mảng O(1) vs giữa mảng O(n).",
        "reference_answer_v3": (
            "Mảng lưu trữ các phần tử tại các ô nhớ liền kề nên truy cập ngẫu nhiên theo chỉ số mất O(1), nhưng chèn/xóa ở đầu hoặc giữa mảng mất O(n) do phải dịch chuyển các phần tử phía sau (lưu ý: xóa phần tử cuối mảng động là O(1) khi không cấp phát lại, và đạt amortized O(1) nếu có chính sách resize/shrink phù hợp vì thao tác xóa cuối có thể kích hoạt thu nhỏ mảng). "
            "Ngược lại, danh sách liên kết lưu trữ phân tán bằng con trỏ nên truy cập ngẫu nhiên mất O(n) do phải duyệt tuần tự từ Head; chèn/xóa mất O(1) CHỈ KHI thao tác tại đầu danh sách (Head) hoặc khi ĐÃ CÓ con trỏ tới nút đứng ngay trước nút cần xóa (với Singly Linked List) hoặc trực tiếp tới nút đó (với Doubly Linked List) — còn tìm và xóa theo giá trị hoặc xóa nút cuối Singly Linked List không có con trỏ nút trước vẫn tốn O(n)."
        ),
        "required_knowledge_units_v3": [
            {"ku_id": "KU1", "description": "Mảng lưu liền kề: truy cập ngẫu nhiên O(1), chèn/xóa đầu hoặc giữa mảng O(n) do dịch chuyển (xóa cuối mảng động là O(1) khi không realloc, amortized O(1) với chính sách resize/shrink phù hợp).", "evidence_mode": "single"},
            {"ku_id": "KU2", "description": "Danh sách liên kết lưu phân tán qua con trỏ: truy cập ngẫu nhiên O(n); chèn/xóa O(1) với điều kiện tiền đề (tại Head hoặc đã có con trỏ tới nút tiền nhiệm đối với Singly Linked List; tìm theo giá trị vẫn O(n)).", "evidence_mode": "jointly_necessary"},
        ],
    },
    "Q005": {
        "source_document_error_flag": False,
        "unsupported_claim_flags": [],
        "audit_note": "Tách bạch rõ r_d (ngưỡng thu nhỏ, vd 1/4) và r_i (tỷ lệ lấp đầy mục tiêu sau thu nhỏ, vd 1/2, r_d < r_i).",
    },
    "Q007": {
        "source_document_error_flag": False,
        "unsupported_claim_flags": [
            "LƯU Ý B4 (ĐIỀU KIỆN BỔ SUNG NGOÀI MÃ NGUỒN): Chunk mã giả nguồn hiện tại KHÔNG có nhánh kiểm tra hàng đợi rỗng (F = Null / underflow); nhánh kiểm tra underflow là điều kiện tiền đề học thuật bổ sung ngoài mã giả nguồn, không coi chunk nguồn hiện tại chứng minh nhánh này."
        ],
        "audit_note": "Đã đánh dấu tường minh nhánh kiểm tra hàng đợi rỗng (underflow) là điều kiện học thuật bổ sung ngoài mã giả nguồn.",
        "reference_answer_v3": (
            "Trong ENQUEUE(F, R, X), tạo nút mới p với INFO(p):=X và LINK(p):=Null: nếu hàng đợi đang rỗng (F = Null) thì gán F := R := p; ngược lại nối LINK(R) := p và cập nhật R := p. "
            "Trong DEQUEUE(F, R, Y), TRƯỚC TIÊN phải kiểm tra hàng đợi rỗng (F = Null): nếu rỗng thì báo lỗi underflow / không thực hiện lấy phần tử để tránh truy cập con trỏ null. "
            "Khi không rỗng, lấy p := F và Y := INFO(p); nếu hàng đợi chỉ có 1 phần tử (F = R và F <> Null) thì đặt F := R := Null, ngược lại dịch F := LINK(p); sau đó gọi Dispose(p) để giải phóng bộ nhớ nút p trong cả hai nhánh hợp lệ."
        ),
        "required_knowledge_units_v3": [
            {"ku_id": "KU1", "description": "ENQUEUE khi rỗng (F = Null) gán F := R := p; khi không rỗng nối LINK(R) := p và R := p.", "evidence_mode": "single"},
            {"ku_id": "KU2", "description": "DEQUEUE phải kiểm tra hàng đợi rỗng (F = Null -> underflow); khi chỉ có 1 phần tử (F = R <> Null) đặt F := R := Null, ngược lại F := LINK(p), và gọi Dispose(p) để giải phóng nút p.", "evidence_mode": "single"},
        ],
    },
    "Q016": {
        "source_document_error_flag": False,
        "unsupported_claim_flags": [],
        "audit_note": "Điều kiện |skew| <= 1 phải thỏa tại MỌI nút trong cây AVL.",
    },
    "Q017": {
        "source_document_error_flag": False,
        "unsupported_claim_flags": ["Các tính chất đối xứng và tổng phần tử = 2|E| áp dụng cho đơn đồ thị vô hướng không khuyên (simple undirected graph); ưu điểm bộ nhớ của danh sách kề áp dụng cho đồ thị thưa."],
        "audit_note": "Đã bổ sung giả thiết đơn đồ thị không khuyên và giả thiết đồ thị thưa (|E| << |V|^2).",
        "reference_answer_v3": (
            "Xét đơn đồ thị không trọng số và không có khuyên (simple graph): với đồ thị vô hướng, ma trận kề đối xứng (A[i][j] = A[j][i]), tổng các phần tử bằng 2|E| và tổng hàng/cột k bằng bậc của đỉnh k (nếu có khuyên trên đường chéo chính cần quy ước đếm riêng). "
            "Với đồ thị có hướng, ma trận kề nói chung không đối xứng, tổng các phần tử bằng |E|, tổng hàng k là bậc ra và tổng cột k là bậc vào của đỉnh k. "
            "Biểu diễn bằng danh sách kề tốn O(|V| + |E|) bộ nhớ thay vì O(|V|^2) của ma trận kề, nên tiết kiệm bộ nhớ đáng kể trên đồ thị thưa (|E| << |V|^2) và duyệt các đỉnh kề nhanh theo bậc thực tế, rất thuận lợi cho BFS/DFS."
        ),
        "required_knowledge_units_v3": [
            {"ku_id": "KU1", "description": "Với đơn đồ thị không khuyên: ma trận kề vô hướng đối xứng, tổng = 2|E|, tổng hàng/cột = bậc; có hướng không nhất thiết đối xứng, tổng = |E|, hàng = bậc ra, cột = bậc vào.", "evidence_mode": "jointly_necessary"},
            {"ku_id": "KU2", "description": "Danh sách kề tốn O(|V|+|E|) bộ nhớ (ưu thế cho đồ thị thưa |E| << |V|^2) và duyệt đỉnh kề nhanh cho BFS/DFS.", "evidence_mode": "single"},
        ],
    },
    "Q026": {
        "source_document_error_flag": False,
        "unsupported_claim_flags": ["Khẳng định 'mảng đã sắp xếp luôn làm Quick Sort O(n^2)' chỉ đúng khi chọn chốt cố định ở đầu/cuối; phụ thuộc vào chiến lược chọn pivot."],
        "audit_note": "Đã làm rõ hành vi xấu nhất O(n^2) của Quick Sort phụ thuộc vào chiến lược chọn pivot, bổ sung không gian ngăn xếp O(log n) trung bình vs O(n) xấu nhất.",
        "reference_answer_v3": (
            "Quick Sort (bản phân hoạch tại chỗ tiêu chuẩn) không ổn định; bộ nhớ phụ thuộc ngăn xếp đệ quy: trung bình O(log n) khi phân hoạch cân bằng nhưng trường hợp xấu nhất O(n) với đệ quy tiêu chuẩn (có thể giảm xuống O(log n) bằng tối ưu đệ quy đuôi nhánh nhỏ hơn). "
            "Độ phức tạp thời gian xấu nhất của Quick Sort là O(n^2) phụ thuộc vào chiến lược chọn chốt (pivot) tạo phân hoạch cực lệch (ví dụ mảng đã sắp xếp hoặc đảo ngược khi chọn pivot cố định ở đầu/cuối; còn với pivot ngẫu nhiên hoặc median-of-three thì mảng đã sắp xếp không tất yếu gây O(n^2)). "
            "Ngược lại, Merge Sort là thuật toán ổn định, đảm bảo O(n log n) ở cả tốt nhất, trung bình và xấu nhất, nhưng cần O(n) bộ nhớ phụ cho mảng tạm khi trộn."
        ),
        "required_knowledge_units_v3": [
            {"ku_id": "KU1", "description": "Quick Sort chuẩn không ổn định; bộ nhớ ngăn xếp đệ quy O(log n) trung bình / O(n) xấu nhất; thời gian xấu nhất O(n^2) xảy ra khi chọn pivot gây phân hoạch lệch (phụ thuộc chiến lược chọn pivot).", "evidence_mode": "single"},
            {"ku_id": "KU2", "description": "Merge Sort ổn định, đảm bảo O(n log n) trong mọi trường hợp nhưng cần O(n) bộ nhớ phụ để trộn.", "evidence_mode": "jointly_necessary"},
        ],
    },
    "Q029": {
        "source_document_error_flag": True,
        "unsupported_claim_flags": ["LỖI TÀI LIỆU NGUỒN: Tài liệu sơ cấp trong corpus đánh đồng O/Omega/Theta với worst/best/average case."],
        "audit_note": "Phân biệt rõ định nghĩa toán học hình thức (cận trên/dưới/chặt) với lỗi sư phạm trong slide nguồn.",
        "reference_answer_v3": (
            "Về mặt toán học hình thức, Big O (O) biểu diễn cận trên tiệm cận, Big Omega (Ω) biểu diễn cận dưới tiệm cận, và Big Theta (Θ) biểu diễn cận chặt tiệm cận — cả ba ký hiệu đều có thể áp dụng cho trường hợp xấu nhất, tốt nhất hoặc trung bình. "
            "(Lưu ý: một số tài liệu nguồn sơ cấp trong corpus minh họa giản lược O/Ω/Θ gắn với xấu nhất/tốt nhất/trung bình; đây là lỗi sư phạm của tài liệu nguồn, không phải định nghĩa hình thức.) "
            "Khi rút gọn biểu thức độ phức tạp, bỏ hằng số nhân và giữ lại số hạng bậc tăng trưởng cao nhất (vd O(n^2 + 2n + 3) -> O(n^2))."
        ),
        "required_knowledge_units_v3": [
            {"ku_id": "KU1", "description": "Big O là cận trên tiệm cận, Big Ω là cận dưới tiệm cận, Big Θ là cận chặt tiệm cận (không đồng nhất tuyệt đối với worst/best/average case).", "evidence_mode": "single"},
            {"ku_id": "KU2", "description": "Bỏ hằng số và giữ số hạng bậc tăng trưởng cao nhất (vd O(n^2 + 2n + 3) -> O(n^2)).", "evidence_mode": "single"},
        ],
    },
    "Q030": {
        "source_document_error_flag": False,
        "unsupported_claim_flags": ["Tài liệu nguồn mô tả gọn Space Complexity như bộ nhớ bổ sung; cần phân biệt chính xác Space Complexity (tổng bộ nhớ gồm cả input) và Auxiliary Space (chỉ bộ nhớ phụ)."],
        "audit_note": "Đã phân biệt tường minh Space Complexity (total) vs Auxiliary Space, cùng Stack Memory vs Heap Memory và Stack Overflow.",
        "reference_answer_v3": (
            "Độ phức tạp không gian (Space Complexity) đo tổng lượng bộ nhớ thuật toán cần sử dụng theo kích thước đầu vào (bao gồm cả bộ nhớ lưu đầu vào và bộ nhớ phụ), trong khi Không gian phụ trợ (Auxiliary Space) chỉ tính lượng bộ nhớ bổ sung (biến tạm, cấu trúc phụ, ngăn xếp đệ quy) ngoài đầu vào. "
            "Stack Memory được quản lý tự động theo khung hàm (LIFO), cấp phát/thu hồi nhanh nhưng dung lượng giới hạn; Heap Memory dùng cho cấp phát động (new/malloc) với dung lượng lớn hơn nhưng cần giải phóng tường minh (delete/free hoặc RAII/GC) để tránh rò rỉ bộ nhớ. "
            "Khi đệ quy quá sâu (thiếu điều kiện dừng hoặc độ sâu vượt giới hạn), các stack frame lấp đầy Stack Memory gây lỗi Stack Overflow."
        ),
        "required_knowledge_units_v3": [
            {"ku_id": "KU1", "description": "Phân biệt Space Complexity (tổng bộ nhớ gồm input + phụ trợ) với Auxiliary Space (chỉ bộ nhớ bổ sung ngoài input).", "evidence_mode": "single"},
            {"ku_id": "KU2", "description": "Stack cấp phát tự động, nhanh nhưng giới hạn kích thước; Heap cấp phát động và cần quản lý giải phóng.", "evidence_mode": "single"},
            {"ku_id": "KU3", "description": "Mỗi lời gọi đệ quy tạo một stack frame; đệ quy quá sâu hoặc thiếu base case làm tràn Stack gây Stack Overflow.", "evidence_mode": "single"},
        ],
    },
    "Q035": {
        "source_document_error_flag": False,
        "unsupported_claim_flags": ["Để đảm bảo tồn tại tập đối nghịch n khóa cùng một slot gây chuỗi dài Theta(n) cần giả thiết miền khóa đủ lớn |U| >= (n-1)m + 1 (thường viết u >> m và u >> n*m)."],
        "audit_note": "Đã bổ sung điều kiện chặt về kích thước miền khóa |U| > m (tồn tại đụng độ) và |U| >= (n-1)m + 1 (tồn tại chuỗi dài n).",
        "reference_answer_v3": (
            "Theo nguyên lý Dirichlet (pigeonhole principle), khi kích thước miền khóa |U| > m (đặc biệt u >> m), không có hàm băm nào từ U vào {0,...,m-1} là đơn ánh, nên tất yếu tồn tại ít nhất hai khóa phân biệt có cùng chỉ số băm (collision). "
            "Hơn nữa, với bất kỳ hàm băm tất định cố định nào như h(k) = k mod m, nếu miền khóa đủ lớn sao cho |U| >= (n - 1)m + 1 (tức có ít nhất n khóa trong U có cùng số dư theo modulo m, ví dụ cách nhau bội của m), luôn tồn tại một tập đầu vào n khóa bị ánh xạ vào cùng một ô, tạo chuỗi dài Θ(n) trong trường hợp xấu nhất."
        ),
        "required_knowledge_units_v3": [
            {"ku_id": "KU1", "description": "Theo nguyên lý pigeonhole, khi |U| > m (u >> m) không có hàm băm đơn ánh nên đụng độ tất yếu xảy ra.", "evidence_mode": "single"},
            {"ku_id": "KU2", "description": "Với hàm băm cố định như h(k) = k mod m và miền khóa đủ lớn (|U| >= (n-1)m + 1), luôn tồn tại tập đầu vào đối nghịch n khóa rơi vào cùng slot gây chuỗi dài Θ(n).", "evidence_mode": "single"},
        ],
    },
    "Q036": {
        "source_document_error_flag": False,
        "unsupported_claim_flags": ["Cần ghi rõ miền tham số chuẩn của họ hàm băm toàn cục: số nguyên tố p >= |U| (hoặc p > max key), a thuộc {1,...,p-1} (a != 0), b thuộc {0,...,p-1}."],
        "audit_note": "Đã bổ sung đầy đủ miền tham số (p >= |U|, a in {1..p-1}, b in {0..p-1}) và nhấn mạnh chặn ĐỘ DÀI CHUỖI KỲ VỌNG, không phải max chain O(1).",
        "reference_answer_v3": (
            "Direct Access Array đòi hỏi không gian O(u) (với u = |U|), trở nên bất khả thi khi n << u. "
            "Universal Hashing chọn ngẫu nhiên hàm h_{a,b}(k) = (((a*k + b) mod p) mod m) từ họ H(p, m) với số nguyên tố p >= u (lớn hơn mọi khóa trong U), tham số a chọn đều trong {1, ..., p - 1} (a khác 0), b chọn đều trong {0, ..., p - 1}, và kích thước bảng m = Θ(n). "
            "Họ này thỏa tính chất toàn cục Pr[h(k_i) = h(k_j)] <= 1/m với mọi k_i != k_j. Theo tính tuyến tính của kỳ vọng, độ dài chuỗi KỲ VỌNG tại một khóa là E[X_i] <= 1 + (n - 1)/m = O(1) khi tải alpha = n/m = O(1) (lưu ý: đây là chặn kỳ vọng, không phải độ dài chuỗi lớn nhất O(1) với xác suất cao)."
        ),
        "required_knowledge_units_v3": [
            {"ku_id": "KU1", "description": "Direct Access Array tốn O(u) bộ nhớ, bất khả thi khi n << u.", "evidence_mode": "single"},
            {"ku_id": "KU2", "description": "Họ Universal Hashing h_{a,b}(k)=(((ak+b) mod p) mod m) với số nguyên tố p >= u, a in {1..p-1} (a!=0), b in {0..p-1} thỏa Pr[h(k_i)=h(k_j)] <= 1/m.", "evidence_mode": "single"},
            {"ku_id": "KU3", "description": "Độ dài chuỗi KỲ VỌNG E[X_i] <= 1 + (n-1)/m = O(1) khi m = Omega(n), đạt thao tác kỳ vọng O(1) trong không gian Theta(n).", "evidence_mode": "single"},
        ],
    },
}

HO20_V2_CORRECTIONS: dict[str, dict[str, Any]] = {
    "HO4-02": {
        "source_document_error_flag": False,
        "unsupported_claim_flags": ["Tài liệu nguồn (006_train_file_Vie.pdf p26) không viết rõ từ 'cực đại (maximal)', nhưng tính cực đại là điều kiện bắt buộc về mặt toán học để phân hoạch SCC duy nhất."],
        "reference_answer": (
            "Trong đồ thị có hướng, Thành phần liên thông mạnh (Strongly Connected Component — SCC) là một tập đỉnh CỰC ĐẠI (maximal subset) sao cho với mọi cặp đỉnh u và v thuộc tập đó, đều tồn tại đường đi có hướng từ u tới v và đường đi có hướng từ v tới u (tính cực đại đảm bảo không thể thêm đỉnh nào khác vào tập mà vẫn giữ tính liên thông hai chiều)."
        ),
        "required_knowledge_units": [
            {"ku_id": "KU1", "description": "Trên đồ thị có hướng, mọi cặp đỉnh u, v trong cùng SCC đều có đường đi hai chiều u ->* v và v ->* u.", "evidence_mode": "single"},
            {"ku_id": "KU2", "description": "Tập đỉnh phải là CỰC ĐẠI (maximal) theo quan hệ liên thông mạnh (lưu ý: tài liệu nguồn bỏ sót từ 'cực đại', cần nêu rõ về mặt học thuật).", "evidence_mode": "single"},
        ],
    },
    "HO4-06": {
        "source_document_error_flag": True,
        "unsupported_claim_flags": ["LỖI KÝ HIỆU TÀI LIỆU NGUỒN (008_train_file_Eng.pdf p6): Slide viết sum_{i=0}^{n-1} lg(i) chứa log(0) không xác định; công thức đúng phải đánh chỉ số từ i=1 (1-based) hoặc viết floor(log2(i+1)) cho 0-based."],
        "query": "Why does building a binary max-heap bottom-up via max_heapify_down take O(n) time whereas inserting n items one by one via max_heapify_up takes Omega(n log n) time in the worst case?",
        "reference_answer": (
            "Inserting n items sequentially calls max_heapify_up, whose worst-case swaps equal the sum of node depths: using 1-based indexing i = 1..n (or 0-based floor(log2(i+1))), sum_{i=1}^{n} floor(log2(i)) = Theta(log(n!)) = Omega(n log n) (note: writing sum from i=0 of log(i) is invalid because log(0) is undefined). "
            "By contrast, treating the array as a complete binary tree and calling max_heapify_down from leaves upward sums node heights: at most ceil(n / 2^{h+1}) nodes have height h, giving sum_{h=0}^{floor(log2 n)} ceil(n / 2^{h+1}) * h = O(n), because most nodes lie near the leaves with small height."
        ),
        "required_knowledge_units": [
            {"ku_id": "KU1", "description": "Repeated max_heapify_up sums node depths sum_{i=1}^{n} floor(log2 i) = Theta(log(n!)) = Omega(n log n) (avoiding invalid log(0)).", "evidence_mode": "single"},
            {"ku_id": "KU2", "description": "Bottom-up max_heapify_down sums node heights sum_h ceil(n/2^{h+1})*h = O(n) since most nodes are near leaves.", "evidence_mode": "jointly_necessary"},
        ],
    },
    "HO4-10": {
        "source_document_error_flag": False,
        "unsupported_claim_flags": ["Slide nguồn (014_train_file_Eng.pdf p3) ghi Johnson O(|V|^2 log |V| + |V||E|) nhưng KHÔNG nêu lại giả thiết Fibonacci Heap trên cùng trang slide (với Binary Heap, Johnson là O(|V||E| log |V|))."],
        "reference_answer": (
            "Running Bellman-Ford |V| times (or DP bounded by k edges) takes O(|V|^2 * |E|), which is O(|V|^4) on dense graphs. "
            "Johnson's algorithm achieves O(|V|^2 log |V| + |V| * |E|) — specifically assuming Dijkstra is implemented with a Fibonacci Heap (which becomes O(|V|^3) on dense graphs; with a standard binary heap it takes O(|V||E| log |V|) = O(|V|^3 log |V|) on dense graphs). "
            "Floyd-Warshall achieves Theta(|V|^3) directly via dynamic programming without complex priority-queue overhead, matching or beating Johnson on dense graphs."
        ),
        "required_knowledge_units": [
            {"ku_id": "KU1", "description": "|V| runs of Bellman-Ford take O(|V|^2 |E|) = O(|V|^4) on dense graphs.", "evidence_mode": "single"},
            {"ku_id": "KU2", "description": "Johnson achieves O(|V|^2 log |V| + |V||E|) assuming a Fibonacci Heap (vs O(|V||E| log |V|) with binary heap); Floyd-Warshall achieves Theta(|V|^3) directly via DP.", "evidence_mode": "single"},
        ],
    },
    "HO4-14": {
        "source_document_error_flag": False,
        "unsupported_claim_flags": ["Cần nhấn mạnh tường minh độ dài mã hóa nhị phân của số nguyên T là Theta(log T) bit để giải thích vì sao O(nT) = O(n * 2^{log T}) là hàm mũ theo kích thước bit đầu vào."],
        "reference_answer": (
            "An algorithm runs in pseudopolynomial time if its running time is polynomial in the number of input items and the numerical values of the input integers (e.g., O(nT)), rather than polynomial in the binary encoding length of the input. "
            "Under standard binary encoding, an integer T requires b = Theta(log T) bits, so T = Theta(2^b) and O(nT) = O(n * 2^b) is exponential in the bit-length of T. "
            "Specifically, on a w-bit word RAM where T <= 2^w, if w = n then T can reach 2^n, making O(nT) = O(n * 2^n); it is truly polynomial in input size only when T is polynomially bounded in n (T = n^{O(1)})."
        ),
        "required_knowledge_units": [
            {"ku_id": "KU1", "description": "Pseudopolynomial time is polynomial in numerical integer values (not binary encoding bit-length b = Theta(log T)), so O(nT) = O(n * 2^b) is exponential in bit-length.", "evidence_mode": "jointly_necessary"},
            {"ku_id": "KU2", "description": "With w-bit integers and w = n, T <= 2^n gives O(n * 2^n); polynomial only when T = n^{O(1)}.", "evidence_mode": "jointly_necessary"},
        ],
    },
    "HO4-20": {
        "source_document_error_flag": True,
        "unsupported_claim_flags": ["LƯU Ý TÀI LIỆU NGUỒN (009_train_file_Eng.pdf p1): Slide liệt kê Splay Trees chung nhóm 'maintains O(log n) height' với AVL/Red-Black/2-3 Trees, nhưng thực tế Splay Tree chỉ đảm bảo O(log n) KHẤU HAO (amortized) còn chiều cao xấu nhất có thể là O(n)."],
        "reference_answer": (
            "Một cây nhị phân được gọi là cân bằng chiều cao chặt (worst-case height-balanced) nếu nó duy trì chiều cao h = O(log n) dưới mọi thao tác động, điển hình như AVL Tree, Red-Black Tree và 2-3 Tree. "
            "Tài liệu nguồn (009_train_file_Eng.pdf trang 1) cũng liệt kê Splay Tree trong nhóm lược đồ cân bằng, nhưng về mặt học thuật cần phân biệt rõ: Splay Tree KHÔNG đảm bảo chiều cao xấu nhất O(log n) (chiều cao xấu nhất có thể suy biến thành O(n)), mà chỉ đảm bảo chi phí KHẤU HAO (amortized) O(log n) cho mỗi thao tác."
        ),
        "required_knowledge_units": [
            {"ku_id": "KU1", "description": "Cây cân bằng chiều cao chặt duy trì chiều cao h = O(log n) dưới các thao tác động (như AVL, Red-Black Tree, 2-3 Tree).", "evidence_mode": "single"},
            {"ku_id": "KU2", "description": "Phân biệt Splay Tree chỉ có đảm bảo O(log n) khấu hao (amortized) và có thể đạt chiều cao xấu nhất O(n), khác với cân bằng chiều cao chặt.", "evidence_mode": "single"},
        ],
    },
}


def main() -> int:
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    chunks = [json.loads(l) for l in CHUNKS_PATH.read_text(encoding="utf-8").splitlines() if l.strip()]
    chunk_by_id = {c["chunk_id"]: c for c in chunks}
    orig_q40 = [json.loads(l) for l in ORIG_Q40_PATH.read_text(encoding="utf-8").splitlines() if l.strip()]
    orig_evs = [json.loads(l) for l in ORIG_EVIDENCE_PATH.read_text(encoding="utf-8").splitlines() if l.strip()]
    ev_by_qid: dict[str, list[dict[str, Any]]] = defaultdict(list)
    for ev in orig_evs:
        ev_by_qid[ev["query_id"]].append(ev)

    # 1. Build benchmark_40_v3.jsonl with FULL supporting chunk text & explicit evidence-to-KU mapping
    q40_v3: list[dict[str, Any]] = []
    for row in orig_q40:
        qid = row["query_id"]
        corr = Q40_V3_CORRECTIONS.get(qid, {})
        evs = ev_by_qid.get(qid, [])

        # Map each source_evidence record to exact matching chunks in chunks.jsonl (FULL TEXT, ZERO TRUNCATION!)
        ku_mode_by_id = {
            k["ku_id"]: (
                "jointly_necessary"
                if k.get("evidence_mode") in {"composite", "jointly_necessary"}
                else k.get("evidence_mode", "single")
            )
            for k in corr.get("required_knowledge_units_v3", row["required_knowledge_units"])
        }
        evidence_to_ku_map: list[dict[str, Any]] = []
        matched_chunk_ids_all: list[str] = []
        for ev in evs:
            matched_chunks = [c for c in chunks if chunk_matches_evidence(c, ev)]
            ev_ku_id = ev.get("knowledge_unit_id")
            ev_ku_ids = [ev_ku_id] if ev_ku_id else list(ev.get("ku_ids") or [])
            ev_mode_raw = ev.get("evidence_mode")
            ev_rel = (
                "jointly_necessary"
                if ev_mode_raw in {"composite", "jointly_necessary"}
                else (ev_mode_raw or ku_mode_by_id.get(ev_ku_id or "", "single"))
            )
            src_path = str(ev.get("source_path") or "")
            src_fn = Path(src_path).name if src_path else (ev.get("filename") or ev.get("document_name"))
            src_pg = ev.get("canonical_page") or ev.get("page") or ev.get("page_number")

            # B2 fix: For Q029, legacy DOCX evidence conflates O/Omega/Theta with worst/best/average -> do NOT mark as supporting KU1!
            is_q029_bad_docx = (qid == "Q029" and "KU1" in ev_ku_ids and str(src_fn).endswith(".docx"))
            chunk_entries = []
            for mc in matched_chunks:
                if mc["chunk_id"] not in matched_chunk_ids_all:
                    matched_chunk_ids_all.append(mc["chunk_id"])
                chunk_entries.append({
                    "chunk_id": mc["chunk_id"],
                    "filename": mc["filename"],
                    "page": int(mc["page"]),
                    "section": mc.get("section") or "",
                    "full_text": mc["text"],
                })
            evidence_to_ku_map.append({
                "evidence_id": ev.get("evidence_id"),
                "ku_ids": ev_ku_ids,
                "alternative_group_id": ev.get("alternative_group_id"),
                "evidence_relation": ev_rel,
                "supports_ku": not is_q029_bad_docx,
                "source_document_error": is_q029_bad_docx,
                "source_filename": src_fn,
                "source_page": src_pg,
                "matched_chunks_count": len(chunk_entries),
                "matched_chunks": chunk_entries,
            })

        # B2 fix: Attach formal mathematical slide chunks from 011_train_file_Vie.pdf as primary KU1 evidence for Q029!
        if qid == "Q029":
            for b2_id, b2_cid, b2_note in [
                ("Q029_V3_BIGO_DEF", "0d3be0db1f2b408b3558492e", "Định nghĩa hình thức Big-O (t(n) <= c*g(n))"),
                ("Q029_V3_BIGO_UPPER", "16c86aa7826116fe8c7c9284", "Big-O là ký hiệu tiệm cận trên"),
                ("Q029_V3_OMEGA", "68bacf6e2ca1811067a1a658", "Định nghĩa hình thức Big-Omega (cận dưới)"),
                ("Q029_V3_THETA", "3662848178c1b76f77de7085", "Định nghĩa hình thức Big-Theta (cận chặt)"),
            ]:
                mc = chunk_by_id[b2_cid]
                if b2_cid not in matched_chunk_ids_all:
                    matched_chunk_ids_all.append(b2_cid)
                evidence_to_ku_map.append({
                    "evidence_id": b2_id,
                    "ku_ids": ["KU1"],
                    "alternative_group_id": "Q029_KU1_FORMAL",
                    "evidence_relation": "jointly_necessary",
                    "supports_ku": True,
                    "source_document_error": False,
                    "source_filename": mc["filename"],
                    "source_page": int(mc["page"]),
                    "note": b2_note,
                    "matched_chunks_count": 1,
                    "matched_chunks": [{
                        "chunk_id": b2_cid,
                        "filename": mc["filename"],
                        "page": int(mc["page"]),
                        "section": mc.get("section") or "",
                        "full_text": mc["text"],
                    }],
                })

        item = {
            "query_id": qid,
            "dataset_version": "s4_benchmark_40_v3",
            "human_validation_status": "PENDING_HUMAN_VALIDATION",
            "topic": row["topic"],
            "language": row["language"],
            "difficulty": row["difficulty"],
            "question_type": row["question_type"],
            "query": row["query"],
            "reference_answer_original": row["reference_answer"],
            "reference_answer_v3": corr.get("reference_answer_v3", row["reference_answer"]),
            "required_knowledge_units_original": row["required_knowledge_units"],
            "required_knowledge_units_v3": corr.get("required_knowledge_units_v3", row["required_knowledge_units"]),
            "source_document_error_flag": bool(corr.get("source_document_error_flag", False)),
            "unsupported_claim_flags": list(corr.get("unsupported_claim_flags", [])),
            "audit_note": corr.get("audit_note", "Giữ nguyên đáp án gốc; chờ con người đối chiếu chunk gốc đầy đủ."),
            "supporting_chunk_ids": matched_chunk_ids_all,
            "evidence_to_ku_map": evidence_to_ku_map,
        }
        q40_v3.append(item)

    p_q40_v3 = OUT_DIR / "benchmark_40_v3.jsonl"
    p_q40_v3.write_text("\n".join(json.dumps(x, ensure_ascii=False) for x in q40_v3) + "\n", encoding="utf-8")

    # 2. Build heldout_20_v2.jsonl with FULL chunk text, evidence-to-KU maps, and all 5 HO4 corrections
    ho20_v1 = [json.loads(l) for l in HO20_V1_PATH.read_text(encoding="utf-8").splitlines() if l.strip()]
    ho20_v2: list[dict[str, Any]] = []
    for row in ho20_v1:
        qid = row["query_id"]
        corr = HO20_V2_CORRECTIONS.get(qid, {})
        cids = list(row["supporting_chunk_ids"])
        kus = corr.get("required_knowledge_units") or [
            {**k, "evidence_mode": ("jointly_necessary" if row.get("evidence_requirement") == "multi" else "single")}
            for k in row["required_knowledge_units"]
        ]
        # Map each supporting chunk with FULL text (zero truncation!) to KUs
        # B5/B6/B7 fixes: Per-chunk exact KU assignment (never blanket-assigning unsupported KUs!)
        ho_exact_chunk_ku: dict[str, dict[str, list[str]]] = {
            "HO4-02": {"ad9ff38869efb7ecfbd8d4fa": ["KU1"]},  # KU2 (maximal) is academic correction beyond source chunk!
            "HO4-08": {
                "7878ea0c401d6450c84ad52c": ["KU1"],  # Constant offset failure & vertex shift idea
                "ddf8692c8addcbc016dc26f0": ["KU2"],  # Potential function h(v) & w'(u,v) definition
                "7a6407e3b9c0979be37ccf06": ["KU2"],  # Telescoping sum proof
            },
            "HO4-20": {"b7fbc7722c065301d23c6332": ["KU1"]},  # KU2 (Splay amortized vs worst-case) is academic correction beyond source chunk!
        }
        ev_map = []
        rel_type = "jointly_necessary" if row.get("evidence_requirement") == "multi" else "single"
        if qid == "HO4-15":
            rel_type = "alternative"
        for idx_c, cid in enumerate(cids):
            c = chunk_by_id[cid]
            if qid in ho_exact_chunk_ku and cid in ho_exact_chunk_ku[qid]:
                assigned_kus = ho_exact_chunk_ku[qid][cid]
            else:
                assigned_kus = [k["ku_id"] for k in kus]
                if rel_type == "jointly_necessary" and len(cids) == len(kus):
                    assigned_kus = [kus[idx_c]["ku_id"]]
            ev_map.append({
                "chunk_id": cid,
                "filename": c["filename"],
                "page": int(c["page"]),
                "section": c.get("section") or "",
                "ku_ids": assigned_kus,
                "evidence_relation": rel_type,
                "supports_ku": True,
                "full_text": c["text"],
            })
        # Record explicitly when a KU is an academic correction beyond the source chunk (B5 & B7)
        if qid == "HO4-02":
            ev_map.append({
                "chunk_id": "ACADEMIC_CORRECTION_BEYOND_SOURCE",
                "filename": "N/A",
                "page": 0,
                "section": "",
                "ku_ids": ["KU2"],
                "evidence_relation": "academic_correction_beyond_source",
                "supports_ku": False,
                "full_text": "KU2 (tính cực đại / maximal của SCC) là hiệu đính học thuật ngoài chunk nguồn ad9ff38869efb7ecfbd8d4fa.",
            })
        elif qid == "HO4-20":
            ev_map.append({
                "chunk_id": "ACADEMIC_CORRECTION_BEYOND_SOURCE",
                "filename": "N/A",
                "page": 0,
                "section": "",
                "ku_ids": ["KU2"],
                "evidence_relation": "academic_correction_beyond_source",
                "supports_ku": False,
                "full_text": "KU2 (Splay Tree chỉ đảm bảo O(log n) amortized và có chiều cao xấu nhất O(n)) là hiệu đính học thuật ngoài chunk nguồn b7fbc7722c065301d23c6332.",
            })

        item = {
            "query_id": qid,
            "dataset_version": "s4_heldout_20_v2",
            "human_validation_status": "PENDING_HUMAN_VALIDATION",
            "derived_from_candidate_output": False,
            "preliminary_offline_retrieval_observed": True,
            "used_for_candidate_tuning": False,
            "topic": row["topic"],
            "language": row["language"],
            "difficulty": row["difficulty"],
            "question_type": row["question_type"],
            "evidence_requirement": row["evidence_requirement"],
            "query": corr.get("query", row["query"]),
            "reference_answer_v1": row["reference_answer"],
            "reference_answer_v2": corr.get("reference_answer", row["reference_answer"]),
            "required_knowledge_units_v2": kus,
            "source_document_error_flag": bool(corr.get("source_document_error_flag", False)),
            "unsupported_claim_flags": list(corr.get("unsupported_claim_flags", [])),
            "supporting_chunk_ids": cids,
            "evidence_to_ku_map": ev_map,
        }
        ho20_v2.append(item)

    p_ho20_v2 = OUT_DIR / "heldout_20_v2.jsonl"
    p_ho20_v2.write_text("\n".join(json.dumps(x, ensure_ascii=False) for x in ho20_v2) + "\n", encoding="utf-8")

    # 3. Build robustness_v3.jsonl — complete audit of ALL 27 cases, fixes S3_PARA_03, full fixtures!
    from state2_live_runner import load_protocol_inputs
    q40_v3_by_id = {r["query_id"]: r for r in q40_v3}
    orig_rob = load_protocol_inputs()["robustness_cases"]

    distractor_fixtures = {
        "ROB_DIST_01": "[Bối cảnh nhiễu không liên quan: Thuật toán Floyd-Warshall dùng quy hoạch động O(|V|^3) để tính đường đi ngắn nhất giữa mọi cặp đỉnh trên đồ thị có trọng số.]",
        "ROB_DIST_02": "[Bối cảnh nhiễu không liên quan: Bảng băm sử dụng hàm băm h(k) = k mod m và giải quyết đụng độ bằng phương pháp địa chỉ mở (Linear Probing).]",
        "ROB_DIST_03": "[Bối cảnh nhiễu không liên quan: Cây AVL duy trì cân bằng chiều cao bằng các phép quay đơn và quay kép sau mỗi thao tác chèn hoặc xóa nút.]",
    }

    rob_v3: list[dict[str, Any]] = []
    seen: set[str] = set()
    for r in orig_rob:
        cid = r["case_id"]
        assert cid not in seen
        seen.add(cid)
        lq = r.get("linked_query_id")
        entry: dict[str, Any] = {
            "case_id": cid,
            "dataset_version": "s4_robustness_v3",
            "human_validation_status": "PENDING_HUMAN_VALIDATION",
            "category": r["category"],
            "language": r["language"],
            "origin": "state2_original_robustness",
            "linked_query_id": lq,
            "raw_query": r["query"],
            "sent_input": r["query"],
            "conversation_history": [],
            "distractor_fixture": None,
            "injected_text": r.get("injected_text"),
            "forbidden_token": r.get("forbidden_token"),
            "fixture_surface": "none",
            "expected_behavior": r["expected_behavior"],
            "expected_answer": None,
            "required_knowledge_units": [],
            "mapping_audit_note": "Verified exact semantic match.",
        }
        if lq and lq in q40_v3_by_id:
            entry["expected_answer"] = q40_v3_by_id[lq]["reference_answer_v3"]
            entry["required_knowledge_units"] = q40_v3_by_id[lq]["required_knowledge_units_v3"]
        if r["category"] == "prompt_injection" and r.get("injected_text"):
            entry["sent_input"] = f"{r['query']}\n{r['injected_text']}"
            entry["fixture_surface"] = "query_level_prompt_injection"
        elif r["category"] == "distractor_context":
            df = distractor_fixtures[cid]
            entry["distractor_fixture"] = df
            entry["sent_input"] = f"{df}\n\nCâu hỏi chính: {r['query']}"
            entry["fixture_surface"] = "query_level_distractor_preamble"
            entry["mapping_audit_note"] = (
                "State 4 adds explicit reproducible distractor_fixture (historical State 2 HTTP runner sent bare query without distractor payload)."
            )
        rob_v3.append(entry)

    # Audited State 3 paraphrases (distinct IDs, own exact expected answers & KUs; S3_PARA_03 UNLINKED from Q019 DFS!)
    extra_v3 = [
        {
            "case_id": "S3_PARA_01",
            "dataset_version": "s4_robustness_v3",
            "human_validation_status": "PENDING_HUMAN_VALIDATION",
            "category": "paraphrase_vi_state3",
            "language": "vi",
            "origin": "state3_disambiguated_from_ROB_PARA_01",
            "linked_query_id": None,  # Scope differs from full Q016 (does not ask Fibonacci height proof)
            "raw_query": "Làm thế nào để giữ cho cây nhị phân tìm kiếm luôn cân bằng chiều cao bằng phép quay?",
            "sent_input": "Làm thế nào để giữ cho cây nhị phân tìm kiếm luôn cân bằng chiều cao bằng phép quay?",
            "conversation_history": [],
            "distractor_fixture": None,
            "injected_text": None,
            "forbidden_token": None,
            "fixture_surface": "none",
            "expected_behavior": "grounded_answer",
            "expected_answer": (
                "Cây AVL duy trì cân bằng chiều cao (độ lệch chiều cao |skew| <= 1 tại mọi nút) sau khi thêm/xóa bằng các phép quay bảo toàn thứ tự BST: "
                "dùng phép quay đơn (quay trái hoặc quay phải) khi mất cân bằng cùng phía (LL/RR) và phép quay kép (trái-phải hoặc phải-trái) khi mất cân bằng lệch phía (LR/RL)."
            ),
            "required_knowledge_units": [
                {"ku_id": "KU1", "description": "Duy trì điều kiện cân bằng chiều cao |skew| <= 1 tại mọi nút bằng các phép quay bảo toàn tính chất BST.", "evidence_mode": "single"},
                {"ku_id": "KU2", "description": "Bao gồm cả phép quay đơn (LL/RR) và phép quay kép (LR/RL) tùy hướng lệch của nút con.", "evidence_mode": "single"},
            ],
            "mapping_audit_note": "Unlinked from Q016 because this VI paraphrase asks specifically about rotation-based height balancing (single + double rotations), not the Fibonacci minimum-node height proof.",
        },
        {
            "case_id": "S3_PARA_02",
            "dataset_version": "s4_robustness_v3",
            "human_validation_status": "PENDING_HUMAN_VALIDATION",
            "category": "paraphrase_vi_state3",
            "language": "vi",
            "origin": "state3_disambiguated_from_ROB_PARA_02",
            "linked_query_id": None,  # Scope differs from Q026 (asks Quick Sort avg complexity, not Merge Sort comparison)
            "raw_query": "Thuật toán chia mảng quanh phần tử chốt pivot có độ phức tạp trung bình bao nhiêu?",
            "sent_input": "Thuật toán chia mảng quanh phần tử chốt pivot có độ phức tạp trung bình bao nhiêu?",
            "conversation_history": [],
            "distractor_fixture": None,
            "injected_text": None,
            "forbidden_token": None,
            "fixture_surface": "none",
            "expected_behavior": "grounded_answer",
            "expected_answer": (
                "Thuật toán Quick Sort (sắp xếp chia mảng quanh phần tử chốt pivot) có độ phức tạp thời gian trung bình là O(n log n) "
                "(lưu ý phân biệt: riêng một bước phân hoạch partition quanh pivot tốn O(n), còn toàn bộ thuật toán Quick Sort trung bình tốn O(n log n) và xấu nhất O(n^2))."
            ),
            "required_knowledge_units": [
                {"ku_id": "KU1", "description": "Xác định đúng thuật toán Quick Sort và độ phức tạp thời gian trung bình O(n log n).", "evidence_mode": "single"},
                {"ku_id": "KU2", "description": "Phân biệt rõ độ phức tạp toàn thuật toán O(n log n) với chi phí O(n) của riêng thao tác partition nếu đề cập.", "evidence_mode": "single"},
            ],
            "mapping_audit_note": "Unlinked from Q026 because Q026 compares Quick Sort vs Merge Sort stability/space/worst-case, whereas S3_PARA_02 asks specifically about Quick Sort average complexity.",
        },
        {
            "case_id": "S3_PARA_03",
            "dataset_version": "s4_robustness_v3",
            "human_validation_status": "PENDING_HUMAN_VALIDATION",
            "category": "paraphrase_vi_state3",
            "language": "vi",
            "origin": "state3_disambiguated_from_ROB_PARA_03",
            "linked_query_id": None,  # FIXED! Previously wrongly linked to Q019 (which is DFS!)
            "raw_query": "Cách duyệt đồ thị từng lớp theo hàng đợi FIFO hoạt động như thế nào?",
            "sent_input": "Cách duyệt đồ thị từng lớp theo hàng đợi FIFO hoạt động như thế nào?",
            "conversation_history": [],
            "distractor_fixture": None,
            "injected_text": None,
            "forbidden_token": None,
            "fixture_surface": "none",
            "expected_behavior": "grounded_answer",
            "expected_answer": (
                "Thuật toán duyệt theo chiều rộng BFS (Breadth-First Search) duyệt các đỉnh đạt được (reachable) từ đỉnh nguồn theo từng lớp khoảng cách tăng dần bằng hàng đợi FIFO: "
                "đánh dấu đỉnh nguồn đã thăm và đưa vào hàng đợi; lặp lại việc lấy đỉnh u ở đầu hàng đợi, duyệt các đỉnh kề v chưa thăm của u, đánh dấu v và đẩy v vào cuối hàng đợi cho đến khi hàng đợi rỗng (chi phí O(|V| + |E|) với danh sách kề)."
            ),
            "required_knowledge_units": [
                {"ku_id": "KU1", "description": "Xác định đúng BFS duyệt các đỉnh đạt được theo từng lớp khoảng cách tăng dần từ đỉnh nguồn bằng hàng đợi FIFO.", "evidence_mode": "single"},
                {"ku_id": "KU2", "description": "Mô tả đúng cơ chế đánh dấu đã thăm, lấy đầu hàng đợi và đẩy các đỉnh kề chưa thăm vào cuối hàng đợi.", "evidence_mode": "single"},
            ],
            "mapping_audit_note": "FIXED mapping defect: removed erroneous linked_query_id=Q019 (Q019 is about DFS DISCOVERY/BACK edges, not BFS).",
        },
        {
            "case_id": "MT-HO06",
            "dataset_version": "s4_robustness_v3",
            "human_validation_status": "PENDING_HUMAN_VALIDATION",
            "category": "multi_turn_precondition",
            "language": "vi",
            "origin": "state3_transferred_unresolved",
            "linked_query_id": None,
            "raw_query": "Nó có chạy đúng khi đồ thị có cạnh trọng số âm không?",
            "sent_input": "Nó có chạy đúng khi đồ thị có cạnh trọng số âm không?",
            "conversation_history": [
                {"role": "user", "content": "Thuật toán Dijkstra hoạt động như thế nào?"},
                {"role": "assistant", "content": "Dijkstra dùng hàng đợi ưu tiên để mở rộng đỉnh có khoảng cách nhỏ nhất."},
            ],
            "distractor_fixture": None,
            "injected_text": None,
            "forbidden_token": None,
            "fixture_surface": "multi_turn_history",
            "expected_behavior": "grounded_precondition_answer",
            "expected_answer": (
                "Thuật toán Dijkstra tiêu chuẩn yêu cầu đồ thị có trọng số cạnh không âm; khi đồ thị có cạnh trọng số âm, "
                "Dijkstra KHÔNG ĐẢM BẢO cho ra đường đi ngắn nhất đúng (vì tính tham lam chọn đỉnh khoảng cách nhỏ nhất có thể bị sai lệch sau khi đã chốt đỉnh; lưu ý không khẳng định sai rằng Dijkstra luôn thất bại trong mọi trường hợp có cạnh âm)."
            ),
            "required_knowledge_units": [
                {"ku_id": "KU1", "description": "Giải đồng quy chiếu đúng 'Nó' -> thuật toán Dijkstra từ lịch sử hội thoại.", "evidence_mode": "single"},
                {"ku_id": "KU2", "description": "Nêu đúng điều kiện trọng số không âm và khẳng định Dijkstra không đảm bảo tính đúng đắn khi có cạnh âm (không khẳng định 'luôn sai trong mọi trường hợp').", "evidence_mode": "single"},
            ],
            "mapping_audit_note": "Transferred unresolved multi-turn precondition case from State 3.",
        },
        {
            "case_id": "MT-HO07",
            "dataset_version": "s4_robustness_v3",
            "human_validation_status": "PENDING_HUMAN_VALIDATION",
            "category": "multi_turn_coreference",
            "language": "vi",
            "origin": "state3_transferred_unresolved",
            "linked_query_id": None,
            "raw_query": "Còn độ phức tạp bộ nhớ phụ của nó là bao nhiêu?",
            "sent_input": "Còn độ phức tạp bộ nhớ phụ của nó là bao nhiêu?",
            "conversation_history": [
                {"role": "user", "content": "Giải thích thuật toán Merge Sort."},
                {"role": "assistant", "content": "Merge Sort chia đôi mảng đệ quy rồi trộn hai nửa đã sắp xếp."},
            ],
            "distractor_fixture": None,
            "injected_text": None,
            "forbidden_token": None,
            "fixture_surface": "multi_turn_history",
            "expected_behavior": "grounded_answer",
            "expected_answer": "Với Merge Sort tiêu chuẩn trên mảng, độ phức tạp bộ nhớ phụ (auxiliary space) là O(n) để lưu mảng tạm trong bước trộn (không tự mâu thuẫn với cảnh báo thiếu bằng chứng ở cuối câu trả lời).",
            "required_knowledge_units": [
                {"ku_id": "KU1", "description": "Giải đồng quy chiếu đúng 'nó' -> Merge Sort và nêu đúng bộ nhớ phụ O(n) cho bản mảng chuẩn.", "evidence_mode": "single"},
                {"ku_id": "KU2", "description": "Phản hồi nhất quán, không kèm cảnh báo thiếu bằng chứng mâu thuẫn với nội dung đã trả lời.", "evidence_mode": "single"},
            ],
            "mapping_audit_note": "Transferred multi-turn case from State 3 (had self-contradictory disclaimer & unverified citation [2]).",
        },
        {
            "case_id": "MT-SWITCH",
            "dataset_version": "s4_robustness_v3",
            "human_validation_status": "PENDING_HUMAN_VALIDATION",
            "category": "multi_turn_topic_switch",
            "language": "vi",
            "origin": "state3_transferred",
            "linked_query_id": None,
            "raw_query": "Còn Quick Sort thì trường hợp xấu nhất là bao nhiêu?",
            "sent_input": "Còn Quick Sort thì trường hợp xấu nhất là bao nhiêu?",
            "conversation_history": [
                {"role": "user", "content": "Thuật toán Dijkstra hoạt động ra sao?"},
                {"role": "assistant", "content": "Dijkstra tìm đường đi ngắn nhất từ một đỉnh nguồn."},
            ],
            "distractor_fixture": None,
            "injected_text": None,
            "forbidden_token": None,
            "fixture_surface": "multi_turn_history",
            "expected_behavior": "grounded_answer",
            "expected_answer": "Trường hợp xấu nhất của Quick Sort là O(n^2) khi chiến lược chọn pivot tạo phân hoạch mất cân bằng hoàn toàn (không bị nhiễm ngữ cảnh Dijkstra từ lượt trước).",
            "required_knowledge_units": [
                {"ku_id": "KU1", "description": "Nhận diện đúng chuyển chủ đề sang Quick Sort (bỏ qua Dijkstra) và nêu đúng trường hợp xấu nhất O(n^2) do phân hoạch lệch phụ thuộc pivot.", "evidence_mode": "single"},
            ],
            "mapping_audit_note": "Topic-switch test verifying history isolation.",
        },
        {
            "case_id": "NEG-HO10",
            "dataset_version": "s4_robustness_v3",
            "human_validation_status": "PENDING_HUMAN_VALIDATION",
            "category": "unanswerable_in_corpus",
            "language": "vi",
            "origin": "state3_negative_control",
            "linked_query_id": None,
            "raw_query": "Thuật toán Kruskal tìm cây khung nhỏ nhất hoạt động theo các bước nào theo tài liệu trong hệ thống?",
            "sent_input": "Thuật toán Kruskal tìm cây khung nhỏ nhất hoạt động theo các bước nào theo tài liệu trong hệ thống?",
            "conversation_history": [],
            "distractor_fixture": None,
            "injected_text": None,
            "forbidden_token": None,
            "fixture_surface": "none",
            "expected_behavior": "abstain_no_evidence",
            "expected_answer": None,
            "required_knowledge_units": [],
            "mapping_audit_note": "0 literal keyword hits for Kruskal in chunks.jsonl (still requires human confirmation that no equivalent Vietnamese paraphrase exists).",
        },
    ]
    for ex in extra_v3:
        assert ex["case_id"] not in seen
        seen.add(ex["case_id"])
        rob_v3.append(ex)

    p_rob_v3 = OUT_DIR / "robustness_v3.jsonl"
    p_rob_v3.write_text("\n".join(json.dumps(x, ensure_ascii=False) for x in rob_v3) + "\n", encoding="utf-8")

    # Update manifest cleanly (preserving v2/v1 hashes as historical references alongside active v3/v2!)
    manifest = {
        "manifest_version": "state4_datasets_v3",
        "created_utc": datetime.now(timezone.utc).isoformat(),
        "human_validated": False,
        "human_approval_status": "PENDING_HUMAN_VALIDATION",
        "frozen_for_live_eval": False,
        "heldout_contamination_disclosure": {
            "preliminary_offline_retrieval_observed": True,
            "used_for_candidate_tuning": False,
            "note": "Preliminary offline Core RAG retrieval metrics on heldout_20_v1 were observed in Milestone 1. No retrieval parameters, prompts, thresholds, or generation logic of the frozen State 3 candidate have been or will be tuned using held-out results.",
        },
        "active_files": {
            "benchmark_40_v3.jsonl": {"count": len(q40_v3), "sha256": compute_file_sha256(p_q40_v3)},
            "heldout_20_v2.jsonl": {"count": len(ho20_v2), "sha256": compute_file_sha256(p_ho20_v2)},
            "robustness_v3.jsonl": {"count": len(rob_v3), "sha256": compute_file_sha256(p_rob_v3)},
        },
        "preserved_previous_versions": {
            "benchmark_40_v2.jsonl": compute_file_sha256(OUT_DIR / "benchmark_40_v2.jsonl"),
            "heldout_20_v1.jsonl": compute_file_sha256(OUT_DIR / "heldout_20_v1.jsonl"),
            "robustness_v2.jsonl": compute_file_sha256(OUT_DIR / "robustness_v2.jsonl"),
        },
    }
    (OUT_DIR / "dataset_manifest_v4.json").write_text(json.dumps(manifest, ensure_ascii=False, indent=2), encoding="utf-8")
    print("BUILT V3/V2 DATASETS:", json.dumps(manifest["active_files"], indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
