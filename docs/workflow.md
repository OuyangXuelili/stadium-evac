# Workflow

Bản kỹ thuật, có hàm của từng bước, nằm ở [kiến trúc, phần kỹ thuật](kien-truc.md#b3-trình-tự-một-lượt-chạy).

Thứ tự công việc của **phần kiểm chứng mô hình** với 300 người tham gia thực nghiệm. Đạt phần này mới chuyển sang cả khán đài, theo thứ tự ở [phần dưới](#tiến-độ-sản-phẩm).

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
| 5. Kiểm chứng độc lập | Chạy lại ngày 24/12 với lõi mới: KB-02, 03, 04 lệch 1,4% đến 5,3%. Tốc độ được đổi sau khi đã xem ba ca này nên chúng không còn độc lập. Cần thử thêm ca chưa đụng tới |
| 6. Chạy tình huống | Đã chạy KB-11 và KB-12 với 5 nhóm khán giả, nhưng đó là số của lõi cũ, phải chạy lại với lõi mới. Xem [kết quả](nghiem-thu.md) |
| 7. Nghiệm thu | Có kết luận tạm cho từng kịch bản, chưa có người ký |

- **Bước 4 và 5 tách riêng** vì mô hình được chỉnh theo KB-01. Khớp KB-01 chưa chứng minh được mô hình đúng với ca khác.
- **Bước 5 không đạt** thì quay lại bước 4. Sau khi chỉnh phải chạy lại mọi kịch bản có số đo thực tế, và cần một ca chưa dùng tới để kiểm chứng, ví dụ [khán đài trên cùng sân](https://ped.fz-juelich.de/da/doku.php?id=stairsupper).
- Người ký biên bản ở bước 7 phải khác người chạy mô phỏng.

## Tiến độ sản phẩm

Thứ tự xây các khối trong [kiến trúc](kien-truc.md). Nhánh `main` hiện là prototype.

| Thứ tự | Việc | Đã có | Còn thiếu |
|---|---|---|---|
| 1 | Khán giả | Đọc vé, quét cổng, camera từ CSV, báo mọi dòng sai; chốt số người; đặt số từng nhóm; 5 nhóm tốc độ, đi theo cặp | AI đếm từ video, người dùng xe lăn |
| 2 | Mô phỏng | Tốc độ từng nhóm, nhiều lượt cùng lúc, tìm điểm chết, tính vị trí camera; vật rơi khi cháy, đèn LED đổi hướng, cửa mở một phần, ai ra trước | Lối không bậc, độ dốc khán đài |
| 3 | Đánh giá | Một kết luận cho mỗi kịch bản, tự tính số lượt cần chạy, kết quả từng nhóm, hai phiếu, duyệt phiếu | Người có thẩm quyền ký biên bản |
| 4 | Chạy đủ 10 lượt trên khán đài Đông | Kết quả ở [nghiệm thu](nghiem-thu.md#5-kết-quả-trên-khán-đài-đông) | Đủ lượt cho KB-11 và KB-12 |
| 5 | Bản sao số | 3D chiếu lại từng người, camera, điểm chết, nhận số camera giả lập trực tiếp | Camera thực tế, tự cập nhật kịch bản |
| 6 | Chạy nhiều máy | Dữ liệu đã ở PostgreSQL từ ngày 23/12 | Hàng đợi, kho file |
| 7 | Khán đài Đông | Bản vẽ đã đọc được vào phần mềm | Chờ phép dùng bản vẽ, khu xe lăn, so với mốc 8 phút |
| 8 | Chia khu cho khán đài lớn | Chưa có | KB-07, lệch không quá 5% |
