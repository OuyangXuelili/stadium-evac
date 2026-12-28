# Kết quả kiểm chứng

Cập nhật 26/12/2026. Các số dưới đây lấy từ lượt chạy đã lưu, không làm tròn trước khi tính trung bình.

## 1. So với thực nghiệm

Thí nghiệm ở ESPRIT arena (Đức) có 300 người rời khán đài qua cầu thang rộng 1,2 m và cửa hầm rộng 2,4 m. Thí nghiệm này chạy hai lần: **TU21 mất 188 giây, TU25 mất 179 giây** ([HERMES, trang 12](http://ped.fz-juelich.de/experiments/2009.05.12_Duesseldorf_Messe_Hermes/docu/VersuchsdokumentationHERMES.pdf#page=15)).

Kết quả hiện nay nằm ở bảng 10 lượt bên dưới. Bảng này là các lượt chạy ngày 22/12 với **thông số cũ** (đi 1,2 m/s, trên bậc bằng một nửa), giữ lại để đối chiếu:

| Seed | Mặt bằng cũ (giây) | Mặt bằng ESPRIT, KB-01 (giây) | KB-01 so với TU21 | KB-01 so với TU25 |
|---|---|---|---|---|
| 1 | 186 | 194,8 | +4% | +9% |
| 2 | 188 | 195,8 | +4% | +9% |
| 3 | 188 | 193,5 | +3% | +8% |

Chạy lại chiều 22/12 sau khi tăng tốc lõi mô phỏng. Trước đó mặt bằng ESPRIT ra 191,5, 192,2 và 192,5 giây.

- **Mặt bằng cũ** có 12 hàng, ghế chia đều hai bên cầu thang. Khi xem ảnh thí nghiệm thì thấy bố trí này **không giống thực tế**.
- **Mặt bằng ESPRIT** dựng theo ảnh và Hình 6 của luận văn, xem [kich-ban.md](kich-ban.md). Từ nay dùng số của mặt bằng này. Ngày 24/12 sửa khối ghế thành 19 × 14 và 10 × 4 theo bản vẽ HERMES.

Chạy lại trong thư mục `backend`:

    uv run python -m scripts.validate
    uv run python -m scripts.validate_esprit

Bán kính người và khoảng cách giữ với người phía trước đã được chỉnh theo mốc 185 giây trong [luận văn Lund, trang 44](https://lup.lub.lu.se/student-papers/record/9159312/file/9159313.pdf#page=44), tức là theo chính thí nghiệm này. File `validate` vẫn in độ lệch so với 185; `validate_esprit` đã so với 188 và 179. Vì vậy KB-01 chỉ cho thấy mô hình tái hiện được một ca đã biết.

### Kiểm chứng độc lập

Ngày 24/12 nhóm đổi mặt bằng và tốc độ rồi chạy lại cả bốn ca, mỗi ca 10 lượt. Người đi 1,05 ± 0,23 m/s trên đường phẳng và 0,71 m/s khi xuống bậc, đều là số đo khán giả ở Canada ([Chin và cộng sự, trang 12](https://utoronto.scholaris.ca/bitstreams/ed80310d-0bfe-4a4e-a6a5-7a34ef143237/download#page=13), [SFPE Europe số 19, bảng 2](https://higherlogicdownload.s3.amazonaws.com/SFPE/93e7d31c-6432-4991-b440-97a413556197/UploadedImages/SFPE_Europe_Digital/Issue19/ANTHROPOMETRIC_DATA_AND_MOVE.pdf#page=4)). Không ai bị kẹt.

**Ba ca KB-02, 03, 04 không còn là kiểm chứng độc lập.** Nhóm đã xem kết quả của chúng trước khi chọn bộ tốc độ này. Muốn có kiểm chứng độc lập phải tìm thêm một thí nghiệm chưa dùng.

<!--DOICHIEU-->
| Kịch bản | Người | Đo thực tế (giây) | Mô hình, trung bình (giây) | Nhanh nhất đến chậm nhất | Số lượt | Mô hình so với thực tế | Trong 10% |
|---|---|---|---|---|---|---|---|
| KB-01 | 300 | 188 và 179 | 196,6 | 192,5 đến 199,5 | 10 | chậm hơn 4,6%, chậm hơn 9,8% | Đạt |
| KB-02 | 150 | 107 | 103,1 | 100,5 đến 105,2 | 10 | nhanh hơn 3,7% | Đạt |
| KB-03 | 100 | 79 | 74,8 | 73,2 đến 75,8 | 10 | nhanh hơn 5,3% | Đạt |
| KB-04 | 75 | 64 | 64,9 | 60,5 đến 67,2 | 10 | chậm hơn 1,4% | Đạt |
<!--/DOICHIEU-->

- **KB-01 đạt rất sát:** chậm hơn TU25 9,8%, ngưỡng là 10%. Lượt chậm nhất chậm hơn TU25 11,5%.
- KB-02 và KB-03 vẫn nhanh hơn thực tế, nên mô hình có thể cho thời gian ngắn hơn thực tế khi khán đài vắng.
- Người tham gia thí nghiệm trẻ và đi nhanh hơn, 1,55 m/s ([Burghardt, trang 42](https://elekpub.bib.uni-wuppertal.de/ubwhsmig/download/pdf/3553853#page=55)). Dùng đúng tốc độ đó thì KB-02, 03, 04 nhanh hơn thực tế 13,9 đến 17,3%, không đạt. Vậy mô hình khớp tổng thời gian một phần nhờ các sai lệch bù nhau.

Phiên bản lõi mô phỏng: `e7485201e00f`, 12 ký tự đầu của mã SHA-256 tính từ toàn bộ mã nguồn và thông số trong `backend/evac`. Kiểm ngày 26/12:

- 40 lượt trong bảng trên chạy lại từ đầu trên lõi này, sau khi gộp phần nhiều chỗ cháy, vật rơi và sửa lỗi tách cặp. Trung bình, nhanh nhất và chậm nhất trùng với 40 lượt ngày 24/12 trên lõi `e8ad712dc46f`. Bốn ca này không có cặp đi cùng và không có sự cố, nên phần vừa gộp không làm đổi kết quả là điều mong đợi, không phải bằng chứng mới.
- Không lượt nào còn người kẹt.
- 293 bài thử đạt, 1 bài bỏ qua vì chỉ chạy trên PostgreSQL.

Cách hiểu và giới hạn: xem [phương pháp luận](phuong-phap-luan.md#kết-quả-bước-2-và-3).

## 2. Tốc độ xuống cầu thang

Đo từ quỹ đạo thực nghiệm của [HERMES](https://doi.org/10.34735/ped.2009.5), trên 4 m giữa cầu thang, không tính lúc đứng chờ:

| Lượt | Mật độ | Số người đo được | Tốc độ theo phương ngang (m/s) | Độ lệch chuẩn |
|---|---|---|---|---|
| TU14 | Rất thấp | 6 | 1,02 | 0,08 |
| TU13 | Thấp | 12 | 0,82 | 0,03 |
| TU12 | Vừa | 15 | 0,52 | 0,03 |
| TU11 | Cao | 21 | 0,61 | 0,05 |

Từ 24/12 code dùng tốc độ riêng cho đi lên và đi xuống bậc của từng nhóm. Người lớn đi xuống 0,71 m/s, vẫn **chậm hơn** 1,02 m/s đo được lúc vắng ở đây, vì khán giả Canada đi chậm hơn người tham gia HERMES.

Số của TU14 chỉ có 6 người nên còn sơ bộ. Chạy lại trong thư mục `backend`, với gói quỹ đạo dạng txt tải từ trang Jülich:

    uv run python -m scripts.measure_stairs <đường dẫn file zip>

## 3. Chặn một cửa

**Đây là khán đài tự dựng, không có số đo thực tế.** Kết quả chỉ dùng để thử phần mềm, không dùng làm số liệu cho sân ESPRIT.

Khán đài giả định có 480 ghế kín chỗ: 10 hàng, 4 cầu thang rộng 1,2 m, 4 cửa rộng 1,2 m, hành lang sâu 5 m. Cửa 1 bị chặn. Hai phương án dùng cùng bộ seed nên so được từng cặp.

| Seed | Đi cửa gần nhất (giây) | Theo phiếu (giây) | Nhanh hơn (giây) | Mật độ cao nhất, cửa gần nhất (người/m²) | Mật độ cao nhất, theo phiếu (người/m²) |
|---|---|---|---|---|---|
| 1 | 129,25 | 113,50 | 15,75 | 5,40 | 3,80 |
| 2 | 133,75 | 118,00 | 15,75 | 5,30 | 3,75 |
| 3 | 131,00 | 119,25 | 11,75 | 5,00 | 3,35 |
| 4 | 131,00 | 117,25 | 13,75 | 5,15 | 3,05 |
| 5 | 132,75 | 115,75 | 17,00 | 5,40 | 3,50 |
| 6 | 132,00 | 114,75 | 17,25 | 5,40 | 3,65 |
| 7 | 130,75 | 114,00 | 16,75 | 5,40 | 3,55 |
| 8 | 130,00 | 116,75 | 13,25 | 4,80 | 3,15 |
| 9 | 128,00 | 115,50 | 12,50 | 5,00 | 3,15 |
| 10 | 130,75 | 114,00 | 16,75 | 5,40 | 3,05 |
| **Trung bình** | **130,9** | **115,9** | **15,1** | **5,2** | **3,4** |

Theo phiếu nhanh hơn ở cả 10 cặp, và không lượt nào còn người bị kẹt. Mật độ đo trong ô 2 m x 2 m ngay trước cửa đông nhất, lấy trung bình 1 giây.

Phiếu đã dùng:

| Khu (cầu thang) | Nửa dưới | Nửa trên |
|---|---|---|
| 1 | Cửa 2 | Cửa 2 |
| 2 | Cửa 3 | Cửa 2 |
| 3 | Cửa 3 | Cửa 3 |
| 4 | Cửa 4 | Cửa 4 |

Kết quả này mới đúng cho một khán đài giả định, một cửa bị chặn và khi mọi người đều làm theo phiếu.

## 4. Thời gian chạy

Một lượt 2.000 người trên khán đài tự dựng mất khoảng 28 phút trên máy của nhóm, đo ngày 19/12.

Khu phía Nam khán đài Đông, 1.400 người, một lượt mất 37 phút khi máy đang chạy cả việc khác. Ước tính cho 20 lượt nằm ở [cấu hình máy](cau-hinh-may.md).

## 5. Chạy thử khán đài Đông

**Lượt cũ ngày 22/12, thông số cũ, seed 1, mở cả 3 lối ra:** 1.400 người ra hết tới hành lang trong **443 giây (7,4 phút)**, không ai kẹt. Mốc của thiết kế là 8 phút.

**Chưa được kết luận là đạt**, vì:
- Mới có một lượt, cần ít nhất 10.
- Tốc độ đi và tốc độ trên cầu thang còn là giả định, chưa chỉnh lại theo số đo thực tế.
- Mọi người cùng một nhóm tốc độ, chưa chia 6 nhóm.
- 1.400 người, chưa phải kín ghế.

## 6. Dữ liệu đặt lên bản 3D có lệch không

Đo ngày 24/12/2026 bằng [`scripts/measure_offset.py`](../backend/scripts/measure_offset.py): lấy tọa độ ghế và lối ra trên mặt bằng làm gốc, so với chỗ ghép ba khu, chỗ engine đặt người ở giây 0 và chỗ bản 3D vẽ. Bản 3D được dựng bằng đúng code đang chạy trên web.

| Khu | Ghế | Lối ra | Ghép tầng, engine, ghế và lối ra 3D | Người trên bản 3D |
|---|---|---|---|---|
| A | 1.454 | 3 | dưới 0,1 mm | lệch nhiều nhất 5 mm |
| VIP | 951 | 2 | dưới 0,1 mm | lệch nhiều nhất 5 mm |
| B | 1.216 | 2 | dưới 0,1 mm | lệch nhiều nhất 5 mm |

5 mm là do vị trí gửi lên web được làm tròn tới xentimét. `tests/test_offset.py` giữ kết quả này và báo lỗi khi đặt sai chỗ một khu.

Phép đo này chỉ nói bản 3D và engine khớp với mặt bằng đã nhập. Nó không nói mặt bằng đã nhập khớp với sân ngoài đời, và độ cao trên 3D chỉ để hiển thị.

## 7. Chưa kiểm chứng

- Chưa có kiểm chứng độc lập cho bộ thông số hiện tại, xem mục 1.
- Chưa so được ca đóng một cánh cửa (KB-06): chưa dựng được mặt bằng đủ căn cứ từ tài liệu HERMES.
- Hai người đi cùng: lúc đông mô hình chưa giữ được họ đi sát nhau. Thử 550 người ở một lối bậc, 23 trên 39 cặp có lúc cách nhau quá 5 m. Bản sửa ngày 24/12 đã có trong lõi `e8ad712dc46f`, giảm nhưng chưa hết: khi khu phía Nam khán đài Đông kín ghế, 71 trên 303 cặp ở 3 lượt vẫn có lúc cách nhau quá 5 m. Quy tắc đợi nhau là giả định, chưa có số đo. Đọc lại hai lượt 400 người: cả 4 lần tách quá 5 m đều xảy ra ở miệng hầm hoặc trong hầm, vì người đi trước không chờ khi có người ngay sau lưng. Đã sửa trong lõi `8cc6e75e035f`: người đi trước vẫn đi nhưng chậm lại và nép vào. Cùng khu kín ghế, 101 cặp, seed 1 từ 25 cặp tách còn 0, seed 2 từ 26 còn 4. Thời gian thoát 483,5 thành 485,8 giây và 476,2 thành 484,8 giây. Mới có 2 lượt, chưa đủ để kết luận về mốc thời gian.
- Khi chặn lối, tách cặp vẫn còn. Khu kín 1.454 ghế, 101 cặp, mỗi ca 1 lượt, seed 1. Bản sửa đầu ngày 26/12 (lõi `7134fbfa3fb2`) có lỗi: người đã ra lối bậc đứng đợi không hạn, vài người đứng ngang nhau làm nghẽn cả lối, nên không dùng số của lõi đó cho ca chặn lối. Lõi `e7485201e00f` cho đợi trên bậc nhiều nhất 30 giây, con số này là giả định.

| Ca | Trước khi sửa: cặp tách, giây ra hết | Lõi `7134fbfa3fb2` | Lõi `e7485201e00f` |
|---|---|---|---|
| Chặn lối 2, theo phiếu | 19, 609 | 7, 604 | 11, 602 |
| Chặn lối 3, tự chọn lối | 24, 927 | 25, 1.121 | 24, 916 |

Ở ca chặn lối 3, người đi trước thường ra lối bậc khi người kia còn cách khoảng 1,5 đến 4,7 m. Dòng người kín nên người sau kẹt ở miệng hàng ghế. Đang chạy đủ 10 lượt mỗi ca.

- Số người ra theo từng giây, nhóm chưa đếm từ video.
- Tốc độ trên bậc của người trẻ, trẻ em và người cần hỗ trợ: chưa có số đo, đang lấy bằng người lớn.
- Thời gian phản ứng 5 đến 70 giây, trung vị 26, lấy từ [Aucoin, 2019, bảng 4.1, trang 51](https://yorkspace.library.yorku.ca/server/api/core/bitstreams/6f2b1fa2-899a-4ec1-b03d-9989fca3bdb8/content#page=62). Số này đo lúc hết trận, không phải lúc sơ tán. Các ca so với HERMES để bằng 0.
- Khoảng cách hàng ghế của khán đài ESPRIT.
