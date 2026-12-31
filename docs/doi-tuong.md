# Đối tượng: khán giả gồm những ai

**Ý chính:** chia khán giả thành 6 nhóm vì mỗi nhóm thoát ra một kiểu khác nhau. Nhóm được xác định từ **vé và đăng ký hỗ trợ**, không đoán qua khuôn mặt.

## 1. Sáu nhóm

| Nhóm | Khác người lớn ở chỗ nào | Số liệu dùng | Nguồn |
|---|---|---|---|
| Người lớn | Nhóm gốc để so | 1,05 m/s | [Chin và cộng sự, trang 12](https://utoronto.scholaris.ca/bitstreams/ed80310d-0bfe-4a4e-a6a5-7a34ef143237/download#page=13) |
| Người trẻ | Đi nhanh hơn | 1,32 m/s | Như trên |
| Người già | Đi chậm hơn | 0,92 m/s | Như trên |
| Trẻ em | Đi cùng người lớn khi ghép được cặp | 1,15 m/s | Như trên |
| Người dùng xe lăn | **Không đi được cầu thang**, chiếm chỗ rộng, có người đi kèm | Chiếm 0,73 m² | [Geoerg và cộng sự, 2022](https://doi.org/10.1038/s41598-022-18142-7) |
| Người khuyết tật trí tuệ cần người đi kèm | Đi không chậm hơn nhiều, nhưng **nhận ra báo động chậm và chờ người dẫn** | 1,24 đến 1,36 m/s, nhận ra sau trung bình 5,6 đến 10,2 giây | [Zhao và cộng sự, 2024](https://doi.org/10.3390/buildings14123737) |

Giới hạn của số liệu:
- Tốc độ theo tuổi trong bảng đo trên **mặt phẳng**, lúc khán giả ra về bình thường. Trên bậc, người lớn lên 0,77 m/s, xuống 0,71 m/s. Người già lên 0,55 m/s, xuống 0,50 m/s. Đây là các mức dùng để tính tỷ lệ so với đi trên mặt phẳng. Giả định người trẻ, trẻ em và nhóm cần người đi kèm dùng cùng mức trên bậc với người lớn. Xem [SFPE Europe số 19, bảng 2](https://higherlogicdownload.s3.amazonaws.com/SFPE/93e7d31c-6432-4991-b440-97a413556197/UploadedImages/SFPE_Europe_Digital/Issue19/ANTHROPOMETRIC_DATA_AND_MOVE.pdf#page=4).
- Nhóm người trẻ chỉ đo 42 người và độ lệch chuẩn lớn (0,51).
- Số của nhóm khuyết tật trí tuệ đo ở **học sinh trong lớp học**, không phải sân vận động. Trong đó 34,4% cần người khác nhắc hoặc dắt mới đi.
- Tốc độ xe lăn trên đường phẳng dùng 1,08 ± 0,46 m/s, xe lăn điện, chỉ đo 17 người; bảng nguồn chưa đưa lên repo. Xe cách nhau 3 giây là giả định.
- Nghiên cứu của Geoerg cho thấy người phía sau xe lăn cũng đi chậm theo. Vì vậy xe lăn ảnh hưởng tới cả dòng người, không chỉ tới người ngồi xe.

## 2. Nhận diện nhóm bằng cách nào

| Nhóm | Nhận từ đâu | Camera giúp gì |
|---|---|---|
| Người lớn, người trẻ, người già, trẻ em | Loại vé | Chỉ đếm số lượng |
| Người dùng xe lăn | Vé ghi `wheelchair` ở cột `support` | Đối chiếu tổng số người, không xác định ai dùng xe lăn |
| Khuyết tật trí tuệ | Khách hoặc người đi kèm tự đăng ký hỗ trợ | Không dùng |

**Không dùng camera để đoán tuổi hay khuyết tật trí tuệ.** Khuyết tật trí tuệ không nhìn ra được qua hình ảnh, đoán sai thì xếp sai người cần giúp. Đây cũng là thông tin sức khỏe nhạy cảm. Hệ thống chỉ lưu "cần người đi kèm" và vị trí ghế, không lưu tên bệnh.

Ai không đăng ký hỗ trợ thì xếp nhóm theo loại vé. Nếu camera đếm nhiều hơn số vé có mặt và chọn số camera, hệ thống giả định người bổ sung là người lớn. **Số người đăng ký hỗ trợ là số tối thiểu**, nhân viên vẫn phải quan sát tại chỗ.

## 3. Mỗi nhóm thoát thế nào trong mô phỏng

| Nhóm | Cách đi | Đã có |
|---|---|---|
| Người lớn, người trẻ, người già | Tự chọn lối hoặc theo phiếu phân luồng | Có, tốc độ tùy nhóm và chiều lên xuống |
| Trẻ em | Khi đi cặp, lấy tốc độ ban đầu của người chậm hơn | Có, đi cùng người lớn thành một khối |
| Khuyết tật trí tuệ | Nhận báo động chậm thêm 5,6 đến 10,2 giây. Khi có người đi cùng, cả hai chờ người sẵn sàng sau | Có, đi cùng người kèm thành một khối |
| Xe lăn và người đi kèm | Từ khu xe lăn ra lối không bậc. Lối đó bị chặn thì chờ nhân viên tại khoang, lấy khoang làm **điểm chờ** là giả định | Có, với khoang đặt ở vị trí đề xuất |

[`walkers.py`](../backend/evac/movement/walkers.py) theo dõi tốc độ và đường đi của từng người. Khi có [số liệu cháy](vung-chay.md), khói có thể làm họ đi chậm, khí độc có thể làm họ không tự đi được nữa. Nhiệt bức xạ có thể khiến họ quay lại sớm hơn.

**Khi vướng nhau** có ba cách xử lý. Các ngưỡng dưới đây là giả định cho mô phỏng.

- **Đi cặp.** Khi cả hai đã đứng dậy, cách nhau trong 1 m và không có ai ở giữa, họ đi thành một khối tới cửa: chiếm chỗ bằng hai người, trên bậc đi theo người chậm hơn. Đã ra tới lối bậc thì mức này là 1,2 m. Chỉ ghép cặp hai ghế cách nhau không quá 2 m. Trước khi nhập khối, người đi trước chậm lại khi cách bạn quá 2 m. Ở miệng hàng ghế, nếu một người còn trong hàng thì ngưỡng là 1,2 m. Người trước có thể đứng đợi nếu không chắn lối; đã ra lối bậc mà bạn còn trong hàng ghế thì vẫn đợi, nhiều nhất 30 giây. Người sau nép mình lách theo. Xem [`companions.py`](../backend/evac/movement/companions.py).
- **Kẹt ở đầu hàng.** Đứng yên 10 giây mà phía trước trống thì xoay vai lách qua. Xem [`squeezing.py`](../backend/evac/movement/squeezing.py).
- **Gặp người ngược chiều trong hàng ghế.** Nếu cả hai cần đi qua nhau mà vướng liên tục 10 giây, bên nào ít người đi cùng chiều hơn thì nhường. Một người nép vào ghế, người kia xoay vai đi qua. Hai người cùng đi tới một lối bậc nằm giữa họ thì không tính. Xem [`passing.py`](../backend/evac/movement/passing.py).

Trên trang kịch bản, chọn một nhóm để xem tốc độ trên đường phẳng, lúc đứng dậy, số người đổi lối và số người có lúc cách người đi cùng quá 5 m.

### Xe lăn và người đi cùng

Khoang xe lăn thay một phần ghế gần lối ra. Hiện chỉ đặt được khoang ở khu có hầm riêng từng lối bậc.

- **Có vé.** Lấy đúng số xe trong danh sách đã chốt, kể cả 0. Nếu không có khoang hoặc số xe vượt số chỗ, người chưa có chỗ và người đi cùng chờ nhân viên.
- **Chốt kín ghế.** Xếp đầy các khoang. Khi tự đặt số từng nhóm, bỏ trống số xe cũng có nghĩa là đầy khoang.
- **Có nhiều khoang.** Vé không ghi rõ từng xe ở khoang nào. Mô hình giả định xếp đầy khoang trước rồi mới sang khoang sau. Nếu lối phẳng của khoang đóng từ đầu, xe ở đó chờ nhân viên, không đi xuống bậc.

[`wheelchair.py`](../backend/evac/layout/wheelchair.py) tính xe và người đi cùng thành một khối, đi theo tốc độ của người chậm hơn. Hai người chỉ có một quỹ đạo nên không dùng số này để đo xem họ có bị tách nhau không.

## 4. Bao nhiêu người

| Mức | Số người | Để làm gì |
|---|---|---|
| 1 | 300 | Kiểm chứng với thực tế |
| 2 | 3.717 | Cả tầng dưới khán đài Đông, ba khu |
| 3 | đến 15.000 | Một khán đài lớn, kiểm tra khả năng mở rộng |

Mức 2 gồm khu A 1.560 ghế, khu VIP 951 và khu B 1.206, đúng số ghế của thiết kế, trước khi thay ghế bằng khoang xe lăn. Mức 3 là mức để thiết kế hệ thống, chưa gắn với sân cụ thể.

### Chia số người cho 6 nhóm

Bảng là hai ví dụ giả định để đặt số từng nhóm. Khi chốt kín ghế, hệ thống chia 5 nhóm đi bộ trên số ghế còn lại sau khi bố trí khoang. Xe lăn và người đi cùng tính riêng.

| Nhóm | Tỷ lệ | 1.400 người | 15.000 người |
|---|---|---|---|
| Người lớn | phần còn lại × 53% | 727 | 7.804 |
| Người trẻ | phần còn lại × 29% | 398 | 4.270 |
| Người già | phần còn lại × 12% | 165 | 1.767 |
| Trẻ em | phần còn lại × 6% | 82 | 884 |
| Khuyết tật trí tuệ | 1% | 14 | 150 |
| Dùng xe lăn | theo số chỗ xe lăn | 14 | 125 |
| **Tổng** | | **1.400** | **15.000** |
| *Trong đó người đi kèm hai nhóm cần hỗ trợ, tính trong nhóm người lớn* | *mỗi người cần hỗ trợ có 1 người* | *28* | *275* |

**Cách chia trong bảng:** trừ hai nhóm cần hỗ trợ ra trước, còn lại chia 53/29/12/6. Mỗi người chỉ thuộc một nhóm, **nhu cầu hỗ trợ xếp trước tuổi**. Ví dụ người già dùng xe lăn thì tính vào nhóm xe lăn, vì xe lăn quyết định họ đi lối nào.

**Căn cứ:**
- **53/29/12/6:** tỷ lệ khán giả ở một sân vận động Canada, tuổi ước lượng bằng mắt ([Chin và cộng sự, trang 12](https://utoronto.scholaris.ca/bitstreams/ed80310d-0bfe-4a4e-a6a5-7a34ef143237/download#page=13)). Tỷ lệ 77/12/11 trước đây lấy từ luận văn Lund là cơ cấu người được chọn để đo tốc độ, không phải khán giả.
- **Xe lăn:** quy định số chỗ của [Scotland](https://www.gov.scot/publications/building-standards-technical-handbook-2022-non-domestic/4-safety/4-10-fixed-seating/). Từ 601 đến 10.000 ghế là 1 chỗ mỗi 100 ghế. Trên 10.000 ghế là 100 chỗ, cộng 5 chỗ mỗi 1.000 ghế thêm. Nhóm áp cho từng khán đài và coi như kín chỗ. Có số của sân thì thay vào. Bảng sức chứa trong hồ sơ thiết kế **không ghi chỗ xe lăn ở khu phía Nam**, nên 14 người chỉ là số giả định để thử lối không bậc.
- **Khuyết tật trí tuệ 1%:** tỷ lệ trong dân số là khoảng 10 trên 1.000 người, tổng hợp từ 52 nghiên cứu ([Maulik và cộng sự, 2011](https://pubmed.ncbi.nlm.nih.gov/21236634/)). **Đây là tỷ lệ dân số, không phải khán giả**, và không phải ai trong số đó cũng cần người đi kèm. Vì vậy cần chạy thêm mức 0,5% và 2,5% để xem kết quả đổi ra sao.
- **Mỗi người một người đi kèm:** giả định của nhóm.

Đây là số để chạy thử. Khi có vé thực tế thì đếm theo vé, không dùng tỷ lệ này.

Ca kiểm chứng 300 người **không chia nhóm** vì người tham gia phần lớn là sinh viên, tuổi trung bình 25 ([Burghardt, trang 42](https://elekpub.bib.uni-wuppertal.de/ubwhsmig/download/pdf/3553853#page=55)).
