# Mảng và Chuỗi (Arrays & Strings)

- **Document ID:** `sys_dsa_02`
- **Topic ID:** `arrays-strings`
- **Version:** `1.1.0-draft`
- **Review Status:** `DRAFT — PENDING ACADEMIC AND RIGHTS REVIEW`

## 1. Mục tiêu học tập (Learning Objectives)
- Nắm vững đặc tính lưu trữ liên tiếp của mảng và tính bất biến (immutability) của chuỗi trong Python.
- Áp dụng các kỹ thuật nền tảng: Prefix Sum, Two Pointers và Sliding Window.
- Nhận diện chi phí ẩn khi chèn/xóa phần tử hoặc nối chuỗi trong vòng lặp.

## 2. Định nghĩa (Definitions)
- **Array (Mảng):** Cấu trúc lưu trữ các phần tử liên tiếp trong bộ nhớ, hỗ trợ truy cập ngẫu nhiên theo chỉ số $A[i]$ trong $O(1)$.
- **Dynamic Array (`list` trong Python, `std::vector` trong C++):** Tự động cấp phát lại vùng nhớ khi đầy, giúp thêm vào cuối đạt amortized $O(1)$.
- **String (Chuỗi):** Dãy ký tự; trong Python `str` là immutable (mỗi phép nối `s += c` có thể tạo chuỗi mới).
- **Subarray (Mảng con liên tiếp):** Đoạn $A[l..r]$ gồm các phần tử liên tiếp; phân biệt với **Subsequence** (không bắt buộc liên tiếp).

## 3. Nguyên lý thuật toán (Algorithm Principles)
- **Prefix Sum:** Tiền xử lý $P[0] = 0$, $P[i] = P[i-1] + A[i-1]$ để truy vấn tổng đoạn $[l, r]$ trong $O(1)$: $\text{sum}(l, r) = P[r+1] - P[l]$.
- **Two Pointers:** Dùng hai chỉ số cùng chiều hoặc ngược chiều để thu hẹp không gian tìm kiếm; đạt $O(n)$ khi mỗi con trỏ di chuyển đơn điệu (tổng số bước dịch chuyển $O(n)$) và chi phí cập nhật/kiểm tra điều kiện mỗi bước là $O(1)$.
- **Sliding Window:** Duy trì cửa sổ $[l, r]$ thỏa điều kiện bài toán, phân biệt hai dạng:
  - **Fixed-size Sliding Window:** Kích thước cửa sổ $k$ cố định; dịch đồng thời $l$ và $r$ qua mảng.
  - **Variable-size Sliding Window:** Kích thước thay đổi động; mở rộng $r$ và thu hẹp $l$ khi cửa sổ vi phạm hoặc thỏa điều kiện.
  - Lưu ý: Không phải mọi thuật toán Two Pointers / Sliding Window đều tự động đạt $O(n)$ — tổng thời gian là $O(n \cdot u)$ nếu mỗi bước cập nhật/truy vấn trạng thái cửa sổ tốn $O(u)$ (ví dụ dùng cấu trúc dữ liệu $O(\log n)$ hoặc quét lại cửa sổ).

## 4. Điều kiện áp dụng (Applicability Conditions)
- Two Pointers ngược chiều thường yêu cầu mảng đã sắp xếp hoặc tính đơn điệu.
- Sliding Window chuẩn yêu cầu tính đơn điệu của hàm mục tiêu khi mở rộng/thu hẹp cửa sổ (ví dụ mảng phần tử không âm cho tổng đoạn; nếu có số âm cần Prefix Sum + Hash Map hoặc kỹ thuật khác).

## 5. Bất biến (Invariants)
- **Prefix Sum Invariant:** Tại mọi bước $i$, $P[i]$ bằng chính xác tổng $i$ phần tử đầu tiên của mảng.
- **Sliding Window Invariant:** Sau mỗi bước thu hẹp $l$, cửa sổ $[l, r]$ luôn ở trạng thái hợp lệ (hoặc là cửa sổ nhỏ nhất kết thúc tại $r$ thỏa điều kiện).

## 6. Mã giả minh họa (Original Pseudocode / Example)
```text
// Xây dựng Prefix Sum và truy vấn tổng đoạn [l, r] (0-indexed):
P = array of size (n + 1) initialized to 0
for i from 0 to n - 1:
    P[i + 1] = P[i] + A[i]

function range_sum(P, l, r):
    return P[r + 1] - P[l]
```

## 7. Độ phức tạp Thời gian & Không gian (Time & Space Complexity)
- Truy cập theo chỉ số: Time $O(1)$, Space $O(1)$.
- Chèn/xóa tại giữa mảng: Time $O(n)$ do dịch chuyển phần tử.
- Prefix Sum: Tiền xử lý Time $O(n)$, Space $O(n)$; mỗi truy vấn $O(1)$.
- Two Pointers / Sliding Window (với con trỏ tiến đơn điệu và cập nhật trạng thái $O(1)$ mỗi bước): Time $O(n)$, Auxiliary Space $O(1)$ đến $O(k)$. Nếu cập nhật cửa sổ tốn $O(\log n)$ (ví dụ dùng BST/heap), độ phức tạp là $O(n \log n)$.

## 8. Trường hợp biên (Edge Cases)
- Mảng rỗng ($n = 0$), mảng 1 phần tử, tất cả phần tử âm hoặc tất cả phần tử bằng nhau.
- Tràn số nguyên 32-bit trong C++ khi cộng dồn tổng mảng (`int` → cần `long long`).
- Lỗi vượt biên chỉ số `IndexError` / out-of-bounds tại $i = 0$ và $i = n - 1$.

## 9. Lỗi thường gặp (Common Mistakes)
- Cắt lát mảng `arr[l:r]` trong Python lặp đi lặp lại trong vòng lặp gây chi phí $O(n^2)$ vì tạo bản sao mới.
- Dùng Sliding Window trực tiếp trên mảng có số âm khi tìm đoạn con có tổng bằng $K$.
- Nhầm lẫn Subarray (liên tiếp) và Subsequence (không liên tiếp).

## 10. Nguồn gốc & Ghi chú bản quyền (Source / Provenance Notes)
- **Origin:** Tài liệu giáo trình nguyên tác do nhóm dự án DSA-Document-Assistant biên soạn mới cho System DSA Knowledge Base MVP.
- **License / Usage Status:** `PENDING_PO_REVIEW`.
