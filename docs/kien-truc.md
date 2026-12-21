# Kiến trúc hệ thống mô phỏng sơ tán sân vận động

Cập nhật: 19/12/2026. Trạng thái: bản đề xuất, chờ duyệt.

Tài liệu này mô tả kiến trúc đích. Mục 10 ghi rõ phần nào đã có trong code.

## 1. Mục tiêu

Giúp ban quản lý sân trả lời: **nếu một cửa bị chặn thì nên hướng dẫn khán giả ở từng khu đi đâu, và mất bao lâu để thoát hết?**

**Khách hàng đầu tiên (dự kiến): ban quản lý sân.**

| Người dùng | Việc cần làm |
|---|---|
| Kỹ sư an toàn | Nhập bản vẽ, lập kịch bản, chạy mô phỏng, soạn phiếu phân luồng |
| Người duyệt | Xem kết quả, duyệt hoặc trả lại phiếu |
| Người xem | Đọc kết quả và phiếu đã duyệt |
| Quản trị | Quản lý tài khoản và quyền trong đơn vị |

**Không làm:** thay thế thẩm định an toàn, điều khiển sơ tán theo thời gian thực, nhận diện người qua camera, mô phỏng khói và lửa.

## 2. Quy trình sử dụng

```mermaid
flowchart LR
  A[Tạo sân] --> B[Nhập bản vẽ, sửa và xác nhận]
  B --> C[Lập kịch bản]
  C --> D[Chạy các phương án]
  D --> E[So sánh, gửi duyệt]
  E --> F[Duyệt, xuất phiếu và báo cáo]
  E -- trả lại --> C
```

## 3. Các thành phần

```mermaid
flowchart TB
  user([Trình duyệt]) -->|HTTPS| proxy[Reverse proxy]
  proxy --> web[Web: React]
  proxy --> api[API: FastAPI]
  api --> pg[(PostgreSQL)]
  api --> s3[(Kho file S3 hoặc MinIO)]
  api --> redis[(Redis: hàng đợi)]
  api --> agent[Mô-đun AI agent]
  agent --> llm[Dịch vụ LLM bên ngoài]
  redis --> wi[Worker đọc bản vẽ]
  redis --> ws[Worker mô phỏng]
  redis --> wr[Worker xuất báo cáo]
  wi & ws & wr --> pg
  wi & ws & wr --> s3
```

| Thành phần | Trách nhiệm | Công nghệ |
|---|---|---|
| Web | Giao diện theo 6 bước | React, TypeScript, Vite |
| API | Đăng nhập, phân quyền, nghiệp vụ, đưa việc vào hàng đợi | FastAPI, SQLAlchemy, Alembic |
| Worker đọc bản vẽ | Chuyển DXF thành mặt bằng, báo chỗ không đọc được | ezdxf, Shapely |
| Worker mô phỏng | Chạy từng lượt, phân tích kết quả | JuPedSim, PedPy |
| Worker báo cáo | Tạo PDF | Chọn thư viện khi làm |
| AI agent | Biến câu hỏi thành kịch bản và đề xuất | Gọi công cụ qua tầng nghiệp vụ |

API và các worker **dùng chung một mã nguồn, một image Docker**, chỉ khác lệnh khởi động. Nhóm nhỏ chưa cần microservice.

### Phân lớp trong backend

```mermaid
flowchart TB
  r[api: nhận và trả HTTP] --> s[services: nghiệp vụ, phân quyền]
  w[workers: nhận việc từ hàng đợi] --> s
  a[agent: công cụ cho LLM] --> s
  s --> d[storage: PostgreSQL, kho file]
  s --> e[evac: hình học, mô phỏng, phân tích]
```

`evac` là lõi tính toán và **không biết gì về web, cơ sở dữ liệu hay người dùng**. Nhờ vậy có thể kiểm chứng riêng và chạy từ dòng lệnh.

## 4. Mô hình dữ liệu

```mermaid
erDiagram
  ORGANIZATION ||--o{ MEMBER : "có"
  USER ||--o{ MEMBER : "tham gia"
  ORGANIZATION ||--o{ VENUE : "sở hữu"
  VENUE ||--o{ STAND : "gồm"
  STAND ||--o{ STAND_VERSION : "có phiên bản"
  STAND_VERSION ||--o{ SCENARIO : "dùng cho"
  SCENARIO ||--o{ OPTION : "có phương án"
  OPTION ||--o{ RUN : "chạy nhiều lượt"
  OPTION ||--o{ APPROVAL : "được duyệt"
  ORGANIZATION ||--o{ AUDIT_LOG : "ghi"
```

| Bảng | Nội dung chính |
|---|---|
| `venue`, `stand` | Sân và từng khán đài |
| `stand_version` | Mặt bằng, ghế, cầu thang, cửa, khu; file gốc; ai xác nhận |
| `scenario` | Cửa bị chặn, số khán giả, tỷ lệ người đi chậm |
| `option` | Cách phân luồng: đi cửa gần nhất, theo phiếu, tự đổi cửa |
| `run` | Seed, trạng thái, tiến độ, kết quả, phiên bản lõi mô phỏng |
| `approval` | Trạng thái, người duyệt, ghi chú, thời điểm |
| `audit_log` | Ai làm gì, lúc nào, trên dữ liệu nào |

Quy tắc bắt buộc:

1. `stand_version` đã xác nhận thì **không sửa được**, muốn đổi phải tạo phiên bản mới.
2. Mỗi `run` lưu đủ đầu vào, seed và phiên bản lõi để **chạy lại và đối chiếu được**.
3. Phương án đã duyệt bị khóa. Có phiên bản khán đài mới thì phiếu cũ bị đánh dấu **lỗi thời**.
4. Mọi bảng nghiệp vụ truy được về `organization_id`, và mọi truy vấn đều lọc theo đơn vị.
5. Quỹ đạo và bản vẽ nằm ở kho file; PostgreSQL chỉ lưu thông tin và đường dẫn.

## 5. Luồng dữ liệu chính

### Nhập bản vẽ

1. Người dùng tải DXF lên và chọn đơn vị đo. Giai đoạn đầu chưa nhận DWG, PDF hay ảnh.
2. Worker đọc các lớp (layer), đề xuất đâu là tường, cầu thang, ghế, cửa.
3. Hệ thống kiểm tra: mặt bằng liền mạch, mọi ghế đều có đường ra cửa, kích thước hợp lý.
4. Người dùng sửa trên web rồi xác nhận. **Không có bước xác nhận thì không được mô phỏng.**

Không có bản vẽ thì nhập kích thước để dựng khán đài mẫu; kết quả cùng một định dạng `stand_version`.

### Chạy mô phỏng

```mermaid
sequenceDiagram
  participant W as Web
  participant A as API
  participant Q as Redis
  participant K as Worker
  participant D as PostgreSQL và kho file
  W->>A: Chạy kịch bản, 2 phương án, 10 lượt
  A->>D: Tạo 20 lượt ở trạng thái chờ
  A->>Q: Đưa 20 việc vào hàng đợi
  A-->>W: Mã các lượt chạy
  K->>Q: Nhận việc
  K->>D: Ghi tiến độ định kỳ
  K->>D: Lưu kết quả và quỹ đạo
  W->>A: Hỏi tiến độ
  A-->>W: Trung bình, nhanh nhất, chậm nhất
```

Trạng thái một lượt: `chờ → đang chạy → xong | lỗi | đã hủy`.

- Mặc định 10 lượt mỗi phương án. Các phương án dùng **cùng bộ seed** để so sánh công bằng.
- Worker chết giữa chừng: việc được đưa lại vào hàng đợi, tối đa 2 lần. Ghi kết quả theo mã lượt nên chạy lại không sinh bản trùng.
- Lượt còn người bị kẹt thì báo rõ và **không được gộp vào trung bình**.

### Duyệt phiếu

Trạng thái: `nháp → chờ duyệt → đã duyệt | trả lại`. Người soạn không được tự duyệt phiếu của mình.

## 6. AI agent

Agent là cách nhập liệu thứ hai bên cạnh biểu mẫu, **không phải nguồn số liệu**.

| Công cụ | Việc |
|---|---|
| `xem_khan_dai` | Đọc cửa, khu, số ghế |
| `de_xuat_phieu` | Gọi thuật toán phân luồng trong `evac` |
| `chay_phuong_an` | Đưa việc vào hàng đợi, tối đa 5 phương án mỗi câu hỏi |
| `so_sanh` | Đọc kết quả đã lưu |

- Dùng đúng quyền của người đang hỏi; không có công cụ duyệt, xóa hay sửa bản vẽ.
- Con số hiển thị lấy thẳng từ kết quả lượt chạy, kèm đường dẫn tới lượt đó.
- Chỉ gửi ra ngoài phần dữ liệu cần cho câu hỏi, không gửi file bản vẽ gốc. Đơn vị có thể tắt agent.
- Agent hỏng thì toàn bộ chức năng còn lại vẫn dùng bình thường.

## 7. API chính

Tiền tố `/api/v1`. Lỗi trả về có mã, thông báo tiếng Việt và trường bị sai.

| Đường dẫn | Việc |
|---|---|
| `POST /auth/login`, `POST /auth/logout` | Đăng nhập, đăng xuất |
| `GET, POST /venues`, `/venues/{id}/stands` | Sân và khán đài |
| `POST /stands/{id}/imports` | Tải bản vẽ |
| `POST /stand-versions/{id}/confirm` | Xác nhận mặt bằng |
| `POST /stand-versions/{id}/scenarios` | Tạo kịch bản |
| `POST /scenarios/{id}/runs` | Chạy các phương án |
| `GET /scenarios/{id}/comparison` | Kết quả gộp |
| `GET /runs/{id}`, `/runs/{id}/frames` | Tiến độ, quỹ đạo |
| `POST /options/{id}/submit`, `/approve`, `/reject` | Duyệt |
| `POST /options/{id}/report` | Xuất PDF |
| `POST /agent/messages` | Hỏi agent |

### Cách đưa vào nơi sử dụng

| Mức | Cách dùng | Khi nào |
|---|---|---|
| 1 | Web riêng, ban quản lý mở bằng đường dẫn và đăng nhập | Bản đầu tiên |
| 2 | Nhúng trang kết quả và phiếu đã duyệt vào cổng nội bộ của sân (iframe), chỉ xem | Khi sân đã có cổng nội bộ |
| 3 | Phần mềm của sân gọi API để tạo kịch bản và lấy kết quả | Khi khách yêu cầu và có đội kỹ thuật |

Mức 2 dùng đường dẫn ký có hạn và danh sách tên miền được phép nhúng (`frame-ancestors`). Cả ba mức dùng chung một API, nên không phải viết lại.

## 8. Yêu cầu chất lượng

### Bảo mật

- Bản vẽ sân là tài liệu nhạy cảm: kho file để riêng tư, tải qua đường dẫn ký có hạn.
- Phân quyền kiểm tra ở tầng `services`, không chỉ ẩn nút trên web.
- Phiên đăng nhập dùng cookie `HttpOnly`, `Secure`, `SameSite`; mật khẩu băm bằng Argon2.
- File tải lên bị giới hạn dung lượng, đọc trong worker riêng có giới hạn thời gian và bộ nhớ.
- Khóa và mật khẩu nằm trong biến môi trường hoặc kho bí mật, không nằm trong repo.

### Độ tin cậy của mô phỏng

- Mỗi lần đổi `evac` phải chạy `validate.py`; lệch quá 10% so với thí nghiệm thì không phát hành.
- Cần ít nhất một thí nghiệm **không dùng để hiệu chỉnh** trước khi công bố con số cho khách.
- Mọi báo cáo ghi phiên bản lõi, số lượt, khoảng dao động và giả định.

### Vận hành (mục tiêu ban đầu, chưa đo)

| Chỉ tiêu | Mục tiêu |
|---|---|
| Phản hồi API thông thường | Dưới 500 ms với 95% yêu cầu |
| Sao lưu PostgreSQL và kho file | Hằng ngày, thử khôi phục hằng tháng |
| Giám sát | Lỗi API, độ dài hàng đợi, lượt lỗi, thời gian chạy |

### Quy mô

JuPedSim chậm khi mặt bằng có nhiều mép. Đo trên máy phát triển với 2.000 người: khán đài mất 176 ms mỗi bước, phòng trống chỉ 12 ms.

Một lượt trọn vẹn với 2.000 người (5 cửa, chặn cửa 1) mất khoảng 28 phút khi chạy 2 lượt song song trên máy đang bận. Như vậy 2 phương án, mỗi phương án 10 lượt, cần khoảng 9 giờ công máy; phải có nhiều worker hoặc giảm số lượt khi xem nhanh.

1. Thêm worker để chạy nhiều lượt song song. Cách này không làm một lượt nhanh hơn.
2. Với cả sân, mô phỏng từng khán đài riêng. Chỉ đúng khi các khán đài **không dùng chung hành lang**.
3. Nếu dùng chung hành lang, ghép dòng người ra khỏi khán đài vào một mô phỏng hành lang. Cần nghiên cứu và kiểm chứng trước khi dùng.

## 9. Các quyết định

| Quyết định | Lý do | Đánh đổi |
|---|---|---|
| Một mã nguồn, nhiều tiến trình | Nhóm 2 người, dễ sửa và deploy | Các phần phát hành cùng nhau |
| Redis và RQ | Mô phỏng dài, cần chạy ngoài API | Worker cần Linux, trên Windows phải dùng Docker |
| PostgreSQL | Có quan hệ, phân quyền, nhật ký | Thêm một dịch vụ phải sao lưu |
| Kho file riêng | Quỹ đạo lớn, không hợp để trong bảng | Phải dọn file mồ côi |
| Web hỏi tiến độ định kỳ | Đơn giản, đủ cho việc kéo dài hàng phút | Chậm hơn WebSocket vài giây |
| Giữ bước 0,05 giây | Ở 0,1 giây có người bị đẩy ra ngoài mặt bằng | Tốn thời gian tính |
| Chia khu theo nửa dưới, nửa trên cầu thang | Nhân viên hướng dẫn được bằng loa, biển báo | Không tối ưu tới từng hàng |

## 10. Hiện trạng và lộ trình

| Phần | Đã có | Còn thiếu |
|---|---|---|
| Lõi mô phỏng | Chạy, hiệu chỉnh theo 1 thí nghiệm, đề xuất phiếu | Thí nghiệm kiểm chứng độc lập, người đi chậm |
| API và tài khoản | API v1, đăng nhập Argon2, phiên lưu trong cơ sở dữ liệu, chống CSRF, giới hạn đăng nhập sai, bốn vai trò, tách dữ liệu theo đơn vị | Chọn nhiều đơn vị cho cùng một tài khoản, SSO |
| Nghiệp vụ | Sân, khán đài, bản nháp và bản đã xác nhận, kịch bản, chạy nhiều lượt cùng bộ seed, gộp kết quả, hủy, nhật ký và duyệt phiếu | Báo cáo PDF |
| Hàng đợi | Nằm trong tiến trình API | Redis, RQ, tự chạy lại khi lỗi |
| Lưu trữ | SQLite, Alembic đến 0002, quỹ đạo trên máy, kho chỉ đọc cho phương án cũ | Kiểm thử với PostgreSQL, kho file |
| Web | Đăng nhập, tài khoản, sân, phiên bản mặt bằng, kịch bản, so sánh, bản đồ chỗ ùn, xuất CSV, duyệt và in phiếu còn hiệu lực | Chỉnh sửa mặt bằng ngay trên hình |
| Bản vẽ | Đọc DXF khán đài thẳng một tầng, chọn layer và đơn vị, xem trước, báo lỗi | Khán đài cong, nhiều tầng, ảnh và PDF làm nền, lưu file gốc |
| Agent, PDF, triển khai | Chưa có | Toàn bộ |

Kỹ sư nhập kích thước hoặc file DXF để dựng mặt bằng. File DXF được đọc rồi bỏ, chỉ lưu phần hình học cần cho mô phỏng. Kịch bản gắn với phiên bản đang được xác nhận. Mỗi phương án lưu đầu vào đã dùng, mỗi lượt mới lưu seed và dấu nhận diện phiên bản lõi. Phiếu phân luồng cần ít nhất ba lượt, toàn bộ phải hoàn tất và thoát hết. Chỉ người khác có vai trò duyệt mới được duyệt hoặc trả lại. Xác nhận bản mới làm phiếu của bản trước lỗi thời.

### Việc tiếp theo

1. Kiểm thử PostgreSQL, tách hàng đợi và kho file.
2. Thử DXF do người khác vẽ, đặt ảnh bản vẽ làm nền để vẽ lại, xuất PDF.
3. Tích hợp AI agent, triển khai và kiểm thử toàn luồng.

Phạm vi dự kiến là **trọn quy trình cho một khán đài**, mục tiêu khoảng 2.000 người. Cả sân, nhiều khán đài chung hành lang, đăng nhập một lần (SSO) và giám sát nâng cao để giai đoạn sau.

### Cấu trúc thư mục đích

```text
backend/
  evac/       lõi: hình học, mô phỏng, phân tích
  services/   nghiệp vụ và phân quyền
  storage/    bảng dữ liệu, migration, kho file
  api/        đường dẫn HTTP
  workers/    việc chạy nền
  agent/      công cụ cho LLM
  tests/
frontend/src/ giao diện theo từng bước
docs/         tài liệu
```

## 11. Câu hỏi còn mở

1. Ban quản lý sân có sẵn phần mềm hay cổng nội bộ nào cần nhúng vào không?
2. Triển khai trên cloud hay trong máy chủ của khách?
3. Dùng file DXF khán đài nào để thử? Nhóm tự tìm, cần kiểm tra giấy phép sử dụng.
4. Ai là chuyên gia an toàn xem lại kết quả?
