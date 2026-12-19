# Mô phỏng sơ tán khán đài

Nhập kích thước khán đài, chọn cửa bị chặn và số người. Hệ thống mô phỏng từng người bằng JuPedSim, so sánh các phương án và xuất phiếu phân luồng (khu nào đi cửa nào).

Đặt dự án ở đường dẫn ngắn (ví dụ `C:\Users\<tên>\stadium-evac`). Đường dẫn quá dài làm JuPedSim không nạp được trên Windows.

## Chạy
Cần `uv` và Node.js. Mở hai cửa sổ lệnh.

Trong `backend`:

    uv sync
    uv run uvicorn api.main:app --port 8000

Trong `frontend`:

    npm install
    npm run dev

Mở http://localhost:5173. Kết quả lưu ở `backend/data`.

| Biến môi trường | Mặc định | Ý nghĩa |
|---|---|---|
| `EVAC_WORKERS` | 2 | Số lượt mô phỏng chạy cùng lúc |
| `EVAC_DATA` | `backend/data` | Nơi lưu kết quả |
| `DATABASE_URL` | SQLite trong `EVAC_DATA` | Địa chỉ PostgreSQL khi deploy |

## Kiểm tra
Trong `backend`:

    uv run pytest
    uv run python validate.py

`validate.py` so với thí nghiệm thật 300 người (185 giây). Chạy lại mỗi khi đổi thông số trong `evac/simulate.py`.

## Cấu trúc
- `backend/evac/stand.py`: dựng mặt bằng từ kích thước.
- `backend/evac/zones.py`: chia khu, đề xuất phiếu phân luồng.
- `backend/evac/simulate.py`: chạy JuPedSim.
- `backend/evac/viewer.py`: phân tích bằng PedPy, trang xem thử cũ.
- `backend/api`: API, hàng đợi và lưu kết quả. Cơ sở dữ liệu tự nâng cấp khi API khởi động (`api/migrations`).
- `frontend/src`: giao diện.

Kiến trúc đích và lộ trình: [docs/kien-truc.md](docs/kien-truc.md).

## Giới hạn
- Khán đài là giả định; thông số mới hiệu chỉnh theo một thí nghiệm.
- Bước thời gian phải giữ 0,05 giây. Ở 0,1 giây có người bị đẩy ra ngoài mặt bằng và mô phỏng dừng.
- Thời gian tính tăng theo số người và số hàng ghế, vì JuPedSim chậm khi mặt bằng có nhiều mép.
- Hàng đợi hiện nằm trong tiến trình API: tắt API thì các lượt đang chạy bị báo lỗi và phải chạy lại. `docker-compose.yml` có sẵn Redis và PostgreSQL cho bản deploy, hiện chưa dùng tới.
