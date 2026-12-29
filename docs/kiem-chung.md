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

**KB-05 và KB-06, chạy ngày 27/12 trên cùng lõi `e7485201e00f`, mỗi ca 10 lượt, không ai kẹt:**

| Kịch bản | Người | Đo thực tế (giây) | Mô hình, trung bình (giây) | Nhanh nhất đến chậm nhất | Mô hình so với thực tế | Trong 10% |
|---|---|---|---|---|---|---|
| KB-05, chia nhóm tuổi | 300 | không có | 206,9 | 204,2 đến 212,0 | chậm hơn KB-01 5,2% | không so được |
| KB-06a, mở cả cửa (MU11) | 300 | 94 | 87,7 | 86,2 đến 89,5 | nhanh hơn 6,7% | Đạt |
| KB-06a, đóng một cánh (MU16) | 300 | 138 | 126,4 | 122,8 đến 129,2 | nhanh hơn 8,4% | Đạt, 1 trên 10 lượt lệch quá 10% |
| KB-06b, mở cả cửa (MU21) | 300 | 113 | 105,0 | 103,2 đến 107,5 | nhanh hơn 7,1% | Đạt |
| KB-06b, đóng một cánh (MU24) | 300 | 143 | 129,2 | 125,5 đến 140,2 | nhanh hơn 9,7% | Đạt, sát ngưỡng, 6 trên 10 lượt lệch quá 10% |

- **Mức tăng khi đóng một cánh cửa gần với thực tế, thấp hơn một chút:** KB-06a tăng 44% (thực tế 47%), KB-06b tăng 23% (thực tế 27%).
- **Cả bốn ca KB-06 đều nhanh hơn thực tế**, tức là mô hình cho thời gian ngắn hơn, phía không an toàn. Đừng dùng số này mà không cộng thêm phần dự phòng.
- Không chỉnh thông số nào cho vừa KB-06. Nhưng cửa rộng 2,4 m, đóng một cánh còn 1,2 m và số ghế mỗi hàng là giả định, nên đây chưa phải kiểm chứng độc lập trọn vẹn.

Chạy lại: `python -m scripts.validate_doors 10` trong thư mục `backend`.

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
- Ca đóng một cánh cửa (KB-06): tài liệu HERMES không ghi bề rộng cửa và số ghế mỗi hàng, nhóm phải giả định, xem mục 1.
- Hai người đi cùng: lúc đông mô hình chưa giữ được họ đi sát nhau. Thử 550 người ở một lối bậc, 23 trên 39 cặp có lúc cách nhau quá 5 m. Bản sửa ngày 24/12 đã có trong lõi `e8ad712dc46f`, giảm nhưng chưa hết: khi khu phía Nam khán đài Đông kín ghế, 71 trên 303 cặp ở 3 lượt vẫn có lúc cách nhau quá 5 m. Quy tắc đợi nhau là giả định, chưa có số đo. Đọc lại hai lượt 400 người: cả 4 lần tách quá 5 m đều xảy ra ở miệng hầm hoặc trong hầm, vì người đi trước không chờ khi có người ngay sau lưng. Đã sửa trong lõi `8cc6e75e035f`: người đi trước vẫn đi nhưng chậm lại và nép vào. Cùng khu kín ghế, 101 cặp, seed 1 từ 25 cặp tách còn 0, seed 2 từ 26 còn 4. Thời gian thoát 483,5 thành 485,8 giây và 476,2 thành 484,8 giây. Mới có 2 lượt, chưa đủ để kết luận về mốc thời gian.
- Khi chặn lối, tách cặp vẫn còn. Khu kín 1.454 ghế, 101 cặp, mỗi ca 1 lượt, seed 1. Bản sửa đầu ngày 26/12 (lõi `7134fbfa3fb2`) có lỗi: người đã ra lối bậc đứng đợi không hạn, vài người đứng ngang nhau làm nghẽn cả lối, nên không dùng số của lõi đó cho ca chặn lối. Lõi `e7485201e00f` cho đợi trên bậc nhiều nhất 30 giây, con số này là giả định.

| Ca | Trước khi sửa: cặp tách, giây ra hết | Lõi `7134fbfa3fb2` | Lõi `e7485201e00f` |
|---|---|---|---|
| Chặn lối 2, theo phiếu | 19, 609 | 7, 604 | 11, 602 |
| Chặn lối 3, tự chọn lối | 24, 927 | 25, 1.121 | 24, 916 |

Ở ca chặn lối 3, người đi trước thường ra lối bậc khi người kia còn cách khoảng 1,5 đến 4,7 m. Dòng người kín nên người sau kẹt ở miệng hàng ghế. Kết quả đủ 10 lượt nằm ở mục 8.

- Số người ra theo từng giây, nhóm chưa đếm từ video.
- Tốc độ trên bậc của người trẻ, trẻ em và người cần hỗ trợ: chưa có số đo, đang lấy bằng người lớn.
- Thời gian phản ứng 5 đến 70 giây, trung vị 26, lấy từ [Aucoin, 2019, bảng 4.1, trang 51](https://yorkspace.library.yorku.ca/server/api/core/bitstreams/6f2b1fa2-899a-4ec1-b03d-9989fca3bdb8/content#page=62). Số này đo lúc hết trận, không phải lúc sơ tán. Các ca so với HERMES để bằng 0.
- Khoảng cách hàng ghế của khán đài ESPRIT.

## 8. Các kịch bản KB-07 đến KB-14, mỗi ca 10 lượt

Chạy từ đêm 26/12/2026 bằng lõi `e7485201e00f`, seed 1 đến 10. Khu A kín 1.454 ghế, trừ ca ghi khác. Thời gian tính tới lúc người cuối ra tới hành lang. Mốc của thiết kế là 480 giây. Chỉ ghi ca đã đủ 10 lượt. Lượt còn người kẹt được báo riêng, không tính vào trung bình, nhanh nhất và chậm nhất.

<!--KQ-->
| Ca | Người | Lượt | Trung bình (giây) | Nhanh nhất | Chậm nhất | Lượt quá 480 giây | Lượt còn người kẹt | Cặp tách quá 5 m |
|---|---|---|---|---|---|---|---|---|
| KB-07, khu VIP | 951 | 10 | 289,4 | 285,0 | 293,2 | 0 trên 10 | 0 | không đo |
| KB-07, khu B | 1.216 | 10 | 488,6 | 474,5 | 506,2 | 9 trên 10 | 0 | không đo |
| KB-07, cả tầng cùng ra | 3.621 | 10 | 503,9 | 495,5 | 530,8 | 10 trên 10 | 0 | không đo |
| KB-08, xe lăn | 1.170 | 10 | 428,7 | 419,8 | 435,0 | 0 trên 10 | 0 | 0,7 trên 81 (0 đến 2) |
| KB-10, 7 người cần đi kèm | 1.454 | 10 | 492,4 | 481,2 | 503,0 | 10 trên 10 | 0 | 2,3 trên 94 (0 đến 4) |
| KB-10, 14 người | 1.454 | 10 | 487,4 | 481,0 | 497,5 | 10 trên 10 | 0 | 2,7 trên 100 (1 đến 5) |
| KB-10, 35 người | 1.454 | 10 | 493,4 | 480,5 | 505,0 | 10 trên 10 | 0 | 2,1 trên 120 (0 đến 4) |
| KB-11, mở 3 lối, tự đi | 1.454 | 10 | 494,0 | 479,2 | 516,8 | 9 trên 10 | 0 | 1,9 trên 101 (0 đến 4) |
| KB-11, mở 3 lối, theo phiếu | 1.454 | 10 | 401,3 | 390,0 | 413,5 | 0 trên 10 | 0 | 5,1 trên 101 (3 đến 8) |
| KB-12, chặn lối 1, tự đi và theo phiếu | 1.454 | 10 | 584,3 | 574,8 | 591,5 | 10 trên 10 | 0 | 2,7 trên 101 (1 đến 5) |
| KB-12, chặn lối 2, tự đi | 1.454 | 10 | 660,1 | 649,2 | 672,5 | 10 trên 10 | 0 | 8,0 trên 101 (3 đến 12) |
| KB-12, chặn lối 2, theo phiếu | 1.454 | 10 | 618,9 | 591,8 | 690,5 | 10 trên 10 | 0 | 15,5 trên 101 (8 đến 20) |
| KB-12, chặn lối 3, tự đi | 1.454 | 10 | 962,2 | 913,5 | 1.012,8 | 9 trên 9 | 1 (18 người) | 24,5 trên 101 (17 đến 31) |
| KB-12, chặn lối 3, theo phiếu | 1.454 | 10 | 769,7 | 727,5 | 849,5 | 10 trên 10 | 0 | 17,4 trên 101 (13 đến 21) |
<!--/KQ-->

**KB-07, từng khu chạy riêng so với cả tầng cùng ra** (cùng seed 1 đến 10, không có khoang xe lăn, không ai kẹt):

| Khu | Người | Chạy riêng, trung bình (giây) | Cả tầng cùng ra, trung bình (giây) | Nhanh nhất đến chậm nhất khi cùng ra | Mốc (giây) | Lượt quá mốc, riêng và chung |
|---|---|---|---|---|---|---|
| Khu A | 1.454 | 494,0 | 500,5 | 476,8 đến 530,4 | 480 | 9 và 9 trên 10 |
| Khu VIP | 951 | 289,4 | 288,2 | 280,0 đến 291,6 | 360 | 0 và 0 trên 10 |
| Khu B | 1.216 | 488,6 | 494,2 | 479,6 đến 506,8 | 480 | 9 và 9 trên 10 |

- **KB-07: khu A và khu B quá mốc 480 giây ở 9 trên 10 lượt, chạy riêng hay chung đều vậy.** Khu VIP kịp mốc 360 giây ở cả 10 lượt. Cả tầng cùng ra thì trung bình khu A lâu hơn 6,5 giây và khu B 5,6 giây, nhưng không phải lượt nào cũng lâu hơn (7 và 8 trên 10), nên chưa kết luận được là ra chung làm chậm. Không ai chuyển sang khu khác.
- **KB-08: cả 16 người dùng xe lăn ra được lối không bậc ở cả 10 lượt.** Người cuối ra trung bình ở giây 109,0, chậm nhất 133,6. Cả khu 1.170 người ra hết trước mốc 480 giây ở mọi lượt. Khu này ít người hơn vì hai khoang xe lăn (10 và 6 xe) chiếm chỗ ghế. Vị trí hai khoang là đề xuất, chưa phải hiện trạng.
- **KB-10 chưa đạt tiêu chí "không ai tách khỏi người đi kèm".** Số lượt có người cần đi kèm từng cách người đi cùng quá 5 m: 5, 4 và 6 trên 10 lượt ở mức 7, 14 và 35 người. Nhiều nhất là 3 người trong một lượt. Cả 30 lượt đều quá mốc 480 giây, trung bình 487 đến 493 giây, gần bằng KB-11 cùng số người (494 giây).
- **Ba mức của KB-10 ra gần bằng nhau, chưa nói được là nhóm này không ảnh hưởng tới thời gian.** Chưa có số đo tốc độ trên bậc của họ nên mô hình lấy bằng người lớn, còn trên đường phẳng thì họ đi theo người chậm hơn trong cặp.
- Các ca này chưa có số đo thực tế để so, nên không nói được lệch bao nhiêu phần trăm.
- **KB-11: đi theo phiếu kịp mốc 480 giây ở cả 10 lượt, tự đi thì 9 trên 10 lượt quá mốc.** Phiếu nhanh hơn ở cả 10 cặp cùng seed, trung bình 92,7 giây.
- **KB-12: chặn một lối khi kín ghế thì cả 50 lượt đều không kịp mốc 480 giây**, kể cả khi đi theo phiếu. Chặn lối 1 thì phiếu trùng hệt cách tự đi nên chỉ chạy một cách.
- **KB-12, chặn lối 2: chưa nói được phiếu nhanh hơn.** Phiếu nhanh hơn ở 9 trên 10 cặp cùng seed, riêng seed 2 chậm hơn 41 giây (690,5 so với 649,2). Số cặp bị tách cũng nhiều hơn, 15,5 so với 8,0.
- **KB-12, chặn lối 3: phiếu nhanh hơn ở cả 9 cặp so được**, trung bình 195,1 giây. Seed 7 không so vì cách tự đi còn người kẹt.
- **Cặp đi cùng vẫn bị tách, nhiều nhất khi chặn lối 3.** Bản sửa ngày 26/12 chỉ giảm được một phần, xem mục 7.
- **Chặn lối 3, tự đi, seed 7: còn 18 người kẹt** ở hàng ghế cạnh lối bậc 2, chương trình dừng ở giây 1.069. Đây là lỗi của mô hình, không phải do đông: ba người chèn nhau ngang miệng hàng rộng 0,55 m. Quy tắc lách thu người lại và giảm luôn lực đẩy, nên họ đứng cân bằng mãi, kể cả khi lối bậc đã vắng. Lõi hiện tại chưa sửa.
