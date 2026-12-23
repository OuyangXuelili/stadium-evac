# Mô phỏng sơ tán khán đài

Làm cho một khán đài có bản vẽ. Chốt số khán giả, chọn lối ra bị chặn, hệ thống mô phỏng từng người bằng JuPedSim, chiếu lại bằng 3D, so với mốc thời gian và xuất phiếu phân luồng, phiếu hỗ trợ.

Đặt dự án ở đường dẫn ngắn (ví dụ `C:\Users\<tên>\stadium-evac`). Đường dẫn quá dài làm JuPedSim không nạp được trên Windows.

## Chạy trên Windows

Dùng Python 3.12 và Node.js. Nếu đã có `.venv` và `node_modules`, có thể chạy trực tiếp các lệnh dưới đây. Khi cài mới, chạy `uv sync` trong `backend` và `npm install` trong `frontend` trước.

Trong PowerShell, mở thư mục `backend`. Nếu đã có dữ liệu, sao lưu cơ sở dữ liệu và thư mục quỹ đạo trước khi nâng cấp. Kích hoạt môi trường rồi tạo quản trị viên đầu tiên một lần.

    .\.venv\Scripts\Activate.ps1
    python -m api.admin create-admin

Nhập email và nhập mật khẩu hai lần. Mật khẩu dài 10–256 ký tự và không hiện trên màn hình. Lệnh này và API dùng chung cấu hình dữ liệu và tự chạy migration.

Nạp khán đài từ file cấu hình (sân, tên, đường dẫn DXF, mốc thời gian): `python -m scripts.load_stand <file.json>`. Mẫu cấu hình ghi ở đầu `scripts/load_stand.py`.

Khởi động API trong cùng cửa sổ.

    python -m uvicorn api.main:app --port 8001

Trong PowerShell thứ hai, mở thư mục `frontend` và chạy

    $env:EVAC_API = "http://127.0.0.1:8001"
    npm run dev -- --port 5174

Mở http://localhost:5174. Khi triển khai ngoài máy cá nhân, dùng HTTPS và chuyển tiếp `/api/v1` cùng nguồn với web. Phiên kéo dài 12 giờ. Sau 5 lần sai cùng email hoặc 30 lần sai cùng địa chỉ mạng trong 15 phút, cần đợi các lần sai hết hạn.

## Lập và duyệt phiếu

1. Quản trị viên mở **Tài khoản** để tạo thành viên, chọn vai trò hoặc đổi quyền. Đổi quyền sẽ kết thúc các phiên của thành viên đó. Mỗi email thuộc một đơn vị. Không có đăng ký công khai.
2. **Khán giả**: kỹ sư chốt số người từ file vé, quét cổng và camera, hoặc dùng trường hợp kín ghế, dữ liệu giả lập. Web nhận số đếm, chưa tự đếm từ video.
3. **Kịch bản**: chọn lần chốt và lối ra bị chặn, xem phiếu đề xuất, sửa nếu cần rồi chạy hai cách: khán giả tự đi và theo phiếu. Khán đài hơn 1.000 người, đủ 20 lượt, chạy mất hàng giờ.
4. Phiếu gửi duyệt được khi có ít nhất 10 lượt, lượt nào cũng xong và không còn người kẹt.
5. Người duyệt xem kết quả và phiếu, duyệt hoặc nhập lý do trả lại. Người soạn không thể tự duyệt. Nếu thay đổi phân luồng, kỹ sư chạy phương án mới. Người xem đọc kết quả và phiếu đã duyệt.

Phiếu đã duyệt bị khóa. Xác nhận mặt bằng mới làm các phiếu của bản trước lỗi thời và ngừng cho in từ giao diện.

| Biến môi trường | Mặc định | Ý nghĩa |
|---|---|---|
| `EVAC_API` | `http://127.0.0.1:8000` | Địa chỉ API cho Vite |
| `EVAC_WORKERS` | Theo số nhân máy, máy 4 nhân là 3 | Số lượt mô phỏng chạy cùng lúc |
| `EVAC_DATA` | `backend/data` | Nơi lưu kết quả |
| `DATABASE_URL` | SQLite trong `EVAC_DATA` | Địa chỉ PostgreSQL khi deploy |

## Nhập bản vẽ DXF
Ở trang **Khán đài**, mở **Đổi mặt bằng**. Bản mẫu nằm ở `frontend/public/khan-dai-mau.dxf`, tạo lại bằng `python -m scripts.make_dxf` trong `backend`.

| Phần | Cách vẽ |
|---|---|
| Hành lang | Một đường khép kín, sâu ít nhất 2 m |
| Lối đi | Hình chữ nhật vuông góc, chân chạm hành lang |
| Ghế | Điểm, hình tròn, khung hoặc block, mỗi ghế một đối tượng |
| Cửa | Đoạn thẳng hoặc khung trên tường ngoài của hành lang, đúng bề rộng thực tế |
| Vật cản | Đường khép kín, có thể bỏ trống |

Mỗi phần nằm trên một layer riêng, tên tùy ý. Cửa được đánh số từ trái sang phải. Chưa hỗ trợ khán đài cong, nhiều tầng, DWG, PDF và ảnh.

## Kiểm tra
Trong `backend`:

    python -m pytest
    python -m scripts.validate
    python -m scripts.validate_esprit

Cả hai file `validate` so với thực nghiệm 300 người, đang dùng mốc 185 giây của luận văn Lund (số gốc của HERMES là 188 và 179 giây); `validate_esprit.py` dùng mặt bằng sát thực tế hơn. Chạy lại mỗi khi đổi thông số trong `evac/simulate.py`.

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
| `frontend/src/components` | Phần dùng lại: khán đài 3D, mặt bằng, so sánh hai cách đi, thanh thời gian |
| `frontend/src/lib` | Gọi API và tính bản đồ nhiệt |
| `docs` | Tài liệu, hình nằm trong `docs/hinh` |

## Tài liệu

| File | Nội dung |
|---|---|
| [`docs/data-flow.md`](docs/data-flow.md) | Dữ liệu đi từ vé, camera đến hai phiếu cho ban quản lý sân |
| [`docs/kien-truc.md`](docs/kien-truc.md) | Các khối của hệ thống sẽ xây, công nghệ và lý do chọn, máy cần dùng |
| [`docs/so-do-khoi.md`](docs/so-do-khoi.md) | Riêng hình kiến trúc |
| [`docs/ky-thuat.md`](docs/ky-thuat.md) | Data flow và kiến trúc kỹ thuật: hàm, định dạng dữ liệu, API |
| [`docs/tai-nguyen.md`](docs/tai-nguyen.md) | Phần mềm cần cài, số đo CPU, RAM, thời gian chạy |
| [`docs/kiem-chung.md`](docs/kiem-chung.md) | Kết quả so với thực nghiệm và cách chạy lại |

## Hiện trạng

| Phần | Đã có | Còn thiếu |
|---|---|---|
| Khán giả | Đọc vé, quét cổng, camera từ CSV; chốt số người; 5 nhóm tốc độ, đi theo cặp | Đếm người từ video, xe lăn và lối không bậc |
| Mô phỏng | Mỗi lối bậc một đường hầm, nhiều lượt song song, chiếu lại 3D | Độ dốc khán đài trong tốc độ đi |
| Đánh giá | So với mốc thời gian, kết quả từng nhóm, phiếu phân luồng, phiếu hỗ trợ, duyệt phiếu | Kết quả đủ 10 lượt khi kín ghế |
| Hạ tầng | SQLite, file kết quả trên ổ đĩa cục bộ | Hàng đợi, PostgreSQL, kho file |

## Giới hạn
- Thông số mới hiệu chỉnh theo một thí nghiệm, chưa kiểm chứng độc lập. Chưa tính độ dốc của khán đài vào tốc độ đi.
- Bước thời gian phải giữ 0,05 giây. Ở 0,1 giây có người bị đẩy ra ngoài mặt bằng và mô phỏng dừng.
- Thời gian tính tăng theo số người và số hàng ghế, vì JuPedSim chậm khi mặt bằng có nhiều mép.
- Hàng đợi hiện nằm trong tiến trình API: tắt API thì các lượt đang chạy bị báo lỗi và phải chạy lại. `docker-compose.yml` có sẵn Redis và PostgreSQL cho bản deploy, hiện chưa dùng tới.
