# Data flow

[Phần A](#a-tổng-quan) dành cho mọi người, không cần biết lập trình. [Phần B](#b-kỹ-thuật) dành cho người làm phần mềm. Các khối của hệ thống nằm ở [kiến trúc](kien-truc.md).

## A. Tổng quan

**Ý chính:** vé và camera cho biết khán đài có bao nhiêu người, thuộc nhóm nào. Hệ thống mô phỏng những người đi được cầu thang, lập danh sách người phải chờ hỗ trợ, rồi trả về hai phiếu cho ban quản lý sân.

![Data flow](hinh/data-flow.png)

**Khán đài dùng làm ví dụ:** [khán đài Đông, khu phía Nam](kich-ban.md#1-mặt-bằng-chung), mặt bằng tham khảo bản vẽ, 3 lối ra, 1.454 ghế trong mô phỏng. Mặt bằng phải chốt trước, vì các bước sau đều dùng nó.

**Cách đọc:** đi từ trên xuống. Ở bước 2, hệ thống tách người đi được cầu thang (nhánh xanh) và người không đi được cùng người đi kèm (nhánh vàng). Nhánh xanh được mô phỏng. Nhánh vàng **chưa mô phỏng**, vì mặt bằng chưa có lối không bậc: họ ở lại chờ và được ghi vào phiếu hỗ trợ. Chưa đủ lượt thì chạy thêm, chưa đạt thì sửa phiếu phân luồng và chạy lại bước 3.

### Bốn bước tính

| Bước | Nhận vào | Làm gì | Đưa ra |
|---|---|---|---|
| 1. Chốt số người | Vé, lượt quét cổng, số đếm camera | So số vé đã quét với số camera đếm được | Số người và những ghế đang có người |
| 2. Chia nhóm | Loại vé, đăng ký hỗ trợ | Xếp mỗi người vào 1 trong 6 nhóm, ghép người đi kèm | Danh sách khán giả: ghế, nhóm, tốc độ, lối đi |
| 3. Mô phỏng | Danh sách khán giả, mặt bằng, cửa bị chặn, chỗ cháy nếu có | Chạy nhiều lượt, mỗi lượt đổi seed | Thời gian thoát, vị trí từng người theo thời gian |
| 4. Đánh giá | Kết quả mọi lượt | Tìm điểm chết, xem riêng từng nhóm, so các phương án. Thiếu lượt thì quay lại bước 3 | Một kết luận nghiệm thu, phiếu phân luồng, phiếu hỗ trợ |

### Ví dụ với 1.400 người

Số vé và số camera dưới đây là số minh họa.

1. **Chốt số người:** 1.414 vé đã quét, camera đếm được 1.400 người. Lệch 1%, dưới ngưỡng 5%, nên lấy 1.400. 14 vé không có người ngồi thì bỏ ngẫu nhiên, nhưng luôn giữ người đã đăng ký hỗ trợ.
2. **Chia nhóm:** 727 người lớn, 398 người trẻ, 165 người già, 82 trẻ em, 14 người khuyết tật trí tuệ, 14 người dùng xe lăn. Có 14 người lớn đi kèm xe lăn nên nhánh vàng có 28 người, nhánh xanh có 1.372 người. Số xe lăn là [giả định để thử](doi-tuong.md#chia-số-người-cho-6-nhóm).
3. **Mô phỏng:** một trong 3 lối ra bị chặn. Chạy hai phương án: để khán giả tự chọn cửa, và chia khu nào đi cửa nào. Mỗi phương án ít nhất 10 lượt, chạy thêm nếu kết quả còn dao động ([cách tính](nghiem-thu.md)).
4. **Đánh giá:** chọn phương án mà **mọi nhóm đều ra được** trong **8 phút** và thời gian ngắn hơn. Mốc 8 phút lấy từ [thiết kế của sân](kich-ban.md#5-ngưỡng-nghiệm-thu).

### Khi nào phải dừng lại

| Bước | Dừng khi | Xử lý |
|---|---|---|
| 1 | Vé và camera lệch quá 5% | Người phụ trách chọn nguồn và ghi lý do |
| 2 | Người cần hỗ trợ chưa có người đi kèm | Đưa vào phiếu hỗ trợ để cử nhân viên |
| 3 | Còn người bị kẹt trong lượt chạy | Báo rõ, không tính lượt đó vào trung bình |
| 4 | Một nhóm không ra được | Phương án không đạt, dù các nhóm khác ra nhanh. Sửa phiếu rồi chạy lại bước 3 |

### Hai phiếu đầu ra

| Phiếu | Ai dùng | Nội dung |
|---|---|---|
| Phân luồng | Nhân viên đứng ở lối đi, cửa hầm | Khu nào đi cửa nào, chỗ nào dễ ùn |
| Hỗ trợ | Nhân viên hỗ trợ | Ghế nào cần giúp, giúp gì, đi lối nào, cần mấy nhân viên |

Phiếu phải được người có quyền duyệt trước khi dùng. Người chạy mô phỏng không tự duyệt.

### Vì sao tin được kết quả

Trước khi dùng cho cả khán đài, mô hình phải tái hiện được một lần thoát của **300 người tham gia thực nghiệm** ở ESPRIT arena.

![Kiểm chứng mô hình](hinh/kiem-chung-mo-hinh.png)

- **188 và 179 giây** là hai lượt thực nghiệm với 300 người ([HERMES, trang 12](http://ped.fz-juelich.de/experiments/2009.05.12_Duesseldorf_Messe_Hermes/docu/VersuchsdokumentationHERMES.pdf#page=15)). Nhóm còn phải đếm từ video để có số người ra theo từng giây.
- **196,6 giây** là trung bình 10 lượt mô phỏng, chậm hơn 4,6% và 9,8%. Mô hình được hiệu chỉnh theo chính thực nghiệm này nên chưa đủ để kết luận mô hình đúng. Ba ca 150, 100 và 75 người lệch 1,4% đến 5,3%, nhưng nhóm đã xem chúng trước khi chọn tốc độ, xem [kiểm chứng](kiem-chung.md#kiểm-chứng-độc-lập).
- Khán đài Đông không có số đo thực tế để so, nên so với mốc 8 phút trong thiết kế.

### Dữ liệu lấy từ đâu

| Dữ liệu | Nguồn |
|---|---|
| Vé, đăng ký hỗ trợ, lượt quét cổng | Sân cung cấp. Trong lúc chờ thì dùng file `.csv` giả lập |
| Số đếm camera | Camera ở cửa hầm. Dùng video HERMES để thử độ chính xác |
| Mặt bằng khu 300 người | Bản vẽ HERMES, luận án Burghardt, khóa luận Meier |
| Mặt bằng khán đài Đông | Bản vẽ trong [hồ sơ xin phép xây dựng năm 2015](https://publicregister.haringey.gov.uk/pr/s/planning-application/a0i8d000002GB1NAAW/hgy20153000?c__r=Arcus_BE_Public_Register). Phải xin phép chủ bản vẽ trước khi trình diễn hay công bố |
| Khu xe lăn, lối không bậc | Hồ sơ không ghi chỗ xe lăn ở khu này, phải hỏi sân |
| Tỷ lệ và tốc độ từng nhóm | Các bài báo ở [doi-tuong.md](doi-tuong.md) |

## B. Kỹ thuật

**Ý chính:** engine không đọc file, không đọc database. Nó chỉ nhận một gói dữ liệu đã kiểm, có mã băm. Đổi engine thì viết thêm một hàm chuyển, phần nhập liệu giữ nguyên.

### Tám bước xử lý

![Data flow: tám bước xử lý với đầu vào, hàm, đầu ra và nơi lưu trữ](hinh/data-flow-ky-thuat.png)

Bước 6 và 7 chạy trong chương trình riêng là `backend/worker.py`. Các bước còn lại chạy trong API. Dấu * trong hình là phần chưa đưa lên Git.

Dữ liệu đi từ file tới engine, chi tiết bước 2 tới bước 6:

```mermaid
flowchart LR
  F["ve.csv, quet-cong.csv, camera.csv"] -->|từng dòng| K["Kiểm lỗi<br/>headcount.py"]
  K -->|dòng sai và lý do| N["Người nhập sửa file"]
  K -->|vé đã bỏ mã, số camera| D[("PostgreSQL")]
  D -->|vé, số camera| C["Chốt số người<br/>headcount.py"]
  C -->|khán giả: ghế, nhóm, người đi cùng| D
  D -->|mặt bằng, ghế, khán giả, cửa chặn| G["Đóng gói, tính mã băm<br/>engine_input.py"]
  G -->|gói dữ liệu| E["Engine JuPedSim"]
  E -->|thời gian, số người còn lại| D
```

### Định dạng dữ liệu

| Dữ liệu | Định dạng | Ràng buộc |
|---|---|---|
| Mặt bằng `spec` | JSON: `concourse` (đa giác, mét), `obstacles[]`, `aisles[[x1, x2, dài]]`, `seats[[x, y]]`, `doors[[x1, x2]]` | Bản đã xác nhận không sửa được. Mẫu đang dùng: 1.454 ghế, 3 lối bậc, 3 cửa |
| `ve.csv` | `ma_ve, khoi, hang, ghe, loai_ve, ho_tro, ma_ve_di_kem`, thêm `hang_ve` nếu có | UTF-8, có tiêu đề, ghế không trùng, hạng vé đúng khu |
| `quet-cong.csv` | `ma_ve, cong, gio` | Mã vé phải có trong `ve.csv` |
| `camera.csv` | `gio, loi_ra, vao, ra` | Tổng vào trừ tổng ra là số người trên khán đài |
| Khán giả `people[]` | `{seat, group, mate}` | `seat` là chỉ số trong `spec.seats` |
| Phiếu `plan` | `{"3-trai-duoi": "2"}` | Khóa là khối, bên, nửa. Không cho hai dòng người đi ngược chiều cắt nhau |
| Quỹ đạo | SQLite, bảng `trajectory_data(frame, id, pos_x, pos_y, ori_x, ori_y)` | Đơn vị mét. 5 Hz, trên 600 người thì 2,5 Hz. Xóa sau khi phân tích |
| Khung hình cho web | gzip JSON `{fps, frames: [[[x, y, s]]]}` | `s`: 0 đang đi, 1 đứng chờ, 2 còn ngồi. Lấy một nửa số khung |
| Số camera trực tiếp | `POST {"at": giây, "out": {"1": n}}` | Cộng dồn từ lúc báo động |

**Kích thước:** lượt KB-11 seed 1 có 933.896 dòng quỹ đạo, 60 MB SQLite, còn 1,7 MB sau khi bớt khung và nén. Các mức khác ở [bảng đo](cau-hinh-may.md).

### Gói dữ liệu cho engine

`GET /scenarios/{id}/engine-input` trả đúng gói mà engine sẽ nhận.

| Trường | Ý nghĩa |
|---|---|
| `version` | Phiên bản định dạng, hiện là 1. Đổi ý nghĩa một trường thì tăng số này |
| `spec` | Mặt bằng, đơn vị mét, đã tính phần cửa bị đóng bớt |
| `blocked` | Cửa bị chặn |
| `people` | Số người được mô phỏng |
| `audience[]` | `seat` (vị trí trong `spec.seats`), `group`, `mate` (ghế người đi cùng), `area`, `seat_class`, `rank` (0 ra trước). Khi vào lõi, `rank` thành `delay` = `rank` × `head_start` giây |
| `waiting[]` | Người dùng xe lăn và người đi kèm. Engine hiện tại chưa mô phỏng nhóm này |
| `areas[]` | Các khu, cửa riêng, có lối phẳng không, thời hạn riêng |
| `narrowed[]` | Cửa chỉ mở một phần: cửa nào, còn rộng bao nhiêu |
| `incident` | Vật rơi khi cháy: lối bậc, từ hàng nào tới hàng nào, giây thứ mấy |
| `priority` | Các đợt ra và số giây đợt sau được báo chậm hơn |
| `sha256` | Mã băm của các trường trên |

Gói bị từ chối nếu ghế trùng, ghế không tồn tại, cặp đi cùng không khớp hai chiều, số người không khớp hoặc không còn cửa mở.

Mã băm được lưu cùng phương án. Dữ liệu khác đi thì hệ thống không cho chạy thêm lượt vào phương án cũ. Cùng mã băm, cùng seed, cùng lõi thì chạy lại được đúng kết quả.

**Nối engine khác:** đọc gói này rồi viết một hàm như `for_engine()` trong `backend/services/engine_input.py`. Lõi chỉ cần biết ai bị báo chậm bao nhiêu giây, không cần biết hạng vé.

### Các bảng trong database

```mermaid
erDiagram
  VENUE ||--o{ STAND : "gồm"
  STAND ||--o{ STAND_VERSION : "có phiên bản"
  STAND_VERSION ||--o{ AREA : "chia khu"
  STAND_VERSION ||--o{ SEAT : "có ghế"
  STAND_VERSION ||--o{ HEADCOUNT : "có lần chốt số người"
  HEADCOUNT ||--o{ SOURCE_FILE : "nhập từ"
  HEADCOUNT ||--o{ TICKET : "có vé"
  HEADCOUNT ||--o{ CAMERA_COUNT : "có số camera"
  HEADCOUNT ||--o{ AUDIENCE : "chốt ra"
  SEAT ||--o{ AUDIENCE : "được ngồi"
  STAND_VERSION ||--o{ SCENARIO : "dùng cho"
  HEADCOUNT ||--o{ SCENARIO : "dùng cho"
  SCENARIO ||--o{ OPTIONS : "có phương án"
  SCENARIO ||--o{ LIVE_COUNT : "nhận số trực tiếp"
  OPTIONS ||--o{ RUNS : "mỗi seed một lượt"
  OPTIONS ||--o| APPROVAL : "được duyệt"
```

| Bảng | Mỗi dòng là | Database tự chặn |
|---|---|---|
| `stand_version` | Mặt bằng của một khán đài, xác nhận rồi thì không sửa được | |
| `headcount` | Một lần chốt số người: số theo vé, theo camera, nguồn được chọn, lý do nếu lệch | |
| `scenario` | Tên kịch bản, lối bị chặn, lần chốt số người | |
| `options` | Một phương án: cách đi, phiếu phân luồng, mã băm đầu vào | |
| `approval` | Người duyệt, lý do, thời điểm | Hai phiếu cho một phương án |
| `area` | Một khu theo loại vé: hạng, cửa riêng, có lối phẳng không | Hạng lạ |
| `seat` | Một ghế của một phiên bản mặt bằng: khối, hàng, số, tọa độ, khu | Trùng ghế, khu không tồn tại |
| `source_file` | Một file đã nhập: mã băm, số dòng | |
| `ticket` | Một vé, đã thay mã vé bằng số thứ tự | Hai vé một ghế, ghế không tồn tại, người đi cùng không tồn tại |
| `camera_count` | Số vào, ra ở một lối trong một khoảng giờ | Trùng giờ và lối, số âm |
| `live_count` | Số camera trực tiếp ở một lối, tại một lần gửi | Số âm |
| `audience` | Một khán giả đã chốt, kèm nguồn: từ vé, thêm theo camera, chia theo tỷ lệ | Hai người một ghế, ghế không tồn tại, nhóm lạ |
| `runs` | Một lượt chạy: seed, tình trạng, ai đang giữ, lần cuối báo còn sống, đã thử mấy lần. Đây cũng là hàng đợi | |
| `worker` | Chương trình chạy mô phỏng đang mở: bản lõi, số lượt cùng lúc | |

Không lưu tên khách, mã vé và nội dung file.

**Kiểm file:** `POST /headcounts/check` báo mọi dòng sai trong một lần mà không lưu gì. Khi nhập chính thức, có một dòng sai thì cả lần nhập bị từ chối.

**Chia khu:** ghi trong file cấu hình khán đài, `load_stand` gán vào từng ghế. Khu ghi trước được xét trước. Không khai thì cả khán đài là một khu và không kiểm hạng vé.

```json
"areas": [
  {"name": "VIP", "class": "vip", "blocks": [1, 2], "doors": ["1", "2"]},
  {"name": "Ghế thường A", "class": "thuong", "blocks": [3, 4, 5]}
]
```

`class` là `vip`, `thuong` hoặc `xe_lan`. Thêm `"rows": [1, 2]` nếu khu chỉ gồm vài hàng, `"step_free": true` nếu khu có lối phẳng, `"time_limit": 360` nếu hồ sơ thiết kế cho khu một thời hạn riêng (giây). `doors` là cửa riêng của khu: phiếu đề xuất cho khách đi cửa đó, cửa bị chặn hết thì sang cửa kề bên của khu khác.

### Vì sao PostgreSQL

| Cách | Được | Không được |
|---|---|---|
| PostgreSQL (chọn) | Nhiều lượt cùng ghi. Khóa ngoại chặn khán giả ngồi ghế không tồn tại. Có sẵn trong `docker-compose.yml` | Phải bật Docker, tốn thêm RAM |
| SQLite | Không cần cài | Mỗi lúc một tiến trình được ghi. Hệ thống không bật kiểm khóa ngoại. Giữ lại để chạy thử |
| MongoDB | Lưu JSON tiện | Dữ liệu ở đây là ghế, vé, khán giả nối với nhau, cần khóa giữa các bảng |

Quỹ đạo từng người không vào PostgreSQL: một lượt gần một triệu dòng, chỉ đọc để chiếu lại nên để ở file nén.

### Khi cháy, ai ra trước

Mặc định là không ưu tiên ai: mọi khán giả ra cùng lúc, đúng như SGSA mô tả khi có sự cố khẩn cấp. Khi phải chia đợt:

| Đợt | Ai | Căn cứ |
|---|---|---|
| 1 | Người ở khu có cháy, và người khó đi lại cùng người đi kèm, ở mọi khu | Cứu hỏa London, Policy 120, mục 6.10 và 6.11; hướng dẫn của chính phủ Anh cho nơi tập trung đông người, trang 57 |
| 2 | Tất cả những người còn lại, gồm cả khách VIP | Như trên |

- Không hướng dẫn nào nhóm đã đọc cho khách VIP ra trước. Mức `vip` chỉ để chạy so sánh ở KB-14, và luôn đứng sau đợt 1 nếu dùng chung.
- Khu có cháy là khối ghế dùng chung lối bậc bị chặn. Nhóm suy ra từ "tầng có cháy" trong hướng dẫn cho nhà nhiều tầng; hướng dẫn không cho khoảng cách mét nào.
- `head_start` là số giây đợt sau được báo chậm hơn. Chưa tìm được nguồn cho con số này nên không có giá trị mặc định: phải tự ghi và chạy thử nhiều mức.
- Khu VIP có cửa riêng (`doors`) và thời hạn riêng (`time_limit`) theo hồ sơ thiết kế. Nguồn từng số ở [bang-chung.md](bang-chung.md).

### Kịch bản nào dùng dữ liệu nào

| Kịch bản | Khai ở đâu | Lõi hiện tại |
|---|---|---|
| KB-01 đến KB-04 | Script `validate`, `validate_esprit`, không qua database | Chạy được |
| KB-05: nhóm tuổi | `POST /headcounts`, `source=mix`, `groups={"adult":159,"young":87,"older":36,"child":18}` | Chạy được |
| KB-06: đóng một cánh | Kịch bản có `narrowed` | Chạy được |
| KB-07: ghép cả tầng | `areas` trong file cấu hình | Chờ mặt bằng cả tầng |
| KB-08: xe lăn | `groups` có `wheelchair`, khu có `step_free` | Chưa, danh sách nằm ở `waiting` |
| KB-10: người cần đi kèm | `groups={"assisted":37}`, `fill=true` | Chạy được |
| KB-11, KB-12 | `source=full` hoặc file vé, `blocked` | Chạy được |
| KB-13: cháy, vật rơi | Kịch bản có `incident`. Bật LED là cách đi `mode=led`, không phải dữ liệu kịch bản | Chạy được |
| KB-14: ai ra trước | `priority` khi bấm chạy: không đặt, `[["nguy_hiem","khuyet_tat"]]`, hoặc `[["vip"]]` để so sánh | Chạy được, mỗi đợt sau được báo chậm hơn `head_start` giây |

Kết quả mỗi lượt được tách theo nhóm người, khu, hạng vé và đợt ra. Khi có vật rơi, người bị trúng hoặc bị cô lập được đếm riêng, không coi là đã ra. Phương án có chia đợt không lẫn vào bảng so hai cách đi, web để ở mục "Ai ra trước".

**Đèn LED:** `POST /scenarios/{id}/leds` tính hướng đèn từ chỗ mọi người đang đứng trong lượt chiếu, `POST /scenarios/{id}/leds/confirm` để người trực xác nhận, `GET /scenarios/{id}/leds` cho bộ điều khiển đèn đọc. Lệnh nằm ở cột `scenario.led_order`, chưa xác nhận thì `GET` không trả gì. Chưa nối đèn thực tế.

### Chuyển dữ liệu cũ và sao lưu

- Lần mở API kế tiếp tự thêm bảng và chép khán giả cũ sang bảng mới. Cột `headcount.people` cũ vẫn còn để đối chiếu.
- `python -m scripts.move_to_postgres` chép SQLite sang PostgreSQL, so từng dòng, lệch là hủy hết. Không ghi vào database đã có dữ liệu.
- Tài khoản đã xóa mà nhật ký còn nhắc tới được giữ chỗ bằng một tài khoản không đăng nhập được.

**Sao lưu**, chạy ở thư mục gốc. Lấy file ra bằng `cp`, không dùng dấu `>` của PowerShell vì nó làm hỏng file nhị phân:

    docker compose exec -T db pg_dump -U evac -Fc -f /tmp/evac.dump evac
    docker compose cp db:/tmp/evac.dump evac.dump

Khôi phục vào một database mới, đang trống:

    docker compose cp evac.dump db:/tmp/evac.dump
    docker compose exec -T db createdb -U evac evac_moi
    docker compose exec -T db pg_restore -U evac -d evac_moi --no-owner /tmp/evac.dump

Khung hình 3D nằm ở file nén trong `backend/data`, không ở trong bản sao lưu này nên phải chép riêng.

### Chưa có

- Bảng ghi lỗi nhập trên web: hiện trang Khán giả chỉ hiện câu báo với 5 lỗi đầu.
- Lấy vé và số camera thẳng từ hệ thống của sân: hiện nhập bằng file.
- Ô nhập chỗ cháy, cửa đóng bớt, thứ tự ưu tiên trên web: hiện khai qua API.
- Số người đếm từ video HERMES: đang là file, chưa vào database.
