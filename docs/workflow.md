# Workflow

Bản kỹ thuật, có hàm của từng bước, nằm ở [kiến trúc kỹ thuật](kien-truc-ky-thuat.md#trình-tự-một-lượt-chạy).

Thứ tự công việc của **phần kiểm chứng mô hình**, bắt đầu với 300 người tham gia thực nghiệm. Phần mềm đã chạy được nhiều khu cùng tầng. Trước khi dùng số liệu để nghiệm thu, cần kiểm chứng lại sau khi đổi lõi.

Bước sau chỉ bắt đầu khi bước trước có đủ kết quả ở cột bên phải.

```mermaid
flowchart LR
  A[1. Chốt mặt bằng] --> B[2. Chốt đối tượng] --> C[3. Đo thực tế] --> D[4. Mô phỏng và chỉnh<br/>theo KB-01]
  D --> E{5. Kiểm chứng độc lập<br/>KB-02, 03, 04, 06}
  E -->|không đạt| D
  E -->|đạt| F[6. Chạy tình huống<br/>KB-05, KB-07 trở đi] --> G[7. Nghiệm thu]
```

| Bước | Hiện trạng |
|---|---|
| 1. Chốt mặt bằng | Có [bản đề xuất](kich-ban.md#1-mặt-bằng-chung), chờ duyệt |
| 2. Chốt đối tượng | Có [bảng đề xuất](kich-ban.md#2-đối-tượng), chờ duyệt |
| 3. Đo thực tế | Đã tải video HERMES, chưa đếm |
| 4. Mô phỏng và chỉnh | Đã sửa số hàng ghế và tốc độ, chạy lại KB-01 10 lượt ngày 24/12: chậm hơn thực tế 4,6% và 9,8%, đạt nhưng sát ngưỡng 10%. Xem [kết quả](kiem-chung.md) |
| 5. Kiểm chứng độc lập | Chạy lại ngày 24/12, KB-02, 03, 04 lệch 1,4% đến 5,3%. Tốc độ được đổi sau khi đã xem ba ca này nên chúng không còn độc lập. Cần thử thêm ca chưa đụng tới |
| 6. Chạy tình huống | Đã chạy lại KB-11 và KB-12 bằng lõi `e7485201e00f`, mỗi ca 10 lượt. Xem [kết quả](kiem-chung.md). Số trong [nghiệm thu](nghiem-thu.md) là của lõi cũ |
| 7. Nghiệm thu | Có kết luận tạm cho từng kịch bản, chưa có người ký |

- **Bước 4 và 5 tách riêng** vì mô hình được chỉnh theo KB-01. Khớp KB-01 chưa chứng minh được mô hình đúng với ca khác.
- **Bước 5 không đạt** thì quay lại bước 4. Sau khi chỉnh phải chạy lại mọi kịch bản có số đo thực tế, và cần một ca chưa dùng tới để kiểm chứng, ví dụ [khán đài trên cùng sân](https://ped.fz-juelich.de/da/doku.php?id=stairsupper).
- Người ký biên bản ở bước 7 phải khác người chạy mô phỏng.

## Tiến độ sản phẩm

Các phần trong [kiến trúc](kien-truc.md) trên nhánh `khan-dai-san-pham`. Các số ở bước 4 và 5 bên trên là kết quả ngày 24/12.

| Thứ tự | Việc | Đã có | Còn thiếu |
|---|---|---|---|
| 1 | Khán giả | Nhận vé, quét cổng, camera và sự kiện ở ghế qua CSV hoặc API. Chốt theo giờ, ghép cặp, lấy số xe lăn theo vé. Kín ghế thì đầy khoang | Đếm người từ video thực tế |
| 2a | Mô phỏng | Đi theo cặp, lách chỗ kẹt, nép vào ghế nhường người ngược chiều. Xe lăn đi lối phẳng. Thử cửa mở một phần, thứ tự ra, vật rơi và đèn LED | Ảnh hưởng của độ dốc thực tế lên tốc độ |
| 2b | [Vùng cháy](vung-chay.md) | Chặn lối và tìm đường vòng. Chỉ tính khói, khí độc và nhiệt bức xạ khi người dùng nhập số liệu có nguồn | Số liệu cháy của sân, ảnh hưởng của gió và mái |
| 3 | Đánh giá | Một kết luận cho mỗi kịch bản, tự tính số lượt cần chạy, kết quả từng nhóm, hai phiếu, duyệt phiếu | Người có thẩm quyền ký biên bản |
| 4 | Chạy đủ 10 lượt trên khán đài Đông | KB-05 đến KB-08, KB-10 đến KB-12, cùng lõi `e7485201e00f`: [mục 1 và mục 8](kiem-chung.md) | KB-13, KB-14. Lỗi kẹt ở miệng hàng ghế đã sửa ngày 29/12, chạy lại KB-05 đến KB-12 bằng lõi mới |
| 5 | Bản sao số | 3D chiếu lại từng người, camera, chỗ ùn, nhận số camera giả lập trực tiếp | Camera thực tế, tự cập nhật kịch bản |
| 6 | Chạy nhiều máy | Dữ liệu và hàng đợi đã ở PostgreSQL | Kho file dùng chung |
| 7 | Khán đài Đông | Đọc được bản vẽ, đặt được khoang xe lăn giả định | Chờ phép dùng bản vẽ, xác nhận vị trí khoang và lối phẳng, so với mốc 8 phút |
| 8 | Chạy chung cả tầng | Trên web có thể chiếu riêng từng khu hoặc ghép các khu để chạy chung. Có đường nối thì người đi bộ sang được lối khu khác | Đối chiếu với cách chia khu ở KB-07, mục tiêu lệch không quá 5% |

### Chạy chung trên web

1. Mở **Cả tầng** khi đã có ít nhất hai khu cùng sân được đặt trên mặt bằng chung. Mặc định web chiếu các lượt chạy riêng cùng lúc.
2. Ở **Chạy chung các khu**, kỹ sư chọn lối đóng và khu có cháy hoặc vật rơi nếu cần. Chỉ bật LED đổi hướng khi có vật rơi.
3. Chọn tỷ lệ khán giả, số lượt rồi bấm **Chạy**. Giảm tỷ lệ chỉ để xem thử. Lượt chung vào cùng hàng đợi với lượt một khu.
4. Chọn phương án ở **Đang chiếu**. Web chiếu lượt lâu nhất đã xong. Xem giờ người cuối ra, số sang khu khác, số chưa ra và chỗ ùn từng khu. Kiểm tra cả số xe chờ nhân viên.
