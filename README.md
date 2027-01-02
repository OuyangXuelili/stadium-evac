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

Khởi động API trong cùng cửa sổ. API tự chạy luôn mô phỏng.

    python -m uvicorn api.main:app --port 8001

Muốn tắt web mà lượt đang chạy vẫn xong thì tách phần mô phỏng ra cửa sổ riêng, như `run.cmd` đang làm: đặt `$env:EVAC_WORKERS = "0"` trước khi mở API, rồi ở cửa sổ khác chạy

    python worker.py --luot 2

Thêm `--het-thi-tat` để hết lượt chờ thì tự tắt.

Trong PowerShell thứ hai, mở thư mục `frontend` và chạy

    $env:EVAC_API = "http://127.0.0.1:8001"
    npm run dev -- --port 5174

Mở http://localhost:5174. Khi triển khai ngoài máy cá nhân, dùng HTTPS và chuyển tiếp `/api/v1` cùng nguồn với web. Phiên kéo dài 12 giờ. Sau 5 lần sai cùng email hoặc 30 lần sai cùng địa chỉ mạng trong 15 phút, cần đợi các lần sai hết hạn.

## Lập và duyệt phiếu

1. Quản trị viên mở **Tài khoản** để tạo thành viên, chọn vai trò hoặc đổi quyền. Đổi quyền sẽ kết thúc các phiên của thành viên đó. Mỗi email thuộc một đơn vị. Không có đăng ký công khai.
2. **Khán giả**: kỹ sư chốt số người từ file vé, quét cổng và camera, hoặc dùng trường hợp kín ghế, dữ liệu giả lập. Web nhận số đếm, chưa tự đếm từ video.
3. **Kịch bản**: chọn lần chốt và lối ra bị chặn, xem phiếu đề xuất, sửa nếu cần rồi chạy hai cách: khán giả tự đi và theo phiếu. Khán đài hơn 1.000 người, đủ 20 lượt, chạy mất hàng giờ.
4. Trang kịch bản cho một kết quả nghiệm thu, chỗ ùn, danh sách camera và bản 3D. Kết quả còn dao động thì trang báo cần chạy thêm bao nhiêu lượt và có nút chạy thêm.
5. Phiếu gửi duyệt được khi có ít nhất 10 lượt, lượt nào cũng xong và không còn người kẹt.
6. Người duyệt xem kết quả và phiếu, duyệt hoặc nhập lý do trả lại. Người soạn không thể tự duyệt. Nếu thay đổi phân luồng, kỹ sư chạy phương án mới. Người xem đọc kết quả và phiếu đã duyệt.

Phiếu đã duyệt bị khóa. Xác nhận mặt bằng mới làm các phiếu của bản trước lỗi thời và ngừng cho in từ giao diện.

| Biến môi trường | Mặc định | Ý nghĩa |
|---|---|---|
| `EVAC_API` | `http://127.0.0.1:8000` | Địa chỉ API cho Vite |
| `EVAC_WORKERS` | Theo số nhân và RAM, máy 4 nhân 8 GB là 2 | Số lượt mô phỏng chạy cùng lúc. Đặt 0 cho API khi đã mở `worker.py` |
| `EVAC_DATA` | `backend/data` | Nơi lưu kết quả |
| `DATABASE_URL` | SQLite trong `EVAC_DATA` | Địa chỉ PostgreSQL, ghi trong `backend/.env` |

## Dùng PostgreSQL

Mở Docker Desktop. Trong `backend`, chép `.env.example` thành `.env`, rồi chuyển dữ liệu đang có trong SQLite sang (chỉ cần một lần, file SQLite không bị sửa):

    docker compose -f ../docker-compose.yml up -d --wait db
    uv run --env-file .env python -m scripts.move_to_postgres

Database mở ở cổng 5434 của máy, vì 5432 hay bị dự án khác dùng. Từ đó `run.cmd` tự dùng PostgreSQL. Bỏ dòng `DATABASE_URL` trong `.env` là quay lại SQLite. Các bảng và gói dữ liệu cho engine ghi ở [`docs/data-flow.md`](docs/data-flow-ky-thuat.md#các-bảng-trong-database).

## Đưa lên máy chủ

Máy chủ Linux x86 có Docker, tên miền đã trỏ về máy, mở cổng 80 và 443. Trong `deploy`, chép `.env.example` thành `.env` rồi điền tên miền và mật khẩu database.

    docker compose up -d --build --wait
    docker compose exec api python -m api.admin create-admin

Lệnh đầu bật web, API, chương trình chạy mô phỏng và PostgreSQL. Caddy tự xin chứng chỉ HTTPS. Lệnh sau tạo quản trị viên, chỉ cần một lần. Database và API không mở cổng ra ngoài. Lấy code mới về thì chạy lại lệnh đầu, dữ liệu giữ nguyên. Không dùng `down -v` vì lệnh đó xóa database.

Hệ thống mới chưa có khán đài nào. Mở trang **Khán đài** để nhập bản vẽ, thử thì dùng bản mẫu `khan-dai-mau.dxf`.

## Thử camera trực tiếp

Bật **Nhận số camera trực tiếp** ở bản 3D rồi chạy lệnh dưới đây trong `backend`. Nó giả lập camera, gửi số người đã ra ở từng lối. Tài khoản đọc từ `EVAC_USER` và `EVAC_PASSWORD`.

    python -m scripts.send_cameras <mã kịch bản> --cham 3=0.6

Lối 3 ra chậm còn 60% nên trang sẽ báo lệch. Mỗi lần gửi được lưu vào database.

## Nhận dữ liệu khách từ máy khác cùng wifi

1. Trong thư mục dự án chạy `run.cmd wifi`. Windows hỏi tường lửa thì chỉ cho phép **Mạng riêng tư**. Không thêm `wifi` thì chỉ máy này gọi được API.
2. Trong `backend`, mở đợt nhận bằng tài khoản kỹ sư. Lệnh in ra địa chỉ, mã đợt, khóa ghi, khóa đọc. Khóa chỉ hiện một lần.

       uv run python -m scripts.match mo --ten "Trận thử" --ngay 2026-12-25

3. Máy kia thử `http://<địa chỉ>:8001/api/v1/intakes/<mã đợt>/seat-map` kèm khóa ở tiêu đề `X-API-Key`.
4. Dữ liệu vào rồi thì xem, chốt số người, chạy, xong thì đóng đợt:

       uv run python -m scripts.match xem --dot <mã đợt>
       uv run python -m scripts.match chot --dot <mã đợt>
       uv run python -m scripts.match chay --dot <mã đợt> --luot 2
       uv run python -m scripts.match dong --dot <mã đợt>

`--ngay` là ngày diễn ra trận: sự kiện ngoài ngày đó và ngày hôm sau bị trả lại.

## Hỏi đáp bằng lời

Mở **Mục khác**, chọn **Hỏi số liệu**, rồi hỏi bằng tiếng Việt, ví dụ "KB-02 có đạt không?". Mô hình ngôn ngữ chọn hàm tra số và đặt câu. Số nào không có trong kết quả tra thì câu đó không tới người dùng. Phần này chỉ đọc, không tạo hay chạy gì.

Thêm một dòng vào `backend/.env` rồi mở lại `run.cmd`. Chưa có dòng này thì trang báo chưa bật, mọi phần khác vẫn chạy.

    GEMINI_API_KEY=<khóa lấy ở Google AI Studio>

Chỉ có dòng này mà không có `DATABASE_URL` thì hệ thống vẫn dùng SQLite. Đừng đưa khóa lên Git. Ở mức miễn phí, Google dùng nội dung gửi lên để cải thiện sản phẩm. Nội dung gửi lên gồm câu hỏi, tên kịch bản và số liệu đã gộp, không có mã vé hay danh sách khách.

| Biến môi trường | Ý nghĩa |
|---|---|
| `GEMINI_API_KEY` | Khóa Gemini. Đủ để bật, và chỉ gửi tới Google |
| `EVAC_LLM_MODEL` | Tên mô hình khác. Bỏ trống thì dùng `gemini-3.5-flash-lite` |
| `EVAC_LLM_KIND` | `chat` (mặc định) cho Gemini, OpenAI, Ollama, LM Studio; `claude` cho Anthropic |
| `EVAC_LLM_URL`, `EVAC_LLM_KEY` | Địa chỉ gốc và khóa của nơi khác. Ví dụ `http://localhost:11434/v1` cho Ollama, không cần khóa |
| `EVAC_LLM_WAIT` | Số giây chờ mỗi lần gọi, mặc định 60 |

Thử 20 câu có đáp án với mô hình thật, mất khoảng 5 phút trở lên. Lệnh này dùng dữ liệu đặt sẵn, không đụng database:

    uv run --env-file .env python -m scripts.twenty

Hỏi trong cửa sổ lệnh thay cho web: `uv run python -m scripts.question "KB-02 có đạt không?"`.

Mỗi câu hỏi gọi mô hình tối đa 8 lần. Phần soát bắt được số không có trong kết quả, nhưng không bắt được hai số cùng đơn vị bị nói nhầm chỗ cho nhau.

## Năm kịch bản chọn lọc

Mở mọi lối, chặn lối gây dồn người nhất, có xe lăn, vật rơi, cháy. Chỗ xảy ra sự cố tính từ mặt bằng đang dùng, nên đổi bản vẽ thì chạy lại lệnh. Thêm `--chay 10` để xếp lượt.

    python -m scripts.five
    python -m scripts.five --bac 3 --hang 5-7 --giay 120
    python -m scripts.five --chan 1,2 --muc 75

Trên web, mở một kịch bản rồi bấm **Sửa thành kịch bản mới** để đổi từ bản có sẵn.

Cho cả khán đài, các khu chạy chung: dùng `five_wide`, lối ghi kèm mã khu. Khi chiếu lại cả khán đài, bấm **Quay video** ở dòng dưới thanh phát.

    python -m scripts.five_wide --chay 1
    python -m scripts.five_wide --chi 2 --chan A-1,B-2 --muc 45 --chay 1

Hai ca trong bảng giao việc nằm ngoài năm kịch bản: người cần đi kèm (1% và 5% khán giả), và khu cháy được ra trước. Từ ngày 01/01/2027 nhóm chỉ chốt năm kịch bản nên hai ca này không chạy, lệnh giữ lại để dùng sau.

    python -m scripts.more_wide --chay 10

Bảng kết luận của mọi kịch bản cả khán đài: có kịp mốc không, khối ghế nào ra cửa nào. Chỉ đọc lượt đã xong, không chạy mô phỏng.

    python -m scripts.conclude --ra ket-luan

Chạy trên máy khác: đóng gói các phương án đang chờ, giải nén ở máy kia, bấm `CHAY.cmd`, rồi nạp file kết quả về. Gói có mặt bằng của sân, không đưa lên mạng.

    python -m scripts.carry --xuat goi.zip --luot 10
    python -m scripts.carry --nhap ket-qua.zip

Đổi lõi mô phỏng thì chạy lại năm kịch bản ở máy khác, đúng đầu vào và seed cũ. Số của lõi cũ vẫn giữ. Dòng đầu chỉ lấy vài lượt để thử bản sửa, dòng sau lấy đủ 50 lượt cho hai máy.

    python -m scripts.rerun --luot KB-01:6,KB-03:3,KB-04:4,KB-05:8 --goi thu-lai
    python -m scripts.rerun --chay 10 --goi nam-kich-ban --may 2

## Bộ tình huống tính sẵn

Mỗi khu có một bộ: mở hết lối ra hoặc chặn từng lối, với 100%, 75% và 50% số ghế. Lệnh đầu chỉ tạo kịch bản, lệnh sau xếp mỗi tình huống 10 lượt vào hàng đợi. Chạy lại thì bỏ qua cái đã có.

    python -m scripts.library
    python -m scripts.library --chay 10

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
| `backend/evac` | Lõi mô phỏng, không biết gì về web và database. `simulate.py` chạy một khu, `tier.py` chạy cả tầng. Bên trong chia bốn nhóm: `layout` dựng mặt bằng, đọc DXF, chia khu; `movement` cho người đi, gọi JuPedSim; `incidents` cháy, vật rơi, đèn LED; `analysis` chỗ ùn, camera, chiếu lại |
| `backend/db` | Bảng dữ liệu và migration, tự nâng cấp khi API khởi động |
| `backend/accounts`, `stands`, `audience`, `scenarios`, `runs`, `results` | Nghiệp vụ, mỗi thư mục một việc: tài khoản, mặt bằng, số người, kịch bản, chạy mô phỏng, kết quả. Địa chỉ web nằm ở `routes.py` của từng thư mục |
| `backend/agent` | Hỏi đáp bằng lời: tra số liệu, nối mô hình ngôn ngữ, soát số trong câu trả lời |
| `backend/api` | Ghép các địa chỉ thành một web, và lệnh tạo quản trị viên |
| `backend/scripts` | Lệnh chạy tay: kiểm chứng, hiệu chỉnh, tạo bản vẽ mẫu |
| `backend/tests` | Kiểm thử tự động |
| `frontend/src/features` | Từng chức năng: màn hình và phần riêng của nó |
| `frontend/src/components` | Phần dùng lại: khán đài 3D, mặt bằng, so sánh hai cách đi, thanh thời gian |
| `frontend/src/lib` | Gọi API và tính bản đồ nhiệt |
| `docs` | Tài liệu, hình nằm trong `docs/hinh` |

## Tài liệu

Mục lục đầy đủ nằm ở [`docs/README.md`](docs/README.md).

| Bạn cần | Đọc |
|---|---|
| Hiểu nhanh, không cần biết lập trình | [Data flow](docs/data-flow.md), [kiến trúc](docs/kien-truc.md) |
| Hàm, bảng dữ liệu, công nghệ | [Data flow kỹ thuật](docs/data-flow-ky-thuat.md), [kiến trúc kỹ thuật](docs/kien-truc-ky-thuat.md) |
| Biết vì sao tin được kết quả | [Kiểm chứng](docs/kiem-chung.md), [phương pháp luận](docs/phuong-phap-luan.md) |

## Kết quả đang dùng

Tầng dưới một khán đài, ba khu, 3.717 ghế. Năm kịch bản KB-01 đến KB-05, lõi mô phỏng `355aa298137e`, mỗi kịch bản 10 lượt. Chưa kịch bản nào đạt, và 2 trên 50 lượt còn người kẹt do lỗi mô hình. Bảng số ở [kiểm chứng, mục 8](docs/kiem-chung.md#8-năm-kịch-bản-trên-cả-khán-đài), kết luận ở [nghiệm thu](docs/nghiem-thu.md#5-kết-quả-trên-khán-đài-đông).

Vé, sự kiện và số đếm camera nhận từ [lakehouse](docs/data-flow.md#nối-với-lakehouse) qua API. Cả ba đều là số giả lập.

## Hiện trạng

| Phần | Đã có | Còn thiếu |
|---|---|---|
| Khán giả | Đọc vé, quét cổng, camera từ CSV hoặc lakehouse; chốt số người; 5 nhóm tốc độ, đi theo cặp; xe lăn đi lối phẳng | Đếm người từ video |
| Mô phỏng | Mỗi lối bậc một đường hầm, nhiều lượt song song, chiếu lại 3D | Độ dốc khán đài trong tốc độ đi |
| Đánh giá | So với mốc thời gian, kết quả từng nhóm, phiếu phân luồng, phiếu hỗ trợ, duyệt phiếu | Đủ lượt đi theo phiếu cho cả khán đài |
| Hạ tầng | PostgreSQL hoặc SQLite, hàng đợi trong database, file kết quả trên ổ đĩa cục bộ | Kho file dùng chung cho nhiều máy |

## Giới hạn
- Thông số hiệu chỉnh theo một thí nghiệm 300 người. Ba ca khác (150, 100, 75 người) lệch 0,9% đến 4,8%, hai ca đông hơn thì mô hình nhanh hơn thực tế. Hai người đi cùng không bị tách là do cách mô phỏng: họ được cho đi thành một khối, chưa có số đo thực tế để so. Tốc độ trên bậc lấy theo tài liệu, chưa đo trên độ dốc của khán đài này.
- Bước thời gian phải giữ 0,05 giây. Ở 0,1 giây có người bị đẩy ra ngoài mặt bằng và mô phỏng dừng.
- Thời gian tính tăng theo số người và số hàng ghế, vì JuPedSim chậm khi mặt bằng có nhiều mép.
- Hàng đợi nằm trong database nên tắt API không mất lượt. Tắt `worker.py` giữa chừng thì lượt dở chạy lại từ đầu với đúng seed cũ. Redis trong `docker-compose.yml` không dùng tới.
