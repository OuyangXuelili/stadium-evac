# 7. Chạy chung cả tầng

**Ý chính:** các khu cạnh nhau được ghép thành một mặt bằng, nên người khu này sang được lối ra của khu kia. Dùng chung hàng đợi và lõi với luồng 3 và 4, chỉ khác bước ghép và bước chia kết quả về từng khu.

## Sơ đồ: tạo phương án

```mermaid
sequenceDiagram
  autonumber
  actor KS as Kỹ sư
  participant A as runs/routes.py
  participant T as Tiers<br/>runs/tier.py
  participant J as evac/layout/join.py
  participant E as evac/tier.py
  participant B as Database

  KS->>A: POST /product/tier/options (shut, where, incident, headcounts, share, repeats)
  A->>T: run_tier(body)
  T->>T: tier_request(body)
  T->>B: tier_stands: các khu đã đặt chung tọa độ
  T->>B: dataset.people: khán giả từng khu
  T->>T: joined(request["tier"])
  loop Từng khu
    T->>T: to_place, add_chairs, tạo Part
  end
  T->>J: join(parts, links)
  J->>J: không chồng nhau, nối liền, check(place)
  J-->>T: Place của cả tầng
  T->>E: prepare(place, rng, share, shut)
  E->>E: thin, with_corridor, close_doors
  E-->>T: Place trước và sau khi đóng lối
  opt Có cháy hoặc vật rơi
    T->>T: closure_of: đổi vị trí sang tọa độ chung
    T->>E: Closure.guide, nhiều chỗ thì Closures.guide: thử dựng
  end
  T->>B: Option không gắn kịch bản, các Run queued
  T-->>KS: 202, đã xếp hàng
```

Mặt bằng được dựng thử ngay lúc bấm. Khai sai thì báo liền, không đợi tới lúc worker chạy.

## Sơ đồ: chạy một lượt

```mermaid
sequenceDiagram
  autonumber
  participant Q as work()<br/>runs/queue.py
  participant O as runs/jobs.py
  participant T as runs/tier.py
  participant E as evac/tier.py
  participant C as evac/movement/core.py
  participant V as evac/analysis/tier_view.py
  participant B as Database, kho file

  Q->>T: tier_job(option)
  T->>B: đọc lại mặt bằng, khán giả
  T->>T: so mã băm với lúc tạo
  T-->>Q: request
  Q->>O: execute rồi _execute
  O->>T: execute(request, seed, db, film, on_progress)
  T->>T: joined(request["tier"], seed), closure_of
  T->>E: run_tier(place, out, seed, share, shut, closure)
  E->>E: prepare, Closure.guide hoặc Closures.guide
  E->>C: run_place(place, out, rng, limit, incident)
  C-->>E: Result
  E->>E: summary: ai ngồi khu nào, ra lối nào
  E-->>T: kết quả từng khu, từng lối
  T->>V: analyse_tier(place, db, stands)
  V->>V: area_at: ai đang đứng trên sàn khu nào
  V->>V: to_local, hotspots.find từng khu
  V-->>T: khung hình và chỗ ùn từng khu
  T->>B: ghi frames.json.gz
  T-->>O: số liệu
  O->>B: save(status = done, summary)
```

Có hai hàm cùng tên `run_tier`. `Tiers.run_tier` ở `runs/tier.py` nhận yêu cầu và xếp hàng. `run_tier` ở `evac/tier.py` chạy mô phỏng thật.

`with_corridor` thêm đường đi dọc hành lang giữa các lối ra. `close_doors` chuyển người của lối bị đóng sang lối gần nhất còn tới được, kể cả của khu khác. Hai hàm này ở `evac/incidents/crossing.py`.

## Class trong luồng

| Class | Ngoài đời là gì | File |
|---|---|---|
| `Stand`, `StandSpec` | Mặt sàn của từng khu và phiếu ghi kích thước của nó, xem [luồng 1](01-mat-bang.md). Mỗi khu là một `Stand`, đổi sang `Place` rồi mới ghép | `evac/layout/stand.py` |
| `Tiers` | Người điều hành cả tầng | `runs/tier.py` |
| `TierInput` | Tờ yêu cầu: đóng lối nào, cháy ở khu nào, khu nào dùng số người nào | `runs/tier.py` |
| `Part` | Một khu và chỗ đặt của nó trên mặt bằng chung, quay 0 hoặc 180 độ | `evac/layout/join.py` |
| `Place` | Cả tầng sau khi ghép | `evac/layout/place.py` |
| `Closure` | Vùng sàn mất đi, theo tọa độ chung | `evac/tier.py` |
| `Closures` | Nhiều vùng trong cùng một lượt, có thể ở nhiều khu | `evac/tier.py` |
| `Blocked` | Phản xạ của khán giả khi thấy cháy, được sang cả khu khác | `evac/incidents/crossing.py` |
| `Signs` | Đèn LED cho cả tầng khi có vật rơi | `evac/incidents/signs.py` |
| `PlaceError` | Lý do các khu không ghép được | `evac/layout/place.py` |
| `Option`, `Run` | Dùng chung bảng với kịch bản một khu, `scenario_id` để trống | `db/tables/runs.py` |

## Vì sao file nằm ở đó

| File | Thư mục | Vì sao tách |
|---|---|---|
| `runs/tier.py` | `runs` | Đọc khu và khán giả từ database, xếp hàng, phân quyền |
| `evac/tier.py` | `evac` | Chạy được bằng dòng lệnh từ một file mặt bằng đã ghép, không cần web |
| `join.py` | `evac/layout` | Ghép hình học, chưa quan tâm ai đi đâu |
| `crossing.py` | `evac/incidents` | Quy tắc sang lối của khu khác. Tách khỏi `join.py` để sửa cách chọn lối mà không đụng cách ghép |
| `tier_view.py` | `evac/analysis` | Chia kết quả về từng khu để web dùng lại bản 3D của khu đó |

## Hạn chế ở bước này

| Điều | Loại |
|---|---|
| Ghế và lối ra sau khi ghép khớp với từng khu, lệch dưới 0,1 mm ([kiểm chứng, mục 6](../kiem-chung.md#6-dữ-liệu-đặt-lên-bản-3d-có-lệch-không)) | Đã đo |
| Người của lối bị đóng chọn lối theo quãng đường, chưa tính chỗ đông | Giả định |
| Đường đi dọc hành lang chỉ có giữa hai lối ra nhìn thẳng thấy nhau, cách tim hành lang dưới 6 m | Giả định |
| Thời gian ra hết của cả tầng | Chưa kiểm chứng, chưa có thí nghiệm nhiều khu để so |

- **Chưa có kết luận nghiệm thu.** Luồng này không gọi `conclude`, không có chạy thêm và không có phiếu duyệt. Mỗi lần chỉ đặt được tối đa 20 lượt.
- Một lượt cả tầng dừng ở 900 giây, kịch bản một khu dừng ở 1.800 giây. Ai chưa ra lúc đó được tính là còn lại.
- `share` lấy bớt khán giả để chạy thử cho nhanh. Kết quả với `share` dưới 1 không dùng để nói về lúc kín ghế.
- Xe lăn không sang khu khác. Lối phẳng của khoang bị đóng thì xe chờ nhân viên và không nằm trong lượt chạy.
