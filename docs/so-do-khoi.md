# Sơ đồ khối hệ thống

![Sơ đồ khối](hinh/so-do-khoi.png)

Ô nét đứt là phần chưa làm.

| Khối | Nhận vào | Trả ra | Code |
|---|---|---|---|
| Web | Thao tác của người dùng | Yêu cầu gửi tới API; bảng kết quả và phiếu | [`frontend/src`](../frontend/src) |
| API | Kích thước khán đài, cửa bị chặn, số khán giả | Lượt chạy; số liệu các lượt | [`main.py`](../backend/api/main.py) |
| Mô phỏng | Khán đài, phiếu, seed | Thời gian thoát, mật độ, vị trí từng người | [`jobs.py`](../backend/api/jobs.py), [`simulate.py`](../backend/evac/simulate.py), [`viewer.py`](../backend/evac/viewer.py) |
| Cơ sở dữ liệu | Phương án, số liệu từng lượt | Dữ liệu cho API | [`db.py`](../backend/api/db.py) |
| File kết quả | Vị trí từng người theo thời gian | Dữ liệu để xem lại lượt chạy | [`jobs.py`](../backend/api/jobs.py) |
| AI agent | Câu hỏi của người dùng, số liệu từ API | Tình huống cần mô phỏng, câu trả lời | Chưa làm, dùng Claude Haiku 5.5 |

Mô phỏng chạy ở tiến trình riêng nên web vẫn dùng được trong lúc chờ. Mỗi khán đài là một lượt chạy riêng. Đường đi của dữ liệu nằm ở [data-flow.md](data-flow.md).
