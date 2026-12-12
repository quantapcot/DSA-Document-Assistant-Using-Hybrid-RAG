# Đệ quy và Tìm kiếm theo Chiều sâu (Recursion & DFS)

- **Document ID:** `sys_dsa_07`
- **Topic ID:** `recursion-dfs`
- **Version:** `1.1.0-draft`
- **Review Status:** `DRAFT — PENDING ACADEMIC AND RIGHTS REVIEW`

## 1. Mục tiêu học tập (Learning Objectives)
- Thiết kế hàm đệ quy đúng với điều kiện dừng (base case) và bước quy nạp thu nhỏ bài toán (recursive step).
- Hiểu cách call stack lưu trạng thái lời gọi đệ quy và cách khử đệ quy bằng Stack tường minh.
- Áp dụng Depth-First Search (DFS) trên cây, đồ thị tổng quát và đồ thị lưới 2D (grid).

## 2. Định nghĩa (Definitions)
- **Base Case (Điều kiện dừng):** Trường hợp cơ sở giải trực tiếp không gọi lại hàm.
- **Call Stack:** Ngăn xếp hệ thống lưu khung gọi hàm (stack frame) chứa tham số, biến cục bộ và địa chỉ trả về.
- **Depth-First Search (DFS):** Chiến lược duyệt đi sâu tối đa theo một nhánh trước khi quay lui (backtrack) sang nhánh khác.
- **Trạng thái đỉnh trong DFS (3 màu):**
  - **Unvisited (Chưa thăm / White):** Chưa từng được chạm tới.
  - **Discovered / Visited (Đã phát hiện / Gray):** Đã vào ngăn xếp gọi hàm hoặc được đánh dấu để không lặp lại, nhưng các nhánh con chưa duyệt xong.
  - **Processed / Finished (Đã xử lý xong / Black):** Toàn bộ đỉnh kề đã được duyệt và đỉnh đã thoát khỏi ngăn xếp.

## 3. Nguyên lý thuật toán (Algorithm Principles)
- Trên **cây có gốc**, không có chu trình hướng xuống nên DFS không cần mảng `visited` khi chỉ đi từ cha xuống con.
- Trên **đồ thị tổng quát hoặc lưới 2D**, cần đánh dấu đỉnh đã thăm để mỗi đỉnh và cạnh chỉ được xử lý hằng số lần. Đánh dấu ngay khi `push` (trước khi đẩy vào Stack/Queue) là **một chiến lược hợp lệ** giúp tránh đẩy trùng lặp vào cấu trúc chờ, nhưng không phải cách duy nhất (DFS đệ quy thường đánh dấu khi bắt đầu hàm; DFS lặp cũng có thể đánh dấu khi `pop` kèm kiểm tra lại `if visited[u]: continue`).

## 4. Điều kiện áp dụng (Applicability Conditions)
- Phù hợp cho bài toán duyệt toàn bộ cấu trúc, đếm thành phần liên thông, phát hiện chu trình, sắp xếp topo (topological sort) và quay lui (backtracking).
- **Không** dùng DFS thuần để tìm đường đi ngắn nhất theo số cạnh trên đồ thị không trọng số (cần BFS).

## 5. Bất biến (Invariants)
- **Visited Invariant:** Mọi đỉnh đã được đánh dấu `visited` sẽ không bao giờ được mở rộng thêm một lần nữa trong cùng lần duyệt.
- **Stack Simulation Invariant:** Mô phỏng DFS bằng Stack tường minh tương đương về tính đầy đủ duyệt đỉnh với DFS đệ quy và tránh lỗi `RecursionError` (Python mặc định giới hạn ~1000 tầng đệ quy) hoặc stack overflow (C++).

## 6. Mã giả minh họa (Original Pseudocode / Example)
```text
// DFS khử đệ quy trên đồ thị biểu diễn bằng danh sách kề adj:
function dfs_iterative(start, adj, visited):
    st = [start]
    visited[start] = true
    while st is not empty:
        u = st.pop()
        process(u)
        for v in adj[u]:
            if not visited[v]:
                visited[v] = true
                st.push(v)
```

## 7. Độ phức tạp Thời gian & Không gian (Time & Space Complexity)
- Trên cây $n$ nút, chiều cao $h$: Time $O(n)$; **DFS đệ quy** dùng Auxiliary Space $O(h)$ **với giả định mỗi stack frame dùng $O(1)$ bộ nhớ** ($O(\log n)$ nếu cân bằng, $O(n)$ nếu suy biến). Lưu ý: **DFS dùng Explicit Stack** trên cây tổng quát (ví dụ cây hình sao có 1 gốc nối tới $n-1$ lá, $h=1$) có thể đẩy toàn bộ con vào Stack cùng lúc và tốn **$O(n)$ bộ nhớ**.
- Trên đồ thị $V$ đỉnh, $E$ cạnh (danh sách kề): Time $O(V + E)$, Auxiliary Space $O(V)$.
- Trên lưới $R \times C$: Time $O(R \cdot C)$, Auxiliary Space $O(R \cdot C)$ trong trường hợp xấu nhất.

## 8. Trường hợp biên (Edge Cases)
- Đồ thị không liên thông (phải khởi chạy DFS từ mọi đỉnh chưa thăm).
- Cây suy biến thành danh sách liên kết dài $10^4$ nút gây `RecursionError` trong Python.
- Đồ thị có tự khuyên (self-loop) hoặc chu trình.

## 9. Lỗi thường gặp (Common Mistakes)
- Thiếu hoặc sai điều kiện dừng dẫn tới đệ quy vô hạn.
- Không kiểm tra biên lưới (`0 <= nr < R and 0 <= nc < C`) trước khi truy cập `grid[nr][nc]`.
- Với DFS dùng Explicit Stack, nếu đánh dấu `visited` sau khi `pop` mà quên kiểm tra bỏ qua đỉnh đã xử lý, cùng một đỉnh có thể bị mở rộng nhiều lần gây TLE/MLE.

## 10. Nguồn gốc & Ghi chú bản quyền (Source / Provenance Notes)
- **Origin:** Tài liệu giáo trình nguyên tác do nhóm dự án DSA-Document-Assistant biên soạn mới cho System DSA Knowledge Base MVP.
- **License / Usage Status:** `PENDING_PO_REVIEW`.
