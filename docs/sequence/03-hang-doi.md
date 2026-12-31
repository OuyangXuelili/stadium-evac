# 3. Tạo kịch bản, xếp hàng đợi, worker lấy lượt chạy

**Ý chính:** bấm chạy trên web chỉ ghi vài dòng `Run` trạng thái `queued` vào database. Một chương trình khác là `worker.py` tự lấy ra chạy. Tắt web không mất lượt nào.

## Sơ đồ: từ kịch bản tới hàng đợi

```mermaid
sequenceDiagram
  autonumber
  actor KS as Kỹ sư
  participant A as scenarios/routes.py,<br/>runs/routes.py
  participant C as Scenarios<br/>scenarios/service.py
  participant R as Runs<br/>runs/service.py
  participant E as scenarios/engine_input.py
  participant S as runs/request.py
  participant B as Database

  KS->>A: POST /stand-versions/{id}/scenarios
  A->>C: create_scenario(key, body)
  C->>C: mặt bằng đã xác nhận, số người đã chốt
  C->>C: Situation(spec, blocked): còn ít nhất một cửa mở
  C->>C: narrow, incident.area: cửa hẹp và chỗ cháy hợp lệ
  C->>B: thêm Scenario
  C-->>KS: Kịch bản

  KS->>A: POST /scenarios/{id}/runs (mode, repeats, priority)
  A->>R: run(key, body)
  R->>C: engine_input(key, priority)
  C->>E: build(spec, blocked, people, crowd, ...)
  E->>E: rank: ai được ra trước
  E->>E: EngineInput.check: người, ghế, cặp đi cùng khớp nhau
  E-->>R: EngineInput
  opt mode = plan và chưa có phiếu
    R->>C: suggest(scenario, version, people)
    C-->>R: khu nào đi lối nào
  end
  R->>S: build_option(OptionRequest, scenario, audience)
  S->>S: check_plan nếu đi theo phiếu
  S-->>R: Option kèm các Run, seed 1 đến n
  R->>E: fingerprint()
  E-->>R: mã băm, ghi vào Option.input_hash
  R->>B: Option và n Run, trạng thái queued
  opt mode = plan
    R->>B: Approval trạng thái draft
  end
  R-->>KS: 202, đã xếp hàng
```

## Sơ đồ: worker lấy lượt

```mermaid
sequenceDiagram
  autonumber
  participant P as worker.py
  participant Q as Runner<br/>runs/queue.py
  participant B as Database
  participant N as Tiến trình con<br/>work()
  participant J as runs/jobs.py

  P->>B: migrate()
  P->>Q: Runner(slots).loop(until_empty)
  loop Mỗi giây ngó một lần
    opt Mỗi 10 giây
      Q->>B: report(): Worker và các lượt đang giữ còn sống
      Q->>B: recover(): lượt im quá 60 giây về lại queued
    end
    opt Còn chỗ trống
      Q->>B: claim(owner): lượt chờ cũ nhất
      B-->>Q: ghi running, owner, tries + 1
      Q->>N: pool.submit(work, org, run_id, owner)
    end
  end

  par Báo còn sống
    loop Mỗi 10 giây
      N->>B: alive(): cập nhật beat
    end
  and Chạy mô phỏng
    N->>J: execute(org, run_id, owner, prepare)
    J->>N: prepare()
    N->>N: engine_version phải bằng CORE
    N->>B: job(option): dựng lại EngineInput, so mã băm
    N-->>J: dữ liệu đầu vào, seed
    J->>J: _execute, xem luồng 4
    J->>B: save(): tiến độ mỗi 2 giây, rồi done
  end
  alt Người dùng đã hủy, hoặc lượt đã về tay worker khác
    J->>J: Canceled, dừng và không ghi đè
  else Có lỗi
    J->>B: failed, kèm câu báo lỗi
  end
```

Web trong lúc đó hỏi `GET /queue` và `GET /scenarios/{id}/comparison` để hiện tiến độ. Khi không đặt `EVAC_WORKERS=0`, API cũng tự mở một `Runner` để chạy thử trên một máy.

Lượt làm sập tiến trình tới lần thứ 3 thì thành `failed`, không thử mãi. Lượt chạy lại dùng đúng seed cũ nên kết quả không đổi.

## Class trong luồng

| Class | Ngoài đời là gì | File |
|---|---|---|
| `Stand`, `StandSpec` | Mặt sàn khán đài và phiếu ghi kích thước của nó, xem [luồng 1](01-mat-bang.md). Ở đây dùng `Stand` để kiểm cửa, chỗ cháy và phiếu đi có hợp lệ không | `evac/layout/stand.py` |
| `Scenario` | Một tình huống: mặt bằng nào, bao nhiêu người, lối nào chặn, cháy ở đâu | `db/tables/scenarios.py` |
| `Option` | Một cách đi trong tình huống đó: tự đi, theo phiếu, đổi cửa hoặc theo đèn | `db/tables/runs.py` |
| `Run` | Một lần diễn thử với một seed. Cùng phương án, mỗi lượt khác nhau ở tốc độ và lúc đứng dậy của từng người | `db/tables/runs.py` |
| `Worker` | Một máy chạy mô phỏng đang mở | `db/tables/runs.py` |
| `Scenarios`, `Runs` | Người lập kịch bản, người cho chạy | `scenarios/service.py`, `runs/service.py` |
| `ScenarioInput`, `RunInput` | Tờ yêu cầu gửi từ web | `scenarios/service.py`, `runs/service.py` |
| `Situation`, `OptionRequest` | Tờ yêu cầu đã ghép với mặt bằng, để kiểm cửa và số người | `stands/spec.py`, `runs/request.py` |
| `EngineInput`, `Member`, `AreaInput` | Gói niêm phong giao cho engine: mặt bằng, từng khán giả, từng khu | `scenarios/engine_input.py` |
| `Priority` | Ai được báo ra trước, đợt sau chậm bao nhiêu giây | `scenarios/situation.py` |
| `Narrowed` | Cửa chỉ mở một phần | `scenarios/situation.py` |
| `Runner` | Người điều phối: giữ đúng số lượt chạy cùng lúc | `runs/queue.py` |
| `Canceled` | Lệnh dừng giữa chừng | `runs/jobs.py` |

## Vì sao file nằm ở đó

| File | Thư mục | Vì sao tách |
|---|---|---|
| `engine_input.py` | `scenarios` | Là hợp đồng giữa database và engine. Đổi engine thì thêm một hàm như `for_engine`, phần nhập liệu giữ nguyên |
| `queue.py` | `runs` | Chỉ lo ai cầm lượt nào, không biết mô phỏng tính ra sao |
| `jobs.py` | `runs` | Chỉ lo chạy một lượt và ghi lại. Tách khỏi `queue.py` vì chạy trong tiến trình con |
| `runs/service.py`, `scenarios/service.py` | `runs`, `scenarios` | Quy định ai được tạo, khi nào được chạy lại |
| `worker.py` | Gốc `backend` | Là một chương trình mở riêng, ngang hàng với API. Mỗi lượt mất nhiều phút nên không chạy trong lúc web đang chờ trả lời |

## Hạn chế ở bước này

| Điều | Loại |
|---|---|
| Cùng seed, cùng lõi, cùng mã băm đầu vào thì ra cùng kết quả | Đã đo trên cùng một máy: chạy lại seed 1 của thí nghiệm 1 đến 4 ra đúng thời gian cũ. Khác máy thì thí nghiệm 2, 3, 4 lệch 0,25 đến 1,75 giây ([kiểm chứng](../kiem-chung.md)) |
| Mỗi lượt cần khoảng 1 GB RAM và một nhân, chừa 5 GB cho máy (`SLOTS`) | Giả định, chưa đo RAM còn trống lúc chạy |
| Số giây đợt sau được báo chậm hơn (`head_start`) | Chưa có nguồn, người dùng phải tự ghi |
| Phiếu đề xuất từ `suggest_plan` là ước tính nhanh theo hàng chờ | Giả định. Con số thời gian luôn lấy từ mô phỏng |

- Khán đài có hầm riêng từng lối bậc không dùng được cách `reroute`, vì đã vào lối thì không đổi cửa được. `build_option` từ chối ngay.
- File chiếu lại nằm trên ổ đĩa của worker, nên API và worker phải ở cùng một máy.
