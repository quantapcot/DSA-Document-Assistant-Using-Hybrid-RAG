# Sắp xếp & Xử lý Đoạn (Sorting & Interval Patterns)

- **Document ID:** `sys_dsa_05`
- **Topic ID:** `sorting`
- **Version:** `1.1.0-draft`
- **Review Status:** `DRAFT — PENDING ACADEMIC AND RIGHTS REVIEW`

## 1. Mục tiêu học tập (Learning Objectives)
- So sánh các thuật toán sắp xếp dựa trên so sánh (Merge Sort, Quick Sort, Heap Sort, Timsort) về độ phức tạp thời gian, bộ nhớ và tính ổn định (stability).
- Hiểu chặn dưới $\Omega(n \log n)$ của thuật toán sắp xếp dựa trên so sánh trong trường hợp xấu nhất tổng quát.
- Áp dụng sắp xếp làm bước tiền xử lý cho bài toán đoạn (intervals) và quét tuyến tính (sweep-line).

## 2. Định nghĩa (Definitions)
- **Stable Sort (Sắp xếp ổn định):** Giữ nguyên thứ tự tương đối ban đầu của các phần tử có khóa bằng nhau (ví dụ Merge Sort, Timsort).
- **In-place Sort:** Theo nghĩa nghiêm ngặt, chỉ dùng $O(1)$ bộ nhớ phụ ngoài mảng đầu vào (như Heap Sort). Cần phân biệt với thuật toán không cấp phát mảng phụ $O(n)$ nhưng vẫn dùng không gian ngăn xếp đệ quy $O(\log n)$ đến $O(n)$ (như Quick Sort).
- **Interval (Đoạn):** Cặp $[s, e]$ với $s \le e$; hai đoạn $[s_1, e_1]$ và $[s_2, e_2]$ (với $s_1 \le s_2$) giao nhau khi và chỉ khi $s_2 \le e_1$.

## 3. Nguyên lý thuật toán (Algorithm Principles)
- **Merge Sort:** Chia đôi mảng, sắp xếp đệ quy từng nửa rồi trộn tuyến tính hai mảng đã sắp xếp trong $O(n)$ → luôn đạt $O(n \log n)$.
- **Quick Sort:** Chọn pivot và phân hoạch (partition) mảng thành phần nhỏ hơn/lớn hơn pivot; trung bình $O(n \log n)$, xấu nhất $O(n^2)$ nếu chọn pivot kém.
- **Tiền xử lý đoạn bằng sắp xếp:** Sắp xếp các đoạn theo điểm đầu tăng dần (và điểm cuối nếu cần) giúp mọi đoạn có khả năng giao nhau nằm liền kề nhau khi duyệt một lượt $O(n)$.

## 4. Điều kiện áp dụng (Applicability Conditions)
- Dùng sắp xếp chuẩn thư viện (`sort`/`sorted` trong Python thường dùng Timsort; `std::sort` trong C++ thường được cài đặt bằng Introsort — lưu ý chuẩn C++ chỉ quy định độ phức tạp worst-case $O(N \log N)$ từ C++11 chứ không bắt buộc một thuật toán cụ thể) trừ khi bài toán yêu cầu tự cài đặt thuật toán riêng.
- Chặn dưới $\Omega(n \log n)$ trong mô hình cây quyết định áp dụng cho **worst-case (và average-case) tổng quát** trên mọi hoán vị; các đầu vào có cấu trúc gần như đã sắp xếp có thể đạt $O(n)$ (ví dụ Timsort).
- Khi cần giữ thứ tự gốc với khóa bằng nhau trong C++, dùng `std::stable_sort`.

## 5. Bất biến (Invariants)
- **Merge Invariant:** Mảng kết quả tạm luôn được sắp xếp và chứa chính xác các phần tử nhỏ nhất đã lấy từ hai nửa.
- **Sorted Interval Sweep Invariant:** Khi duyệt các đoạn đã sắp xếp theo điểm đầu $s_i$, tập đoạn đã gộp hiện tại luôn đôi một rời nhau và được sắp xếp tăng dần; đoạn mới chỉ cần so sánh với đoạn cuối cùng trong tập kết quả.

## 6. Mã giả minh họa (Original Pseudocode / Example)
```text
// Trộn hai mảng đã sắp xếp L và R thành một mảng sắp xếp:
i = 0, j = 0, out = []
while i < len(L) and j < len(R):
    if L[i] <= R[j]:
        out.append(L[i]); i = i + 1
    else:
        out.append(R[j]); j = j + 1
append remaining elements of L[i..] and R[j..] to out
return out
```

## 7. Độ phức tạp Thời gian & Không gian (Time & Space Complexity)
- **Merge Sort:** Time $O(n \log n)$ mọi trường hợp; Auxiliary Space $O(n)$.
- **Quick Sort:** Average Time $O(n \log n)$, Worst-case $O(n^2)$; Space $O(\log n)$ đến $O(n)$.
- **Heap Sort:** Time $O(n \log n)$ mọi trường hợp; Auxiliary Space $O(1)$; không ổn định.
- **Sắp xếp + duyệt đoạn:** Time $O(n \log n)$ (do bước sắp xếp chi phối), Auxiliary Space $O(\log n)$ đến $O(n)$.

## 8. Trường hợp biên (Edge Cases)
- Danh sách rỗng hoặc chỉ có 1 phần tử/1 đoạn.
- Các đoạn lồng nhau hoàn toàn (ví dụ $[1, 10]$ và $[2, 5]$ — điểm cuối sau gộp là $\max(e_1, e_2)$, không phải $e_2$).
- Các đoạn chạm biên $[1, 4]$ và $[4, 5]$ (cần kiểm tra định nghĩa đề bài xem chạm biên có tính giao nhau hay không).

## 9. Lỗi thường gặp (Common Mistakes)
- Trong gộp đoạn, gán nhầm `end = next_end` thay vì `end = max(end, next_end)`, làm mất phần đuôi khi đoạn sau nằm lọt trong đoạn trước.
- Viết hàm so sánh (comparator) trong C++ không thỏa strict weak ordering (ví dụ dùng `<=` thay vì `<`), gây Undefined Behavior trong `std::sort`.

## 10. Nguồn gốc & Ghi chú bản quyền (Source / Provenance Notes)
- **Origin:** Tài liệu giáo trình nguyên tác do nhóm dự án DSA-Document-Assistant biên soạn mới cho System DSA Knowledge Base MVP.
- **License / Usage Status:** `PENDING_PO_REVIEW`.
