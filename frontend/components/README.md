# Thành phần giao diện dùng lại — A2

Thư mục dự kiến đặt các widget/component UI dùng lại giữa nhiều màn hình Streamlit.

## Hiện trạng

- Thành phần hiển thị nguồn minh chứng và cảnh báo chế độ `extractive` (`show_study_metadata`) hiện được định nghĩa trong `frontend/screens/chat_ui.py` và được `frontend/screens/quiz_ui.py` tái sử dụng trực tiếp.
- Chưa tách file riêng vào `frontend/components/`.
