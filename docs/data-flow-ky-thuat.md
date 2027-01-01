# Data flow kỹ thuật

Trang này dành cho người làm phần mềm: hàm nào xử lý, bảng nào lưu, định dạng nào đi qua. Bản dễ hiểu nằm ở [data flow](data-flow.md), công nghệ và cổng nằm ở [kiến trúc kỹ thuật](kien-truc-ky-thuat.md).

**Ý chính:** engine không đọc file, không đọc database. Nó chỉ nhận một gói dữ liệu đã kiểm, có mã băm. Đổi engine thì viết thêm một hàm chuyển, phần nhập liệu giữ nguyên.

## Chín bước xử lý

![Data flow kỹ thuật: chín bước, hàm xử lý, bảng trong PostgreSQL và phần chạy trong worker](hinh/data-flow-ky-thuat.png)

Cột giữa là database. API ở bên trái ghi vào, `backend/worker.py` ở bên phải lấy lượt chờ ra chạy rồi ghi kết quả lại. Nét đứt là vòng chạy thêm lượt khi kết quả còn dao động.

Dữ liệu đi từ file tới engine, chi tiết bước 2 tới bước 6:

```mermaid
flowchart LR
  F["tickets.csv, gate.csv, camera.csv"] -->|từng dòng| K["Kiểm lỗi<br/>headcount.py"]
  K -->|dòng sai và lý do| N["Người nhập sửa file"]
  K -->|vé đã bỏ mã, số camera| D[("PostgreSQL")]
  D -->|vé, số camera| C["Chốt số người<br/>headcount.py"]
  C -->|khán giả: ghế, nhóm, người đi cùng| D
  D -->|mặt bằng, ghế, khán giả, cửa chặn| G["Đóng gói, tính mã băm<br/>engine_input.py"]
  G -->|gói dữ liệu| E["Engine JuPedSim"]
  E -->|thời gian, số người còn lại| D
```

## Đọc code bắt đầu từ đâu

Mỗi việc nằm ở một file. Đọc theo thứ tự dưới đây là đi hết đường của dữ liệu.

| Việc | File | Nhận vào | Trả ra |
|---|---|---|---|
| 1. Dựng mặt bằng | [`evac/layout/drawing.py`](../backend/evac/layout/drawing.py), [`evac/layout/stand.py`](../backend/evac/layout/stand.py) | File DXF, đơn vị mét | `Stand`: vùng đi được, ghế, lối bậc, cửa, đường hầm |
| 2. Chốt khán giả | [`audience/headcount.py`](../backend/audience/headcount.py), [`evac/audience.py`](../backend/evac/audience.py) | `tickets.csv`, `gate.csv`, `camera.csv` | Danh sách `Person`: ghế, nhóm, tốc độ, người đi cùng |
| 3. Chia khu, đề xuất phiếu | [`evac/layout/zones.py`](../backend/evac/layout/zones.py) | Mặt bằng, lối bị chặn, ghế có người | `{khu ghế: lối ra}` |
| 4. Mô phỏng một lượt | [`evac/simulate.py`](../backend/evac/simulate.py) gọi [`evac/movement/core.py`](../backend/evac/movement/core.py) | Ba thứ trên và một seed | File SQLite: vị trí từng người, 0,2 đến 0,4 giây một lần |
| 5. Phân tích lượt | [`evac/analysis/viewer.py`](../backend/evac/analysis/viewer.py), [`evac/analysis/hotspots.py`](../backend/evac/analysis/hotspots.py), [`evac/analysis/cameras.py`](../backend/evac/analysis/cameras.py) | File SQLite | Thời gian ra hết, từng nhóm, hàng chờ ở từng chỗ, số camera đếm được |
| 6. Nghiệm thu | [`results/acceptance.py`](../backend/results/acceptance.py) | Kết quả mọi lượt, mốc thời gian | Một kết luận, các tiêu chí, số lượt cần chạy thêm |
| 7. Hiển thị | [`workflow.py`](../backend/workflow.py), [`api/main.py`](../backend/api/main.py), [`frontend/src`](../frontend/src) | Kết luận và quỹ đạo | Trang kịch bản, bản 3D, phiếu phân luồng, phiếu hỗ trợ |

## Một người đi như thế nào trong một lượt

1. Ngồi ở ghế trong danh sách khán giả.
2. Nghe báo động, chờ 5 đến 70 giây rồi mới đứng dậy. Một nửa số người đứng dậy trước 26 giây.
3. Đi ngang hàng ghế ra giữa lối bậc.
4. Đi theo lối bậc ra miệng hầm. Tốc độ trên bậc riêng cho từng nhóm và cho đi lên hay đi xuống.
5. Qua đường hầm ra hành lang. Tới vạch cửa thì tính là đã ra.

Hai người đi cùng nhau thì đứng dậy cùng lúc. Ở sát nhau thì họ đi thành một khối tới cửa, quỹ đạo vẫn ghi đủ hai người. Trước khi nhập khối, người đi trước đợi khi cách người kia quá 2 m, trừ khi đứng lại sẽ chắn người ngay phía sau.

**Seed** là số quyết định phần ngẫu nhiên của một lượt: tốc độ từng người và lúc họ đứng dậy. Cùng seed, cùng đầu vào thì ra đúng kết quả cũ. Hai cách đi được so bằng cùng bộ seed, nên khán giả ở hai bên là như nhau.

## Định dạng dữ liệu

| Dữ liệu | Định dạng | Ràng buộc |
|---|---|---|
| Mặt bằng `spec` | JSON: `concourse` (đa giác, mét), `obstacles[]`, `aisles[[x1, x2, dài]]`, `seats[[x, y]]`, `doors[[x1, x2]]` | Bản đã xác nhận không sửa được. Đang dùng ba mặt bằng: khu A 1.560 ghế, khu VIP 951, khu B 1.206 |
| `tickets.csv` | `ticket_id, block, row, seat_number, age_group, support, companion_ticket_id`, thêm `seat_class` nếu có | UTF-8, có tiêu đề, ghế không trùng, hạng vé đúng khu |
| `gate.csv` | `ticket_id, gate, time` | Mã vé phải có trong `tickets.csv` |
| `camera.csv` | `time, exit_id, count_in, count_out` | Tổng vào trừ tổng ra là số người trên khán đài |
| Khán giả `people[]` | `{seat, group, mate}` | `seat` là chỉ số trong `spec.seats` |
| Phiếu `plan` | `{"3-trai-duoi": "2"}` | Khóa là khối, bên, nửa. Không cho hai dòng người đi ngược chiều cắt nhau |
| Quỹ đạo | SQLite, bảng `trajectory_data(frame, id, pos_x, pos_y, ori_x, ori_y)` | Đơn vị mét. 5 Hz, trên 600 người thì 2,5 Hz. Xóa sau khi phân tích |
| Khung hình cho web | gzip JSON `{fps, frames: [[[x, y, s]]]}` | `s`: 0 đang đi, 1 đứng chờ, 2 còn ngồi. Lấy một nửa số khung |
| Số camera trực tiếp | `POST {"at": giây, "out": {"1": n}}` | Cộng dồn từ lúc báo động |

**Kích thước, đo trên mặt bằng cũ 1.454 ghế:** lượt KB-01 seed 1 có 933.896 dòng quỹ đạo, 60 MB SQLite, còn 1,7 MB sau khi bớt khung và nén. Các mức khác ở [bảng đo](cau-hinh-may.md).

## Gói dữ liệu cho engine

`GET /scenarios/{id}/engine-input` trả đúng gói mà engine sẽ nhận.

| Trường | Ý nghĩa |
|---|---|
| `version` | Phiên bản định dạng, hiện là 1. Đổi ý nghĩa một trường thì tăng số này |
| `spec` | Mặt bằng, đơn vị mét, đã tính phần cửa bị đóng bớt |
| `blocked` | Cửa bị chặn |
| `people` | Số người được mô phỏng |
| `audience[]` | `seat` (vị trí trong `spec.seats`), `group`, `mate` (ghế người đi cùng), `area`, `seat_class`, `rank` (0 ra trước). Khi vào lõi, `rank` thành `delay` = `rank` × `head_start` giây |
| `waiting[]` | Người dùng xe lăn và người đi kèm có trong danh sách khán giả. Xe lăn được mô phỏng theo số chỗ của khoang trên mặt bằng, chưa lấy từ danh sách này |
| `areas[]` | Các khu, cửa riêng, có lối phẳng không, thời hạn riêng |
| `narrowed[]` | Cửa chỉ mở một phần: cửa nào, còn rộng bao nhiêu |
| `incident` | Vùng cháy (`kind: fire`, từ mét nào tới mét nào, từ hàng nào tới hàng nào, giây thứ mấy) hoặc vật rơi (lối bậc, hàng, giây) |
| `priority` | Các đợt ra và số giây đợt sau được báo chậm hơn |
| `sha256` | Mã băm của các trường trên. Riêng hạng ghế băm bằng tên cũ (`thuong`, `xe_lan`) để phương án đã chạy vẫn khớp |

Gói bị từ chối nếu ghế trùng, ghế không tồn tại, cặp đi cùng không khớp hai chiều, số người không khớp hoặc không còn cửa mở.

Mã băm được lưu cùng phương án. Dữ liệu khác đi thì hệ thống không cho chạy thêm lượt vào phương án cũ. Cùng mã băm, cùng seed, cùng lõi thì chạy lại được đúng kết quả.

**Nối engine khác:** đọc gói này rồi viết một hàm như `for_engine()` trong `backend/scenarios/engine_input.py`. Lõi chỉ cần biết ai bị báo chậm bao nhiêu giây, không cần biết hạng vé.

## Các bảng trong database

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
  {"name": "Ghế thường A", "class": "standard", "blocks": [3, 4, 5]}
]
```

`class` là `vip`, `standard` hoặc `wheelchair`. Thêm `"rows": [1, 2]` nếu khu chỉ gồm vài hàng, `"step_free": true` nếu khu có lối phẳng, `"time_limit": 360` nếu hồ sơ thiết kế cho khu một thời hạn riêng (giây). `doors` là cửa riêng của khu: phiếu đề xuất cho khách đi cửa đó, cửa bị chặn hết thì sang cửa kề bên của khu khác.

## Vì sao PostgreSQL

| Cách | Được | Không được |
|---|---|---|
| PostgreSQL (chọn) | Nhiều lượt cùng ghi. Khóa ngoại chặn khán giả ngồi ghế không tồn tại. Có sẵn trong `docker-compose.yml` | Phải bật Docker, tốn thêm RAM |
| SQLite | Không cần cài | Mỗi lúc một tiến trình được ghi. Hệ thống không bật kiểm khóa ngoại. Giữ lại để chạy thử |
| MongoDB | Lưu JSON tiện | Dữ liệu ở đây là ghế, vé, khán giả nối với nhau, cần khóa giữa các bảng |

Quỹ đạo từng người không vào PostgreSQL: một lượt gần một triệu dòng, chỉ đọc để chiếu lại nên để ở file nén.

## Khi cháy, ai ra trước

Mặc định là không ưu tiên ai: mọi khán giả ra cùng lúc, đúng như SGSA mô tả khi có sự cố khẩn cấp. Khi phải chia đợt:

| Đợt | Ai | Căn cứ |
|---|---|---|
| 1 | Người ở khu có cháy, và người khó đi lại cùng người đi kèm, ở mọi khu | Cứu hỏa London, Policy 120, mục 6.10 và 6.11; hướng dẫn của chính phủ Anh cho nơi tập trung đông người, trang 57 |
| 2 | Tất cả những người còn lại, gồm cả khách VIP | Như trên |

- Không hướng dẫn nào nhóm đã đọc cho khách VIP ra trước. Mức `vip` chỉ để chạy so sánh ở KB-05, và luôn đứng sau đợt 1 nếu dùng chung.
- Khi chạy cả khán đài, đợt 1 là cả khu có cháy (`first`) và người cần đi kèm cùng người đi với họ ở mọi khu (`needy_first`, mặc định bật). Phương án tạo trước ngày 31/12/2026 chưa có `needy_first` thì giữ cách cũ: người cần đi kèm ở khu khác vẫn phải chờ.
- Trong một khu, khu có cháy là khối ghế dùng chung lối bậc bị chặn. Nhóm suy ra từ "tầng có cháy" trong hướng dẫn cho nhà nhiều tầng; hướng dẫn không cho khoảng cách mét nào.
- `head_start` là số giây đợt sau được báo chậm hơn. Chưa tìm được nguồn cho con số này nên không có giá trị mặc định: phải tự ghi và chạy thử nhiều mức.
- Khu VIP có cửa riêng (`doors`) và thời hạn riêng (`time_limit`) theo hồ sơ thiết kế. Bảng nguồn từng số chưa đưa lên repo.

## Kịch bản nào dùng dữ liệu nào

KB-01 đến KB-05 là [năm kịch bản đang dùng](kiem-chung.md#8-năm-kịch-bản-trên-cả-khán-đài). Các ca chia nhóm tuổi, đóng một cánh cửa, ghép cả tầng và người cần đi kèm nằm ngoài năm kịch bản này, phần mềm vẫn chạy được: nhóm tuổi và cánh cửa bằng `scripts.validate_doors`, người cần đi kèm bằng `scripts.more_wide`.

| Kịch bản | Khai ở đâu | Lõi hiện tại |
|---|---|---|
| Thí nghiệm 1 đến 4 | Script `validate`, `validate_esprit`, không qua database | Chạy được |
| Chia nhóm tuổi | `POST /headcounts`, `source=mix`, `groups={"adult":159,"young":87,"older":36,"child":18}` | Chạy được |
| Đóng một cánh cửa | Kịch bản có `narrowed` | Chạy được |
| Ghép cả tầng | `POST /product/tier/options`, ghép các khu cùng sân | Chạy được |
| KB-03: xe lăn | `groups` có `wheelchair`, khu có `step_free` | Chạy được khi mặt bằng có khoang xe lăn (`bays`), số xe lấy theo số chỗ của khoang |
| Người cần đi kèm | `groups={"assisted":37}`, `fill=true` | Chạy được |
| KB-01, KB-02 | `source=full` hoặc file vé, `blocked` | Chạy được |
| KB-04, KB-05: vật rơi, cháy | Kịch bản có `incident`. Bật LED là cách đi `mode=led`, không phải dữ liệu kịch bản | Chạy được |
| KB-05: cháy, so thứ tự ra | `priority` khi bấm chạy: không đặt, `[["nguy_hiem","khuyet_tat"]]`, hoặc `[["vip"]]` để so sánh | Chạy được, mỗi đợt sau được báo chậm hơn `head_start` giây |

Kết quả mỗi lượt được tách theo nhóm người, khu, hạng vé và đợt ra. Lượt cả khán đài ghi thêm `groups`, `pairs`, `zones` (khối ghế nào ra cửa nào) và `waves` (từng đợt ra lúc mấy), tính ở [`runs/people.py`](../backend/runs/people.py). Lượt chạy trước khi có các mục này thì `python -m scripts.conclude` đọc lại từ file chiếu. Khi có vật rơi, người bị trúng hoặc bị cô lập được đếm riêng, không coi là đã ra. Phương án có chia đợt không lẫn vào bảng so hai cách đi, web để ở mục "Ai ra trước".

**Đèn LED:** `POST /scenarios/{id}/leds` tính hướng đèn từ chỗ mọi người đang đứng trong lượt chiếu, `POST /scenarios/{id}/leds/confirm` để người trực xác nhận, `GET /scenarios/{id}/leds` cho bộ điều khiển đèn đọc. Lệnh nằm ở cột `scenario.led_order`, chưa xác nhận thì `GET` không trả gì. Chưa nối đèn thực tế.

## Chuyển dữ liệu cũ và sao lưu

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

## Chưa có

- Bảng ghi lỗi nhập trên web: hiện trang Khán giả chỉ hiện câu báo với 5 lỗi đầu.
- Lấy vé và số camera thẳng từ hệ thống của sân: hiện nhập bằng file hoặc nhận từ [lakehouse](data-flow.md#nối-với-lakehouse), đều là số giả lập.
- Ô nhập chỗ cháy, cửa đóng bớt, thứ tự ưu tiên trên web: hiện khai qua API.
- Số người đếm từ video HERMES: đang là file, chưa vào database.

## Từ dùng trong code và trên màn hình

| Trên màn hình | Trong code | Nghĩa |
|---|---|---|
| Kịch bản | `Scenario` | Mặt bằng, số khán giả và lối bị chặn |
| Cách đi | `mode`: `nearest`, `plan`, `led` | Khán giả tự đi, đi theo phiếu, hoặc theo đèn LED khi có vật rơi |
| Ai ra trước | `priority`, `rank`, `delay` | Các đợt ra, đợt của từng người, số giây người đó được báo chậm hơn |
| Lượt | `Run` | Một lần chạy với một seed |
| Mốc | `limit` | Thời gian tối đa cho phép, đang là 480 giây |
| Thời gian nghiệm thu | `fit.bound` | Mức mà ít nhất 95% số lần sơ tán theo mô hình không vượt |
| Điểm chết | `dead` | Chỗ có hàng chờ kéo dài, lặp lại ở hầu hết các lượt |
| Lối bậc, đường hầm | `aisle`, `tunnel` | Cầu thang giữa các khối ghế, và lối từ đó ra hành lang |
