# Cây Nhị phân, BST và Cây Cân bằng AVL (Trees, BST & AVL)

- **Document ID:** `sys_dsa_08`
- **Topic ID:** `trees-bst`
- **Version:** `1.1.0-draft`
- **Review Status:** `DRAFT — PENDING ACADEMIC AND RIGHTS REVIEW`

## 1. Mục tiêu học tập (Learning Objectives)
- Nắm vững các phép duyệt cây nhị phân: Preorder, Inorder, Postorder (đệ quy và dùng Stack) và Level-order (BFS).
- Hiểu bất biến khóa của Binary Search Tree (BST) và nguyên nhân BST suy biến thành $O(n)$.
- Nắm chính xác định nghĩa hệ số cân bằng và các phép xoay của cây AVL (đã rà soát học thuật nghiêm ngặt).

## 2. Định nghĩa (Definitions)
- **Binary Tree (Cây nhị phân):** Mỗi nút có tối đa 2 nút con: con trái (`left`) và con phải (`right`).
- **Inorder Traversal (Duyệt trung thứ tự):** Duyệt theo thứ tự `Left -> Root -> Right`.
- **Preorder / Postorder:** `Root -> Left -> Right` / `Left -> Right -> Root`.
- **Binary Search Tree (BST):** Với mọi nút $u$, toàn bộ khóa trong cây con trái nhỏ hơn $u.\text{val}$ và toàn bộ khóa trong cây con phải lớn hơn $u.\text{val}$ (giả sử khóa phân biệt).
- **AVL Tree:** BST tự cân bằng sao cho tại **mọi nút** $u$, hệ số cân bằng $\text{BF}(u) = \text{height}(\text{left}(u)) - \text{height}(\text{right}(u)) \in \{-1, 0, +1\}$. **Quy ước chiều cao cây:** cây rỗng (`null`) có chiều cao `-1` và nút lá đơn lẻ có chiều cao `0` (nếu quy ước nút lá có chiều cao `1` và cây rỗng `0`, phải áp dụng nhất quán cho cả hai nhánh).

## 3. Nguyên lý thuật toán (Algorithm Principles)
- **Duyệt Inorder trên BST** luôn cho ra dãy khóa theo thứ tự tăng dần.
- **Duyệt Inorder khử đệ quy bằng Stack:** Đi liên tục sang nhánh trái và đẩy các nút vào Stack; khi gặp `null`, lấy nút trên đỉnh Stack ra xử lý rồi chuyển sang nhánh con phải của nút đó.
- **Tái cân bằng cây AVL:** Khi chèn hoặc xóa làm $|\text{BF}(u)| = 2$, thực hiện phép xoay **cục bộ** (local rotation) trong **$O(1)$** (chỉ đổi liên kết 1–2 nút và cập nhật chiều cao tại chỗ) theo đúng một trong 4 trường hợp:
  - **LL (Left-Left):** Xoay phải đơn (Right Rotation) tại $u$.
  - **RR (Right-Right):** Xoay trái đơn (Left Rotation) tại $u$.
  - **LR (Left-Right):** Xoay trái tại con trái rồi xoay phải tại $u$.
  - **RL (Right-Left):** Xoay phải tại con phải rồi xoay trái tại $u$.
  - **Phân biệt cục bộ vs toàn quá trình:** Mỗi phép xoay cục bộ tốn $O(1)$, nhưng **toàn bộ quá trình tái cân bằng** đi ngược từ nút vừa sửa lên gốc (đặc biệt khi xóa nút có thể cần nhiều phép xoay trên đường đi) tốn **$O(\log n)$**.
  - **Chiều cao cây AVL:** Số nút tối thiểu của cây AVL chiều cao $h$ (quy ước lá = 0, rỗng = -1) thỏa hệ thức Fibonacci $N(h) = F_{h+3} - 1$, suy ra $h = \Theta(\log n)$ (xấp xỉ $\approx 1.44 \log_2 n$ về mặt tiệm cận; tránh dùng hằng số làm tròn như một bất đẳng thức chính xác tuyệt đối). Nhờ đó tìm kiếm, chèn và xóa đều đạt $O(\log n)$ worst-case.

## 4. Điều kiện áp dụng (Applicability Conditions)
- Dùng BST cân bằng (AVL, Red-Black Tree như `std::set`/`std::map`) khi cần đồng thời chèn/xóa động và truy vấn theo thứ tự (min, max, predecessor, successor trong $O(\log n)$; **range reporting** trả về $k$ phần tử trong đoạn tốn **$O(\log n + k)$**).

## 5. Bất biến (Invariants)
- **BST Global Invariant:** Không chỉ kiểm tra `left.val < node.val < right.val` cục bộ, mà mọi nút trong toàn bộ cây con trái đều phải nhỏ hơn `node.val` và mọi nút trong toàn bộ cây con phải đều phải lớn hơn `node.val`.
- **AVL Invariant:** Mọi phép xoay đơn và xoay kép đều bảo toàn thứ tự Inorder (tính chất BST) trong khi khôi phục $|\text{BF}| \le 1$.

## 6. Mã giả minh họa (Original Pseudocode / Example)
```text
// Duyệt Level-order (theo từng tầng) trên cây nhị phân bằng Queue:
if root is null: return []
q = queue([root])
levels = []
while q is not empty:
    level_size = len(q)
    cur = []
    for _ from 1 to level_size:
        node = q.dequeue()
        cur.append(node.val)
        if node.left is not null: q.enqueue(node.left)
        if node.right is not null: q.enqueue(node.right)
    levels.append(cur)
return levels
```

## 7. Độ phức tạp Thời gian & Không gian (Time & Space Complexity)
- Duyệt cây (Pre/In/Post/Level-order): Time $O(n)$; Auxiliary Space $O(h)$ (DFS) hoặc $O(w)$ với $w \le \lceil n/2 \rceil$ (BFS).
- BST không cân bằng: Tìm kiếm/chèn/xóa trung bình $O(\log n)$ **dưới giả định thứ tự chèn ngẫu nhiên / phân bố khóa đều**, xấu nhất $O(n)$ khi chèn theo thứ tự tăng/giảm dần.
- AVL Tree: Tìm kiếm/chèn/xóa xấu nhất $O(\log n)$, Space $O(n)$.

## 8. Trường hợp biên (Edge Cases)
- Cây rỗng (`root == null`), cây chỉ có 1 nút gốc.
- Cây lệch hẳn sang trái hoặc sang phải ($h = n$).
- Giá trị khóa bằng giới hạn `INT_MIN` / `INT_MAX` khi kiểm tra tính hợp lệ BST (nên dùng `long long` hoặc `None` làm cận ban đầu).

## 9. Lỗi thường gặp (Common Mistakes)
- Kiểm tra tính hợp lệ BST chỉ bằng `node.left.val < node.val < node.right.val` mà quên truyền khoảng cận `(low, high)` từ tổ tiên.
- Quên cập nhật lại chiều cao (`height`) của các nút sau phép xoay AVL.
- Nhầm thứ tự đẩy con trái/con phải vào Stack khi mô phỏng Preorder/Inorder/Postorder.

## 10. Nguồn gốc & Ghi chú bản quyền (Source / Provenance Notes)
- **Origin:** Tài liệu giáo trình nguyên tác do nhóm dự án DSA-Document-Assistant biên soạn mới cho System DSA Knowledge Base MVP (đã kiểm tra chéo tính chính xác học thuật về BST và AVL).
- **License / Usage Status:** `PENDING_PO_REVIEW`.
