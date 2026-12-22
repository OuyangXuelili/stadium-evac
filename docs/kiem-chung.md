# Kết quả kiểm chứng

Cập nhật 22/12/2026. Các số dưới đây lấy từ lượt chạy đã lưu, không làm tròn trước khi tính trung bình.

## 1. So với thí nghiệm thật

Thí nghiệm ở ESPRIT arena (Đức) có 300 người rời khán đài qua cầu thang rộng 1,2 m và cửa hầm rộng 2,4 m. Thí nghiệm này chạy hai lần: **TU21 mất 188 giây, TU25 mất 179 giây** ([HERMES, trang 12](http://ped.fz-juelich.de/experiments/2009.05.12_Duesseldorf_Messe_Hermes/docu/VersuchsdokumentationHERMES.pdf#page=15)).

Đã chạy trên hai mặt bằng, cùng thông số, 3 seed:

| Seed | Mặt bằng cũ (giây) | Mặt bằng ESPRIT, KB-01 (giây) | KB-01 so với TU21 | KB-01 so với TU25 |
|---|---|---|---|---|
| 1 | 189 | 191,5 | +2% | +7% |
| 2 | 186 | 192,2 | +2% | +7% |
| 3 | 186 | 192,5 | +2% | +8% |

- **Mặt bằng cũ** có 12 hàng, ghế chia đều hai bên cầu thang. Khi xem ảnh thí nghiệm thì thấy bố trí này **không giống thật**.
- **Mặt bằng ESPRIT** dựng theo ảnh và Hình 6 của luận văn. Từ nay dùng số của mặt bằng này.

Chạy lại trong thư mục `backend`:

    uv run python -m scripts.validate
    uv run python -m scripts.validate_esprit

Bán kính người và khoảng cách giữ với người phía trước đã được chỉnh theo mốc 185 giây trong [luận văn Lund, trang 44](https://lup.lub.lu.se/student-papers/record/9159312/file/9159313.pdf#page=44), tức là theo chính thí nghiệm này. Hai file trên vẫn in độ lệch so với 185, chưa đổi sang 188 và 179. Vì vậy kết quả chỉ cho thấy mô hình tái hiện được một ca đã biết. Để kiểm chứng độc lập, cần so với các lượt 150, 100 và 75 người của HERMES (107, 79 và 64 giây) mà không chỉnh lại thông số.

## 2. Tốc độ xuống cầu thang

Đo từ quỹ đạo người thật của [HERMES](https://doi.org/10.34735/ped.2009.5), trên 4 m giữa cầu thang, không tính lúc đứng chờ:

| Lượt | Mật độ | Số người đo được | Tốc độ theo phương ngang (m/s) | Độ lệch chuẩn |
|---|---|---|---|---|
| TU14 | Rất thấp | 6 | 1,02 | 0,08 |
| TU13 | Thấp | 12 | 0,82 | 0,03 |
| TU12 | Vừa | 15 | 0,52 | 0,03 |
| TU11 | Cao | 21 | 0,61 | 0,05 |

Code đang để người đi cầu thang bằng nửa tốc độ thường, tức 0,6 m/s kể cả khi vắng. Số đo lúc vắng là khoảng 1,02 m/s, nên **giả định này quá chậm**. Mô hình vẫn ra gần đúng tổng thời gian vì các thông số khác đã được chỉnh bù. Cần đổi tốc độ rồi chỉnh lại KB-01.

Số của TU14 chỉ có 6 người nên còn sơ bộ. Chạy lại trong thư mục `backend`, với gói quỹ đạo dạng txt tải từ trang Jülich:

    uv run python -m scripts.measure_stairs <đường dẫn file zip>

## 3. Chặn một cửa

**Đây là khán đài tự dựng, không có số đo người thật.** Kết quả chỉ dùng để thử phần mềm, không dùng làm số liệu cho sân ESPRIT.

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

Một lượt 2.000 người mất khoảng 28 phút trên máy phát triển, xem [mục Hạ tầng](kien-truc.md#5-hạ-tầng). Hai phương án, mỗi phương án 10 lượt, cần khoảng 9 giờ công máy.

## 5. Chưa kiểm chứng

- Các lượt không dùng để chỉnh thông số (KB-02 đến KB-04).
- Mới có 3 seed cho KB-01, chưa đủ 10.
- Số người ra theo từng giây, nhóm chưa đếm từ video.
- Tốc độ đi 1,2 m/s và giảm một nửa trên cầu thang là giả định, khác số đo thật (1,55 m/s trên đường phẳng, [Burghardt, trang 42](https://elekpub.bib.uni-wuppertal.de/ubwhsmig/download/pdf/3553853#page=55)).
- Thời gian phản ứng 5 đến 70 giây chưa đối chiếu với bài gốc. Các ca so với HERMES để bằng 0.
- Khoảng cách hàng và số hàng ghế của khán đài ESPRIT.
