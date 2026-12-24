# Đối tượng: khán giả gồm những ai

**Ý chính:** chia khán giả thành 6 nhóm vì mỗi nhóm thoát ra một kiểu khác nhau. Nhóm được xác định từ **vé và đăng ký hỗ trợ**, không đoán qua khuôn mặt.

## 1. Sáu nhóm

| Nhóm | Khác người lớn ở chỗ nào | Số liệu dùng | Nguồn |
|---|---|---|---|
| Người lớn | Nhóm gốc để so | 1,05 m/s | [Chin và cộng sự, trang 12](https://utoronto.scholaris.ca/bitstreams/ed80310d-0bfe-4a4e-a6a5-7a34ef143237/download#page=13) |
| Người trẻ | Đi nhanh hơn | 1,32 m/s | Như trên |
| Người già | Đi chậm hơn | 0,92 m/s | Như trên |
| Trẻ em | Đi cùng người lớn, không tách ra | 1,15 m/s | Như trên |
| Người dùng xe lăn | **Không đi được cầu thang**, chiếm chỗ rộng, có người đi kèm | Chiếm 0,73 m² | [Geoerg và cộng sự, 2022](https://doi.org/10.1038/s41598-022-18142-7) |
| Người khuyết tật trí tuệ cần người đi kèm | Đi không chậm hơn nhiều, nhưng **nhận ra báo động chậm và chờ người dẫn** | 1,24 đến 1,36 m/s, nhận ra sau trung bình 5,6 đến 10,2 giây | [Zhao và cộng sự, 2024](https://doi.org/10.3390/buildings14123737) |

Giới hạn của số liệu:
- Tốc độ theo tuổi đo trên **mặt phẳng**, lúc khán giả ra về bình thường. Chưa có số theo tuổi trên cầu thang.
- Nhóm người trẻ chỉ đo 42 người và độ lệch chuẩn lớn (0,51).
- Số của nhóm khuyết tật trí tuệ đo ở **học sinh trong lớp học**, không phải sân vận động. Trong đó 34,4% cần người khác nhắc hoặc dắt mới đi.
- Tốc độ xe lăn trên đường phẳng **chưa có số chắc chắn**. Cần đọc [Boyce và cộng sự, 1999](https://doi.org/10.1023/A:1015339216366).
- Nghiên cứu của Geoerg cho thấy người phía sau xe lăn cũng đi chậm theo. Vì vậy xe lăn ảnh hưởng tới cả dòng người, không chỉ tới người ngồi xe.

## 2. Nhận diện nhóm bằng cách nào

| Nhóm | Nhận từ đâu | Camera giúp gì |
|---|---|---|
| Người lớn, người trẻ, người già, trẻ em | Loại vé | Chỉ đếm số lượng |
| Người dùng xe lăn | Vé khu xe lăn | Đếm số xe lăn để đối chiếu |
| Khuyết tật trí tuệ | Khách hoặc người đi kèm tự đăng ký hỗ trợ | Không dùng |

**Không dùng camera để đoán tuổi hay khuyết tật trí tuệ.** Khuyết tật trí tuệ không nhìn ra được qua hình ảnh, đoán sai thì xếp sai người cần giúp. Đây cũng là thông tin sức khỏe nhạy cảm. Hệ thống chỉ lưu "cần người đi kèm" và vị trí ghế, không lưu tên bệnh.

Ai không đăng ký thì được tính là người lớn. Vì vậy phiếu hỗ trợ phải ghi rõ: **số này là số tối thiểu**, nhân viên vẫn phải quan sát tại chỗ.

## 3. Mỗi nhóm thoát thế nào trong mô phỏng

| Nhóm | Cách đi | Đã có |
|---|---|---|
| Người lớn, người trẻ, người già | Ra cầu thang, theo phiếu phân luồng | Có, mới một nhóm tốc độ |
| Trẻ em | Đi cặp với người lớn, theo tốc độ người chậm hơn | Chưa |
| Khuyết tật trí tuệ | Chờ người đi kèm rồi đi cặp | Chưa |
| Xe lăn và người đi kèm | Từ khu xe lăn ra lối không bậc. Lối đó bị chặn thì tới **điểm chờ** và báo cần nhân viên | Chưa |

JuPedSim cho đặt tốc độ, kích thước và đường đi riêng từng người. Phần đi theo cặp không có sẵn, nhóm phải tự viết và kiểm thử.

## 4. Bao nhiêu người

| Mức | Số người | Để làm gì |
|---|---|---|
| 1 | 300 | Kiểm chứng với thực tế |
| 2 | 1.400 đến 1.454 | Khu phía Nam, khán đài Đông |
| 3 | đến 15.000 | Một khán đài lớn, kiểm tra khả năng mở rộng |

Mức 2 kín ghế là 1.454 người theo [mặt bằng mô phỏng](kich-ban.md#1-mặt-bằng-chung), thiết kế ghi 1.560 ghế. Mức 3 là mức để thiết kế hệ thống, chưa gắn với sân cụ thể.

### Chia số người cho 6 nhóm

| Nhóm | Tỷ lệ | 1.400 người | 15.000 người |
|---|---|---|---|
| Người lớn | phần còn lại × 53% | 727 | 7.804 |
| Người trẻ | phần còn lại × 29% | 398 | 4.270 |
| Người già | phần còn lại × 12% | 165 | 1.767 |
| Trẻ em | phần còn lại × 6% | 82 | 884 |
| Khuyết tật trí tuệ | 1% | 14 | 150 |
| Dùng xe lăn | theo số chỗ xe lăn | 14 | 125 |
| **Tổng** | | **1.400** | **15.000** |
| *Trong đó người đi kèm, tính trong nhóm người lớn* | *mỗi người cần hỗ trợ có 1 người* | *28* | *275* |

**Cách chia:** trừ hai nhóm cần hỗ trợ ra trước, còn lại chia 53/29/12/6. Mỗi người chỉ thuộc một nhóm, **nhu cầu hỗ trợ xếp trước tuổi**. Ví dụ người già dùng xe lăn thì tính vào nhóm xe lăn, vì xe lăn quyết định họ đi lối nào.

**Căn cứ:**
- **53/29/12/6:** tỷ lệ khán giả ở một sân vận động Canada, tuổi ước lượng bằng mắt ([Chin và cộng sự, trang 12](https://utoronto.scholaris.ca/bitstreams/ed80310d-0bfe-4a4e-a6a5-7a34ef143237/download#page=13)). Tỷ lệ 77/12/11 trước đây lấy từ luận văn Lund là cơ cấu người được chọn để đo tốc độ, không phải khán giả.
- **Xe lăn:** quy định số chỗ của [Scotland](https://www.gov.scot/publications/building-standards-technical-handbook-2022-non-domestic/4-safety/4-10-fixed-seating/). Từ 601 đến 10.000 ghế là 1 chỗ mỗi 100 ghế. Trên 10.000 ghế là 100 chỗ, cộng 5 chỗ mỗi 1.000 ghế thêm. Nhóm áp cho từng khán đài và coi như kín chỗ. Có số của sân thì thay vào. Bảng sức chứa trong hồ sơ thiết kế **không ghi chỗ xe lăn ở khu phía Nam**, nên 14 người chỉ là số giả định để thử lối không bậc.
- **Khuyết tật trí tuệ 1%:** tỷ lệ trong dân số là khoảng 10 trên 1.000 người, tổng hợp từ 52 nghiên cứu ([Maulik và cộng sự, 2011](https://pubmed.ncbi.nlm.nih.gov/21236634/)). **Đây là tỷ lệ dân số, không phải khán giả**, và không phải ai trong số đó cũng cần người đi kèm. Vì vậy cần chạy thêm mức 0,5% và 2,5% để xem kết quả đổi ra sao.
- **Mỗi người một người đi kèm:** giả định của nhóm.

Đây là số để chạy thử. Khi có vé thực tế thì đếm theo vé, không dùng tỷ lệ này.

Ca kiểm chứng 300 người **không chia nhóm** vì người tham gia phần lớn là sinh viên, tuổi trung bình 25 ([Burghardt, trang 42](https://elekpub.bib.uni-wuppertal.de/ubwhsmig/download/pdf/3553853#page=55)).
