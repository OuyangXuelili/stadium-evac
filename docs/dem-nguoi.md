# Đếm số người trên khán đài

**Ý chính:** số người lấy từ vé và camera. Người dùng không tự gõ số.

| Nguồn | Cho biết | Không cho biết |
|---|---|---|
| Vé đã bán | Ghế nào, loại vé nào | Người mua có đến không |
| Quét vé ở cổng | Ai đã vào sân, lúc nào | Đang ngồi ghế hay ở ngoài hành lang |
| Camera ở cửa hầm | Bao nhiêu người đang ở trên khán đài | Ai ngồi ghế nào |

Không nguồn nào đủ một mình, nên phải ghép: **camera cho số lượng, vé cho vị trí và nhóm khán giả**.

## Cách chốt số người

1. Đếm vé của khán đài đã được quét ở cổng.
2. Lấy số người vào trừ số người ra ở mọi cửa hầm của khán đài.
3. So hai số:

| Kết quả so | Hệ thống làm |
|---|---|
| Lệch không quá 5% | Dùng số camera, chọn ghế trong các vé đã quét. Luôn giữ người đã đăng ký hỗ trợ |
| Camera ít hơn quá 5% | Báo: có thể khách còn ở hành lang, hoặc camera đếm sót |
| Camera nhiều hơn quá 5% | Báo: có thể ngồi sai khán đài, hoặc camera đếm trùng |
| Mất camera | Dùng số vé đã quét, ghi rõ trên kết quả |

Khi có cảnh báo, người phụ trách chọn dùng nguồn nào và ghi lý do. Họ vẫn không gõ số khác vào. Ngưỡng 5% là đề xuất, cần anh duyệt.

**Lập phương án trước trận** thì chưa có ai vào sân, nên dùng số vé đã bán và tính cho trường hợp kín ghế.

**Nhóm khán giả** lấy theo loại vé và đăng ký hỗ trợ, xem [doi-tuong.md](doi-tuong.md). Sân không bán vé theo tuổi thì dùng tỷ lệ 53% người lớn, 29% người trẻ, 12% người già, 6% trẻ em ở [đối tượng](doi-tuong.md#chia-số-người-cho-6-nhóm) và ghi rõ là số của một sân ở Canada.

## Quét mặt

Quét mặt ở cổng chỉ để xác nhận đúng người cầm vé. Để đếm người thì chỉ cần **mã vé, cổng và giờ quét**. Hệ thống này không nhận và không lưu ảnh khuôn mặt, vì đó là dữ liệu cá nhân nhạy cảm.

## Giả lập khi chưa có sân thực tế

| Thiết bị | Bản giả lập | Các cột |
|---|---|---|
| Hệ thống vé | `tickets.csv`, sinh theo mặt bằng | mã vé, khu, hàng, ghế, loại vé, cần hỗ trợ gì, mã vé người đi kèm |
| Máy quét ở cổng | `gate.csv`, có vé không đến | mã vé, cổng, giờ |
| Camera cửa hầm | Video HERMES | giờ, cửa hầm, số vào, số ra |

Video HERMES chỉ quay cảnh khán giả đi ra ở một cửa hầm, dùng để thử độ chính xác khi đếm. Số người của cả khán đài thì phải giả lập thêm `camera.csv` cùng định dạng.

## Khán đài này cần bao nhiêu camera

**Khu A cần 6 camera**, tính trên mặt bằng cũ 1.454 ghế: 3 camera đếm treo trong 3 hầm và 3 camera bao quát nhìn lên khu ghế. Vị trí, độ cao và cách tính nằm ở [nghiem-thu.md](nghiem-thu.md#3-camera).

Khi chưa có camera thực tế, web tạo số đếm từ lượt mô phỏng, cho sót 1% số người. Có thể phát trực tiếp các số này vào web như camera thực tế bằng `scripts/send_cameras.py`. Web so với mô phỏng ở cùng giây và báo lối nào chậm hơn.

## Nghiệm thu

| Kiểm tra | Input | Đạt khi |
|---|---|---|
| Đếm từ video | Video tu21 đến tu25 | Lệch không quá 5% so với đếm tay |
| Ghép vé với camera | 3 file `.csv` có sẵn đáp án | Ra đúng số người, đúng khu |
| Báo lệch | File cố ý sai 10% | Có cảnh báo, không tự chạy tiếp |
| Mất camera | Bỏ `camera.csv` | Vẫn chạy bằng vé, có ghi chú |

## Hiện trạng

| Phần | Trạng thái |
|---|---|
| Ghép vé, quét cổng, camera; báo lệch quá 5%; thiếu camera | Đã chạy bằng file CSV |
| Nhận vé, sự kiện, camera từ [lakehouse](data-flow.md#nối-với-lakehouse) | Đã gửi một trận giả lập, 3.717 vé |
| File giả lập để thử | Có, tải được ở trang Khán giả |
| Nhận số camera trực tiếp, so với mô phỏng | Đã chạy với số giả lập |
| AI đếm người từ video | Chưa làm. `camera.csv` hiện là số giả lập |

Web chỉ nhận số vào, số ra, nên dùng loại camera nào cũng được, miễn là xuất được bốn cột ở trên. Phần AI đếm sẽ là một chương trình riêng đọc video và ghi ra đúng file đó.
