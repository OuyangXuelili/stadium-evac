# 6. Cháy, vật rơi và đèn LED

**Ý chính:** tới giây đã chọn, một vùng sàn biến mất. Một lượt có thể có nhiều chỗ cháy và vật rơi, mỗi chỗ một giờ riêng. Người chưa ra tới gần mới biết và tìm đường khác, hoặc đi theo đèn LED. Mô phỏng tính việc mất lối đi. Khói, khí độc và nhiệt chỉ tính khi người dùng nhập số liệu.

## Sơ đồ: sự cố trong một lượt chạy

```mermaid
sequenceDiagram
  autonumber
  participant J as runs/jobs.py
  participant H as scenarios/situation.py
  participant M as evac/simulate.py
  participant G as Escape, Guide,<br/>Signs hoặc Several
  participant K as Blocking<br/>evac/movement/blocking.py
  participant X as Exposure<br/>evac/incidents/exposure.py
  participant E as Crowd<br/>evac/movement/engine.py

  J->>H: hazard(request["incident"])
  H-->>J: Fire hoặc Incident của scenarios
  J->>H: for_engine(led)
  H-->>J: Fire, Incident của evac, hoặc danh sách nhiều chỗ
  J->>M: run(..., incident)
  alt Cháy
    M->>G: Escape(stand, incident, place)
  else Vật rơi, cầu thang giữa hàng ghế
    M->>G: guide_wells(...) trả về Signs
  else Vật rơi, hầm riêng từng lối
    M->>G: Guide(stand, incident, rng, open_exits)
  else Nhiều chỗ
    M->>G: Several(place, part_of từng chỗ, hàng ghế, rng)
  end
  Note over M,E: core.run bắt đầu, xem luồng 4
  loop Từng chặng, tới giây có thêm chỗ bị chặn
    K->>K: _start(area)
    K->>E: remove: người ở đúng chỗ, đếm vào hit
    K->>E: close_area: bỏ vùng đó khỏi mặt sàn
    K->>K: ai không còn đường ra thì đứng lại, đếm vào cut_off
  end
  loop Mỗi 2 giây
    K->>G: ai đang ở đâu, đi lối nào?
    opt Có LED và đã qua thời gian chờ
      G->>G: choose: mỗi nhóm đèn chỉ về một lối
    end
    G->>G: tới gần hoặc được báo thì tìm lối khác
    G-->>K: người đổi hướng: chỗ đi tới, đường mới, lối mới
    K->>E: turn: đổi đường cho người đó
  end
  loop Mỗi giây, khi có số liệu cháy
    X->>X: slowdown, dose_rate, radiation
    X->>E: remove: người không tự đi được nữa, đếm vào down
    X-->>K: bớt người đó khỏi cut_off
  end
  G->>G: report(): vùng chặn, từng đèn chỉ đi đâu
```

`turn` nằm ở `Walkers`, sơ đồ vẽ gộp vào `Crowd` cho gọn. `Blocking` không biết mình đang gặp cháy hay vật rơi. Nó chỉ cần một vật có `at`, `area`, gọi được và có `report`. Nhiều chỗ thì `Several` có thêm `stages`: từ giây nào thì những đâu đã bị chặn. Sang chặng mới, `Several` dựng lại `Signs` với mọi chỗ đã chặn, nên người đã đổi đường mà đường mới lại mất thì được đổi lần nữa.

| Sự cố | Người trong mô phỏng biết lối bị chặn khi nào |
|---|---|
| Cháy | Cách mép vùng cháy 10 m, hoặc đã thấy rát vì nhiệt |
| Vật rơi, không theo đèn | Cách chỗ rơi 5 m |
| Vật rơi, theo đèn | Đèn đổi hướng, 15 giây sau khi vật rơi |
| Cầu thang giữa hàng ghế và cả tầng | Như trên, thêm trường hợp gặp người quay lại trong vòng 2 m |

## Sơ đồ: đèn LED lúc trực

```mermaid
sequenceDiagram
  autonumber
  actor KS as Kỹ sư trực
  participant A as scenarios/routes.py
  participant L as Live<br/>scenarios/live.py
  participant G as Guide hoặc Signs<br/>evac
  participant B as Database
  participant D as Bộ điều khiển đèn

  KS->>A: POST /scenarios/{id}/leds (run_id, at, aisle, hàng)
  A->>L: led_propose(key, body)
  L->>L: đọc khung hình của lượt chạy ở giây at
  L->>G: choose: người đang đứng ở đâu
  G-->>L: từng nhóm đèn chỉ về lối nào
  L->>B: Scenario.led_order, trạng thái proposed
  L-->>KS: Hướng đèn đề xuất, chưa phát
  D->>A: GET /scenarios/{id}/leds
  A-->>D: chưa có lệnh
  KS->>A: POST /scenarios/{id}/leds/confirm
  A->>L: led_confirm(key)
  L->>B: trạng thái confirmed, ai xác nhận, lúc nào
  L->>B: audit "led"
  D->>A: GET /scenarios/{id}/leds
  A->>L: led_order(key)
  L-->>D: Hướng của từng đèn
```

Hướng đèn do phép tính hàng chờ chọn, không phải AI tự nghĩ ra. Chưa có người xác nhận thì bộ điều khiển không nhận được gì.

## Class trong luồng

| Class | Ngoài đời là gì | File |
|---|---|---|
| `Stand`, `StandSpec` | Mặt sàn khán đài và phiếu ghi kích thước của nó, xem [luồng 1](01-mat-bang.md). Vùng cháy và chỗ rơi được cắt từ mặt sàn của `Stand` | `evac/layout/stand.py` |
| `Fire` (scenarios) | Tờ khai vùng cháy từ web, có giới hạn từng ô | `scenarios/situation.py` |
| `Fire` (evac) | Vùng cháy đưa vào mô phỏng: từ đâu tới đâu, từ giây nào | `evac/incidents/fire.py` |
| `Incident` (scenarios và evac) | Vật rơi chặn mấy hàng của một lối bậc | `scenarios/situation.py`, `evac/incidents/incident.py` |
| `Escape` | Phản xạ của khán giả khi thấy cháy: quay sang lối khác | `evac/incidents/fire.py` |
| `Guide` | Hệ thống đèn ở khu có hầm riêng từng lối bậc | `evac/incidents/incident.py` |
| `Signs` | Hệ thống đèn ở khu có cầu thang giữa hàng ghế và ở cả tầng | `evac/incidents/signs.py` |
| `Several` (scenarios) | Tờ khai 2 đến 12 chỗ cháy và vật rơi trong một kịch bản | `scenarios/situation.py` |
| `Several` (evac) | Diễn biến nhiều chỗ bị chặn theo giờ | `evac/incidents/several.py` |
| `Part` | Một chỗ trong số đó: vùng nào, từ giây nào, cháy hay vật rơi | `evac/incidents/several.py` |
| `Detour` | Người biết đường: tìm đường vòng trên các đoạn còn thông | `evac/incidents/detour.py` |
| `News` | Tin truyền miệng: người quay lại báo cho người đang đi tới | `evac/incidents/detour.py` |
| `Blocking` | Vùng sàn mất đi, ai ở đúng chỗ, ai bị cô lập | `evac/movement/blocking.py` |
| `Air`, `Level` | Tình trạng đám cháy theo từng mốc thời gian: công suất, khói, CO, CO₂, O₂ | `evac/incidents/exposure.py` |
| `Exposure` | Khói và khí tác động lên từng người | `evac/incidents/exposure.py` |
| `Live`, `Report`, `Reading` | Bàn trực: báo chỗ rơi, số camera trực tiếp | `scenarios/live.py` |

## Vì sao file nằm ở đó

| File | Thư mục | Vì sao tách |
|---|---|---|
| `situation.py` | `scenarios` | Kiểm số người dùng nhập và đổi sang kiểu của `evac`. Có hai lớp `Fire` vì một bên lo dữ liệu nhập, một bên lo hình học |
| `fire.py`, `incident.py`, `signs.py` | `evac/incidents` | Mỗi loại sự cố một cách phản ứng. Thêm loại mới thì viết thêm một file, lõi không đổi |
| `several.py` | `evac/incidents` | Ghép nhiều chỗ thành từng chặng. Chỉ có một chỗ thì không dùng tới, nên cách chạy cũ giữ nguyên |
| `detour.py` | `evac/incidents` | Tìm đường vòng dùng chung cho cháy, LED và cả tầng |
| `blocking.py`, `exposure.py` | `evac/incidents`, `evac/movement` | Mất lối đi và khói khí là hai việc khác nhau: có cháy mà chưa có số liệu khói vẫn chạy được |
| `live.py` | `scenarios` | Lệnh đèn cần người xác nhận, cần nhật ký, nên là nghiệp vụ |

## Hạn chế ở bước này

| Điều | Loại |
|---|---|
| 66% người đi theo hướng đèn (`FOLLOW`), Galea và cộng sự 2017, thử ở nhà ga có đèn động kèm loa | Đã đo, ở nơi khác |
| Công thức khói làm đi chậm và khí độc tích lũy: FDS+Evac; bức xạ: NISTIR 6546 ([vùng cháy](../vung-chay.md)) | Công thức có nguồn, chưa so với cháy thực tế trên khán đài |
| Thấy cháy từ 10 m, thấy vật rơi từ 5 m, đèn đổi hướng sau 15 giây | Giả định |
| Người quay lại báo cho người trong vòng 2 m | Giả định |
| Khói đều nhau trong khoảng đã nhập, không tính gió, mái và khói bay lên | Giả định |
| Đèn LED có giúp ra nhanh hơn ngoài đời không | Chưa kiểm chứng |

- Vùng cháy đứng yên, bị chặn ngay trong một giây. Lửa không lan.
- Nhiều đám cháy có khói chồng nhau thì cộng hệ số tắt, cộng liều khí và cộng bức xạ. Mỗi chặng đèn tính lại hướng sau 15 giây. Cả hai là giả định, chưa có số đo để so.
- LED chỉ dùng khi có vật rơi, chưa dùng cho cháy. Xe lăn không đổi đường khi có sự cố.
- Chưa nối với đèn thực tế. Địa chỉ `GET /scenarios/{id}/leds` mới là chỗ để bộ điều khiển đọc.
- Người ở đúng chỗ bị chặn chỉ được đếm. Mô phỏng không kết luận họ ra sao.
