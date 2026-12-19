# Data flow

Đường đi của dữ liệu từ lúc người dùng nhập khán đài đến lúc nhận phiếu phân luồng. Phần chưa xong được ghi ở cuối.

## DFD mức 0

```mermaid
flowchart LR
  U[Ban quản lý sân] -->|"mặt bằng, cửa bị chặn, số khán giả"| S(("Hệ thống mô phỏng sơ tán"))
  S -->|"thời gian thoát, chỗ ùn, phiếu phân luồng"| U
```

## DFD mức 1

Ô vuông là người dùng, ô bo góc là bước xử lý, hình trụ là nơi lưu dữ liệu.

```mermaid
flowchart TB
  U[Ban quản lý sân]
  P1("1. Dựng mặt bằng<br/>ezdxf, Shapely")
  P2("2. Lập phương án<br/>chia khu, tạo phiếu")
  P3("3. Mô phỏng<br/>JuPedSim")
  P4("4. Phân tích<br/>PedPy")
  P5("5. Trình bày kết quả<br/>React")
  D1[("D1 Khán đài")]
  D2[("D2 Phương án")]
  D3[("D3 Kết quả")]
  U -->|"kích thước hoặc file .dxf"| P1
  P1 -->|"vùng đi được, ghế, cửa"| D1
  D1 -->|"mặt bằng đã xác nhận"| P2
  U -->|"cửa bị chặn, số khán giả"| P2
  P2 -->|"phương án, phiếu"| D2
  D2 -->|"lượt chạy"| P3
  P3 -->|"quỹ đạo .sqlite"| P4
  P4 -->|"số liệu 1 lượt"| D3
  D3 -->|"số liệu nhiều lượt"| P5
  D2 -->|"phiếu phân luồng"| P5
  P5 -->|"kết quả, phiếu, file .csv"| U
```

## Đối chiếu với code

| Bước | Dữ liệu vào | Dữ liệu ra | Code |
|---|---|---|---|
| 1 | Kích thước, hoặc file `.dxf` và tên layer | Vùng đi được, tọa độ ghế, cửa | [`stand.py`](../backend/evac/stand.py); phần đọc `.dxf` đang làm |
| 2 | Mặt bằng, cửa bị chặn, số khán giả | Phiếu: khu ghế nào đi cửa nào | [`zones.py`](../backend/evac/zones.py) |
| 3 | Mặt bằng, phiếu, seed | Quỹ đạo từng người (`.sqlite`, file tạm) | [`simulate.py`](../backend/evac/simulate.py) |
| 4 | Quỹ đạo | Thời gian thoát, mật độ cao nhất, thời gian chờ | [`viewer.py`](../backend/evac/viewer.py) |
| 5 | Số liệu các lượt, vị trí từng người | Bảng so sánh, bản đồ chỗ ùn, phiếu, `.csv` | [`Compare.tsx`](../frontend/src/Compare.tsx) |

| Nơi lưu | Nội dung | Chỗ lưu |
|---|---|---|
| D1 | Mặt bằng theo từng phiên bản | Cơ sở dữ liệu |
| D2 | Đầu vào của phương án, kèm mặt bằng và phiếu | Cơ sở dữ liệu |
| D3 | Số liệu từng lượt; vị trí từng người | Cơ sở dữ liệu; file `.frames.json.gz` |

## Chưa xong

- Đọc bản vẽ `.dxf`, bản đồ chỗ ùn và xuất `.csv` đã chạy trên máy phát triển, chưa có trên nhánh `main`.
- AI agent (tuần 5) sẽ nối vào bước 2 để chuyển câu hỏi thành cửa bị chặn và số khán giả. Số liệu vẫn lấy từ bước 3 và 4.
