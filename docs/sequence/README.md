# Sequence của backend

Mỗi trang là một luồng nghiệp vụ, gồm bốn phần: sơ đồ, bảng class, vì sao file nằm ở thư mục đó, và mô phỏng còn hạn chế gì ở bước đó. Tên hàm và thứ tự gọi lấy từ code ngày 26/12/2026.

| Luồng | Bắt đầu từ | Kết thúc ở |
|---|---|---|
| [1. Bản vẽ thành mặt bằng](01-mat-bang.md) | File DXF | Mặt bằng đã xác nhận |
| [2. Chốt số người](02-so-nguoi.md) | Vé, cổng, camera | Danh sách khán giả từng ghế |
| [3. Kịch bản và hàng đợi](03-hang-doi.md) | Lối nào chặn, đi cách nào | Worker cầm một lượt để chạy |
| [4. Bên trong một lượt](04-mot-luot-chay.md) | Gói dữ liệu và seed | Thời gian ra hết, khung hình, chỗ ùn |
| [5. Kết luận và duyệt phiếu](05-ket-luan-va-duyet.md) | Kết quả từng lượt | Phiếu được duyệt hoặc trả lại |
| [6. Cháy, vật rơi và LED](06-chay-vat-roi-led.md) | Chỗ bị chặn, giây bắt đầu | Ai đổi đường, đèn chỉ đi đâu |
| [7. Chạy chung cả tầng](07-ca-tang.md) | Nhiều khu trên một mặt bằng | Kết quả từng khu |

## Các thư mục của backend

```mermaid
flowchart LR
  Web["Web<br/>frontend/src"] -->|HTTP| api["api<br/>ghép web, kiểm đăng nhập"]
  api --> nv
  worker["worker.py"] --> nv
  subgraph nv["Nghiệp vụ, mỗi thư mục một việc"]
    accounts["accounts<br/>tài khoản"]
    stands["stands<br/>mặt bằng"]
    audience["audience<br/>số người"]
    scenarios["scenarios<br/>kịch bản"]
    runs["runs<br/>chạy mô phỏng"]
    results["results<br/>kết quả, duyệt"]
  end
  nv --> db["db<br/>bảng dữ liệu"]
  nv --> evac["evac<br/>mô phỏng"]
  evac --> jps["JuPedSim, PedPy"]
```

Trong mỗi thư mục nghiệp vụ, `routes.py` là địa chỉ web, các file còn lại là quy tắc.

| Thư mục | Giữ việc gì | Vì sao tách |
|---|---|---|
| `backend/evac` | Mặt bằng, cách đi lại, chạy JuPedSim, đọc quỹ đạo | Không biết web và database là gì, nên chạy được bằng dòng lệnh và so được với thí nghiệm. `tests/test_structure.py` báo lỗi nếu có file trong này import `api`, `db`, thư mục nghiệp vụ, FastAPI hoặc SQLAlchemy |
| `accounts`, `stands`, `audience`, `scenarios`, `runs`, `results` | Quy tắc nghiệp vụ: ai được làm gì, số người chốt ra sao, thế nào là đạt | API và worker cùng gọi vào đây, nên mỗi quy tắc chỉ viết một lần. Sửa nghiệp vụ nào thì mở thư mục đó |
| `backend/api` | Ghép địa chỉ của các nghiệp vụ thành một web, kiểm đăng nhập, đổi lỗi thành câu cho người dùng | Đổi địa chỉ hay cách gửi dữ liệu thì không đụng tới quy tắc |
| `backend/db` | Bảng, khóa ngoại, các lần đổi cấu trúc | Một chỗ duy nhất biết dữ liệu lưu thế nào, đổi giữa SQLite và PostgreSQL chỉ cần đổi địa chỉ kết nối |

Mọi thay đổi trong `backend/evac` làm đổi mã `CORE` ở `runs/request.py`. Lượt chạy bằng mã cũ được đánh dấu là lõi cũ và không trộn với lượt mới.

## Bước chung của mọi yêu cầu từ web

Các sơ đồ bỏ qua bước này cho gọn. Mỗi yêu cầu đi qua hàm `workflow` trong `api/deps.py`: `auth.authenticate` kiểm phiên đăng nhập, tạo `Workflow(s, actor, x-stand)`, chạy nghiệp vụ, rồi mới `commit`. Có lỗi giữa chừng thì không dòng nào được ghi. `Workflow` ở `workflow.py` gộp các lớp nghiệp vụ `Runs`, `Approvals`, `Live`, `Tiers`.

## Cách đọc phần hạn chế

- **Đã đo:** có số đo thực tế hoặc phép đo đã chạy, kèm nơi xem.
- **Giả định:** nhóm chọn, hoặc lấy số đo ở hoàn cảnh khác.
- **Chưa kiểm chứng:** chưa có gì để so.
