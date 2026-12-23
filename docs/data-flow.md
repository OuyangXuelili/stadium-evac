# Data flow

**Ý chính:** vé và camera cho biết khán đài có bao nhiêu người, thuộc nhóm nào. Hệ thống mô phỏng họ thoát ra theo hai lối, rồi trả về hai phiếu cho ban quản lý sân.

![Data flow](hinh/data-flow.png)

**Khán đài dùng làm ví dụ:** khán đài Đông, khu phía Nam, sân Tottenham Hotspur, 3 lối ra, 1.454 ghế trong mô phỏng. Mặt bằng phải chốt trước, vì các bước sau đều dùng nó.

**Cách đọc:** đi từ trên xuống. Ở bước 2, hệ thống hỏi từng người có đi được cầu thang không. Được thì theo nhánh xanh. Không được thì theo nhánh vàng, cùng người đi kèm. Cả hai nhánh chạy trong **cùng một lần mô phỏng**, rồi gộp lại ở bước 4. Chưa đạt thì sửa phiếu phân luồng và chạy lại bước 3.

## Bốn bước

| Bước | Nhận vào | Làm gì | Đưa ra |
|---|---|---|---|
| 1. Chốt số người | Vé, lượt quét cổng, số đếm camera | So số vé đã quét với số camera đếm được | Số người và những ghế đang có người |
| 2. Chia nhóm | Loại vé, đăng ký hỗ trợ | Xếp mỗi người vào 1 trong 6 nhóm, ghép người đi kèm | Danh sách khán giả: ghế, nhóm, tốc độ, lối đi |
| 3. Mô phỏng | Danh sách khán giả, mặt bằng, cửa bị chặn | Chạy nhiều lượt, mỗi lượt đổi seed | Thời gian thoát, vị trí từng người theo thời gian |
| 4. Đánh giá | Kết quả mọi lượt | Gộp lại, xem riêng từng nhóm, so các phương án | Phiếu phân luồng và phiếu hỗ trợ |

## Ví dụ với 1.400 người

Số vé và số camera dưới đây là số minh họa.

1. **Chốt số người:** 1.414 vé đã quét, camera đếm được 1.400 người. Lệch 1%, dưới ngưỡng 5%, nên lấy 1.400. 14 vé không có người ngồi thì bỏ ngẫu nhiên, nhưng luôn giữ người đã đăng ký hỗ trợ.
2. **Chia nhóm:** 727 người lớn, 398 người trẻ, 165 người già, 82 trẻ em, 14 người khuyết tật trí tuệ, 14 người dùng xe lăn. Có 14 người lớn đi kèm xe lăn nên nhánh vàng có 28 người, nhánh xanh có 1.372 người. Số xe lăn là giả định để thử.
3. **Mô phỏng:** một trong 3 lối ra bị chặn. Chạy hai phương án: để khán giả tự chọn cửa, và chia khu nào đi cửa nào. Mỗi phương án 10 lượt.
4. **Đánh giá:** chọn phương án mà **mọi nhóm đều ra được** trong **8 phút** và thời gian ngắn hơn. Mốc 8 phút lấy từ thiết kế của sân.

## Khi nào phải dừng lại

| Bước | Dừng khi | Xử lý |
|---|---|---|
| 1 | Vé và camera lệch quá 5% | Người phụ trách chọn nguồn và ghi lý do |
| 2 | Người cần hỗ trợ chưa có người đi kèm | Đưa vào phiếu hỗ trợ để cử nhân viên |
| 3 | Còn người bị kẹt trong lượt chạy | Báo rõ, không tính lượt đó vào trung bình |
| 4 | Một nhóm không ra được | Phương án không đạt, dù các nhóm khác ra nhanh. Sửa phiếu rồi chạy lại bước 3 |

## Hai phiếu đầu ra

| Phiếu | Ai dùng | Nội dung |
|---|---|---|
| Phân luồng | Nhân viên đứng ở lối đi, cửa hầm | Khu nào đi cửa nào, chỗ nào dễ ùn |
| Hỗ trợ | Nhân viên hỗ trợ | Ghế nào cần giúp, giúp gì, đi lối nào, cần mấy nhân viên |

Phiếu phải được người có quyền duyệt trước khi dùng. Người chạy mô phỏng không tự duyệt.

## Vì sao tin được kết quả

Trước khi dùng cho cả khán đài, mô hình phải tái hiện được một lần thoát của **300 người tham gia thực nghiệm** ở ESPRIT arena.

![Kiểm chứng mô hình](hinh/kiem-chung-mo-hinh.png)

- **188 và 179 giây** là hai lượt thực nghiệm với 300 người ([HERMES, trang 12](http://ped.fz-juelich.de/experiments/2009.05.12_Duesseldorf_Messe_Hermes/docu/VersuchsdokumentationHERMES.pdf#page=15)). Nhóm còn phải đếm từ video để có số người ra theo từng giây.
- **194,5 giây** là trung bình 10 lượt mô phỏng, chậm hơn 3,5% và 8,7%. Mô hình được hiệu chỉnh theo chính thực nghiệm này nên chưa đủ để kết luận mô hình đúng. Ba ca độc lập 150, 100 và 75 người lệch 5,4% đến 9,2%, xem [kiểm chứng](kiem-chung.md#kiểm-chứng-độc-lập).
- Sân Tottenham không có số đo thực tế để so, nên so với mốc 8 phút trong thiết kế.

## Dữ liệu lấy từ đâu

| Dữ liệu | Nguồn |
|---|---|
| Vé, đăng ký hỗ trợ, lượt quét cổng | Sân cung cấp. Trong lúc chờ thì dùng file `.csv` giả lập |
| Số đếm camera | Camera ở cửa hầm. Dùng video HERMES để thử độ chính xác |
| Mặt bằng khu 300 người | Bản vẽ HERMES, luận án Burghardt, khóa luận Meier |
| Mặt bằng khán đài Đông | Bản vẽ trong [hồ sơ xin phép xây dựng năm 2015](https://publicregister.haringey.gov.uk/pr/s/planning-application/a0i8d000002GB1NAAW/hgy20153000?c__r=Arcus_BE_Public_Register). Phải xin phép chủ bản vẽ trước khi trình diễn hay công bố |
| Khu xe lăn, lối không bậc | Hồ sơ không ghi chỗ xe lăn ở khu này, phải hỏi sân |
| Tỷ lệ và tốc độ từng nhóm | Các bài báo khoa học, sẽ dẫn nguồn trong tài liệu riêng |

Xem thêm: [bản kỹ thuật](ky-thuat.md), [kiến trúc](kien-truc.md), [kết quả kiểm chứng](kiem-chung.md), [phần đã có và còn thiếu](../README.md#hiện-trạng).
