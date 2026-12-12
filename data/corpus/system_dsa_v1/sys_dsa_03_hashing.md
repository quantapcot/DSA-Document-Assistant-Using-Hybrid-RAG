# Bảng băm (Hashing & Hash Tables)

- **Document ID:** `sys_dsa_03`
- **Topic ID:** `hash-table`
- **Version:** `1.1.0-draft`
- **Review Status:** `DRAFT — PENDING ACADEMIC AND RIGHTS REVIEW`

## 1. Mục tiêu học tập (Learning Objectives)
- Hiểu cơ chế ánh xạ khóa sang chỉ số bucket thông qua hàm băm (hash function).
- Phân biệt độ phức tạp trung bình $O(1)$ và trường hợp xấu nhất $O(n)$ khi xảy ra đụng độ (hash collision).
- Sử dụng Hash Table (`dict`/`set` trong Python, `std::unordered_map`/`std::unordered_set` trong C++) để tối ưu tra cứu phần bù, đếm tần suất và khử trùng lặp.

## 2. Định nghĩa (Definitions)
- **Hash Function $h(k)$:** Hàm ánh xạ khóa $k$ sang chỉ số trong bảng kích thước $m$.
- **Collision (Đụng độ):** Hai khóa khác nhau $k_1 \ne k_2$ có cùng giá trị băm $h(k_1) = h(k_2)$.
- **Load Factor $\alpha = n / m$:** Tỷ số giữa số phần tử hiện có $n$ và số bucket $m$.
- **Separate Chaining:** Mỗi bucket lưu một danh sách liên kết (hoặc mảng động) các cặp khóa-giá trị.
- **Open Addressing:** Lưu trực tiếp trong mảng bảng băm, dò vị trí trống theo linear/quadratic probing hoặc double hashing.

## 3. Nguyên lý thuật toán (Algorithm Principles)
- Thay vì duyệt lại toàn bộ phần tử đã thấy ($O(n)$ mỗi bước → tổng $O(n^2)$), lưu trạng thái các phần tử đã duyệt vào Hash Table để kiểm tra tồn tại hoặc lấy chỉ số trong thời gian trung bình $O(1)$.
- Khi load factor vượt ngưỡng (thường $\approx 0.7$), bảng thực hiện **rehashing** (cấp phát bảng lớn hơn và băm lại), giữ chi phí amortized $O(1)$.

## 4. Điều kiện áp dụng (Applicability Conditions)
- Khóa phải **hashable** và **bất biến** trong suốt thời gian tồn tại trong bảng (ví dụ `int`, `str` trong Python; `tuple` chỉ hashable khi **mọi phần tử bên trong nó cũng hashable đệ quy**, ví dụ `([1, 2], 3)` là `tuple` nhưng không hashable; không dùng `list` làm khóa).
- Bài toán không yêu cầu duy trì thứ tự sắp xếp theo giá trị khóa (nếu cần truy vấn thứ tự/cận trên-dưới, dùng Balanced BST như `std::map`).

## 5. Bất biến (Invariants)
- Mọi khóa đang lưu trong bảng đều truy cập được thông qua cùng hàm băm $h(k)$ và phép so sánh bằng `==` đã dùng khi chèn.
- Trong mô hình duyệt một lượt (one-pass lookup), tại chỉ số $i$, bảng băm chỉ chứa các phần tử ở vị trí $< i$, giúp tránh ghép một phần tử với chính nó.

## 6. Mã giả minh họa (Original Pseudocode / Example)
```text
// Đếm tần suất xuất hiện của từng giá trị trong mảng A:
freq = empty hash map
for x in A:
    if x in freq:
        freq[x] = freq[x] + 1
    else:
        freq[x] = 1
return freq
```

## 7. Độ phức tạp Thời gian & Không gian (Time & Space Complexity)
- Tra cứu, chèn, xóa: **Expected / Amortized Time $O(1)$** dưới giả định hàm băm phân bố đều (Simple Uniform Hashing Assumption) và load factor $\alpha = n/m$ được giữ bị chặn bởi ngưỡng nhỏ thông qua rehashing; **Worst-case Time $O(n)$** nếu xảy ra đụng độ dồn vào một bucket.
- Space Complexity: $O(n)$ theo số khóa duy nhất lưu trong bảng.

## 8. Trường hợp biên (Edge Cases)
- Dữ liệu chứa nhiều khóa trùng lặp (cần xác định rõ lưu giá trị đầu tiên, giá trị cuối cùng hay danh sách chỉ số).
- Trong C++, `std::unordered_map` với hàm băm mặc định có thể bị suy biến $O(n^2)$ trên input đối kháng (anti-hash tests). Lưu ý: `reserve()` chỉ cấp phát trước số bucket để giảm chi phí rehashing, **không** bảo đảm chống collision; ngay cả custom hash cũng **không** bảo đảm worst-case $O(1)$ tuyệt đối về mặt lý thuyết (dù randomized hash giúp giảm rủi ro anti-hash trong thực tế).

## 9. Lỗi thường gặp (Common Mistakes)
- Tự chèn phần tử hiện tại vào bảng trước khi kiểm tra điều kiện cần tìm, dẫn đến ghép nhầm phần tử với chính nó.
- Giả định Hash Table luôn chạy $O(1)$ tuyệt đối trong mọi trường hợp xấu nhất.
- Thay đổi khóa sau khi đã đưa vào bảng băm.

## 10. Nguồn gốc & Ghi chú bản quyền (Source / Provenance Notes)
- **Origin:** Tài liệu giáo trình nguyên tác do nhóm dự án DSA-Document-Assistant biên soạn mới cho System DSA Knowledge Base MVP.
- **License / Usage Status:** `PENDING_PO_REVIEW`.
