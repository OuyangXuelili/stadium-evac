# Đọc code theo đường đi của dữ liệu

Một kịch bản đi qua 7 bước. Mỗi bước là một file, nhận gì và trả gì ghi ở bảng dưới. Đọc từ trên xuống là hiểu được cả chương trình.

```mermaid
flowchart LR
  A[Bản vẽ DXF] -->|ghế, lối bậc, cửa| B[1. Dựng mặt bằng]
  C[Vé, lượt quét, camera] -->|số người, ghế có người| D[2. Chốt khán giả]
  B -->|mặt bằng| E[3. Chia khu, đề xuất phiếu]
  D -->|danh sách người| E
  E -->|kịch bản, seed| F[4. Mô phỏng một lượt]
  F -->|vị trí từng người| G[5. Phân tích lượt]
  G -->|số liệu, điểm chết, số camera đếm| H[6. Nghiệm thu]
  H -->|cần thêm lượt| F
  H -->|một kết luận| I[7. Trang web, bản 3D, phiếu]
```

| Bước | File | Nhận vào | Trả ra |
|---|---|---|---|
| 1. Dựng mặt bằng | [`evac/drawing.py`](../backend/evac/drawing.py), [`evac/stand.py`](../backend/evac/stand.py) | File DXF, đơn vị mét | `Stand`: vùng đi được, ghế, lối bậc, cửa, đường hầm |
| 2. Chốt khán giả | [`services/headcount.py`](../backend/services/headcount.py), [`evac/audience.py`](../backend/evac/audience.py) | `ve.csv`, `quet-cong.csv`, `camera.csv` | Danh sách `Person`: ghế, nhóm, tốc độ, người đi cùng |
| 3. Chia khu, đề xuất phiếu | [`evac/zones.py`](../backend/evac/zones.py) | Mặt bằng, lối bị chặn, ghế có người | `{khu ghế: lối ra}` |
| 4. Mô phỏng một lượt | [`evac/simulate.py`](../backend/evac/simulate.py) gọi [`evac/core.py`](../backend/evac/core.py) | Ba thứ trên và một seed | File SQLite: vị trí từng người, 0,2 đến 0,4 giây một lần |
| 5. Phân tích lượt | [`evac/viewer.py`](../backend/evac/viewer.py), [`evac/hotspots.py`](../backend/evac/hotspots.py), [`evac/cameras.py`](../backend/evac/cameras.py) | File SQLite | Thời gian ra hết, từng nhóm, hàng chờ ở từng chỗ, số camera đếm được |
| 6. Nghiệm thu | [`services/acceptance.py`](../backend/services/acceptance.py) | Kết quả mọi lượt, mốc thời gian | Một kết luận, các tiêu chí, số lượt cần chạy thêm |
| 7. Hiển thị | [`services/workflow.py`](../backend/services/workflow.py), [`api/main.py`](../backend/api/main.py), [`frontend/src`](../frontend/src) | Kết luận và quỹ đạo | Trang kịch bản, bản 3D, phiếu phân luồng, phiếu hỗ trợ |

**Dữ liệu tới qua API** đi thêm bốn file trước khi vào bước 2, mỗi file một việc:

| File | Việc |
|---|---|
| [`services/intake.py`](../backend/services/intake.py) | Mở đợt, cấp khóa, nhận dòng gửi tới, xem tình trạng |
| [`services/intake_rows.py`](../backend/services/intake_rows.py) | Kiểm từng dòng, băm mã vé |
| [`services/intake_checks.py`](../backend/services/intake_checks.py) | Kiểm giữa các dòng: hai vé một ghế, camera chồng giờ, ghép cặp |
| [`services/intake_results.py`](../backend/services/intake_results.py) | Chốt số người từng khu, trả kết quả cho bên gửi |

Địa chỉ API nằm ở [`api/intakes.py`](../backend/api/intakes.py), lệnh điều khiển ở [`scripts/match.py`](../backend/scripts/match.py). `api/feeds.py` và `services/feed.py` là cách nhận cũ, mỗi khu một đợt.

[`services/jobs.py`](../backend/services/jobs.py) nối bước 4 với bước 5: mỗi lượt chạy trong một tiến trình riêng nên lượt này lỗi không làm hỏng lượt khác. [`services/queue.py`](../backend/services/queue.py) là hàng đợi, [`worker.py`](../backend/worker.py) lấy lượt ra chạy. [`services/ask.py`](../backend/services/ask.py) là các hàm chỉ đọc để dành cho agent, chưa nối mô hình ngôn ngữ nào.

## Một người đi như thế nào trong một lượt

1. Ngồi ở ghế trong danh sách khán giả.
2. Nghe báo động, chờ 5 đến 70 giây rồi mới đứng dậy. Một nửa số người đứng dậy trước 26 giây.
3. Đi ngang hàng ghế ra giữa lối bậc.
4. Đi theo lối bậc ra miệng hầm. Tốc độ trên bậc riêng cho từng nhóm và cho đi lên hay đi xuống.
5. Qua đường hầm ra hành lang. Tới vạch cửa thì tính là đã ra.

Hai người đi cùng nhau thì đứng dậy cùng lúc. Người đi trước đợi khi cách người kia quá 2 m, trừ khi đứng lại sẽ chắn người ngay phía sau. Lúc đông họ vẫn có thể bị tách.

**Seed** là số quyết định phần ngẫu nhiên của một lượt: tốc độ từng người và lúc họ đứng dậy. Cùng seed, cùng đầu vào thì ra đúng kết quả cũ. Hai cách đi được so bằng cùng bộ seed, nên khán giả ở hai bên là như nhau.

**Lõi tách làm ba phần:** `from_stand.py` đổi khán đài sang định dạng chung (`place.py`), `core.py` cho người đi, `engine.py` là chỗ duy nhất gọi JuPedSim. Tốc độ, tỷ lệ nhóm và thời gian phản ứng nằm ở `thong_so/khan_dai.json`, số nào cũng phải ghi nguồn. Vật rơi và đèn LED ở `incident.py`.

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
