# Data flow

Đường đi của dữ liệu từ lúc người dùng nhập sân đến lúc nhận phiếu phân luồng. Ô nét đứt là phần chưa làm.

![Data flow](hinh/data-flow.png)

Sơ đồ các thành phần của hệ thống nằm ở [so-do-khoi.md](so-do-khoi.md).

## Đối chiếu với code

| Bước | Dữ liệu vào | Dữ liệu ra | Code |
|---|---|---|---|
| 1 | Kích thước từng khán đài, hoặc file `.dxf` và tên layer | Vùng đi được, tọa độ ghế, cửa | [`stand.py`](../backend/evac/stand.py), [`drawing.py`](../backend/evac/drawing.py) |
| 2 | Mặt bằng, cửa bị chặn, số khán giả | Phiếu: khu ghế nào đi cửa nào | [`zones.py`](../backend/evac/zones.py) |
| 3 | Chỗ cháy, tốc độ khói lan | Vùng khói theo thời gian, cửa phải đóng | Chưa làm |
| 4 | Mặt bằng, phiếu, vùng khói, seed | Quỹ đạo từng người (`.sqlite`, file tạm) | [`simulate.py`](../backend/evac/simulate.py), chưa có khói |
| 5 | Quỹ đạo | Thời gian thoát, mật độ cao nhất, thời gian chờ | [`viewer.py`](../backend/evac/viewer.py) |
| 6 | Số liệu của 4 khán đài | Kết quả cả sân, bảng so các cửa bị chặn | Chưa làm |
| 7 | Số liệu các lượt, vị trí từng người | Bảng so sánh, bản đồ chỗ ùn, phiếu, `.csv` | [`Compare.tsx`](../frontend/src/Compare.tsx) |

Mỗi khán đài có cửa riêng nên được mô phỏng riêng, rồi gộp ở bước 6. Cách này không đúng khi các khán đài dùng chung hành lang. Nếu không có cháy thì bỏ qua bước 3.

| Nơi lưu | Nội dung | Chỗ lưu |
|---|---|---|
| Khán đài | Mặt bằng theo từng phiên bản | Cơ sở dữ liệu |
| Phương án | Đầu vào của phương án, kèm mặt bằng và phiếu | Cơ sở dữ liệu |
| Kết quả | Số liệu từng lượt; vị trí từng người | Cơ sở dữ liệu; file `.frames.json.gz` |

## Chưa xong

- Đọc `.dxf` mới nhận khán đài thẳng, một tầng, và mới thử với bản vẽ mẫu tự vẽ ([`khan-dai-mau.dxf`](../frontend/public/khan-dai-mau.dxf)). Chưa có bản vẽ sân thật.
- Mới chạy từng khán đài. Phần gộp cả sân và so các cửa bị chặn chưa làm.
- Người đi chậm chưa có trong mô phỏng. Tốc độ đi sẽ lấy theo [số liệu của NIST](https://www.nist.gov/publications/stair-evacuation-older-adults-and-people-mobility-impairments): trung bình 0,11 đến 0,29 m/s trên cầu thang, đo ở người già và người khó đi lại.
- Vùng khói chỉ là khói lan dần từ chỗ cháy, không tính lửa cháy lan. Mức đi chậm trong khói lấy theo [nghiên cứu của Đại học Lund](https://lup.lub.lu.se/record/4249321). Tốc độ khói lan do người dùng nhập.
- AI agent đổi câu hỏi thành tình huống ở bước 2. Số liệu vẫn lấy từ mô phỏng.
