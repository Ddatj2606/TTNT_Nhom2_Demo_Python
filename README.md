# TTNT Nhóm 2 – 75DCTT26 | Demo Python Localhost (MOA & SLC)

Ứng dụng web chạy **cục bộ bằng Python (Flask)** tại `http://127.0.0.1:5000` cho hai thuật toán tối ưu hóa:
- **Mayfly Optimization Algorithm (MOA)**
- **Soccer League Competition Algorithm (SLC)**

## Cách chạy (chỉ 1 bước)
1. Nhấn đúp vào tệp **`run_demo.bat`**.
2. Nếu máy đã có sẵn `Flask` hoặc `.venv`, trình duyệt sẽ tự mở ngay.
3. Nếu máy mới chưa có `Flask`, script sẽ tự tạo môi trường ảo `.venv` riêng trong thư mục này và cài `Flask` (cần Internet cho lần đầu tiên), sau đó tự động mở trình duyệt tại `http://127.0.0.1:5000`.

> Yêu cầu: Máy đã cài **Python 3.8+** (tải tại `https://www.python.org/downloads/` và nhớ tích **Add Python to PATH**).

## Cấu trúc thư mục
- `run_demo.bat` — Tệp khởi động nhanh (Windows)
- `requirements.txt` — Thư viện cần thiết (`flask>=3.0.0`)
- `webapp/` — Mã nguồn server Flask, giao diện và biểu đồ offline
- `output/` — Mã nguồn Python thuần (`run_mayfly_test.py`, `run_slc_test.py`), 2 báo cáo PDF/DOCX và 2 bộ slide PPTX
- `data/` — Dữ liệu CSV kết quả đối chứng gốc dùng cho tab đối chiếu trong ứng dụng

## Dừng server
Nhấn `Ctrl + C` trong cửa sổ đen (hoặc đóng cửa sổ).
