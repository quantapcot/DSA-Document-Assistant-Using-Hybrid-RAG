# Ngăn xếp và Hàng đợi (Stack & Queue)

- **Document ID:** `sys_dsa_06`
- **Topic ID:** `stack-queue`
- **Version:** `1.1.0-draft`
- **Review Status:** `DRAFT — PENDING ACADEMIC AND RIGHTS REVIEW`

## 1. Mục tiêu học tập (Learning Objectives)
- Phân biệt cơ chế hoạt động LIFO của Stack và FIFO của Queue/Deque.
- Áp dụng Stack cho kiểm tra cấu trúc lồng nhau (nested structures), đánh giá biểu thức, mô phỏng đệ quy và Monotonic Stack.
- Áp dụng Queue (`collections.deque` trong Python, `std::queue` trong C++) cho BFS và xử lý theo thứ tự đến trước phục vụ trước.

## 2. Định nghĩa (Definitions)
- **Stack (Ngăn xếp):** Cấu trúc dữ liệu LIFO (Last-In, First-Out) hỗ trợ `push`, `pop`, `top/peek` tại một đầu.
- **Queue (Hàng đợi):** Cấu trúc dữ liệu FIFO (First-In, First-Out) hỗ trợ `enqueue` (thêm vào cuối) và `dequeue` (lấy ra ở đầu).
- **Deque (Double-Ended Queue):** Cấu trúc hai đầu hỗ trợ thêm/xóa ở cả đầu và cuối; **không** bắt buộc tuân theo FIFO (có thể dùng như Stack lẫn Queue).
- **Monotonic Stack:** Ngăn xếp duy trì các phần tử theo thứ tự đơn điệu tăng hoặc giảm để tìm phần tử lớn hơn/nhỏ hơn kế tiếp trong $O(n)$.

## 3. Nguyên lý thuật toán (Algorithm Principles)
- Với các cấu trúc lồng nhau (dấu ngoặc, thẻ HTML, lời gọi hàm), phần tử mở gần nhất chưa đóng phải là phần tử được đóng đầu tiên → phù hợp tự nhiên với Stack.
- Với duyệt theo tầng (level-order / BFS), các nút ở khoảng cách $d$ phải được mở rộng hết trước các nút ở khoảng cách $d + 1$ → phù hợp tự nhiên với Queue.

## 4. Điều kiện áp dụng (Applicability Conditions)
- Dùng `list` làm Stack trong Python (`append`/`pop`), nhưng **không** dùng `list.pop(0)` làm Queue vì tốn $O(n)$; phải dùng `collections.deque.popleft()` để đạt $O(1)$.

## 5. Bất biến (Invariants)
- **Stack Matching Invariant:** Tại mọi vị trí đang xét của chuỗi đầu vào, Stack chứa chính xác dãy các ký tự mở chưa được đóng theo đúng thứ tự xuất hiện.
- **Amortized Monotonic Stack Invariant:** Mỗi phần tử được đẩy vào Stack tối đa 1 lần và lấy ra tối đa 1 lần → tổng số thao tác trên Stack là $O(n)$.

## 6. Mã giả minh họa (Original Pseudocode / Example)
```text
// Tìm phần tử lớn hơn đầu tiên bên phải cho mỗi vị trí bằng Monotonic Stack:
ans = array of size n filled with -1
st = empty stack  // lưu chỉ số, A[st[...]] giảm dần
for i from 0 to n - 1:
    while st is not empty and A[st.top()] < A[i]:
        idx = st.pop()
        ans[idx] = A[i]
    st.push(i)
return ans
```

## 7. Độ phức tạp Thời gian & Không gian (Time & Space Complexity)
- `push`, `pop`, `peek`, `enqueue`, `dequeue`: độ phức tạp phụ thuộc cấu trúc nền (không phải mọi cài đặt đều có cùng worst-case):
  - **Dynamic array (`list.append`/`pop` ở cuối):** **Amortized $O(1)$**, nhưng worst-case một lần `append` có thể tốn $O(n)$ khi cấp phát lại.
  - **`collections.deque` (CPython — danh sách liên kết các block cố định):** $O(1)$ ở hai đầu, $O(n)$ khi truy cập chỉ số giữa.
  - **`std::deque` (C++):** Đảm bảo $O(1)$ ở hai đầu (theo chuẩn) và $O(1)$ random access; danh sách liên kết thuần đạt worst-case $O(1)$ tại đầu nhưng tốn chi phí con trỏ/cache.
- Không gian lưu trữ: Auxiliary Space $O(n)$ trong trường hợp xấu nhất.

## 8. Trường hợp biên (Edge Cases)
- Lấy phần tử từ Stack/Queue rỗng (underflow) — ví dụ chuỗi bắt đầu bằng ký tự đóng hoặc chuỗi rỗng.
- Kết thúc duyệt chuỗi nhưng Stack vẫn còn phần tử chưa được đóng.
- Chuỗi có độ dài lẻ khi kiểm tra cặp đối xứng.

## 9. Lỗi thường gặp (Common Mistakes)
- Quên kiểm tra `stack` rỗng trước khi gọi `top()` hoặc `pop()` (gây `IndexError` trong Python hoặc Undefined Behavior trong C++).
- Quên kiểm tra `stack` rỗng sau khi duyệt hết đầu vào.
- Dùng `list.pop(0)` trong Python cho BFS làm tăng độ phức tạp từ $O(V + E)$ lên $O(V^2 + E)$.

## 10. Nguồn gốc & Ghi chú bản quyền (Source / Provenance Notes)
- **Origin:** Tài liệu giáo trình nguyên tác do nhóm dự án DSA-Document-Assistant biên soạn mới cho System DSA Knowledge Base MVP.
- **License / Usage Status:** `PENDING_PO_REVIEW`.
