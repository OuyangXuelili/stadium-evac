# 4. Bên trong một lượt mô phỏng

**Ý chính:** mặt bằng và khán giả được đổi sang một định dạng chung (`Place`), lõi cho từng người đi ra theo JuPedSim, rồi `viewer.py` đọc lại quỹ đạo để tính thời gian, mật độ và chỗ ùn.

## Sơ đồ: từ gói dữ liệu tới kết quả

```mermaid
sequenceDiagram
  autonumber
  participant J as runs/jobs.py
  participant D as evac/layout/drawing.py
  participant M as evac/simulate.py
  participant F as evac/layout/from_stand.py
  participant C as evac/movement/core.py
  participant V as evac/analysis/viewer.py
  participant B as Database, kho file

  J->>D: stand_from(request["spec"])
  D-->>J: Stand
  J->>M: run(stand, opened, db, seed, plan, audience, incident, chairs)
  opt Chưa có danh sách khán giả
    M->>M: chọn ghế theo seed, by_share nếu có khoang xe lăn
  end
  M->>F: to_place(stand, open_exits, audience, seats, plan, params, way)
  F->>F: zone_of, usual_exit: mỗi người ra lối nào
  F-->>M: Place
  opt Có khoang xe lăn
    M->>M: add_chairs(place, stand, seed, ...)
  end
  opt Có cháy hoặc vật rơi
    M->>M: tạo Escape, Guide hoặc Signs, xem luồng 6
  end
  M->>C: run_place(place, out, rng, incident, ...)
  loop Trong lúc chạy
    C-->>J: on_progress(giây, số người còn lại)
    J->>B: save(): tiến độ mỗi 2 giây
  end
  C-->>M: Result
  M-->>J: Result
  J->>V: analyse(stand, db, opened)
  V->>V: moving: PedPy tính tốc độ, ai đang đứng chờ
  V->>V: mật độ 2 m trước chỗ nghẽn
  V->>V: cameras.crossings, hotspots.find, cameras.readings
  V->>V: _by_group, _gaps: từng nhóm, từng cặp
  V-->>J: số liệu và khung hình
  opt Có danh sách khán giả
    J->>J: by_mark: kết quả từng khu, hạng vé, mức ưu tiên
  end
  J->>B: ghi frames.json.gz, giữ một nửa số khung
  J->>B: save(status = done, summary)
```

`run_place` là tên gọi trong `simulate.py` của hàm `run` ở `core.py`.

## Sơ đồ: vòng lặp trong lõi

```mermaid
sequenceDiagram
  autonumber
  participant C as run()<br/>evac/movement/core.py
  participant W as Walkers<br/>evac/movement/walkers.py
  participant R as Các quy tắc<br/>đi lại
  participant E as Crowd<br/>evac/movement/engine.py
  participant P as JuPedSim

  C->>C: check(place): ai cũng có đường ra
  C->>E: Crowd(area, dt, scale, out, every)
  E->>P: Simulation(CollisionFreeSpeedModelV2)
  C->>W: Walkers(place, crowd, radius)
  C->>W: onward: dựng sẵn các đường đi
  C->>W: draw(place, rng, react)
  W-->>C: tốc độ, giây đứng dậy, các cặp
  loop Từng người
    C->>W: add(person, speed, start, ...)
    W->>E: add(x, y, route, ...)
  end
  loop Mỗi 0,25 giây mô phỏng, tới khi hết người
    C->>R: Blocking.update: vùng bị chặn, ai đi vòng
    C->>W: pace: người tới giờ thì đứng dậy
    C->>R: Exposure.update: khói, khí độc, nhiệt
    C->>R: Floor.update: ai vào lối, ai lên bậc
    C->>R: Companions.update: chờ người đi cùng
    C->>W: pace: đổi tốc độ những người vừa thay đổi
    C->>R: Squeezing.update: lách chỗ kẹt
    C->>R: Passing.update: nhường người ngược chiều
    opt mode = reroute, mỗi 2 giây
      C->>C: change_goal: gọi choose_doors
    end
    C->>E: step(5)
    E->>P: iterate: 5 bước, mỗi bước 0,05 giây
  end
  C->>E: close()
  C->>C: ghi file ghi chú .json, trả Result
```

Vòng lặp dừng khi: mọi người đã ra, chỉ còn người bị cô lập, hết 1.800 giây, hoặc 90 giây liền không ai ra thêm (coi là kẹt).

## `simulate.py` không có class

File này chỉ có một hàm là `run`. Nó làm ba việc, không tự tính bước đi nào:

1. Đổi khán đài và khán giả sang `Place` bằng `to_place`, thêm xe lăn bằng `add_chairs`.
2. Chọn ai chỉ đường khi có sự cố: `Escape` cho cháy, `Guide` hoặc `guide_wells` cho vật rơi.
3. Gọi lõi `run` ở `core.py` và trả nguyên `Result`.

Bên trong có hàm con `change`, chỉ dùng khi khán giả được tự đổi cửa. Không cần class vì hàm không giữ gì lại sau khi chạy xong: cùng đầu vào, cùng seed thì ra cùng kết quả.

## Class trong luồng

| Class | Ngoài đời là gì | File |
|---|---|---|
| `StandSpec` | Phiếu ghi kích thước khán đài đều. Chỉ dùng khi mặt bằng không đến từ bản vẽ, và đã đổi thành `Stand` trước khi vào `simulate.py` | `evac/layout/stand.py` |
| `Stand` | Mặt sàn khán đài | `evac/layout/stand.py` |
| `Person` | Một khán giả: ngồi ghế nào, nhóm nào, đi cùng ai, được báo chậm bao nhiêu | `evac/audience.py` |
| `Place` | Một nơi cần sơ tán nói chung, không riêng khán đài | `evac/layout/place.py` |
| `Diem`, `Doan`, `Dich` | Điểm rẽ, đoạn đường hoặc bậc, và chỗ bước vào là coi như đã ra | `evac/layout/place.py` |
| `Nguoi` | Một người trong nơi đó, kèm đường phải đi | `evac/layout/place.py` |
| `Crowd` | Đám đông đang đi trong JuPedSim. Là chỗ duy nhất gọi JuPedSim | `evac/movement/engine.py` |
| `Walkers` | Sổ theo dõi: ai ở đoạn nào, đi nhanh bao nhiêu, còn bao xa | `evac/movement/walkers.py` |
| `Floor` | Người gác ở lối: biết ai vừa vào lối, ai đang trên bậc | `evac/movement/core.py` |
| `Companions` | Hai người đi cùng chờ nhau, rồi nhập thành một khối | `evac/movement/companions.py` |
| `Squeezing` | Người xoay vai lách khi kẹt ở đầu hàng ghế | `evac/movement/squeezing.py` |
| `Passing` | Người nép vào ghế nhường người đi ngược chiều | `evac/movement/passing.py` |
| `Blocking` | Một vùng sàn mất đi giữa chừng | `evac/movement/blocking.py` |
| `Exposure` | Khói, khí độc, nhiệt tác động lên từng người | `evac/incidents/exposure.py` |
| `Result` | Bao nhiêu người ra, bao nhiêu còn lại, hết bao lâu | `evac/movement/core.py` |

## Vì sao file nằm ở đó

| File | Thư mục | Vì sao tách |
|---|---|---|
| `jobs.py` | `runs` | Phải biết database để ghi tiến độ, nên không để trong `evac` |
| `simulate.py` | `evac` | Biết khán đài là gì, dịch sang ngôn ngữ chung của lõi |
| `from_stand.py` | `evac/layout` | Bộ chuyển riêng của khán đài. Nơi khác, ví dụ một tòa nhà, chỉ cần viết bộ chuyển khác |
| `core.py` | `evac/movement` | Vòng lặp chung, không có chữ nào hỏi đây có phải khán đài không |
| `engine.py` | `evac/movement` | Gói JuPedSim vào một chỗ. Đổi thư viện thì chỉ viết lại file này |
| `walkers.py`, `companions.py`, `squeezing.py`, `passing.py`, `blocking.py`, `exposure.py` | `evac/movement`, riêng `exposure.py` ở `evac/incidents` | Mỗi quy tắc đi lại một file, để sửa và thử riêng từng quy tắc |
| `viewer.py`, `hotspots.py`, `cameras.py` | `evac/analysis` | Chỉ đọc quỹ đạo đã ghi, không ảnh hưởng tới lúc chạy |

## Hạn chế ở bước này

| Điều | Loại |
|---|---|
| So với thí nghiệm ESPRIT arena, 10 lượt mỗi ca, ngày 31/12, lõi `355aa298137e`: thí nghiệm 1 chậm hơn 4,2% và 9,4% so với hai lần đo, thí nghiệm 2 nhanh hơn 3,6%, thí nghiệm 3 nhanh hơn 4,8%, thí nghiệm 4 chậm hơn 0,9% ([kiểm chứng](../kiem-chung.md)) | Đã đo. Thí nghiệm 1 sát ngưỡng 10% |
| Tốc độ theo tuổi, tốc độ người lớn và người già trên bậc: đo khán giả ở Canada | Đã đo, ở nơi khác, lúc ra về bình thường |
| Lúc đứng dậy: 5 đến 70 giây, giữa là 26 giây | Đã đo lúc hết trận, dùng cho sơ tán là giả định |
| Bán kính người 0,15 m và khoảng cách 0,8 giây | Chỉnh theo chính thí nghiệm 1, nên ca này không phải bằng chứng độc lập |
| Tốc độ trên bậc của người trẻ, trẻ em, người cần đi kèm: lấy bằng người lớn | Giả định |
| Hai người đi cùng ở sát nhau thì đi thành một khối tới cửa. Trước đó thì chờ người đi cùng khi cách quá 2 m, đứng đợi trên lối bậc nhiều nhất 30 giây khi có người ngay sau lưng, kẹt 10 giây thì lách, vướng 10 giây thì nhường | Giả định |
| Người đi cùng có bị tách khi đông không: 50 lượt cả khán đài, còn 1 trên 12.680 cặp có lúc cách nhau quá 5 m ([kiểm chứng, mục 8](../kiem-chung.md#8-năm-kịch-bản-trên-cả-khán-đài)) | Do cách mô phỏng, chưa có số đo thực tế để so |
| Còn người kẹt ở 2 trên 50 lượt, có lượt 83 người | Lỗi mô hình, chưa sửa |

- Chưa có kiểm chứng độc lập. Nhóm đã xem kết quả thí nghiệm 2, 3, 4 trước khi chọn bộ tốc độ.
- Mặt bằng phẳng: bậc chỉ làm đi chậm lại, không tính vấp ngã, mệt hay xô đẩy.
- Ra tới hành lang hoặc cửa của khu là tính xong. Đoạn đường từ đó ra ngoài sân chưa mô phỏng.
