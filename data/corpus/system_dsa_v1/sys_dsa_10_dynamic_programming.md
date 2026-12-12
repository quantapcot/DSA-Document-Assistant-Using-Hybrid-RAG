# Quy hoạch động (Dynamic Programming)

- **Document ID:** `sys_dsa_10`
- **Topic ID:** `dynamic-programming`
- **Version:** `1.1.0-draft`
- **Review Status:** `DRAFT — PENDING ACADEMIC AND RIGHTS REVIEW`

## 1. Mục tiêu học tập (Learning Objectives)
- Nhận diện hai tính chất cốt lõi của Quy hoạch động: Optimal Substructure và Overlapping Subproblems.
- Xây dựng chính xác trạng thái (state), công thức chuyển trạng thái (transition), trường hợp cơ sở (base case) và thứ tự tính toán.
- Phân biệt Top-Down (Memoization) và Bottom-Up (Tabulation), cùng kỹ thuật tối ưu bộ nhớ (rolling array / $O(1)$ state).

## 2. Định nghĩa (Definitions)
- **Optimal Substructure (Cấu trúc con tối ưu):** Nghiệm tối ưu của bài toán lớn được xây dựng từ nghiệm tối ưu của các bài toán con nhỏ hơn.
- **Overlapping Subproblems (Bài toán con gối nhau):** Cùng một trạng thái con được tính lặp lại nhiều lần trong cây đệ quy thuần.
- **Memoization (Top-Down):** Đệ quy kết hợp lưu cache kết quả của từng trạng thái đã tính.
- **Tabulation (Bottom-Up):** Điền bảng DP theo thứ tự topo từ trạng thái cơ sở đến trạng thái đích bằng vòng lặp.

## 3. Nguyên lý thuật toán (Algorithm Principles)
- **Bước 1 — Định nghĩa trạng thái:** Diễn đạt rõ ý nghĩa của `dp[i]` hoặc `dp[i][j]` (ví dụ: tổng lớn nhất kết thúc tại vị trí $i$, hoặc số lượng tối thiểu để đạt giá trị $x$).
- **Bước 2 — Công thức chuyển trạng thái:** Biểu diễn trạng thái hiện tại thông qua các trạng thái nhỏ hơn đã xác định.
- **Bước 3 — Khởi tạo & Giá trị sentinel:** Với bài toán tìm giá trị nhỏ nhất (min), khởi tạo trạng thái chưa đạt tới bằng giá trị vô cực $\infty$ lớn hơn mọi đáp án hợp lệ (tránh tràn số khi cộng thêm 1).
- **Bước 4 — Tối ưu bộ nhớ (Rolling Array / $O(1)$ state):** Chỉ áp dụng được khi (a) đồ thị phụ thuộc chỉ nhìn về một cửa sổ hữu hạn các trạng thái liền trước (ví dụ `dp[i-1]` hoặc hàng trước), **và** (b) không cần truy vết lại toàn bộ đường đi/bảng DP (hoặc có chiến lược tái dựng riêng như Hirschberg).

## 4. Điều kiện áp dụng (Applicability Conditions)
- Đối với mô hình **DP quy hoạch động acyclic thông thường**, đồ thị phụ thuộc giữa các trạng thái phải là **DAG (không có chu trình)** để tồn tại thứ tự topo tính toán (nếu có chu trình, phải dùng phương pháp lặp thư giãn, shortest path, hoặc giải hệ phương trình).
- Khi chiến lược tham lam (Greedy) thất bại, DP là một ứng viên mạnh **nếu** bài toán thỏa Optimal Substructure và Overlapping Subproblems — tuy nhiên Greedy thất bại **không** đồng nghĩa bắt buộc phải dùng DP (có thể bài toán thuộc lớp Backtracking, Branch & Bound, Luồng mạng/Đồ thị, Chia để trị hoặc Binary Search on Answer).

## 5. Bất biến (Invariants)
- **Bottom-Up Invariant:** Tại thời điểm tính `dp[s]`, mọi trạng thái tiền đề $s'$ xuất hiện ở vế phải của công thức chuyển đã được tính chính xác và cố định.
- **Unreachable Sentinel Invariant:** Trạng thái không thể tạo thành luôn giữ giá trị sentinel $\infty$ (hoặc `-inf`) và không bị cập nhật sai thành nghiệm hợp lệ.

## 6. Mã giả minh họa (Original Pseudocode / Example)
```text
// Ví dụ kinh điển: Đếm số cách leo cầu thang n bậc (mỗi bước 1 hoặc 2 bậc) với O(1) bộ nhớ:
if n <= 1: return 1
prev2 = 1  // dp[0]
prev1 = 1  // dp[1]
for i from 2 to n:
    cur = prev1 + prev2
    prev2 = prev1
    prev1 = cur
return prev1
```

## 7. Độ phức tạp Thời gian & Không gian (Time & Space Complexity)
- **Công thức chung:** Worst-case Time $\le (\text{Số trạng thái}) \times (\text{Worst-case chi phí mỗi chuyển trạng thái})$; cần phân biệt với **Average / Amortized transition cost** (nhiều bài toán như DP cây hoặc Knuth/CHT có tổng chi phí chuyển trạng thái trên toàn bảng thấp hơn tích worst-case).
- **Space:** $O(\text{Số trạng thái})$ cho bảng đầy đủ; có thể tối ưu xuống $O(1)$ hoặc $O(W)$ khi chỉ phụ thuộc hàng/trạng thái liền trước.

## 8. Trường hợp biên (Edge Cases)
- Trạng thái đích bằng $0$ (ví dụ mục tiêu $0$ thường cần $0$ bước hoặc $1$ cách tùy đề bài).
- Không tồn tại lời giải hợp lệ (phải kiểm tra `dp[target] == INF` để trả về `-1` hoặc giá trị quy ước).
- Mảng toàn số âm trong bài toán tìm tổng đoạn con lớn nhất (không được khởi tạo kết quả bằng `0` nếu đề bài yêu cầu đoạn con khác rỗng).

## 9. Lỗi thường gặp (Common Mistakes)
- Khởi tạo `INF = INT_MAX` trong C++ rồi cộng `INF + 1` gây tràn số nguyên (Integer Overflow → số âm).
- Nhầm lẫn thứ tự vòng lặp giữa tổ hợp (combinations — không tính thứ tự) và hoán vị (permutations — có tính thứ tự) trong DP dạng ba lô/đổi xu.
- Dùng Greedy thay cho DP khi tính chất lựa chọn tham lam không thỏa mãn.

## 10. Nguồn gốc & Ghi chú bản quyền (Source / Provenance Notes)
- **Origin:** Tài liệu giáo trình nguyên tác do nhóm dự án DSA-Document-Assistant biên soạn mới cho System DSA Knowledge Base MVP.
- **License / Usage Status:** `PENDING_PO_REVIEW`.
