# Data flow

Đường đi của dữ liệu từ lúc người dùng nhập khán đài đến lúc nhận phiếu phân luồng. Phần chưa xong được ghi ở cuối.

![Data flow](hinh/data-flow.png)

Sơ đồ các thành phần của hệ thống nằm ở [so-do-khoi.md](so-do-khoi.md).

## Đối chiếu với code

| Bước | Dữ liệu vào | Dữ liệu ra | Code |
|---|---|---|---|
| 1 | Kích thước, hoặc file `.dxf` và tên layer | Vùng đi được, tọa độ ghế, cửa | [`stand.py`](../backend/evac/stand.py); phần đọc `.dxf` đang làm |
| 2 | Mặt bằng, cửa bị chặn, số khán giả | Phiếu: khu ghế nào đi cửa nào | [`zones.py`](../backend/evac/zones.py) |
| 3 | Mặt bằng, phiếu, seed | Quỹ đạo từng người (`.sqlite`, file tạm) | [`simulate.py`](../backend/evac/simulate.py) |
| 4 | Quỹ đạo | Thời gian thoát, mật độ cao nhất, thời gian chờ | [`viewer.py`](../backend/evac/viewer.py) |
| 5 | Số liệu các lượt, vị trí từng người | Bảng so sánh, bản đồ chỗ ùn, phiếu, `.csv` | [`Compare.tsx`](../frontend/src/Compare.tsx) |

| Nơi lưu | Nội dung | Chỗ lưu |
|---|---|---|
| Khán đài | Mặt bằng theo từng phiên bản | Cơ sở dữ liệu |
| Phương án | Đầu vào của phương án, kèm mặt bằng và phiếu | Cơ sở dữ liệu |
| Kết quả | Số liệu từng lượt; vị trí từng người | Cơ sở dữ liệu; file `.frames.json.gz` |

## Chưa xong

- Đọc bản vẽ `.dxf`, bản đồ chỗ ùn và xuất `.csv` đã chạy trên máy phát triển, chưa có trên nhánh `main`.
- AI agent (tuần 5) sẽ nối vào bước 2 để chuyển câu hỏi thành cửa bị chặn và số khán giả. Số liệu vẫn lấy từ bước 3 và 4.
