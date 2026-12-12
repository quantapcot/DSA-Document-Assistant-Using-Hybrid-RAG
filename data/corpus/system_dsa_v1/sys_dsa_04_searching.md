# Tìm kiếm & Tìm kiếm Nhị phân (Searching & Binary Search)

- **Document ID:** `sys_dsa_04`
- **Topic ID:** `searching`
- **Version:** `1.0.0-draft`
- **Review Status:** `DRAFT — PENDING ACADEMIC AND RIGHTS REVIEW`

## 1. Mục tiêu học tập (Learning Objectives)
- Phân biệt Linear Search và Binary Search cùng điều kiện tiên quyết của từng phương pháp.
- Thiết lập chính xác vòng lặp, bất biến khoảng tìm kiếm (loop invariant) và điều kiện dừng của Binary Search.
- Áp dụng Binary Search cho tìm chính xác giá trị, `lower_bound`, `upper_bound` và tìm kiếm trên không gian đáp án đơn điệu.

## 2. Định nghĩa (Definitions)
- **Linear Search:** Duyệt tuần tự từng phần tử từ đầu đến cuối mảng ($O(n)$).
- **Binary Search:** Giảm một nửa không gian tìm kiếm sau mỗi bước so sánh dựa trên tính đơn điệu ($O(\log n)$).
- **Lower Bound:** Vị trí đầu tiên $i$ thỏa $A[i] \ge \text{target}$.
- **Upper Bound:** Vị trí đầu tiên $i$ thỏa $A[i] > \text{target}$.

## 3. Nguyên lý thuật toán (Algorithm Principles)
- Duy trì đoạn đóng $[l, r]$ (hoặc nửa mở $[l, r)$) luôn chứa đáp án nếu đáp án tồn tại.
- Tính điểm giữa $mid = l + \lfloor(r - l) / 2\rfloor$ (tránh tràn số `l + r` trong C++ với `int`).
- So sánh $A[mid]$ với mục tiêu để loại bỏ chắc chắn ít nhất một nửa khoảng hiện tại.

## 4. Điều kiện áp dụng (Applicability Conditions)
- Mảng đầu vào phải được sắp xếp (tăng dần hoặc giảm dần), HOẶC tồn tại một vị từ đơn điệu $P(x)$ chuyển từ `False` sang `True` đúng một lần trên miền tìm kiếm.

## 5. Bất biến (Invariants)
- **Đoạn đóng $[l, r]$:** Nếu `target` tồn tại trong mảng, chỉ số của nó luôn nằm trong $[l, r]$ trước và sau mỗi vòng lặp `while l <= r`.
- **Tính dừng (Termination):** Mỗi lần lặp phải làm giảm nghiêm ngặt độ dài khoảng $(r - l + 1)$, đảm bảo thuật toán dừng sau tối đa $\lfloor \log_2 n \rfloor + 1$ bước.

## 6. Mã giả minh họa (Original Pseudocode / Example)
```text
// Tìm lower_bound (chỉ số đầu tiên có A[i] >= target) trên đoạn nửa mở [l, r):
l = 0
r = n
while l < r:
    mid = l + (r - l) // 2
    if A[mid] < target:
        l = mid + 1
    else:
        r = mid
return l
```

## 7. Độ phức tạp Thời gian & Không gian (Time & Space Complexity)
- Linear Search: Time $O(n)$, Auxiliary Space $O(1)$.
- Binary Search (vòng lặp): Time $O(\log n)$, Auxiliary Space $O(1)$.
- Binary Search (đệ quy): Time $O(\log n)$, Auxiliary Space $O(\log n)$ do call stack.

## 8. Trường hợp biên (Edge Cases)
- Mảng rỗng ($n = 0$), mảng 1 phần tử.
- `target` nhỏ hơn phần tử đầu tiên, lớn hơn phần tử cuối cùng, hoặc không tồn tại trong mảng.
- Nhiều phần tử có giá trị trùng với `target` (cần phân biệt tìm bất kỳ vị trí nào vs vị trí đầu tiên/cuối cùng).

## 9. Lỗi thường gặp (Common Mistakes)
- **Vòng lặp vô tận (Infinite Loop):** Cập nhật `l = mid` thay vì `l = mid + 1` khi làm tròn xuống `mid = (l + r) // 2` trên đoạn có 2 phần tử.
- **Off-by-one:** Nhầm lẫn điều kiện `l < r` và `l <= r` giữa quy ước đoạn đóng $[l, r]$ và nửa mở $[l, r)$.
- **Integer Overflow trong C++:** Viết `(l + r) / 2` khi `l, r` gần `INT_MAX` thay vì `l + (r - l) / 2`.

## 10. Nguồn gốc & Ghi chú bản quyền (Source / Provenance Notes)
- **Origin:** Tài liệu giáo trình nguyên tác do nhóm dự án DSA-Document-Assistant biên soạn mới cho System DSA Knowledge Base MVP.
- **License / Usage Status:** `PENDING_PO_REVIEW`.
