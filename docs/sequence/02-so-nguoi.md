# 2. Nhận vé, cổng, camera rồi chốt số người

**Ý chính:** vé cho biết ai ngồi đâu, cổng cho biết ai đã vào, camera cho biết trên khán đài đang có bao nhiêu người. Ba nguồn lệch nhau không quá 5% thì máy tự chốt theo camera. Lệch hơn thì dừng lại chờ kỹ sư chọn.

## Sơ đồ: nộp file CSV

```mermaid
sequenceDiagram
  autonumber
  actor KS as Kỹ sư
  participant A as audience/routes.py
  participant C as Crowds<br/>audience/crowds.py
  participant H as audience/headcount.py
  participant T as audience/dataset.py
  participant B as Database

  opt Kiểm trước, không lưu
    KS->>A: POST /headcounts/check
    A->>C: check_files(files)
    C->>H: count(...)
    H-->>KS: ok hoặc mọi dòng sai
  end
  KS->>A: POST /headcounts (source = files)
  A->>C: create_headcount(name, source, files, ...)
  C->>T: fill_seats(s, version), classes(s, version_id)
  C->>H: count(stand, tickets, gate, camera, classes, events)
  H->>H: read_tickets: ghế có thật, không trùng, đủ người đi cùng
  H->>H: read_gate, read_events, read_camera
  alt Có dòng sai
    H-->>KS: Rejected 422, kèm số dòng và lý do
  end
  H->>H: anonymous: thay mã vé bằng số thứ tự
  H->>H: compare: gap = (camera - đã vào) / đã vào
  H-->>C: sold, scanned, camera, gap, chosen
  C->>C: save_count(item, found, built)
  C->>B: thêm Headcount
  C->>T: save_import
  T->>B: SourceFile, Ticket, TicketEvent, CameraCount
  alt Lệch không quá 5%, hoặc không có camera
    C->>C: settle(item, built)
  else Lệch quá 5%
    C-->>KS: chosen để trống, chưa dùng được
    KS->>A: POST /headcounts/{id}/choose (source, reason)
    A->>C: choose(key, source, reason)
    C->>C: settle(item, built)
  end
  C->>H: settle(stand, tickets, target)
  H-->>C: từng ghế: nhóm, người đi cùng
  C->>T: save_audience
  T->>B: Audience, mỗi ghế một người
  C-->>KS: Tổng số người, số người được mô phỏng
```

`target` là số người theo camera, hoặc để trống khi chọn theo vé.
- Camera ít hơn số vé đã vào: bỏ bớt người theo ngẫu nhiên cố định, nhưng giữ người cần hỗ trợ và mọi cặp đi cùng.
- Camera nhiều hơn: thêm người lớn vào ghế trống cho đủ.

Không có file thì `source` là `full` (kín ghế, gọi `full`), `mix` (tự đặt số từng nhóm, gọi `mix`) hoặc `sample` (bốn file giả lập, gọi `sample`).

## Sơ đồ: hệ thống khác gửi qua API

```mermaid
sequenceDiagram
  autonumber
  actor KS as Kỹ sư
  participant M as Hệ thống vé,<br/>máy quét, camera
  participant A as audience/intake_routes.py
  participant I as audience/intake.py
  participant R as audience/intake_results.py
  participant W as Workflow
  participant B as Database

  KS->>A: POST /intakes (name, match_date)
  A->>I: open_intake(w, name, day)
  I->>B: Intake, chỉ lưu mã băm của khóa
  I-->>KS: khóa ghi và khóa đọc, hiện một lần
  loop Suốt trận
    M->>A: PUT hoặc POST /intakes/{id}/tickets, /events, /camera
    A->>I: enter(s, key, submitted, write)
    I-->>A: đúng khóa, đợt còn mở
    A->>I: receive(s, item, plan, kind, rows)
    I->>I: clean từng dòng
    I->>B: IntakeRow, dòng gửi sau thay dòng trước
    I-->>M: số dòng đã ghi, dòng sai kèm lý do
  end
  KS->>A: POST /intakes/{id}/headcounts
  A->>R: settle(w, key, name)
  R->>R: problems, timeline, pairs
  loop Từng khu
    R->>R: anonymous rồi compare, như khi nộp CSV
    R->>W: save_count(head, found, built)
    W->>B: Headcount, Ticket, Audience
  end
  R-->>KS: Số người từng khu
```

Có thêm đường `/feeds` ở `audience/feed_routes.py` cho một khu: bốn khóa riêng cho bốn nguồn, lưu ở `FeedRow`, tới lúc chốt cũng gọi `count` như nộp CSV. Ba đường vào khác nhau nhưng chung một chỗ đối chiếu là `compare`.

**Lấy số người ở một phút bất kỳ.** `POST /headcounts/{id}/snapshot` gọi `snapshot`, đọc bảng `TicketEvent` và tạo một lần chốt mới chỉ gồm người đang ngồi ở ghế lúc đó.

## Class trong luồng

| Class | Ngoài đời là gì | File |
|---|---|---|
| `Stand`, `StandSpec` | Mặt sàn khán đài và phiếu ghi kích thước của nó, xem [luồng 1](01-mat-bang.md). Ở đây chỉ dùng danh sách ghế và lối ra của `Stand` để biết vé, camera có khớp mặt bằng không | `evac/layout/stand.py` |
| `Crowds` | Người phụ trách chốt số khán giả | `audience/crowds.py` |
| `Rejected` | Tờ trả lại file, ghi đủ dòng nào sai vì sao | `audience/headcount.py` |
| `Headcount` | Một lần chốt số người, có tên, giờ, nguồn, lý do chọn | `db/tables/audience.py` |
| `Ticket` | Một vé đã bỏ mã vé, chỉ còn số thứ tự, ghế, nhóm | `db/tables/audience.py` |
| `TicketEvent` | Một lần quét vé, quét mặt, vào ghế hoặc rời ghế, và phút xảy ra | `db/tables/audience.py` |
| `CameraCount` | Số người vào, ra ở một lối trong một khoảng giờ | `db/tables/audience.py` |
| `SourceFile` | Dấu vết của file đã nộp: mã băm và số dòng, không giữ nội dung | `db/tables/audience.py` |
| `Audience` | Danh sách cuối: mỗi ghế một người, nhóm nào, đi cùng ai | `db/tables/audience.py` |
| `Intake`, `IntakeRow` | Một đợt nhận dữ liệu cho cả trận, và từng dòng đã nhận | `db/tables/audience.py` |
| `Feed`, `FeedRow` | Một đợt nhận cho một khu, và từng dòng đã nhận | `db/tables/audience.py` |
| `Plan` | Sơ đồ ghế và lối ra của cả khán đài, để tra vé thuộc khu nào | `audience/intake_rows.py` |

## Vì sao file nằm ở đó

| File | Thư mục | Vì sao tách |
|---|---|---|
| `headcount.py` | `audience` | Chỉ có quy tắc đối chiếu, không đụng database, nên thử được bằng dữ liệu tự tạo |
| `crowds.py` | `audience` | Giữ trình tự: ai được chốt, lúc nào phải dừng chờ chọn |
| `dataset.py` | `audience` | Chỗ ghi các bảng ghế, vé, khán giả. Engine đọc lại đúng những gì đã chốt |
| `intake.py`, `intake_rows.py`, `intake_checks.py`, `intake_results.py` | `audience` | Chia theo việc: nhận và giữ khóa, kiểm từng dòng, kiểm giữa các dòng, chốt |
| `intakes.py`, `feeds.py` | `api` | Máy gửi dữ liệu đăng nhập bằng khóa, không bằng tài khoản như người dùng, nên tách khỏi `main.py` |

`evac` không có file nào ở luồng này. Engine không cần biết số người tới từ vé hay camera.

## Hạn chế ở bước này

| Điều | Loại |
|---|---|
| Tỷ lệ nhóm khi không có vé: 53% người lớn, 29% trẻ, 12% già, 6% trẻ em, đếm ở một sân Canada | Đã đo, ở nơi khác |
| Ngưỡng lệch 5% giữa vé và camera (`TOLERANCE`) | Giả định, nhóm đề xuất |
| Người thêm vào cho khớp camera đều là người lớn, ngồi ghế trống ngẫu nhiên | Giả định |
| 1% khán giả cần người đi kèm, lấy theo tỷ lệ dân số chứ không phải khán giả | Giả định |
| Bốn file mẫu: bán 97% vé, 3% không đến, camera sót 1% hoặc 10% | Giả định, chỉ để thử phần mềm |
| Camera thực tế đếm sai bao nhiêu | Chưa kiểm chứng |

- Chưa có phần AI đếm người từ video. Hệ thống chỉ nhận con số đã đếm sẵn.
- Mô phỏng chỉ gồm người ở ghế. Người đang ở hành lang lúc báo động không được tính.
- Camera báo tổng số, không báo ai ngồi ghế nào. Khi phải bỏ bớt hoặc thêm người thì vị trí từng người chỉ là phỏng đoán.
