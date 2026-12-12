# Phân tích Độ phức tạp Thuật toán (Algorithm Analysis)

- **Document ID:** `sys_dsa_01`
- **Topic ID:** `algorithm-analysis`
- **Version:** `1.1.0-draft`
- **Review Status:** `DRAFT — PENDING ACADEMIC AND RIGHTS REVIEW`

## 1. Mục tiêu học tập (Learning Objectives)
- Phân biệt ký hiệu tiệm cận Big-O ($O$), Big-Omega ($\Omega$) và Big-Theta ($\Theta$).
- Xác định Time Complexity và Auxiliary Space Complexity của vòng lặp lồng nhau, đệ quy và cấu trúc dữ liệu.
- Hiểu sự khác biệt giữa độ phức tạp tiệm cận (asymptotic complexity) và thời gian thực thi thực tế (wall-clock runtime).

## 2. Định nghĩa (Definitions)
- **$O(g(n))$ (Upper Bound):** $f(n) \in O(g(n))$ nếu tồn tại hằng số $c > 0, n_0 \ge 1$ sao cho $0 \le f(n) \le c \cdot g(n)$ với mọi $n \ge n_0$.
- **$\Omega(g(n))$ (Lower Bound):** Chặn dưới tiệm cận của tốc độ tăng trưởng.
- **$\Theta(g(n))$ (Tight Bound):** Khi $f(n) \in O(g(n))$ và $f(n) \in \Omega(g(n))$.
- **Auxiliary Space:** Bộ nhớ phụ thuật toán sử dụng ngoài dữ liệu đầu vào (bao gồm ngăn xếp đệ quy call stack).
- **Amortized Complexity:** Chi phí trung bình trên mỗi thao tác qua một chuỗi dài thao tác trong trường hợp xấu nhất (ví dụ `append` vào dynamic array có amortized $O(1)$).

## 3. Nguyên lý phân tích (Algorithm Principles)
- Đếm số thao tác cơ bản theo biến kích thước đầu vào ($n$, $m$, $V$, $E$, $k$, ...).
- Vòng lặp tuần tự: cộng độ phức tạp và lấy bậc trội. Vòng lặp lồng nhau độc lập: nhân số lần lặp.
- Đệ quy chia để trị dạng $T(n) = a T(n/b) + f(n)$ có thể ước lượng bằng **Master Theorem** khi $a \ge 1, b > 1$, $f(n)$ dương tiệm cận và thuộc một trong 3 trường hợp so sánh $f(n)$ với $n^{\log_b a}$ (trong đó Trường hợp 3: $f(n) \in \Omega(n^{\log_b a + \varepsilon})$ với $\varepsilon > 0$ **bắt buộc thêm điều kiện chính quy — regularity condition:** tồn tại $c < 1$ và $n_0$ sao cho $a f(n/b) \le c f(n)$ với mọi $n \ge n_0$). Nếu rơi vào khe hở giữa các trường hợp, cần dùng phương pháp cây đệ quy hoặc Akra–Bazzi.

## 4. Điều kiện áp dụng (Applicability Conditions)
- Phải xác định rõ **biến đầu vào** (không ép mọi bài toán chỉ theo một biến $n$; ví dụ đồ thị phụ thuộc $V$ và $E$, chuỗi phụ thuộc độ dài $n$ và bảng chữ cái $|\Sigma|$).
- Chỉ dùng Big-O để đánh giá khả năng mở rộng (scalability), không thay thế cho đo thực thi thực tế trên Judge.

## 5. Bất biến & Quy tắc đánh giá (Invariants)
- Hằng số nhân (constant factor) và các hạng tử bậc thấp bị bỏ qua trong ký hiệu tiệm cận, nhưng vẫn ảnh hưởng đáng kể đến thời gian chạy thực tế khi $n$ vừa phải.
- Bộ nhớ ngăn xếp đệ quy tỷ lệ với độ sâu đệ quy tối đa $O(d)$ **với giả định mỗi stack frame chỉ dùng $O(1)$ bộ nhớ phụ** (nếu mỗi lời gọi cấp phát mảng/chuỗi kích thước $O(k)$, tổng bộ nhớ ngăn xếp có thể lên tới $O(d \cdot k)$).

## 6. Mã giả minh họa (Original Pseudocode / Example)
```text
// Ví dụ vòng lặp hai con trỏ có tổng bước di chuyển tuyến tính:
i = 0
j = 0
while i < n:
    while j < n and condition(i, j):
        j = j + 1
    i = i + 1
// Dù có 2 vòng lặp lồng nhau, j chỉ tăng tối đa n lần -> Tổng O(n)
```

## 7. Độ phức tạp Thời gian & Không gian (Time & Space Complexity)
- Thứ tự tăng trưởng phổ biến: $O(1) < O(\log n) < O(n) < O(n \log n) < O(n^2) < O(2^n) < O(n!)$.
- Tham chiếu ước lượng sơ bộ (chỉ mang tính hướng dẫn lý thuyết, không thay thế Judge): $n \le 10^5$ thường cần $O(n)$ hoặc $O(n \log n)$; $n \le 2000$ có thể chấp nhận $O(n^2)$.

## 8. Trường hợp biên (Edge Cases)
- Đầu vào rỗng ($n = 0$) hoặc có 1 phần tử ($n = 1$).
- Nhiều biến đầu vào với kích thước chênh lệch lớn (ví dụ $m \gg n$ hoặc đồ thị thưa $E \approx V$ vs đồ thị dày $E \approx V^2$).

## 9. Lỗi thường gặp (Common Mistakes)
- Nhầm hai vòng lặp lồng nhau với hai con trỏ (Two Pointers) là $O(n^2)$ thay vì $O(n)$.
- Quên tính bộ nhớ call stack của đệ quy vào Auxiliary Space.
- Khẳng định chắc chắn code sẽ Accepted hoặc TLE chỉ từ Big-O mà không xét hằng số ngôn ngữ (Python vs C++), I/O hoặc Judge limits.

## 10. Nguồn gốc & Ghi chú bản quyền (Source / Provenance Notes)
- **Origin:** Tài liệu giáo trình nguyên tác do nhóm dự án DSA-Document-Assistant biên soạn mới cho System DSA Knowledge Base MVP (có hỗ trợ AI soạn thảo, cần kiểm duyệt học thuật và bản quyền bởi Project Owner).
- **License / Usage Status:** `PENDING_PO_REVIEW` (nội dung nguyên tác, không sao chép tài liệu bên thứ ba).
