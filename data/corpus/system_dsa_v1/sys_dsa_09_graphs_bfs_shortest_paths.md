# Đồ thị, BFS và Đường đi Ngắn nhất (Graphs, BFS & Shortest Paths)

- **Document ID:** `sys_dsa_09`
- **Topic ID:** `graphs`
- **Version:** `1.1.0-draft`
- **Review Status:** `DRAFT — PENDING ACADEMIC AND RIGHTS REVIEW`

## 1. Mục tiêu học tập (Learning Objectives)
- Lựa chọn biểu diễn đồ thị phù hợp: Adjacency List, Adjacency Matrix và Implicit Grid Graph.
- Phân biệt ứng dụng của BFS và DFS trong tìm thành phần liên thông và đường đi ngắn nhất.
- Phân biệt chính xác điều kiện áp dụng giữa BFS, Dijkstra và Bellman-Ford (đã kiểm duyệt học thuật).

## 2. Định nghĩa (Definitions)
- **Graph $G = (V, E)$:** Tập đỉnh $V$ và tập cạnh $E$ (có hướng hoặc vô hướng, có trọng số hoặc không trọng số).
- **Connected Component (Thành phần liên thông):** Tập đỉnh cực đại trong đồ thị vô hướng sao cho giữa hai đỉnh bất kỳ đều có đường đi.
- **Breadth-First Search (BFS):** Duyệt đồ thị mở rộng từng lớp theo khoảng cách số cạnh tăng dần từ đỉnh nguồn bằng Queue (FIFO).
- **Implicit Grid Graph:** Lưới 2D kích thước $R \times C$ trong đó mỗi ô $(r, c)$ là một đỉnh kề tối đa 4 ô lân cận (lên, xuống, trái, phải).

## 3. Nguyên lý thuật toán (Algorithm Principles)
- **BFS trên đồ thị không trọng số (hoặc trọng số đồng nhất không âm):** Vì Queue xử lý đỉnh theo thứ tự khoảng cách không giảm, lần đầu tiên BFS chạm tới đỉnh $v$ chắc chắn cho đường đi ngắn nhất (theo số cạnh / tổng trọng số đồng nhất) từ nguồn $s$ tới $v$.
- **Đếm thành phần liên thông:** Duyệt mọi đỉnh $u \in V$; mỗi lần gặp đỉnh hợp lệ chưa thăm, tăng bộ đếm thành phần lên 1 và gọi BFS hoặc DFS để đánh dấu toàn bộ thành phần chứa $u$.
- **Dijkstra (trọng số không âm):** Sử dụng hàng đợi ưu tiên (min-heap) chọn đỉnh có khoảng cách tạm nhỏ nhất để nới lỏng (relax) các cạnh kề.
- **Bellman-Ford (có cạnh trọng số âm):** Nới lỏng toàn bộ $|E|$ cạnh đúng $|V| - 1$ lượt **với điều kiện tiên quyết `dist[u]` hữu hạn (`dist[u] != INF`) trước khi relax cạnh $(u, v)$**; lượt thứ $|V|$ phát hiện chu trình âm **reachable từ nguồn $s$** nếu vẫn còn cạnh nới lỏng được.

## 4. Điều kiện áp dụng (Applicability Conditions)
- **BFS:** Đồ thị không trọng số hoặc mọi cạnh có **trọng số đồng nhất không âm** ($w(u, v) = c \ge 0$).
- **Dijkstra:** Mọi trọng số cạnh phải **không âm** ($w(u, v) \ge 0$). Nếu tồn tại cạnh trọng số âm, Dijkstra chuẩn có thể cho kết quả sai.
- **Bellman-Ford:** Chấp nhận trọng số âm và phát hiện được chu trình âm reachable từ nguồn. **Giới hạn khi có chu trình âm:** Với mọi đỉnh đi tới được từ một chu trình âm, đường đi ngắn nhất không xác định (tiến về $-\infty$ nếu cho phép lặp đỉnh; bài toán tìm đường đi đơn ngắn nhất khi có chu trình âm là NP-hard).

## 5. Bất biến (Invariants)
- **BFS Queue Invariant:** Tại mọi thời điểm, Queue chỉ chứa các đỉnh có khoảng cách là $d$ hoặc $d + 1$ (với các đỉnh khoảng cách $d$ đứng trước $d + 1$).
- **Dijkstra Settled Invariant:** Khi một đỉnh $u$ được lấy ra khỏi min-heap với khoảng cách nhỏ nhất (và chưa bị stale), khoảng cách `dist[u]` đã là tối ưu cuối cùng nhờ giả thiết $w \ge 0$.

## 6. Mã giả minh họa (Original Pseudocode / Example)
```text
// BFS tìm đường đi ngắn nhất (số cạnh) từ nguồn s trên đồ thị không trọng số:
dist = array of size |V| initialized to -1
q = queue([s])
dist[s] = 0
while q is not empty:
    u = q.dequeue()
    for v in adj[u]:
        if dist[v] == -1:
            dist[v] = dist[u] + 1
            q.enqueue(v)
return dist
```

## 7. Độ phức tạp Thời gian & Không gian (Time & Space Complexity)
- **BFS / DFS (Adjacency List):** Time $O(V + E)$, Space $O(V)$.
- **BFS / DFS (Grid $R \times C$):** Time $O(R \cdot C)$, Space $O(R \cdot C)$.
- **Dijkstra (Binary Min-Heap):** Time $O((V + E) \log V)$, Space $O(V + E)$.
- **Bellman-Ford:** Time $O(V \cdot E)$, Space $O(V)$.

## 8. Trường hợp biên (Edge Cases)
- Đồ thị rỗng, đồ thị 1 đỉnh, đồ thị không có cạnh ($E = 0$), hoặc đồ thị gồm nhiều thành phần rời nhau.
- Đích không thể đi tới từ nguồn (cần trả về giá trị báo không tồn tại thay vì vô cực chưa xử lý).
- Lưới 2D toàn ô cản (0 thành phần) hoặc toàn ô đi được (1 thành phần lớn).

## 9. Lỗi thường gặp (Common Mistakes)
- Đánh dấu `visited` khi `dequeue` thay vì ngay khi `enqueue` trong BFS, khiến cùng một đỉnh bị đưa vào Queue nhiều lần.
- Dùng Dijkstra trên đồ thị có cạnh trọng số âm.
- Biến đổi trực tiếp input lưới 2D khi bài toán yêu cầu giữ nguyên dữ liệu gốc (hoặc ngược lại quên đánh dấu gây lặp vô hạn).

## 10. Nguồn gốc & Ghi chú bản quyền (Source / Provenance Notes)
- **Origin:** Tài liệu giáo trình nguyên tác do nhóm dự án DSA-Document-Assistant biên soạn mới cho System DSA Knowledge Base MVP (đã kiểm tra học thuật chặt chẽ về BFS, Dijkstra và Bellman-Ford).
- **License / Usage Status:** `PENDING_PO_REVIEW`.
