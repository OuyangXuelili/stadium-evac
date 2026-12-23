# Chạy code cần máy gì

**Ý chính:** một máy tính xách tay 4 nhân, RAM 16 GB là đủ cho một khán đài. Không cần GPU. RAM 8 GB vẫn chạy được nhưng chỉ nên để 2 lượt kín ghế cùng lúc.

## 1. Cần cài gì

| Phần | Bản đang dùng | Ghi chú |
|---|---|---|
| Hệ điều hành | Windows 11 | Đường dẫn thư mục phải ngắn, dài quá thì JuPedSim không nạp được |
| Python | 3.12 | Cài thư viện bằng `uv`, chiếm 381 MB |
| Node.js | 24 | Chỉ để chạy và đóng gói trang web |
| Trình duyệt | Chrome hoặc Edge có WebGL | Bản 3D dùng đồ họa có sẵn trong CPU |

Bấm đúp `run.cmd` ở thư mục gốc: file này cài thư viện còn thiếu, mở máy chủ và mở trang http://localhost:5174.

## 2. Đo trên máy của nhóm

Máy: Intel i7-1165G7, 4 nhân 8 luồng, RAM 8 GB, đồ họa Iris Xe. Chạy 2 lượt cùng lúc. Mỗi lượt là một tiến trình và chỉ dùng một nhân.

<!--BANGMAY-->
| Người | Thời gian CPU | Thời gian chờ | RAM một lượt | Đĩa tạm | Đĩa giữ lại | Số lượt đo |
|---|---|---|---|---|---|---|
| 60 | 5 giây | 5 giây | 194 MB | 1 MB | 0,0 MB | 1 |
| 153 | 12 giây | 12 giây | 217 MB | 4 MB | 0,1 MB | 40 |
| 364 | 43 giây | 43 giây | 289 MB | 12 MB | 0,3 MB | 2 |
| 727 | 188 giây | 194 giây | 346 MB | 17 MB | 0,4 MB | 2 |
| 1.090 | 435 giây | 443 giây | 575 MB | 36 MB | 1,0 MB | 2 |
| 1.454 | 741 giây | 752 giây | 878 MB | 60 MB | 1,7 MB | 1 |
<!--/BANGMAY-->

- **CPU quyết định tốc độ.** Thời gian CPU là phần xử lý thực tế; thời gian chờ dài hơn vì máy chạy việc khác và Windows hạ xung nhịp. Để chế độ nguồn Best performance trước khi chạy kín ghế.
- **RAM một lượt** là mức cao nhất Windows ghi nhận cho tiến trình. Cộng thêm khoảng 1 GB cho máy chủ, trang web và trình duyệt.
- **Đĩa:** quỹ đạo gốc bị xóa ngay sau khi phân tích. Chỉ giữ bản nén để xem lại.
- **GPU không dùng** trong mô phỏng. Khi làm AI đếm người từ video thì cần đo lại.

## 3. Một kịch bản mất bao lâu

Thời gian = số lượt × thời gian một lượt ÷ số lượt chạy cùng lúc.

<!--THOIGIAN-->
| Kịch bản | Số lượt | Máy của nhóm, 2 lượt cùng lúc |
|---|---|---|
| 153 người, một cách đi | 13 | khoảng 1 phút |
| Kín ghế, một cách đi | 10 | khoảng 68 phút |
| Kín ghế, hai cách đi | 20 | khoảng 2,3 giờ |
| Kín ghế, một cách đi, sát mốc | 65 | khoảng 7,3 giờ |
<!--/THOIGIAN-->

| Máy | Số lượt kín ghế cùng lúc | Nhận xét |
|---|---|---|
| 4 nhân, RAM 8 GB | 2 | Máy của nhóm, đã đo |
| 4 nhân, RAM 16 GB | 3 | Đề xuất tối thiểu, chưa đo |
| 8 nhân, RAM 16 GB | 7 | Đề xuất khi phải chạy nhiều kịch bản, chưa đo |

Số lượt cùng lúc tự tính theo số nhân máy. Muốn đổi thì đặt biến `EVAC_WORKERS` trước khi mở máy chủ, ví dụ `2` cho máy 8 GB.
