# 1. Bản vẽ DXF thành mặt bằng

**Ý chính:** kỹ sư đưa file DXF, máy dựng thành `Stand` và kiểm mọi ghế đều có đường ra. Chỉ bản đã được kỹ sư xác nhận mới dùng để mô phỏng, và từ đó không sửa được nữa.

## Sơ đồ

```mermaid
sequenceDiagram
  autonumber
  actor KS as Kỹ sư
  participant W as Web<br/>features/stands/Import.tsx
  participant A as stands/routes.py
  participant S as stands/spec.py,<br/>stands/layout.py
  participant D as evac/layout/drawing.py
  participant V as Stands<br/>stands/service.py
  participant B as Database

  KS->>W: Chọn file DXF
  W->>A: POST /drawings (file, mapping, unit)
  A->>A: require("engineer"), file tối đa 50 MB
  A->>S: import_drawing(name, data, mapping, unit)
  S->>D: read(data)
  D-->>S: các layer, đơn vị ghi trong file
  opt Kỹ sư chưa gán layer
    S->>D: guess(layers)
    D-->>S: layer nào là hành lang, lối đi, ghế, cửa
  end
  S->>D: convert(layers, mapping, unit)
  D-->>S: tọa độ bằng mét, gốc ở chân khán đài
  S->>S: Drawing(...) kiểm dữ liệu, gọi build() và stand_of(spec)
  S->>D: stand_from(spec)
  D->>D: build_drawing(d)
  D->>D: _reachable: ghế và cửa nào cũng tới được
  D->>D: _own_tunnels: mỗi lối bậc có hầm riêng không
  D-->>S: Stand
  S-->>A: layers, mapping, unit, drawing hoặc error
  A-->>W: Bản xem trước
  W->>A: POST /layout
  A->>S: layout(body)
  S->>S: describe_layout(stand, opened)
  S-->>W: Hình mặt bằng, khu, phiếu đề xuất
  W-->>KS: Xem hình, gán lại layer nếu sai

  KS->>W: Xác nhận mặt bằng
  W->>A: POST /stands/{id}/versions
  A->>V: version(key, spec)
  V->>B: thêm StandVersion, chưa xác nhận
  W->>A: POST /stand-versions/{id}/confirm
  A->>V: edit_version(key, None)
  V->>B: ghi confirmed_by, confirmed_at nếu còn trống
  alt Bản này đã xác nhận trước đó
    V-->>W: 409, hãy tạo phiên bản mới
  else Xác nhận được
    V->>B: Stand.current_id = bản này
    V->>B: dataset.fill_seats: ghi Area và Seat
    V->>B: audit "confirm"
    V-->>W: Mặt bằng đã khóa
  end
```

Lỗi bản vẽ (thiếu layer, sai đơn vị, hai ghế quá sát, ghế không có đường ra) được trả về cùng danh sách layer, nên kỹ sư chọn lại ngay mà không phải tải file lần nữa.

**`stand_from` có bốn nhánh.** File DXF đi nhánh thứ nhất. Các nhánh khác dùng cho mặt bằng nạp bằng lệnh hoặc nhập kích thước.

| Mô tả có gì | Hàm dựng | Ra loại khán đài |
|---|---|---|
| `concourse` | `build_drawing` | Có hành lang, từ bản vẽ |
| `concourse` và `bays` | `build_drawing` rồi `with_bays` | Như trên, thêm khoang xe lăn |
| `stairs` | `build_wells` | Cầu thang nằm giữa hàng ghế |
| Chỉ có kích thước | `build_stand(StandSpec(**spec))` | Khán đài đều, tự sinh |

Đường thứ hai để nạp mặt bằng là lệnh `python -m scripts.load_stand`. Hàm `read_spec` cũng gọi `import_drawing`, nhưng `load` tạo luôn bản đã xác nhận, không qua bước xem trên web.

## Class trong luồng

| Class | Ngoài đời là gì | File |
|---|---|---|
| `StandSpec` | Phiếu ghi kích thước của một khán đài đều: mấy hàng, mấy lối, ghế rộng bao nhiêu, cửa rộng bao nhiêu. Chưa có hình | `evac/layout/stand.py` |
| `Stand` | Mặt sàn thực sự để người đi: vùng đi được (`walkable`), lối bậc (`aisles`), từng ghế (`seats`), từng lối ra (`exits`), hầm, cầu thang giữa hàng ghế (`wells`), khoang xe lăn (`bays`). Mọi mô phỏng chạy trên lớp này | `evac/layout/stand.py` |
| `Drawing` | Mặt bằng đọc từ bản vẽ, đã đổi ra mét, chưa dựng thành sàn | `stands/spec.py` |
| `Spec` | Kích thước người dùng nhập trên web, có giới hạn từng ô. Khi dựng thì đổi sang `StandSpec` | `stands/spec.py` |
| `Wells`, `Stairs` | Khu có cầu thang đi xuống giữa các hàng ghế, và từng cầu thang | `stands/spec.py` |
| `Well` | Một cầu thang giữa hàng ghế khi đã dựng xong | `evac/layout/stairwell.py` |
| `Bay` | Khoang xe lăn: số chỗ, lối phẳng, đi cùng lối ra nào | `stands/spec.py` |
| `DrawingError` | Lý do bản vẽ không dùng được, viết cho kỹ sư đọc | `evac/layout/drawing.py` |
| `Stands` | Người giữ hồ sơ mặt bằng: tạo bản mới, xác nhận, tìm bản đang dùng | `stands/service.py` |
| `Stand`, `StandVersion` (bảng) | Một khu khán đài trong hồ sơ, và từng phiên bản mặt bằng của nó | `db/tables/stands.py` |
| `Seat`, `Area` (bảng) | Từng ghế có số khối, hàng, ghế; và khu theo hạng vé | `db/tables/stands.py` |

**Có hai lớp cùng tên `Stand`.** Lớp ở `evac/layout/stand.py` là hình học của mặt sàn. Lớp ở `db/tables/stands.py` là một dòng hồ sơ, chỉ giữ tên khu và mã bản đang dùng.

**`StandSpec` khác `Stand` ở đâu:** `StandSpec` là số đo đưa vào, `Stand` là mặt bằng dựng ra. Khán đài vẽ bằng DXF không qua `StandSpec`, nhưng vẫn ra `Stand`. Nhờ vậy phần mô phỏng phía sau chỉ cần biết một kiểu.

## Vì sao file nằm ở đó

| File | Thư mục | Vì sao tách |
|---|---|---|
| `stand.py` | `evac/layout` | Là hình học thuần, dùng chung cho bản vẽ, kích thước nhập tay và ca thí nghiệm |
| `drawing.py` | `evac/layout` | Đọc DXF chỉ để ra `Stand`. Để ngoài web thì chạy lệnh và chạy thử cũng dùng được |
| `spec.py`, `layout.py` | `stands` | Là chỗ nối: kiểm dữ liệu từ web, đổi lỗi của `evac` thành câu báo 422 |
| `service.py` | `stands` | Phiên bản, xác nhận, phân quyền là quy định của người dùng, không phải hình học |
| `routes.py` | `stands` | Chỉ nhận file, giới hạn 50 MB và chuyển tiếp |

## Hạn chế ở bước này

| Điều | Loại |
|---|---|
| Ghế và lối ra trong engine trùng mặt bằng đã nhập, lệch dưới 0,1 mm; người trên bản 3D lệch nhiều nhất 5 mm ([kiểm chứng, mục 6](../kiem-chung.md#6-dữ-liệu-đặt-lên-bản-3d-có-lệch-không)) | Đã đo |
| Bản vẽ không có phần đi lại giữa hai hàng ghế. Máy tự lấy dải rộng 0,55 m quanh hàng (`ROW_CLEAR`), và nối dài 0,35 m từ ghế ngoài cùng (`SEAT_SIDE`) | Giả định |
| Các nét vẽ hở nhau dưới 0,3 m (`GAP`) thì coi là chạm nhau | Giả định |
| Mặt bằng đã nhập có đúng với sân ngoài đời không. Máy chỉ kiểm được bản vẽ có hợp lý, còn đúng hay sai dựa vào mắt kỹ sư | Chưa kiểm chứng |

- Chỉ đọc được khán đài thẳng, một tầng, lối đi hình chữ nhật vuông góc với hành lang, tối đa 5.000 ghế. Khán đài cong bị từ chối.
- Mặt bằng là hình phẳng. Độ dốc không nằm trong hình, chỉ thể hiện qua tốc độ đi trên bậc.
- Một kỹ sư vừa nạp vừa xác nhận được. Chưa có bước người thứ hai kiểm lại mặt bằng.
