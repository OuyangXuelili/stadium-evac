# Kiến trúc hệ thống

Cập nhật 24/12/2026. [Phần A](#a-tổng-quan) dành cho mọi người, không cần biết lập trình. [Phần B](#b-kỹ-thuật) dành cho người làm phần mềm. Dữ liệu đi thế nào nằm ở [data flow](data-flow.md), máy cần dùng nằm ở [cấu hình máy](cau-hinh-may.md), việc nào đã xong nằm ở [tiến độ](workflow.md#tiến-độ-sản-phẩm).

## A. Tổng quan

### A1. Hệ thống gồm những gì

**Khán đài đầu tiên:** [khán đài Đông, khu phía Nam](kich-ban.md#1-mặt-bằng-chung), mặt bằng tham khảo bản vẽ, 3 lối ra, 1.454 ghế trong mô phỏng.

**Ý chính:** một lượt mô phỏng kín ghế mất khoảng 12 phút, mà phải chạy ít nhất 10 lượt mới tin được. Vì vậy hệ thống chạy nhiều lượt cùng lúc, rồi gộp thành một kết quả.

![Kiến trúc](hinh/so-do-khoi.png)

**Cách đọc:** bên trái là nguồn dữ liệu và người dùng. Máy chủ API ghi lượt chờ vào PostgreSQL, chương trình mô phỏng (viền xanh) tự lấy ra chạy. Nét đứt là phần chưa nối với bên ngoài: camera trực tiếp và agent. Đường đi của dữ liệu nằm ở [data flow](data-flow.md).

Một yêu cầu đi qua hệ thống như sau:
1. Ban quản lý chọn khán đài và cửa bị chặn trên trang web.
2. Máy chủ lấy danh sách khán giả đã chốt, tạo các lượt chạy và đưa vào hàng đợi.
3. Chương trình mô phỏng lấy từng lượt ra chạy, phân tích rồi lưu kết quả. Lượt nào dở thì chạy lại lượt đó.
4. Máy chủ gộp các lượt, xem riêng từng nhóm khán giả và kết luận.
5. Người có quyền xem kết quả và duyệt phiếu.

### A2. Các khối và lý do chọn công nghệ

| Khối | Nhiệm vụ | Công nghệ | Vì sao chọn |
|---|---|---|---|
| Trang web | Chọn ca, xem kết quả, duyệt phiếu | React, TypeScript | Mở bằng trình duyệt, không phải cài |
| Đếm người | Nhận số người vào, ra ở cửa hầm | File `.csv` hoặc API | Dùng số đếm có sẵn của camera. Tự đếm từ video thì chưa làm |
| Khán giả | Chốt số người, chia 6 nhóm, ghép người đi kèm | Python | Dùng chung ngôn ngữ với phần mô phỏng |
| Máy chủ | Phân quyền, giữ phiên bản mặt bằng, tạo lượt chạy, duyệt phiếu | FastAPI | Gọi thẳng được phần mô phỏng viết bằng Python |
| Hàng đợi | Giữ các lượt chờ, chạy lại lượt dở | Bảng trong PostgreSQL | Tắt máy giữa chừng không mất việc, không phải nuôi thêm Redis |
| Mô phỏng | Tính đường đi của từng người | JuPedSim | Đặt được tốc độ, kích thước, đường đi riêng cho từng người |
| Phân tích, đánh giá | Tìm điểm chết, tính thời gian từng nhóm, gộp các lượt, so phương án | PedPy | PedPy là thư viện phân tích đi cùng JuPedSim |
| Cơ sở dữ liệu | Khán giả, kết quả, phiếu | PostgreSQL | Nhiều người dùng và nhiều lượt cùng ghi được. SQLite chỉ cho ghi từng lượt một |
| Kho file | Vị trí từng người theo thời gian | Thư mục `backend/data` | Đủ cho một máy. Nhiều máy thì chuyển sang kho kiểu S3 |
| Hàm hỏi đáp | Trả số liệu đã có cho agent, chỉ đọc | Python, `services/ask.py` | Agent không tự bịa số. Chưa chọn mô hình ngôn ngữ |

Vé và cổng quét nối vào qua file `.csv` trước, sau đó qua API của sân. Hai cách dùng chung một định dạng nên phần còn lại không phải sửa.

### A3. Phạm vi

**Làm:** một khán đài cho ban quản lý sân. Bắt đầu với khu phía Nam khán đài Đông, mặt bằng tham khảo bản vẽ, thiết kế để mở rộng đến 15.000 người.

**Không làm ở giai đoạn này:** cả sân, khói và lửa, điều khiển sơ tán trực tiếp và nhận diện khuôn mặt.

## B. Kỹ thuật

### B1. Kiến trúc đang chạy

![Kiến trúc: trình duyệt, tiến trình API, chương trình mô phỏng, lưu trữ](hinh/kien-truc-ky-thuat.png)

| Thành phần | Công nghệ | Cổng | Giữ trạng thái không | Khi bị tắt |
|---|---|---|---|---|
| Web | React 19, TypeScript, Vite, three.js | 5174 | Không | Mở lại là dùng tiếp |
| API | FastAPI, uvicorn, SQLAlchemy, Alembic | 8001 | Không, phiên đăng nhập nằm trong database | Lượt đang chạy vẫn chạy tiếp |
| `worker.py` | Python, JuPedSim, PedPy, mỗi lượt một tiến trình con | Không mở cổng | Không, tiến độ nằm trong database | Lượt dở quay lại hàng đợi, chạy lại cùng seed |
| Database | PostgreSQL 17 trong Docker | 5434 | Có | API và worker báo lỗi tới khi database lên lại |
| Kho file | `backend/data` trên ổ đĩa | Không | Có | Không xem lại được 3D, kết quả số vẫn còn |

API và worker không gọi nhau, chỉ trao đổi qua database. Kho file đang nằm trên ổ đĩa, nên API và worker phải ở cùng một máy.

### B2. Quyết định thiết kế

| Quyết định thiết kế | Lý do | Điều kiện thay đổi |
|---|---|---|
| Song song theo lượt, không chia nhỏ một lượt | JuPedSim chạy một luồng. Các lượt độc lập nên thêm nhân là nhanh thêm | Khán đài trên 5.000 người |
| Hàng đợi nằm trong database, `worker.py` lấy lượt ra chạy | Không phải cài thêm Redis. Tắt web hay tắt máy đều không mất lượt. Lượt chạy tính bằng phút nên hỏi database mỗi giây là đủ | Khi có hàng chục máy cùng lấy việc: chuyển sang Redis và RQ |
| PostgreSQL 17 trong Docker. Không có `backend/.env` thì dùng SQLite | Nhiều lượt cùng ghi, khóa ngoại chặn ghế và khán giả sai | Khi dữ liệu vượt một máy |
| Phân tích trong tiến trình con | Không chuyển gần một triệu dòng qua lại giữa hai tiến trình | |
| Polling định kỳ, không dùng WebSocket | Tiến độ chỉ đổi mỗi 2 giây | Khi camera thực tế gửi với tần suất cao hơn |

### B3. Trình tự một lượt chạy

```mermaid
sequenceDiagram
  participant W as Web
  participant A as API
  participant D as Database
  participant P as worker.py
  W->>A: POST /scenarios/{id}/runs {mode, plan, repeats}
  A->>A: check_plan, kiểm quyền
  A->>D: Option + n Run (queued, seed 1..n)
  A-->>W: 202
  P->>D: lấy lượt chờ cũ nhất, ghi running và tên người giữ
  loop trong lúc chạy
    P->>D: tiến độ mỗi 2 giây, báo còn sống mỗi 10 giây
    W->>A: GET /scenarios/{id}/comparison
  end
  P->>P: analyse(), ghi frames.json.gz
  P->>D: done, summary
  W->>A: GET comparison
  A->>A: conclude() trên mọi lượt
  A-->>W: verdict {state, fit.runs_needed}
  opt chưa kết luận
    W->>A: POST /options/{id}/extend
    A->>D: thêm Run, seed n+1..
  end
```

Trạng thái một lượt: `queued → running → done | failed | canceled`. Hủy thì ghi `canceled`, tiến trình chạy thấy ở lần ghi kế tiếp và tự dừng.

Người giữ lượt im quá 60 giây thì lượt quay lại `queued` và chạy lại từ đầu với đúng seed cũ, nên kết quả không đổi. Người giữ cũ có tỉnh lại cũng không ghi đè được. Một lượt làm chết tiến trình 3 lần thì thành `failed`, thường là do thiếu RAM. Lượt tạo bằng lõi khác lõi đang mở thì báo lỗi chứ không chạy. Lượt của bộ tính sẵn (`later`) nhường các lượt vừa bấm trên web.

### B4. Chạy song song và mở rộng

Một lượt chỉ dùng được một nhân CPU. Mỗi phương án phải chạy ít nhất 10 lượt, nên cách nhanh nhất là **chạy nhiều lượt cùng lúc**, mỗi lượt đủ cả khu.

Đo trên mặt bằng khu phía Nam bằng lõi cũ, trước khi tăng tốc, một seed. Nay một lượt kín ghế còn khoảng 12 phút, nhưng tỷ lệ giữa hai cách vẫn dùng được để so:

| Cách chạy | Số người | Máy chạy | Thời gian thoát |
|---|---|---|---|
| Cả 3 lối ra trong một lượt | 1.400 | 37 phút | 443 giây |
| Chỉ khu quanh lối ra số 3, đông nhất | 635 | 24 phút | 452 giây |

Tách khu chỉ rút từ 37 xuống 24 phút mà phải chạy thêm hai khu còn lại, nên ở quy mô này **không chia khu**.

**Khi mở rộng tới khán đài lớn hơn** thì mới chia, mỗi khu là các ghế quanh một lối ra, theo 3 quy tắc:
1. **Cửa bị chặn:** gộp khu đó với các khu bên cạnh thành một lượt.
2. **Chung hành lang phía sau:** mô phỏng thêm hành lang, với dòng người ra từ từng khu.
3. **Kiểm tra trước khi dùng:** chạy theo cả hai cách với cùng số người, ít nhất 10 seed. Lệch quá 5% thì không chia.

### B5. Lõi mô phỏng

Lõi nằm ở `backend/evac`. `from_stand.py` đổi khán đài sang định dạng chung, `core.py` chạy vòng lặp, `engine.py` là chỗ duy nhất gọi JuPedSim. Đổi thư viện mô phỏng thì chỉ viết lại `engine.py`. Thông số người đi bộ và nguồn nằm ở `thong_so/khan_dai.json`.

| Thông số | Giá trị | Nguồn |
|---|---|---|
| Bước thời gian | 0,05 giây | Ở 0,1 giây có người bị đẩy ra ngoài mặt bằng |
| Bán kính người, khoảng cách thời gian | 0,15 m; 0,8 giây | Chỉnh theo KB-01 |
| Lực đẩy của tường | 1 | Mặc định 5 làm kẹt hàng ghế |
| Lúc đứng dậy | lognormal, trung vị 26 giây, σ = 0,61, cắt ở 5 và 70 | Aucoin, 2018 |
| Tốc độ | chuẩn theo nhóm, cắt ở 0,5 và 2,0 m/s. Trên bậc: lên 0,77 m/s, xuống 0,71 m/s, người già 0,55 và 0,50 m/s | Chin và cộng sự; tốc độ trên bậc theo SFPE Europe số 19, bảng 2. Người trẻ, trẻ em, người cần đi kèm lấy bằng người lớn, là giả định |
| Xử lý hai người chặn nhau | ai đứng yên quá 10 giây (đi chưa tới 0,1 m) mà trong 1 m phía trước không còn ai, thì bán kính 0,15 còn 0,12 m và lực bị người khác đẩy 8 còn 2, tới khi đi được 0,4 m | Giả định. Không có quy tắc này thì hai người ở hai bên miệng hàng ghế nhường nhau mãi |
| Đi theo cặp | cách nhau quá 2 m thì người trước còn 30% tốc độ | Giả định |
| Phóng to hình học | 1,5 lần | Tầm dò của JuPedSim ghi cứng 3 m và 4 m. Phóng to để tầm dò thực tế còn 2 m, nhanh hơn 2,5 đến 3,5 lần |

Vòng lặp: mỗi 0,25 giây mô phỏng thì cho người tới giờ đứng dậy, chuyển người vừa tới lối bậc sang đường ra, cập nhật tốc độ, rồi chạy 5 bước JuPedSim. Dừng khi hết người, khi 90 giây không ai ra (coi là kẹt), hoặc sau 1.800 giây.

**Chi phí:** tăng nhanh hơn số người, vì người ở lại lâu hơn và đứng dày hơn. Từ 727 lên 1.454 người (gấp 2) thì CPU tăng khoảng 4 lần.

`suggest_plan` tìm phiếu bằng thuật toán leo đồi (hill climbing): chuyển một khu hoặc đổi chỗ hai khu, giữ cách nào làm hàng chờ dài nhất ngắn lại, dừng khi không cải thiện được. Đây là ước tính nhanh, không bảo đảm tối ưu. Con số cuối luôn do mô phỏng tính.

### B6. API chính

| Lệnh | Vai trò | Việc |
|---|---|---|
| `POST /drawings` | Kỹ sư | DXF thành `spec` |
| `POST /stand-versions/{id}/confirm` | Kỹ sư | Khóa mặt bằng |
| `POST /headcounts`, `/headcounts/{id}/choose` | Kỹ sư | Chốt số người, chọn nguồn khi lệch quá 5% |
| `POST /stand-versions/{id}/scenarios` | Kỹ sư | Tạo kịch bản |
| `POST /scenarios/{id}/runs` | Kỹ sư | Chạy 1 đến 65 lượt |
| `POST /options/{id}/extend` | Kỹ sư | Chạy thêm đúng số lượt còn thiếu |
| `GET /queue` | Mọi vai trò | Số lượt chờ, đang chạy, chương trình chạy có mở không |
| `GET /scenarios/{id}/comparison` | Mọi vai trò | Kết quả hai cách đi, kết luận |
| `POST`, `GET /scenarios/{id}/live` | Kỹ sư gửi | Số camera trực tiếp |
| `POST /headcounts/check` | Kỹ sư | Kiểm file, trả mọi dòng sai, không lưu |
| `POST /scenarios/{id}/leds`, `/leds/confirm` | Kỹ sư | Tính hướng đèn LED, xác nhận |
| `GET /scenarios/{id}/leds` | Mọi vai trò | Lệnh đèn đã xác nhận |
| `POST /options/{id}/submit`, `approve`, `reject` | Kỹ sư, người duyệt | Duyệt phiếu |
| `GET /runs/{id}/frames` | Mọi vai trò | Khung hình để chiếu lại |

Mọi truy vấn lọc theo `organization_id`. Header `x-stand` chọn khu khán đài đang xem, bỏ trống thì dùng khu mặc định. Lệnh ghi phải có header `x-csrf-token`.

### B7. Bảo mật

- **Mật khẩu** băm bằng Argon2. Phiên đăng nhập dài 12 giờ, token chỉ lưu dạng băm.
- **Bốn vai trò:** quản trị, kỹ sư, người duyệt, người xem. Máy chủ kiểm vai trò ở mọi lệnh, người chạy mô phỏng không tự duyệt phiếu.
- **Chống dò mật khẩu:** 5 lần sai cùng tài khoản hoặc 30 lần sai cùng địa chỉ mạng trong 15 phút thì phải đợi.
- **Dữ liệu cá nhân:** không lưu họ tên, ảnh, tên bệnh, mã vé.
- **Triển khai ra ngoài:** phải dùng HTTPS và đổi mật khẩu database trong `docker-compose.yml`.

### B8. Lỗi và cách xử lý

| Lỗi | Hệ thống làm | Còn thiếu |
|---|---|---|
| Một lượt chạy lỗi | Lượt đó `failed`, các lượt khác vẫn chạy, có nút chạy lại | |
| Còn người kẹt | Không tính vào trung bình, kết luận không đạt | |
| Tắt web hoặc tắt máy giữa chừng | Tắt web thì lượt vẫn chạy tiếp. Tắt máy thì lượt dở chạy lại từ đầu, cùng seed | |
| Thiếu RAM | Số lượt cùng lúc tính theo cả nhân và RAM, máy 8 GB chạy 2 lượt. Chưa đo RAM còn trống lúc chạy | Đang mở nhiều chương trình thì đặt `EVAC_WORKERS=1`, hoặc mở `worker.py --luot 1` |
| Mất số camera trực tiếp | Trang ghi số cũ bao nhiêu giây | |
