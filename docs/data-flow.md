# Data flow

Trang này dành cho mọi người, không cần biết lập trình. Người làm phần mềm đọc [data flow kỹ thuật](data-flow-ky-thuat.md). Các phần của hệ thống nằm ở [kiến trúc](kien-truc.md).

**Ý chính:** vé và đăng ký hỗ trợ cho biết mỗi người thuộc nhóm nào. Lượt quét cổng và số đếm camera giúp chốt số người có mặt. Người đi bộ đi theo lối bậc. Xe lăn đi theo lối phẳng của khoang nếu còn chỗ và lối mở.

![1.400 khán giả đi qua hệ thống: sân gửi dữ liệu, đếm, chia nhóm, chạy thử, so với mốc 8 phút, phát phiếu](hinh/data-flow.png)

**Khán đài đang làm:** cả tầng dưới khán đài Đông, gồm Khu A (phía Nam, 1.560 ghế, 3 lối ra), Khu VIP (ở giữa, 951 ghế, 2 lối ra) và Khu B (phía Bắc, 1.206 ghế, 2 lối ra). Tổng 3.717 ghế trong mô phỏng, 7 lối ra, chưa trừ chỗ làm khoang xe lăn. Mặt bằng tham khảo bản vẽ. [Năm kịch bản đang dùng](kiem-chung.md#8-năm-kịch-bản-trên-cả-khán-đài) chạy chung cả ba khu. Mặt bằng phải chốt trước, vì các bước sau đều dùng nó.

**Cách đọc:** hình minh họa trường hợp mặt bằng chưa có khoang xe lăn. Đọc từ trái sang phải.

- Mỗi vạch là 10 người.
- Người đi được cầu thang được chia thành 5 nhóm rồi cho chạy thử trên máy. Chưa đạt mốc 8 phút thì đổi cách chia cửa và chạy lại.
- Đường vàng là người dùng xe lăn và người đi cùng. Trong ví dụ này họ chờ nhân viên. Khi có khoang, xem cách tính ở dưới.

## Bốn bước tính cho một khu

| Bước | Nhận vào | Làm gì | Đưa ra |
|---|---|---|---|
| 1. Chốt số người | Vé, lượt quét cổng, số đếm camera | So số vé đã quét với số camera đếm được | Số người và những ghế đang có người |
| 2. Chia nhóm | Loại vé, đăng ký hỗ trợ, vé đi kèm | Xếp mỗi người vào 1 trong 6 nhóm, ghép cặp và đếm xe lăn | Danh sách người đi bộ, số xe trong khoang và người phải chờ |
| 3. Mô phỏng | Khán giả, mặt bằng, lối mở, sự cố nếu có | Mỗi lượt đổi seed để rút tốc độ và lúc đứng dậy. Chỉ tính khói, khí độc và nhiệt bức xạ khi có số liệu cháy do người dùng nhập | Quỹ đạo, thời gian thoát, số người chưa ra và ảnh hưởng của sự cố |
| 4. Đánh giá | Kết quả mọi lượt | Tìm chỗ ùn, xem riêng từng nhóm, so các phương án. Thiếu lượt thì quay lại bước 3 | Một kết luận nghiệm thu, phiếu phân luồng, phiếu hỗ trợ |

### Xe lăn nào đi được

- **Chốt từ vé.** Đếm vé có `support` là `wheelchair` trong danh sách đã chốt. Có bao nhiêu xe thì xếp bấy nhiêu, tối đa bằng số chỗ. Không có vé xe lăn thì khoang trống.
- **Chốt kín ghế.** Mọi khoang đều đầy. Nếu tự đặt số từng nhóm, bỏ trống số xe thì đầy khoang, ghi 0 thì không có xe.
- **Chờ nhân viên.** Không có khoang hoặc hết chỗ thì người chưa có chỗ và người đi cùng chờ nhân viên. Nếu lối phẳng bị đóng từ đầu, xe đã xếp vào khoang đó cũng phải chờ. Ghi riêng số xe chờ, không tính là đã ra.

Mỗi xe đi được và người đi cùng có chung một quỹ đạo. Vì vậy không lấy số chấm trên bản chiếu làm tổng số khán giả.

## Ví dụ với 1.400 người

Số vé và số camera dưới đây là số minh họa.

1. **Chốt số người:** 1.414 vé đã quét, camera đếm được 1.400 người. Lệch 1%, dưới ngưỡng 5%, nên lấy 1.400. Giữ người đã đăng ký hỗ trợ và các cặp đi cùng. Trong số còn lại, bỏ ngẫu nhiên 14 vé. Camera không cho biết ghế nào trống.
2. **Chia nhóm:** 727 người lớn, 398 người trẻ, 165 người già, 82 trẻ em, 14 người khuyết tật trí tuệ, 14 người dùng xe lăn. Có 14 người lớn đi kèm xe lăn nên nhánh vàng có 28 người, nhánh xanh có 1.372 người. Số xe lăn là [giả định để thử](doi-tuong.md#chia-số-người-cho-6-nhóm).
3. **Mô phỏng:** một trong 3 lối ra bị chặn. Chạy hai phương án: để khán giả tự chọn cửa, và chia khu nào đi cửa nào. Mỗi phương án ít nhất 10 lượt, chạy thêm nếu kết quả còn dao động ([cách tính](nghiem-thu.md)).
4. **Đánh giá:** mọi lượt phải ra hết trong **8 phút** và thời gian nghiệm thu cũng phải trong mốc này. Xem riêng người chờ nhân viên vì họ chưa được tính vào thời gian thoát. Mốc 8 phút lấy từ thiết kế của sân.

## Khi nào phải dừng lại

| Bước | Dừng khi | Xử lý |
|---|---|---|
| 1 | Vé và camera lệch quá 5% | Người phụ trách chọn nguồn và ghi lý do |
| 2 | Tất cả đều chờ nhân viên | Không có ai để mô phỏng. Kiểm tra khoang và lối không bậc |
| 3 | Còn người chưa ra trong lượt chạy | Báo riêng, bỏ lượt đó khi tính trung bình thời gian thoát hết. Nếu có sự cố, vẫn ghi số người ra được và lúc người cuối trong số đó ra |
| 4 | Có lượt còn người trong mô phỏng chưa ra hoặc vượt mốc | Phương án không đạt, dù các lượt khác ra nhanh. Sửa phiếu rồi chạy lại bước 3 |

## Hai phiếu đầu ra

| Phiếu | Ai dùng | Nội dung |
|---|---|---|
| Phân luồng | Nhân viên đứng ở lối đi, cửa hầm | Khu nào đi cửa nào, chỗ nào dễ ùn |
| Hỗ trợ | Nhân viên hỗ trợ | Ghế, nhu cầu, người đi kèm, lối ra và những ai cần nhân viên vì thiếu người đi kèm hoặc không có lối ra |

Người soạn phiếu phân luồng không tự duyệt. Khi lõi đổi, phải chạy lại trước khi gửi duyệt.

## Nối với lakehouse

Vé, sự kiện và số đếm camera của một trận nằm trong lakehouse do Vũ dựng. Đường đi:

1. `gui.py`, chạy ở phía lakehouse, đọc các bảng của trận và gửi qua API nhận dữ liệu `/api/v1/intakes/<mã đợt>`. Mặc định là gửi thử, không ghi gì. Thêm `--that` mới gửi thật.
2. API kiểm khóa, tên cột, mã ghế, khu và hạng vé, dòng nào sai thì báo lỗi.
3. Dữ liệu hợp lệ được lưu vào PostgreSQL. Chốt số người xong thì mô phỏng lấy số đó để chạy.

Đã gửi trận thử ngày 31/12: 3.717 vé, 11.117 sự kiện, 70 dòng đếm camera. **Vé, sự kiện và camera đều là giả lập.** Số camera được tính từ chính sự kiện vé, nên việc hai bên khớp nhau không chứng minh camera ngoài đời đếm đúng.

## Khi chạy chung cả tầng

Trang **Cả tầng** lấy kín ghế từng khu. Qua API có thể chọn lần chốt riêng cho từng khu. Khu nào không chỉ định thì kín ghế. Khi giảm tỷ lệ khán giả để xem thử, hai người đi cùng được lấy hoặc bỏ cùng nhau, xe lăn vẫn giữ đủ. Không dùng lượt giảm người để nghiệm thu.

Hệ thống ghép mặt bằng, đặt sự cố vào đúng khu rồi chạy chung. Bảng từng khu ghi lúc người cuối ra, số sang lối khu khác và số chưa ra theo khu ghế ban đầu. Khi chiếu lại và tìm chỗ ùn, ai đứng ở khu nào thì tính cho khu đó. Người trên hành lang nối được tính cho khu gần nhất.

## Vì sao tin được kết quả

Trước khi dùng cho cả khán đài, mô hình phải tái hiện được một lần thoát của **300 người tham gia thực nghiệm** ở ESPRIT arena.

![Kiểm chứng mô hình](hinh/kiem-chung-mo-hinh.png)

- **188 và 179 giây** là hai lượt thực nghiệm với 300 người ([HERMES, trang 12](http://ped.fz-juelich.de/experiments/2009.05.12_Duesseldorf_Messe_Hermes/docu/VersuchsdokumentationHERMES.pdf#page=15)). Nhóm còn phải đếm từ video để có số người ra theo từng giây.
- **195,8 giây** là trung bình 10 lượt mô phỏng, chậm hơn 4,2% và 9,4%. Mô hình được hiệu chỉnh theo chính thực nghiệm này nên chưa đủ để kết luận mô hình đúng. Ba ca 150, 100 và 75 người lệch 0,9% đến 4,8%, nhưng nhóm đã xem chúng trước khi chọn tốc độ, xem [kiểm chứng](kiem-chung.md#kiểm-chứng-độc-lập).
- Khán đài Đông không có số đo thực tế để so, nên so với mốc 8 phút trong thiết kế.

## Dữ liệu lấy từ đâu

| Dữ liệu | Nguồn |
|---|---|
| Vé, đăng ký hỗ trợ, lượt quét cổng | Sân cung cấp. Hiện dùng số giả lập, từ lakehouse hoặc file `.csv` |
| Số đếm camera | Camera ở cửa hầm. Dùng video HERMES để thử độ chính xác |
| Mặt bằng khu 300 người | Bản vẽ HERMES, luận án Burghardt, khóa luận Meier |
| Mặt bằng khán đài Đông | Bản vẽ trong hồ sơ xin phép xây dựng năm 2015. Phải xin phép chủ bản vẽ trước khi trình diễn hay công bố |
| Khu xe lăn, lối không bậc | Hồ sơ không ghi chỗ xe lăn ở khu này, phải hỏi sân |
| Khói, khí độc, công suất cháy và phần thành bức xạ | Người dùng nhập theo mốc thời gian và ghi nguồn từ FDS hoặc kỹ sư phòng cháy. Xem [vùng cháy](vung-chay.md) |
| Tỷ lệ và tốc độ từng nhóm | Các bài báo ở [doi-tuong.md](doi-tuong.md) |
