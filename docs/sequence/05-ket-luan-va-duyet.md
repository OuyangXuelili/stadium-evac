# 5. Gộp lượt, kết luận, chạy thêm và duyệt phiếu

**Ý chính:** một lượt chỉ là một lần diễn thử. Máy gộp nhiều lượt thành một kết luận, báo còn thiếu bao nhiêu lượt. Người soạn phiếu không được tự duyệt.

## Sơ đồ: gộp lượt và kết luận

```mermaid
sequenceDiagram
  autonumber
  actor KS as Kỹ sư
  participant A as results/routes.py,<br/>runs/routes.py
  participant R as Results, Runs<br/>results/service.py,<br/>runs/service.py
  participant S as results/summary.py
  participant C as results/acceptance.py
  participant B as Database

  KS->>A: GET /scenarios/{id}/comparison
  A->>R: options(scenario_id)
  R->>B: describe_many: Option, Run, Approval, Stand
  loop Từng phương án
    R->>R: present(option, approval, ...)
    R->>S: view(option, limit)
    S->>S: stats(runs): trung bình, nhóm, khu, chỗ ùn
    S->>S: verdict(runs, result, limit)
    S->>C: conclude(times, total, stuck, limit, ...)
    C->>C: assess: factor, error, số lượt cần
    C-->>S: state, fit, checks, notes
    S-->>R: kết quả và kết luận
    R->>R: stale, old_core
  end
  R-->>KS: Bảng so sánh các cách đi

  opt Kết luận là few hoặc unsure
    KS->>A: POST /options/{id}/extend
    A->>R: extend(key)
    R->>R: cùng lõi, phiếu chưa gửi duyệt
    R->>B: thêm Run cho đủ runs_needed, seed nối tiếp
    R-->>KS: 202, quay lại luồng 3
  end
  opt Có lượt lỗi
    KS->>A: POST /options/{id}/retry
    A->>R: retry(key)
    R->>B: lượt failed về queued, giữ seed
  end
```

Lượt còn người kẹt được đếm riêng, không tính vào trung bình. `conclude` xét theo thứ tự, gặp điều kiện nào trước thì dừng ở đó:

| `state` | Khi nào |
|---|---|
| `running` | Còn lượt chờ hoặc đang chạy |
| `stuck` | Có lượt còn người chưa ra được |
| `over` | Có ít nhất một lượt vượt mốc |
| `failed` | Có lượt lỗi hoặc bị hủy |
| `few` | Dưới 10 lượt |
| `done` | Đủ lượt nhưng khu này chưa có mốc thời gian |
| `unsure` | Trung bình chưa đủ chắc, hoặc thời gian nghiệm thu còn vượt mốc |
| `noted` | Đạt, nhưng còn chỗ ùn lâu, cặp bị tách hoặc xe lăn phải chờ |
| `ok` | Đạt |

## Sơ đồ: gửi và duyệt phiếu

```mermaid
sequenceDiagram
  autonumber
  actor KS as Kỹ sư soạn phiếu
  actor ND as Người duyệt
  participant A as results/routes.py,<br/>runs/routes.py
  participant P as Approvals<br/>results/approvals.py
  participant B as Database

  Note over B: Approval đã có từ lúc chạy mode = plan, trạng thái draft
  KS->>A: POST /options/{id}/submit
  A->>P: transition(key, "submit")
  P->>P: đúng người soạn, mặt bằng và lõi chưa đổi
  P->>P: ít nhất 10 lượt, tất cả done, không còn ai kẹt
  P->>B: draft hoặc returned thành pending
  P->>B: audit

  ND->>A: GET /approvals
  ND->>A: GET /options/{id}/support
  A-->>ND: Phiếu, và danh sách người cần giúp
  alt Đồng ý
    ND->>A: POST /options/{id}/approve
    A->>P: transition(key, "approve")
    P->>P: vai trò reviewer, không phải người soạn
    P->>B: pending thành approved, khóa phiếu
  else Trả lại
    ND->>A: POST /options/{id}/reject (reason)
    A->>P: transition(key, "reject", reason)
    P->>P: bắt buộc có lý do
    P->>B: pending thành returned
  end
  P->>B: audit
  Note over P,B: Hai người bấm cùng lúc thì chỉ một người ghi được, người kia nhận 409
```

## Class trong luồng

| Class | Ngoài đời là gì | File |
|---|---|---|
| `Stand`, `StandSpec` | Mặt sàn khán đài và phiếu ghi kích thước của nó, xem [luồng 1](01-mat-bang.md). Ở đây chỉ dùng để biết ghế nào thuộc khu nào khi soạn phiếu hỗ trợ | `evac/layout/stand.py` |
| `Results` | Người đọc kết quả: gộp lượt, so sánh, phiếu hỗ trợ | `results/service.py` |
| `Runs` | Người cho chạy thêm, chạy lại, hủy | `runs/service.py` |
| `Approvals` | Bàn duyệt phiếu | `results/approvals.py` |
| `Option`, `Run` | Một cách đi, và từng lần diễn thử của nó | `db/tables/runs.py` |
| `Approval` | Tờ phiếu phân luồng: ai soạn, ai duyệt, đang ở bước nào, lý do trả lại | `db/tables/runs.py` |
| `AuditLog` | Sổ nhật ký: ai làm gì, lúc nào | `db/tables/accounts.py` |
| `Member` | Tài khoản trong đơn vị, kèm vai trò | `db/tables/accounts.py` |

`acceptance.py` không có class. Nó gồm bốn hàm: `factor` và `error` tính hệ số và sai số, `assess` tính thời gian nghiệm thu và số lượt cần, `conclude` ra kết luận.

## Vì sao file nằm ở đó

| File | Thư mục | Vì sao tách |
|---|---|---|
| `acceptance.py` | `results` | Chỉ có phép tính trên danh sách thời gian, không đụng web, database hay mô phỏng. Thử được hàng nghìn lần bằng số giả để biết quy tắc cho đạt nhầm bao nhiêu |
| `service.py` | `results` | Chỉ đọc. Tách khỏi `runs/service.py` để xem kết quả không bao giờ làm phát sinh lượt chạy |
| `approvals.py` | `results` | Quy định về người, không phải về con số |
| `hotspots.py` | `evac/analysis` | Tìm chỗ ùn cần hiểu mặt bằng và quỹ đạo. `results/summary.py` chỉ gọi `combine` để gộp nhiều lượt |

Thế nào là đạt nằm ở `results` chứ không ở `evac`, vì đó là quy định của người dùng. Đổi mốc hay đổi số lượt tối thiểu không làm lượt cũ thành lõi cũ.

## Hạn chế ở bước này

| Điều | Loại |
|---|---|
| Quy tắc 10 đến 65 lượt cho đạt nhầm không quá 5%, thử bằng số sinh ngẫu nhiên ([phương pháp luận, mục 3](../phuong-phap-luan.md#3-bao-nhiêu-lượt-là-đủ)) | Đã đo, trên các dạng phân bố nhóm chọn để thử |
| Sai số trung bình không quá 5%, lấy theo hai lần thí nghiệm giống nhau lệch nhau 5% | Có căn cứ, từ một thí nghiệm |
| Ngưỡng ùn: từ 5 người đứng yên liên tục 60 giây, lặp lại ở 8 trên 10 lượt | Giả định, nhóm đề xuất |
| Cách nhau quá 5 m thì coi là lạc người đi cùng | Giả định |
| Thời gian mô phỏng có khớp với một cuộc sơ tán thực tế ở sân này không | Chưa kiểm chứng |

- "Đạt" nghĩa là đạt theo mô hình. Chạy thêm lượt chỉ bớt sai số do ngẫu nhiên, không sửa được sai lệch của mô hình.
- **Bước gửi duyệt chưa chặn phiếu vượt mốc.** `transition` kiểm đủ 10 lượt và không ai kẹt, không kiểm `state`. Phiếu có kết luận `over` hoặc `unsure` vẫn gửi và duyệt được, nên người duyệt phải tự xem kết luận.
- Kịch bản có cháy hoặc vật rơi mà có người ở đúng chỗ bị chặn thì không gửi duyệt được, vì điều kiện đòi còn 0 người.
