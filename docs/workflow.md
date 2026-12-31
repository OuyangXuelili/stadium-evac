# Workflow

Bản kỹ thuật, có hàm của từng bước, nằm ở [kiến trúc kỹ thuật](kien-truc-ky-thuat.md#trình-tự-một-lượt-chạy).

Thứ tự công việc của **phần kiểm chứng mô hình**, bắt đầu với 300 người tham gia thực nghiệm. Phần mềm đã chạy được nhiều khu cùng tầng. Trước khi dùng số liệu để nghiệm thu, cần kiểm chứng lại sau khi đổi lõi.

Bước sau chỉ bắt đầu khi bước trước có đủ kết quả ở cột bên phải.

```mermaid
flowchart LR
  A[1. Chốt mặt bằng] --> B[2. Chốt đối tượng] --> C[3. Đo thực tế] --> D[4. Mô phỏng và chỉnh<br/>theo thí nghiệm 1]
  D --> E{5. Kiểm chứng độc lập<br/>thí nghiệm 2, 3, 4}
  E -->|không đạt| D
  E -->|đạt| F[6. Chạy tình huống<br/>KB-01 đến KB-05] --> G[7. Nghiệm thu]
```

| Bước | Hiện trạng |
|---|---|
| 1. Chốt mặt bằng | Đang dùng ba khu, 3.717 ghế, theo số ghế của thiết kế |
| 2. Chốt đối tượng | Có [bảng đề xuất](doi-tuong.md#chia-số-người-cho-6-nhóm), chờ duyệt |
| 3. Đo thực tế | Đã tải video HERMES, chưa đếm |
| 4. Mô phỏng và chỉnh | Đã sửa số hàng ghế và tốc độ, chạy lại 10 lượt thí nghiệm 1 ngày 30/12: chậm hơn thực tế 4,2% và 9,4%, đạt nhưng sát ngưỡng 10%. Xem [kết quả](kiem-chung.md) |
| 5. Kiểm chứng độc lập | Chạy lại ngày 30/12, thí nghiệm 2, 3, 4 lệch 0,9% đến 4,8%. Tốc độ được đổi sau khi đã xem ba ca này nên chúng không còn độc lập. Cần thử thêm ca chưa đụng tới |
| 6. Chạy tình huống | Xong KB-01 đến KB-05 trên cả khán đài, lõi `355aa298137e`, mỗi kịch bản 10 lượt. Xem [kết quả](kiem-chung.md#8-năm-kịch-bản-trên-cả-khán-đài) |
| 7. Nghiệm thu | [Chưa kịch bản nào đạt](nghiem-thu.md#5-kết-quả-trên-khán-đài-đông), chưa có người ký |

- **Bước 4 và 5 tách riêng** vì mô hình được chỉnh theo thí nghiệm 1. Khớp thí nghiệm 1 chưa chứng minh được mô hình đúng với ca khác.
- **Bước 5 không đạt** thì quay lại bước 4. Sau khi chỉnh phải chạy lại mọi kịch bản có số đo thực tế, và cần một ca chưa dùng tới để kiểm chứng, ví dụ [khán đài trên cùng sân](https://ped.fz-juelich.de/da/doku.php?id=stairsupper).
- Người ký biên bản ở bước 7 phải khác người chạy mô phỏng.

## Tiến độ sản phẩm

Các phần trong [kiến trúc](kien-truc.md) trên nhánh `main`.

| Thứ tự | Việc | Đã có | Còn thiếu |
|---|---|---|---|
| 1 | Khán giả | Nhận vé, quét cổng, camera và sự kiện ở ghế qua CSV hoặc API. Đã nối [lakehouse](data-flow.md#nối-với-lakehouse), dữ liệu giả lập. Chốt theo giờ, ghép cặp, lấy số xe lăn theo vé. Kín ghế thì đầy khoang | Đếm người từ video thực tế |
| 2a | Mô phỏng | Đi theo cặp, lách chỗ kẹt, nép vào ghế nhường người ngược chiều. Xe lăn đi lối phẳng. Thử cửa mở một phần, thứ tự ra, vật rơi và đèn LED | Ảnh hưởng của độ dốc thực tế lên tốc độ |
| 2b | [Vùng cháy](vung-chay.md) | Chặn lối và tìm đường vòng. Chỉ tính khói, khí độc và nhiệt bức xạ khi người dùng nhập số liệu có nguồn | Số liệu cháy của sân, ảnh hưởng của gió và mái |
| 3 | Đánh giá | Một kết luận cho mỗi kịch bản, tự tính số lượt cần chạy, kết quả từng nhóm, hai phiếu, duyệt phiếu | Người có thẩm quyền ký biên bản |
| 4 | Chạy đủ 10 lượt trên khán đài Đông | Năm kịch bản, 50 lượt tự đi, cùng lõi `355aa298137e`: [mục 8](kiem-chung.md#8-năm-kịch-bản-trên-cả-khán-đài) | Sửa lỗi hai người đẩy nhau trong hàng ghế và lỗi cặp đi cùng đứng chặn ở góc lỗ cầu thang. Chạy đủ 10 lượt đi theo phiếu |
| 5 | Bản sao số | 3D chiếu lại từng người, camera, chỗ ùn, nhận số camera giả lập trực tiếp | Camera thực tế, tự cập nhật kịch bản |
| 6 | Chạy nhiều máy | Dữ liệu và hàng đợi đã ở PostgreSQL | Kho file dùng chung |
| 7 | Khán đài Đông | Đọc được bản vẽ, đặt được khoang xe lăn giả định | Chờ phép dùng bản vẽ, xác nhận vị trí khoang và lối phẳng, so với mốc 8 phút |
| 8 | Chạy chung cả tầng | Trên web có thể chiếu riêng từng khu hoặc ghép các khu để chạy chung. Có đường nối thì người đi bộ sang được lối khu khác | Đường từ hành lang ra ngoài sân |

### Chạy chung trên web

1. Mở **Cả tầng** khi đã có ít nhất hai khu cùng sân được đặt trên mặt bằng chung. Mặc định web chiếu các lượt chạy riêng cùng lúc.
2. Ở **Chạy chung các khu**, kỹ sư chọn lối đóng và khu có cháy hoặc vật rơi nếu cần. Chỉ bật LED đổi hướng khi có vật rơi.
3. Chọn tỷ lệ khán giả, số lượt rồi bấm **Chạy**. Giảm tỷ lệ chỉ để xem thử. Lượt chung vào cùng hàng đợi với lượt một khu.
4. Chọn phương án ở **Đang chiếu**. Web chiếu lượt lâu nhất đã xong. Xem giờ người cuối ra, số sang khu khác, số chưa ra và chỗ ùn từng khu. Kiểm tra cả số xe chờ nhân viên.
