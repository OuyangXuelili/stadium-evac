# Mô phỏng sơ tán khán đài

Nhập kích thước khán đài, chọn cửa bị chặn và số người. Hệ thống mô phỏng từng người bằng JuPedSim, so sánh các phương án và xuất phiếu phân luồng (khu nào đi cửa nào).

Đặt dự án ở đường dẫn ngắn (ví dụ `C:\Users\<tên>\stadium-evac`). Đường dẫn quá dài làm JuPedSim không nạp được trên Windows.

## Chạy trên Windows

Dùng Python 3.12 và Node.js. Nếu đã có `.venv` và `node_modules`, có thể chạy trực tiếp các lệnh dưới đây. Khi cài mới, chạy `uv sync` trong `backend` và `npm install` trong `frontend` trước.

Trong PowerShell, mở thư mục `backend`. Nếu đã có dữ liệu, sao lưu cơ sở dữ liệu và thư mục quỹ đạo trước khi nâng cấp. Kích hoạt môi trường rồi tạo quản trị viên đầu tiên một lần.

    .\.venv\Scripts\Activate.ps1
    python -m api.admin create-admin

Nhập email và nhập mật khẩu hai lần. Mật khẩu dài 10–256 ký tự và không hiện trên màn hình. Lệnh này và API dùng chung cấu hình dữ liệu và tự chạy migration. Phương án có từ trước nằm ở mục **Kho cũ** của đơn vị đầu tiên, chỉ để tra cứu.

Khởi động API trong cùng cửa sổ.

    python -m uvicorn api.main:app --port 8001

Trong PowerShell thứ hai, mở thư mục `frontend` và chạy

    $env:EVAC_API = "http://127.0.0.1:8001"
    npm run dev -- --port 5174

Mở http://localhost:5174. Khi triển khai ngoài máy cá nhân, dùng HTTPS và chuyển tiếp `/api/v1` cùng nguồn với web. Phiên kéo dài 12 giờ. Sau 5 lần sai cùng email hoặc 30 lần sai cùng địa chỉ mạng trong 15 phút, cần đợi các lần sai hết hạn.

## Lập và duyệt phiếu

1. Quản trị viên mở **Tài khoản** để tạo thành viên, chọn vai trò hoặc đổi quyền. Đổi quyền sẽ kết thúc các phiên của thành viên đó. Mỗi email thuộc một đơn vị. Không có đăng ký công khai.
2. Kỹ sư thêm sân và khán đài, nhập kích thước, lưu nháp rồi xác nhận mặt bằng. Khi cần sửa bản đã xác nhận, tạo phiên bản mới.
3. Chọn **Lập kịch bản**, đặt tên, chọn cửa bị chặn và số khán giả. Chạy các phương án, chọn tối đa ba phương án để so sánh.
4. Với phương án **Theo phiếu phân luồng**, người soạn có thể gửi duyệt sau ít nhất ba lượt. Tất cả các lượt phải hoàn tất và không còn người kẹt.
5. Người duyệt xem kết quả và phiếu, duyệt hoặc nhập lý do trả lại. Người soạn không thể tự duyệt. Nếu thay đổi phân luồng, kỹ sư chạy phương án mới. Người xem đọc kết quả và phiếu đã duyệt.

Phiếu đã duyệt bị khóa. Xác nhận mặt bằng mới làm các phiếu của bản trước lỗi thời và ngừng cho in từ giao diện.

| Biến môi trường | Mặc định | Ý nghĩa |
|---|---|---|
| `EVAC_API` | `http://127.0.0.1:8000` | Địa chỉ API cho Vite |
| `EVAC_WORKERS` | 2 | Số lượt mô phỏng chạy cùng lúc |
| `EVAC_DATA` | `backend/data` | Nơi lưu kết quả |
| `DATABASE_URL` | SQLite trong `EVAC_DATA` | Địa chỉ PostgreSQL khi deploy |

## Nhập bản vẽ DXF
Trong trang khán đài, chọn **Nhập bản vẽ DXF**. Bản mẫu nằm ở `frontend/public/khan-dai-mau.dxf`, tạo lại bằng `python -m scripts.make_dxf` trong `backend`.

| Phần | Cách vẽ |
|---|---|
| Hành lang | Một đường khép kín, sâu ít nhất 2 m |
| Lối đi | Hình chữ nhật vuông góc, chân chạm hành lang |
| Ghế | Điểm, hình tròn, khung hoặc block, mỗi ghế một đối tượng |
| Cửa | Đoạn thẳng hoặc khung trên tường ngoài của hành lang, đúng bề rộng thật |
| Vật cản | Đường khép kín, có thể bỏ trống |

Mỗi phần nằm trên một layer riêng, tên tùy ý. Cửa được đánh số từ trái sang phải. Chưa hỗ trợ khán đài cong, nhiều tầng, DWG, PDF và ảnh.

## Kiểm tra
Trong `backend`:

    python -m pytest
    python -m scripts.validate
    python -m scripts.validate_esprit

Cả hai file `validate` so với thí nghiệm thật 300 người, đang dùng mốc 185 giây của luận văn Lund (số gốc của HERMES là 188 và 179 giây); `validate_esprit.py` dùng mặt bằng giống thật hơn. Chạy lại mỗi khi đổi thông số trong `evac/simulate.py`.

## Cấu trúc

| Thư mục | Chứa gì |
|---|---|
| `backend/evac` | Lõi mô phỏng: dựng mặt bằng (`stand.py`), đọc DXF (`drawing.py`), chia khu và đề xuất phiếu (`zones.py`), chọn lại cửa (`rerouting.py`), chạy JuPedSim (`simulate.py`), phân tích bằng PedPy (`viewer.py`) |
| `backend/db` | Bảng dữ liệu và migration, tự nâng cấp khi API khởi động |
| `backend/services` | Nghiệp vụ: đăng nhập và phân quyền, phiên bản mặt bằng, chạy mô phỏng nền (`jobs.py`), duyệt phiếu |
| `backend/api` | Các địa chỉ API và lệnh tạo quản trị viên |
| `backend/scripts` | Lệnh chạy tay: kiểm chứng, hiệu chỉnh, tạo bản vẽ mẫu |
| `backend/tests` | Kiểm thử tự động |
| `frontend/src/pages` | Từng màn hình |
| `frontend/src/components` | Phần dùng lại: sơ đồ khán đài, so sánh phương án, thanh bước |
| `frontend/src/lib` | Gọi API và tính bản đồ nhiệt |
| `docs` | Tài liệu, hình nằm trong `docs/hinh` |

## Tài liệu

| File | Nội dung |
|---|---|
| [`docs/data-flow.md`](docs/data-flow.md) | Dữ liệu đi từ vé, camera đến hai phiếu cho ban quản lý sân |
| [`docs/kien-truc.md`](docs/kien-truc.md) | Các khối của hệ thống sẽ xây, công nghệ và lý do chọn, máy cần dùng |
| [`docs/so-do-khoi.md`](docs/so-do-khoi.md) | Riêng hình kiến trúc |
| [`docs/kiem-chung.md`](docs/kiem-chung.md) | Kết quả so với thí nghiệm thật và cách chạy lại |

## Hiện trạng

Code trên `main` là prototype. Data flow và kiến trúc mô tả bản sẽ xây, đang chờ duyệt.

| Phần | Đã có | Còn thiếu |
|---|---|---|
| Khán giả | Đặt người vào ghế, một nhóm tốc độ, số người gõ tay | Đọc vé và camera, chốt số người, chia 6 nhóm |
| Mô phỏng | Đi cầu thang, nhiều lượt trên một máy | Tốc độ từng nhóm, đi theo cặp, lối không bậc |
| Đánh giá | So phương án, duyệt phiếu phân luồng | Kết quả từng nhóm, phiếu hỗ trợ |
| Hạ tầng | SQLite, file kết quả trên máy | Hàng đợi, PostgreSQL, kho file |

## Giới hạn
- Khán đài là giả định; thông số mới hiệu chỉnh theo một thí nghiệm.
- Bước thời gian phải giữ 0,05 giây. Ở 0,1 giây có người bị đẩy ra ngoài mặt bằng và mô phỏng dừng.
- Thời gian tính tăng theo số người và số hàng ghế, vì JuPedSim chậm khi mặt bằng có nhiều mép.
- Hàng đợi hiện nằm trong tiến trình API: tắt API thì các lượt đang chạy bị báo lỗi và phải chạy lại. `docker-compose.yml` có sẵn Redis và PostgreSQL cho bản deploy, hiện chưa dùng tới.
