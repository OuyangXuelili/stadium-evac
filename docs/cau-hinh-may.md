# Cấu hình máy

**Ý chính:** mô phỏng chạy bằng CPU, không cần GPU. Một khán đài nên dùng máy 8 nhân, RAM 32 GB. Cả sân 60.000 chỗ nên dùng máy chủ 32 nhân, RAM 64 GB.

## 1. Cấu hình cần có

| Mức | CPU | RAM | GPU | Số lượt chạy cùng lúc |
|---|---|---|---|---|
| Tối thiểu | 4 nhân thật | 16 GB | Không cần | 3 |
| Nên dùng cho một khán đài | 8 nhân thật | 32 GB | Không cần | 7 |
| Nhanh nhất cho một khán đài | 16 nhân thật | 32 GB | Không cần | 15 |
| Cả sân | 32 nhân thật | 64 GB | Không cần | 31 |
| Cả sân, cần nhanh | 64 nhân thật | 128 GB | Không cần | 63 |

- **CPU:** mỗi lượt dùng một nhân, chừa một nhân cho máy chủ. Đếm nhân thật, không đếm luồng. Nên chọn CPU có xung nhịp cao.
- **RAM:** tính 1,5 GB cho mỗi lượt, cộng 5 GB cho hệ điều hành, cơ sở dữ liệu và trang web. Số đo cao nhất là 1,25 GB, ở bước phân tích sau khi chạy xong.
- **GPU:** JuPedSim tính trên CPU nên thêm GPU không nhanh hơn. Xem 3D chỉ cần đồ họa có sẵn trong CPU. Phần AI đếm người từ video chưa đo nên chưa ghi cấu hình.
- **Ổ đĩa:** SSD, còn trống 20 GB. Mỗi lượt cần khoảng 0,1 GB đĩa tạm, giữ lại khoảng 2 MB.

## 2. Mất bao lâu

**Số trong mục này và mục 3 đo trên lõi cũ và mặt bằng cũ 3.621 ghế, chưa đo lại trên mặt bằng 3.717 ghế.** Bảng tính theo cách chạy riêng từng khu. Chạy chung cả khán đài trong một lượt thì lâu hơn nhiều.

Mỗi khu chạy 10 lượt, kín ghế, mở hết lối. Đây là số ước tính từ thời gian một lượt đã đo, chưa chạy thử trên các máy này.

| Máy | Một khu, 1.454 người | Một khán đài tầng 1, 3 khu, 3.621 người | Cả sân, 60.000 người |
|---|---|---|---|
| 4 nhân, 16 GB | 49 phút | 1,6 giờ | 29 giờ |
| 8 nhân, 32 GB | 25 phút | 45 phút | 12 giờ |
| 16 nhân, 32 GB | 12 phút | 23 phút | 5,7 giờ |
| 32 nhân, 64 GB | 12 phút | 12 phút | 2,9 giờ |
| 64 nhân, 128 GB | 12 phút | 12 phút | 86 phút |

- **Một lượt không nhanh hơn khi thêm nhân.** Một khu 1.454 người mất khoảng 12 phút một lượt. Thêm nhân chỉ giúp chạy nhiều lượt cùng lúc. Muốn một lượt nhanh hơn thì cần CPU có nhân mạnh hơn.
- **Chặn một lối thì lâu hơn**, tới khoảng 2,5 lần một lượt mở hết lối.
- **Kết quả sát mốc thì phải thêm lượt**, có trường hợp cần 65 lượt thay vì 10.

### Cách tính cho cả sân

- Chia sân thành 42 khu, mỗi khu khoảng 1.454 người và có lối ra riêng. Mỗi khu là một lượt mô phỏng riêng, tổng cộng 420 lượt.
- Cách chia này là giả định. Nó chưa tính người từ nhiều khu dồn vào chung một hành lang hay cầu thang.
- Hiện mới dựng 3 khu của một khán đài. Chưa chạy cả sân, và phần mềm đang giới hạn 5.000 người một lượt.
- Máy 64 nhân cần thử trước, vì chương trình chưa chạy trên máy lớn như vậy.

## 3. Số đo làm căn cứ

Đo trên CPU Intel i7-1165G7, chạy 2 lượt cùng lúc. Bảng dưới đo bằng bản lõi trước.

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

Lõi cũ `e7485201e00f`, kín ghế, mở hết lối, trung vị 10 lượt:

| Người | Thời gian một lượt |
|---|---|
| 951 | 301 giây |
| 1.216 | 684 giây |
| 1.454 | 739 giây |

Số người tăng gấp đôi thì thời gian tăng khoảng 4 đến 5 lần, nên chia sân thành từng khu nhanh hơn chạy cả sân trong một lượt.

## 4. Cần cài gì

| Phần | Bản đang dùng | Ghi chú |
|---|---|---|
| Hệ điều hành | Windows 11 | Đường dẫn thư mục phải ngắn, dài quá thì JuPedSim không nạp được |
| Python | 3.12 | Cài thư viện bằng `uv`, chiếm 381 MB |
| Node.js | 24 | Chỉ để chạy và đóng gói trang web |
| Trình duyệt | Chrome hoặc Edge có WebGL | Bản 3D dùng đồ họa có sẵn trong CPU |

Bấm đúp `run.cmd` ở thư mục gốc: file này cài thư viện còn thiếu, mở máy chủ và mở trang http://localhost:5174.

Số lượt cùng lúc tự tính theo số nhân và RAM của máy. Muốn đổi thì đặt biến `EVAC_WORKERS` trước khi mở `run.cmd`.
