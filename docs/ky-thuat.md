# Data flow và kiến trúc kỹ thuật

Bản tóm tắt nằm ở [data-flow.md](data-flow.md) và [kien-truc.md](kien-truc.md). Tài liệu này mô tả luồng xử lý và kiến trúc theo code, cập nhật ngày 23/12/2026. Dấu * là phần đang hoàn thiện, **chưa có trên nhánh này**.

## 1. Data flow mức 1

![Data flow: tám bước xử lý với đầu vào, hàm, đầu ra và nơi lưu trữ](hinh/data-flow-ky-thuat.png)

Bước 6 và 7 chạy trong tiến trình con. Các bước còn lại chạy trong tiến trình API.

## 2. Hợp đồng dữ liệu

| Dữ liệu | Định dạng | Ràng buộc |
|---|---|---|
| Mặt bằng `spec` | JSON: `concourse` (đa giác, mét), `obstacles[]`, `aisles[[x1, x2, dài]]`, `seats[[x, y]]`, `doors[[x1, x2]]` | Bản đã xác nhận không sửa được. Mẫu đang dùng: 1.454 ghế, 3 lối bậc, 3 cửa |
| `ve.csv` | `ma_ve, khoi, hang, ghe, loai_ve, ho_tro, ma_ve_di_kem`, thêm `hang_ve` * nếu có | UTF-8, có tiêu đề, ghế không trùng, hạng vé đúng khu |
| `quet-cong.csv` | `ma_ve, cong, gio` | Mã vé phải có trong `ve.csv` |
| `camera.csv` | `gio, loi_ra, vao, ra` | Tổng vào trừ tổng ra là số người trên khán đài |
| Khán giả `people[]` | `{seat, group, mate}` | `seat` là chỉ số trong `spec.seats` |
| Đầu vào của engine * | JSON `EngineInput`, lấy tại `GET /scenarios/{id}/engine-input` | Có mã băm SHA-256, lưu ở `options.input_hash` |
| Phiếu `plan` | `{"3-trai-duoi": "2"}` | Khóa là khối, bên, nửa. Không cho hai dòng người đi ngược chiều cắt nhau |
| Quỹ đạo | SQLite, bảng `trajectory_data(frame, id, pos_x, pos_y, ori_x, ori_y)` | Đơn vị mét. 5 Hz, trên 600 người thì 2,5 Hz. Xóa sau khi phân tích |
| Khung hình cho web | gzip JSON `{fps, frames: [[[x, y, s]]]}` | `s`: 0 đang đi, 1 đứng chờ, 2 còn ngồi. Lấy một nửa số khung |
| Số camera trực tiếp | `POST {"at": giây, "out": {"1": n}}` | Cộng dồn từ lúc báo động |

**Kích thước:** lượt KB-11 seed 1 có 933.896 dòng quỹ đạo, 60 MB SQLite, còn 1,7 MB sau khi bớt khung và nén. Các mức khác ở [bảng đo](tai-nguyen.md).

## 3. Kiến trúc đang chạy

![Kiến trúc: trình duyệt, tiến trình API, tiến trình con, lưu trữ](hinh/kien-truc-ky-thuat.png)

| Quyết định thiết kế | Lý do | Điều kiện thay đổi |
|---|---|---|
| Song song theo lượt, không chia nhỏ một lượt | JuPedSim chạy một luồng. Các lượt độc lập nên thêm nhân là nhanh thêm | Khán đài trên 5.000 người |
| `ProcessPoolExecutor` trong API | Không phải cài thêm gì ở máy cá nhân | Khi chạy nhiều máy: chuyển sang Redis và RQ |
| SQLite ở môi trường hiện tại, PostgreSQL * khi triển khai | Nhiều lượt cùng ghi, khóa ngoại chặn ghế và khán giả sai | Khi dữ liệu vượt một máy |
| Phân tích trong tiến trình con | Không chuyển gần một triệu dòng qua lại giữa hai tiến trình | |
| Polling định kỳ, không dùng WebSocket | Tiến độ chỉ đổi mỗi 2 giây | Khi camera thực tế gửi với tần suất cao hơn |

## 4. Trình tự xử lý một lượt chạy

```mermaid
sequenceDiagram
  participant W as Web
  participant A as API
  participant D as Database
  participant P as Tiến trình con
  W->>A: POST /scenarios/{id}/runs {mode, plan, repeats}
  A->>A: check_plan, kiểm quyền
  A->>D: Option + n Run (queued, seed 1..n)
  A-->>W: 202
  A->>P: execute(run_id, seed)
  P->>D: running
  loop mỗi 2 giây
    P->>D: sim_time, remaining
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

Trạng thái một lượt: `queued → running → done | failed | canceled`. Hủy thì ghi `canceled`, tiến trình con thấy ở lần ghi kế tiếp và tự dừng. API khởi động lại thì lượt dở thành `failed`, chạy lại bằng `/retry` với đúng seed cũ.

## 5. Trong `simulate.run`

| Thông số | Giá trị | Nguồn |
|---|---|---|
| Bước thời gian | 0,05 giây | Ở 0,1 giây có người bị đẩy ra ngoài mặt bằng |
| Bán kính người, khoảng cách thời gian | 0,15 m; 0,8 giây | Chỉnh theo KB-01 |
| Lực đẩy của tường | 1 | Mặc định 5 làm kẹt hàng ghế |
| Lúc đứng dậy | lognormal, trung vị 26 giây, σ = 0,61, cắt ở 5 và 70 | Aucoin, 2018 |
| Tốc độ | chuẩn theo nhóm, cắt ở 0,5 và 2,0 m/s; trên lối bậc nhân 0,5 | Chin và cộng sự; hệ số 0,5 là giả định |
| Xử lý hai người chặn nhau | ai đứng yên quá 10 giây (đi chưa tới 0,1 m) mà trong 1 m phía trước không còn ai, thì bán kính 0,15 còn 0,12 m và lực bị người khác đẩy 8 còn 2, tới khi đi được 0,4 m | Giả định. Không có quy tắc này thì hai người ở hai bên miệng hàng ghế nhường nhau mãi |
| Đi theo cặp | cách nhau quá 2 m thì người trước còn 30% tốc độ | Giả định |
| Phóng to hình học | 1,5 lần | Tầm dò của JuPedSim ghi cứng 3 m và 4 m. Phóng to để tầm dò thực tế còn 2 m, nhanh hơn 2,5 đến 3,5 lần |

Vòng lặp: mỗi 0,25 giây mô phỏng thì cho người tới giờ đứng dậy, chuyển người vừa tới lối bậc sang đường ra, cập nhật tốc độ, rồi chạy 5 bước JuPedSim. Dừng khi hết người, khi 90 giây không ai ra (coi là kẹt), hoặc sau 1.800 giây.

**Chi phí:** tăng nhanh hơn số người, vì người ở lại lâu hơn và đứng dày hơn. Từ 727 lên 1.454 người (gấp 2) thì CPU tăng khoảng 4 lần.

`suggest_plan` tìm phiếu bằng thuật toán leo đồi (hill climbing): chuyển một khu hoặc đổi chỗ hai khu, giữ cách nào làm hàng chờ dài nhất ngắn lại, dừng khi không cải thiện được. Đây là ước tính nhanh, không bảo đảm tối ưu. Con số cuối luôn do mô phỏng tính.

## 6. API chính

| Lệnh | Vai trò | Việc |
|---|---|---|
| `POST /drawings` | Kỹ sư | DXF thành `spec` |
| `POST /stand-versions/{id}/confirm` | Kỹ sư | Khóa mặt bằng |
| `POST /headcounts`, `/headcounts/{id}/choose` | Kỹ sư | Chốt số người, chọn nguồn khi lệch quá 5% |
| `POST /stand-versions/{id}/scenarios` | Kỹ sư | Tạo kịch bản |
| `POST /scenarios/{id}/runs` | Kỹ sư | Chạy 1 đến 65 lượt |
| `POST /options/{id}/extend` | Kỹ sư | Chạy thêm đúng số lượt còn thiếu |
| `GET /scenarios/{id}/comparison` | Mọi vai trò | Kết quả hai cách đi, kết luận |
| `POST`, `GET /scenarios/{id}/live` | Kỹ sư gửi | Số camera trực tiếp |
| `POST /options/{id}/submit`, `approve`, `reject` | Kỹ sư, người duyệt | Duyệt phiếu |
| `GET /runs/{id}/frames` | Mọi vai trò | Khung hình để chiếu lại |

Mọi truy vấn lọc theo `organization_id`. Lệnh ghi phải có header `x-csrf-token`.

## 7. Lỗi và cách xử lý

| Lỗi | Hệ thống làm | Còn thiếu |
|---|---|---|
| Một lượt chạy lỗi | Lượt đó `failed`, các lượt khác vẫn chạy, có nút chạy lại | |
| Còn người kẹt | Không tính vào trung bình, kết luận không đạt | |
| Tắt máy giữa chừng | Lượt dở `failed` khi mở lại | Hàng đợi bền vững (Redis, RQ) |
| Thiếu RAM | Chưa tự chặn | Đặt `EVAC_WORKERS=2` trên máy 8 GB |
| Mất số camera trực tiếp | Trang ghi số cũ bao nhiêu giây | |
