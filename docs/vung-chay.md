# Vùng cháy

**Ý chính:** chọn một vùng trên mặt bằng và giây bắt đầu chặn. Để trống số liệu cháy thì mô phỏng chỉ tính việc **mất lối đi**. Muốn tính thêm khói, khí độc và nhiệt bức xạ, người dùng phải nhập số liệu và ghi nguồn.

## Tính gì, chưa tính gì

| Đã tính | Chưa tính |
|---|---|
| Lối bậc và hàng ghế bị chặn | Lửa lan ra, vùng cháy to dần |
| Ai đổi lối, ai hết đường ra | Xe lăn đổi đường khi cháy. Xe vẫn theo lối phẳng của khoang |
| Tầm nhìn và tốc độ đi trong khói, liều khí độc tích lũy nếu có số liệu | Khói bay lên cao, ảnh hưởng của gió, mái và độ dốc khán đài |
| Bức xạ tới từng người nếu có số liệu | Bỏng, thương tích và tử vong |

Kết quả không dùng để kết luận khán đài có an toàn khi cháy hay không.

## Người trong mô phỏng làm gì

1. Đến giây đã chọn, [`blocking.py`](../backend/evac/blocking.py) bỏ vùng cháy khỏi mặt sàn. Ở khu có hầm riêng, vùng chạm vào lối bậc nào thì mất cả bề rộng đoạn đó.
2. Ai ở ngay chỗ bị chặn thì được đếm riêng và đưa ra khỏi mô phỏng. Ai còn trên phần sàn không nối tới cửa mở nào thì đứng lại. Cả hai đều chưa thoát.
3. Cứ 2 giây, mô hình xét lại ai phải đổi đường. Người đi tới chỗ bị chặn nhận ra khi cách mép vùng cháy 10 m theo mặc định. Nếu bức xạ đã tới 2,5 kW/m² thì có thể quay lại sớm hơn.
4. Ở khu có hầm riêng, người đi bộ chuyển sang lối bậc gần nhất còn tới được. Nếu đang ở trên lối bậc phía trên chỗ cháy thì lên hàng ghế phía trên rồi đi ngang.
5. Ở khu có cầu thang giữa hàng ghế và khi chạy chung cả tầng, người đi tới còn có thể được người quay lại báo tin. [`detour.py`](../backend/evac/detour.py) tìm đường vòng trên các đoạn còn thông, có tính việc đi chậm trên bậc.

## Giả định cần xác nhận

| Giả định | Vì sao phải hỏi |
|---|---|
| Tới gần 10 m thì biết lối bị chặn | Căn cứ ở dưới bảng. Sửa được trên trang tạo kịch bản để thử 5 m hay 20 m |
| Vùng cháy đứng yên, bị chặn ngay trong một giây | Cháy thật lan dần, người ở gần có thời gian tránh ra |
| Người quay lại đi được 1 m thì báo cho người trong vòng 2 m ở bước 5 | Chưa đo được lúc nào người đi tới nhận ra có người quay lại |

**Căn cứ của mức 10 m**

- [Hướng dẫn của Engineers Australia, 2014, trang 15](https://www.engineersaustralia.org.au/sites/default/files/2024-01/tenability-criteria-practice-note_0.pdf) dùng tầm nhìn 10 m cho không gian lớn, 5 m cho phòng nhỏ cỡ 10 m. Khán đài là không gian lớn. Trang 13 lấy 2,5 kW/m² làm mức bức xạ tối đa.
- Tính thử bằng công thức nguồn điểm của [NISTIR 6546, công thức 7](https://nvlpubs.nist.gov/nistpubs/Legacy/IR/nistir6546.pdf), giả định đám cháy 4 MW và 35% năng lượng thành bức xạ: mức 2,5 kW/m² nằm ở khoảng 6,7 m, còn ở 5 m là khoảng 4,5 kW/m². Vậy người chờ tới 5 m mới quay lại thì đã vào chỗ quá nóng. Công thức này cho số cao hơn thực tế khi đứng gần lửa.
- Giới hạn: 10 m là tiêu chí thiết kế khi có khói, không phải số đo người ta quay lại ở đâu. 4 MW và 35% là giả định để tính thử.

## So trước và sau

Trang kịch bản một khu tìm lượt không có sự cố, cùng mặt bằng, lần chốt, số người, lối đóng và độ mở cửa. Phương án đối chiếu để khán giả tự đi, không chia đợt ưu tiên. Chưa có hoặc lượt cũ dùng lõi khác thì bấm "Chạy tình huống không cháy để so". Khi so từng cặp, lấy hai lượt cùng seed.

Xem riêng số người ở chỗ cháy lúc bị chặn, số hết đường ra và số không tự đi được vì khí độc. Thời gian người cuối ra chỉ tính những người ra được. Ở mục hành vi từng nhóm, chọn một nhóm để tô riêng trên bản 3D. Xem [Đối tượng](doi-tuong.md).

## Chạy một khu và cả tầng

Dùng được cho khu có hầm riêng từng lối bậc và khu có cầu thang giữa hàng ghế (khu VIP). [`fire.py`](../backend/evac/fire.py) xác định phần sàn mất đi và cách đổi lối trong một khu. Ở khu VIP, cháy trên chỗ rẽ không tự động chặn cả lòng cầu thang bên dưới.

Trên trang **Cả tầng**, chọn **Chạy chung các khu**, chọn khu xảy ra sự cố rồi chọn **Cháy một vùng**. Người bị chặn có thể đi ngang hàng ghế liền nhau hoặc dọc hành lang sang lối ra khu bên cạnh. [`services/tier.py`](../backend/services/tier.py) đổi vị trí cháy sang mặt bằng chung rồi giao cho [`evac/tier.py`](../backend/evac/tier.py) chạy.

**Vật rơi** là tình huống riêng. Chỉ tình huống này mới có tùy chọn đèn LED đổi hướng. Ở khu VIP và khi chạy chung cả tầng, [`signs.py`](../backend/evac/signs.py) chọn hướng cho từng nhóm đèn theo đường còn thông và hàng chờ ở cửa.

## Khói, khí độc và nhiệt bức xạ

Ở một khu hoặc cả tầng, chọn **Tính thêm khói, khí độc và nhiệt**. Ghi nguồn, chẳng hạn tên bài chạy FDS hoặc kỹ sư phòng cháy cung cấp số liệu. Nhập từng mốc theo số giây sau hiệu lệnh, theo thứ tự tăng dần. Mỗi mốc giữ nguyên tới mốc kế tiếp. Mốc cuối giữ tới hết lượt. Phần nào chưa có số thì để trống.

| Muốn tính | Cần nhập |
|---|---|
| Khói | Khoảng lan từ mép vùng cháy (m), hệ số tắt của khói K (1/m) |
| Khí độc và thiếu ôxy | Khoảng lan (m), CO (ppm) hoặc O₂ (% thể tích), hoặc cả hai. Có CO mới nhập thêm CO₂ (% thể tích) |
| Nhiệt bức xạ | Công suất cháy Q (kW) từng mốc và phần công suất thành bức xạ f dùng chung cho các mốc (lớn hơn 0, tối đa 1) |

**Giả định** của [`exposure.py`](../backend/evac/exposure.py) là khói và khí phân bố đều trong khoảng đã nhập. Ngoài khoảng đó, người đi không nhận thêm liều khí độc. Bức xạ tính riêng theo khoảng cách tới tâm vùng cháy. Mô hình tính mỗi giây từ mốc đầu tiên.

- **Khói.** Nhân tốc độ khi không có khói với `1 − 0,057 × K / 0,706`. Nếu hệ số này dưới 0,1 thì lấy 0,1. Với K lớn hơn 0, tầm nhìn bằng `ln(10) / K` mét. Đếm riêng người từng đi trong khói và người từng nhìn được dưới 10 m.
- **Khí độc.** Mỗi giây cộng liều do CO và thiếu O₂. CO₂ làm tăng phần liều do CO. Khi tổng liều tới 1, người đó không tự đi được nữa. Mô hình đưa họ ra khỏi dòng người để không chắn lối, vẫn tính là chưa thoát.
- **Bức xạ.** Giả định người quay mặt về phía lửa. Ở cách tâm vùng cháy r mét, bức xạ bằng `f × Q / (4πr²)` kW/m². Khi tính, lấy r ít nhất 0,1 m. Đếm người từng chịu từ 2,5 kW/m² trở lên.

Trong một lượt, mỗi người chỉ được đếm một lần trong từng mục, nhưng có thể có mặt ở nhiều mục. Không cộng các mục để ra tổng số người. Khi có nhiều lượt, web hiện số trung bình của từng mục.

**Công thức và nguồn**

Hàm `dose_rate` cộng hai phần liều sau mỗi giây trong vùng khói. Dùng đúng đơn vị ở bảng trên.

| Phần liều | Cách tính |
|---|---|
| CO | `4,607 × 10⁻⁷ × CO^1,036 × exp(0,1930 × CO₂ + 2,0004) / 7,1`. Thiếu CO thì bỏ phần này. Có CO nhưng thiếu CO₂ thì thay CO₂ bằng 0 trong công thức |
| Thiếu ôxy | `1 / (60 × exp(8,13 − 0,54 × (20,9 − O₂)))`. Chỉ cộng khi có số O₂ dưới 20,9% |

- [FDS+Evac, VTT Working Papers 119, 2009](https://sarjaweb.vtt.fi/pdf/workingpapers/2009/W119.pdf), trang 23, công thức 10 về tốc độ và 11 đến 14 về liều khí độc. Ngưỡng 1 ở trang 24.
- [NISTIR 6546](https://nvlpubs.nist.gov/nistpubs/Legacy/IR/nistir6546.pdf), công thức 7 về bức xạ của nguồn điểm.
- [Engineers Australia, Tenability Criteria, 2014](https://www.engineersaustralia.org.au/sites/default/files/2024-01/tenability-criteria-practice-note_0.pdf), hình 5 trang 11 về tầm nhìn, trang 13 và 15 về hai ngưỡng bức xạ và tầm nhìn.
