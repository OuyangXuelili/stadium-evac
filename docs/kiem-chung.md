# Kết quả kiểm chứng

Cập nhật 19/12/2026. Các số dưới đây lấy từ lượt chạy đã lưu, không làm tròn trước khi tính trung bình.

## 1. So với thí nghiệm thật

Thí nghiệm ở ESPRIT arena (Đức) có 300 người rời khán đài qua cầu thang rộng 1,2 m và lối ra rộng 2,4 m. Thời gian thoát hết là 185 giây, theo trang 44 của [luận văn Đại học Lund](https://lup.lub.lu.se/student-papers/record/9159312).

| Lượt (seed) | Mô phỏng (giây) | Lệch so với 185 giây |
|---|---|---|
| 1 | 189 | +2% |
| 2 | 186 | +1% |
| 3 | 186 | +1% |

Chạy lại trong thư mục `backend`:

    uv run python validate.py

Bán kính người và khoảng cách giữ với người phía trước đã được chỉnh theo chính thí nghiệm này. Vì vậy kết quả chỉ cho thấy mô hình tái hiện được một ca đã biết, chưa chứng minh dự đoán đúng ca khác. Cần thêm một thí nghiệm không dùng để chỉnh, ví dụ [bộ dữ liệu cầu thang sân vận động](https://ped.fz-juelich.de/da/doku.php?id=stairslower) của Jülich.

## 2. Chặn một cửa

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

## 3. Thời gian chạy

Một lượt 2.000 người mất khoảng 28 phút trên máy phát triển, xem [mục Quy mô](kien-truc.md#quy-mô). Hai phương án, mỗi phương án 10 lượt, cần khoảng 9 giờ công máy.

## 4. Chưa kiểm chứng

- Thí nghiệm thứ hai, không dùng để chỉnh thông số.
- Tốc độ đi 1,2 m/s, giảm một nửa trên cầu thang, và thời gian phản ứng 5 đến 70 giây đang là giả định.
- Khán đài thật: chưa có bản vẽ và thời gian thoát thực tế.
