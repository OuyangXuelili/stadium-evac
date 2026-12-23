# Kiến trúc hệ thống

Bản thiết kế đề xuất, cập nhật 22/12/2026, chờ duyệt. Tài liệu này mô tả hệ thống **sẽ xây**. Phần nào đã có nằm ở [hiện trạng](../README.md#hiện-trạng). Kiến trúc đang chạy, định dạng dữ liệu và API nằm ở [bản kỹ thuật](ky-thuat.md).

## 1. Nhìn nhanh

**Khán đài đầu tiên:** khán đài Đông, khu phía Nam, sân Tottenham Hotspur, 3 lối ra, 1.454 ghế trong mô phỏng.

**Ý chính:** một lượt mô phỏng 1.400 người mất hơn nửa giờ, mà phải chạy ít nhất 10 lượt mới tin được. Vì vậy hệ thống chạy nhiều lượt cùng lúc, rồi gộp thành một kết quả.

![Kiến trúc](hinh/so-do-khoi.png)

**Cách đọc:** bên trái là nguồn dữ liệu và người dùng. Máy chủ ở giữa điều phối. Các lượt màu xanh là phần tính toán nặng. Số 1 đến 4 là các bước trong [data flow](data-flow.md).

Một yêu cầu đi qua hệ thống như sau:
1. Ban quản lý chọn khán đài và cửa bị chặn trên trang web.
2. Máy chủ lấy danh sách khán giả đã chốt, tạo các lượt chạy và đưa vào hàng đợi.
3. Các máy mô phỏng lấy từng lượt ra chạy. Lượt nào lỗi thì chạy lại lượt đó.
4. Phần đánh giá gộp các lượt, tính riêng từng nhóm khán giả, rồi gửi máy chủ lưu lại.
5. Người có quyền xem kết quả và duyệt phiếu.

## 2. Các khối

| Khối | Nhiệm vụ | Công nghệ | Vì sao chọn |
|---|---|---|---|
| Trang web | Chọn ca, xem kết quả, duyệt phiếu | React, TypeScript | Mở bằng trình duyệt, không phải cài |
| Đếm người | Đếm người vào, ra ở cửa hầm | OpenCV | Chạy trong mạng của sân, không gửi video ra ngoài |
| Khán giả | Chốt số người, chia 6 nhóm, ghép người đi kèm | Python | Dùng chung ngôn ngữ với phần mô phỏng |
| Máy chủ | Phân quyền, giữ phiên bản mặt bằng, tạo lượt chạy, duyệt phiếu | FastAPI | Gọi thẳng được phần mô phỏng viết bằng Python |
| Hàng đợi | Giữ các lượt chờ, chạy lại lượt lỗi | Redis, RQ | Tắt máy giữa chừng không mất việc, thêm máy là chạy nhanh hơn |
| Mô phỏng | Tính đường đi của từng người | JuPedSim | Đặt được tốc độ, kích thước, đường đi riêng cho từng người |
| Đánh giá | Gộp các lượt, tính mật độ, so phương án | PedPy, pandas | PedPy là thư viện phân tích đi cùng JuPedSim |
| Cơ sở dữ liệu | Khán giả, kết quả, phiếu | PostgreSQL | Nhiều người dùng và nhiều lượt cùng ghi được. SQLite chỉ cho ghi từng lượt một |
| Kho file | Bản vẽ gốc, vị trí từng người | Kho file kiểu S3 | File lớn, nhiều máy cùng đọc |

Vé và cổng quét nối vào qua file `.csv` trước, sau đó qua API của sân. Hai cách dùng chung một định dạng nên phần còn lại không phải sửa.

## 3. Chạy song song

Một lượt chỉ dùng được một nhân CPU. Mỗi phương án phải chạy ít nhất 10 lượt, nên cách nhanh nhất là **chạy nhiều lượt cùng lúc**, mỗi lượt đủ cả khu.

Đo trên mặt bằng Tottenham, một seed, máy của nhóm đang chạy cả việc khác:

| Cách chạy | Số người | Máy chạy | Thời gian thoát |
|---|---|---|---|
| Cả 3 lối ra trong một lượt | 1.400 | 37 phút | 443 giây |
| Chỉ khu quanh lối ra số 3, đông nhất | 635 | 24 phút | 452 giây |

Tách khu chỉ rút từ 37 xuống 24 phút mà phải chạy thêm hai khu còn lại, nên ở quy mô này **không chia khu**.

**Khi mở rộng tới khán đài lớn hơn** thì mới chia, mỗi khu là các ghế quanh một lối ra, theo 3 quy tắc:
1. **Cửa bị chặn:** gộp khu đó với các khu bên cạnh thành một lượt.
2. **Chung hành lang phía sau:** mô phỏng thêm hành lang, với dòng người ra từ từng khu.
3. **Kiểm tra trước khi dùng:** chạy theo cả hai cách với cùng số người, ít nhất 10 seed. Lệch quá 5% thì không chia.

## 4. Dữ liệu lưu

```mermaid
erDiagram
  VENUE ||--o{ STAND : "gồm"
  STAND ||--o{ STAND_VERSION : "có phiên bản"
  STAND_VERSION ||--o{ SCENARIO : "dùng cho"
  SCENARIO ||--o{ OPTION : "có phương án"
  OPTION ||--o{ RUN : "mỗi seed một lượt"
  OPTION ||--o{ APPROVAL : "được duyệt"
  STAND ||--o{ HEADCOUNT : "có lần chốt số người"
  HEADCOUNT ||--o{ SPECTATOR : "gồm"
  HEADCOUNT ||--o{ SCENARIO : "dùng cho"
```

| Bảng | Nội dung |
|---|---|
| `stand_version` | Mặt bằng đã xác nhận: ghế, cửa, khu xe lăn, lối không bậc, điểm chờ. Không sửa được |
| `headcount` | Số theo vé, số theo camera, số được chốt, lý do nếu lệch |
| `spectator` | Ghế, nhóm, người đi kèm. **Không lưu họ tên, ảnh mặt, tên bệnh** |
| `scenario` | Tên ca, cửa mở, lần chốt số người |
| `option`, `run` | Phương án, seed, phiên bản mô phỏng, kết quả từng nhóm |
| `approval` | Người duyệt, ghi chú, thời điểm |

- **Chạy lại được:** mỗi lượt lưu đủ đầu vào, seed và phiên bản mô phỏng.
- **Quyền:** dữ liệu tách theo từng đơn vị, máy chủ kiểm tra quyền ở mọi yêu cầu.

## 5. Hạ tầng

| Quy mô | Máy | Thời gian |
|---|---|---|
| 300 người, 10 lượt | 4 nhân, RAM 8 GB (máy của nhóm) | khoảng 30 phút, suy từ số đo 3 lượt song song mất 9,5 phút |
| 1.400 người, 2 phương án, mỗi phương án 10 lượt | 4 nhân, RAM 8 GB | khoảng 3 giờ, ước tính |
| Như trên | 8 nhân, RAM 16 GB | khoảng 2 giờ, ước tính |
| Như trên | 20 nhân trở lên, RAM 32 GB | khoảng 40 phút, ước tính |

- **Cách ước tính:** 20 lượt, mỗi lượt 37 phút, mỗi nhân chạy một lượt. RAM là đề xuất.
- **Khán đài đến 15.000 người** chưa có ước tính, phải đo sau khi thử chia khu.
- **CPU quyết định tốc độ**, vì mỗi lượt dùng một nhân. Thêm máy thì nhanh hơn mà không phải sửa code.
- **GPU không cần cho mô phỏng.** Chỉ cần khi đếm người bằng mô hình AI.
- **Kết quả phải có trước trận**, vì chạy mất hàng giờ. Hệ thống dùng để lập phương án, không điều khiển trực tiếp lúc đang sơ tán.

## 6. Phạm vi

**Làm:** một khán đài cho ban quản lý sân. Bắt đầu với khu phía Nam khán đài Đông của Tottenham, thiết kế để mở rộng đến 15.000 người.

**Không làm ở giai đoạn này:** cả sân, khói và lửa, điều khiển sơ tán trực tiếp, nhận diện khuôn mặt, AI agent.
