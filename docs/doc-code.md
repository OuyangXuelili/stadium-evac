# Bảng file code

Bảng này ghi việc của từng file, dữ liệu nhận vào và kết quả trả về. Bấm tên file để đọc code.

Chiều gọi: `frontend` → `api` → `services` → `evac`. `evac` là engine, không biết gì về web và database; `tests/test_structure.py` giữ quy tắc này.

## Engine: `backend/evac`

| File | Chức năng | Đầu vào | Đầu ra |
|---|---|---|---|
| [`evac/audience.py`](../backend/evac/audience.py) | Đánh số ghế, chia 5 nhóm đi bộ theo tỷ lệ, ghép cặp khi có ghế cạnh nhau | mặt bằng, ghế có người, seed | danh sách Person gồm ghế, nhóm và người đi cùng |
| [`evac/blocking.py`](../backend/evac/blocking.py) | Bỏ phần sàn bị cháy hoặc có vật rơi, cho người còn đường đi vòng | Walkers, sự cố | ai ở ngay chỗ bị chặn, ai bị cô lập, ai đổi đường |
| [`evac/cameras.py`](../backend/evac/cameras.py) | Khán đài này cần bao nhiêu camera, đặt ở đâu, và số camera sẽ đếm được khi mô phỏng | mặt bằng, quỹ đạo | số camera, chỗ đặt, số đếm được theo thời gian |
| [`evac/companions.py`](../backend/evac/companions.py) | Cho người đi trước chờ, người đi sau lách theo | Walkers, các cặp đi cùng | ai đi chậm, đứng đợi hoặc nép sang bên |
| [`evac/core.py`](../backend/evac/core.py) | Lõi mô phỏng chung: đọc một nơi ở định dạng chung (place.py), cho mọi người đi ra, ghi quỹ đạo | một Place, một seed | file quỹ đạo và ghi chú của lượt |
| [`evac/crossing.py`](../backend/evac/crossing.py) | Người khu này sang lối ra của khu khác khi các khu đã ghép: đi ngang hàng ghế liền nhau hoặc đi dọc hành lang | Place đã ghép, đoạn hành lang nối khu, lối bị đóng hoặc vùng bị chặn | Place đã đổi lối, ai phải đi vòng |
| [`evac/detour.py`](../backend/evac/detour.py) | Tìm đường khác khi một vùng sàn không đi qua được nữa, trên mạng điểm và đoạn | Place, vùng bị chặn | đường đang đi có bị cắt không, đường mới của một người |
| [`evac/drawing.py`](../backend/evac/drawing.py) | Đọc bản vẽ DXF một khán đài thẳng, một tầng, thành mặt bằng mô phỏng | file DXF, layer nào là gì | Stand |
| [`evac/engine.py`](../backend/evac/engine.py) | Chỗ duy nhất gọi JuPedSim | vùng đi được, người, đích, tính bằng mét và giây | vị trí từng người sau mỗi bước |
| [`evac/exposure.py`](../backend/evac/exposure.py) | Tính ảnh hưởng của khói, khí độc và nhiệt bức xạ khi người dùng nhập số liệu cháy | Walkers, vùng cháy, số liệu từng mốc | tốc độ còn lại, liều tích lũy, số người bị ảnh hưởng, mức bức xạ cao nhất |
| [`evac/fire.py`](../backend/evac/fire.py) | Vùng cháy trên khán đài: từ giây đã chọn không ai đi qua được, người chưa ra phải tìm lối khác | vùng cháy trên mặt bằng, lúc bắt đầu chặn | ai phải đổi sang lối nào, và vùng bị chặn để vẽ |
| [`evac/from_stand.py`](../backend/evac/from_stand.py) | Bộ chuyển khán đài: mặt bằng khán đài và danh sách khán giả -> định dạng chung (place.py) | Stand, khán giả, phiếu, lối mở | Place |
| [`evac/hotspots.py`](../backend/evac/hotspots.py) | Tìm điểm chết của mặt bằng | quỹ đạo của các lượt | chỗ ùn, số người, thời gian ùn |
| [`evac/incident.py`](../backend/evac/incident.py) | Vật rơi từ trên cao chặn một khoảng lối bậc, và đèn LED chỉ đường đi vòng | chỗ vật rơi, lúc rơi, hướng đèn | đoạn lối bậc bị chặn, đường đi vòng |
| [`evac/join.py`](../backend/evac/join.py) | Ghép nhiều khu của cùng một tầng thành một nơi để mô phỏng chung | Place của từng khu, vị trí trên mặt bằng chung | một Place cho cả tầng |
| [`evac/params.py`](../backend/evac/params.py) | Đọc file thông số trong thong_so/ | tên file trong thong_so/ | thông số và nguồn |
| [`evac/passing.py`](../backend/evac/passing.py) | Hai người ngược chiều vướng nhau trong hàng ghế, một người nép vào ghế cho người kia qua | Walkers, người đang lách | ai nép, ai xoay vai đi qua, khi nào đi tiếp |
| [`evac/place.py`](../backend/evac/place.py) | Định dạng chung cho mọi nơi cần sơ tán | dữ liệu của bộ chuyển | Place: vùng, điểm, đoạn, đích, người |
| [`evac/rerouting.py`](../backend/evac/rerouting.py) | Quy tắc tự đổi sang cửa ít đông hơn | vị trí người, hàng chờ ở từng cửa | người nào đổi sang cửa nào |
| [`evac/signs.py`](../backend/evac/signs.py) | Chọn đường vòng sau khi vật rơi ở khu có cầu thang giữa hàng ghế hoặc trên cả tầng | mạng lối đi, chỗ và lúc vật rơi, có dùng LED hay không | đường mới của từng người, hướng từng đèn |
| [`evac/several.py`](../backend/evac/several.py) | Nhiều vùng cháy, nhiều chỗ vật rơi trong một lượt, mỗi chỗ một giờ | Place, các chỗ bị chặn kèm giờ | ai đổi đường, từng chỗ và từng chặng để vẽ và báo cáo |
| [`evac/simulate.py`](../backend/evac/simulate.py) | Chạy một phương án sơ tán khán đài: đổi khán đài sang định dạng chung rồi giao cho lõi (core.py) | Stand, phương án, seed | file quỹ đạo của một lượt |
| [`evac/squeezing.py`](../backend/evac/squeezing.py) | Cho người kẹt lâu ở đầu hàng xoay vai lách qua khi phía trước trống | Walkers, người đang nép chờ bạn | ai đang lách, ai đã qua chỗ kẹt |
| [`evac/stairwell.py`](../backend/evac/stairwell.py) | Khán đài có cầu thang đi xuống nằm giữa các hàng ghế, mỗi lối bậc một cầu thang | vị trí và kích thước cầu thang | điểm, đoạn và đường đi của từng ghế |
| [`evac/stand.py`](../backend/evac/stand.py) | Tạo mặt bằng 2D của một khán đài từ thông số (đơn vị: mét) | số hàng, số lối, bề rộng | Stand: vùng đi được, ghế, lối bậc, cửa |
| [`evac/tier.py`](../backend/evac/tier.py) | Chạy chung cả tầng từ web hoặc dòng lệnh | Place đã ghép, tỷ lệ khán giả, lối đóng, cháy hoặc vật rơi, seed | quỹ đạo, kết quả theo khu ghế ban đầu và số ra từng lối |
| [`evac/tier_view.py`](../backend/evac/tier_view.py) | Đổi tọa độ chung về từng khu theo chỗ đang đứng. Ở hành lang nối thì lấy khu gần nhất | Place đã ghép, quỹ đạo, mặt bằng từng khu | khung hình, chỗ ùn, vùng bị chặn và đèn từng khu |
| [`evac/viewer.py`](../backend/evac/viewer.py) | Phân tích quỹ đạo bằng PedPy và tạo một trang HTML tự chứa để xem | file quỹ đạo | số liệu của lượt và từng khung hình |
| [`evac/walkers.py`](../backend/evac/walkers.py) | Rút tốc độ và lúc xuất phát, theo dõi đường đi, điều chỉnh tốc độ từng người | Place, đám đông, bộ sinh số ngẫu nhiên | Walkers lưu đoạn đang đi, đích, quãng đường còn lại và tốc độ |
| [`evac/wheelchair.py`](../backend/evac/wheelchair.py) | Thay một phần ghế bằng khoang và lối phẳng. Gộp xe và người đi kèm thành một khối | Stand, khoang, số xe có chỗ, lối mở | mặt bằng, đường đi từng xe, số xe chờ vì lối đóng |
| [`evac/zones.py`](../backend/evac/zones.py) | Chia khán đài thành khu và đề xuất khu nào đi lối ra nào | Stand, lối mở, ghế có người | khu của từng ghế, phiếu đề xuất |

Thông số đi bộ, tỷ lệ nhóm và nguồn của từng số ở [`evac/thong_so/khan_dai.json`](../backend/evac/thong_so/khan_dai.json).

## Nghiệp vụ: `backend/services`

| File | Chức năng | Đầu vào | Đầu ra |
|---|---|---|---|
| [`services/acceptance.py`](../backend/services/acceptance.py) | Từ nhiều lượt chạy ra một kết luận nghiệm thu, và cho biết đã chạy đủ lượt chưa | kết quả từng lượt, mốc thời gian | đạt, không đạt hoặc chưa đủ lượt, kèm số lượt cần thêm |
| [`services/access.py`](../backend/services/access.py) | Nền chung của mọi nghiệp vụ: chỉ đọc và ghi dữ liệu trong đơn vị của người đang dùng, theo đúng vai trò | phiên database, người dùng, khu đang xem | đối tượng tìm được, hoặc lỗi 403, 404, 409, 422 bằng câu cho người dùng đọc |
| [`services/approvals.py`](../backend/services/approvals.py) | Nghiệp vụ duyệt phiếu phân luồng: người soạn gửi, người khác duyệt hoặc trả lại kèm lý do | mã phương án và thao tác | phương án với trạng thái phiếu mới |
| [`services/ask.py`](../backend/services/ask.py) | Các hàm để agent tra số liệu và soạn kịch bản nháp | câu hỏi đã tách thành tham số | số liệu có nguồn, hoặc lý do chưa có |
| [`services/auth.py`](../backend/services/auth.py) | Tài khoản, đăng nhập, vai trò và nhật ký thao tác | email và mật khẩu, hoặc mã phiên | người dùng đang thao tác, hoặc lỗi 401, 403, 429 |
| [`services/crowds.py`](../backend/services/crowds.py) | Nghiệp vụ chốt số người: tạo lần chốt từ file, từ sự kiện tại một thời điểm, hoặc kín ghế; chọn nguồn khi vé và camera lệch nhau | file vé, quét cổng, camera, sự kiện | lần chốt và danh sách khán giả đã lưu |
| [`services/dataset.py`](../backend/services/dataset.py) | Kho dữ liệu đầu vào: ghế của từng mặt bằng, vé, số camera và khán giả đã chốt | ghế, vé, số camera, khán giả đã kiểm | các dòng đã lưu, đọc lại đúng như lúc chốt |
| [`services/engine_input.py`](../backend/services/engine_input.py) | Kiểm và đóng gói dữ liệu cho một khu, tính mã băm đầu vào | mặt bằng, khán giả đã chốt, số xe trong khoang, kịch bản | EngineInput có phiên bản, danh sách đi bộ, số xe và người chờ hỗ trợ |
| [`services/export.py`](../backend/services/export.py) | Xuất kết quả từng lượt ra CSV để người khác tự tính lại kết luận | các lượt đã chạy, danh sách khách | nội dung file CSV |
| [`services/feed.py`](../backend/services/feed.py) | Nhận vé, quét cổng, camera và sự kiện ở ghế qua API trong lúc trận đấu diễn ra | vé, lượt quét, số camera, sự kiện gửi bằng khóa | các dòng đã lưu, số người hiện tại, dòng sai kèm lý do |
| [`services/headcount.py`](../backend/services/headcount.py) | Đối chiếu vé với camera, tách người đi bộ và xe lăn. Vé ghi 0 xe thì khoang trống, chốt kín ghế thì đầy khoang | vé, quét cổng, camera, sự kiện ở ghế, số chỗ trong khoang | danh sách đã chốt, số xe có chỗ, người chờ nhân viên vì hết chỗ |
| [`services/intake.py`](../backend/services/intake.py) | Đợt nhận dữ liệu của một trận: mở đợt, cấp khóa, nhận dòng gửi tới, xem tình trạng | vé, sự kiện, camera kèm khóa | số dòng đã ghi, dòng sai kèm lý do |
| [`services/intake_checks.py`](../backend/services/intake_checks.py) | Kiểm giữa các dòng: hai vé một ghế, camera chồng giờ, ghép cặp | các dòng sạch | chỗ cần sửa, cặp đi cùng, dòng thời gian từng vé |
| [`services/intake_results.py`](../backend/services/intake_results.py) | Chốt số người từng khu, trả kết quả cho bên gửi | mã đợt | số người đã chốt, kịch bản, kết quả từng lượt |
| [`services/intake_rows.py`](../backend/services/intake_rows.py) | Kiểm từng dòng, băm mã vé | một dòng thô, danh sách ghế và lối ra | dòng sạch hoặc các ô sai kèm lý do |
| [`services/jobs.py`](../backend/services/jobs.py) | Chạy một lượt mô phỏng trong tiến trình riêng, ghi tiến độ vào cơ sở dữ liệu | mã lượt đang giữ | file chuyển động và số liệu của lượt đó |
| [`services/live.py`](../backend/services/live.py) | Nghiệp vụ lúc đang sơ tán: số người camera đếm được ở từng lối, và hướng của đèn chỉ dẫn | số đếm camera, chỗ vật rơi | số mới nhất, lệnh đèn chờ xác nhận |
| [`services/queue.py`](../backend/services/queue.py) | Hàng đợi các lượt mô phỏng, nằm ngay trong database | các lượt trạng thái queued | lượt được giao cho tiến trình chạy, lượt mất thì trả lại hàng đợi |
| [`services/results.py`](../backend/services/results.py) | Nghiệp vụ kết quả: đọc các lượt đã chạy thành thời gian, kết luận, bảng so sánh, phiếu hỗ trợ và bản ghi chuyển động | mã phương án hoặc mã lượt | số liệu để hiện lên web hoặc xuất CSV |
| [`services/runs.py`](../backend/services/runs.py) | Nghiệp vụ chạy mô phỏng: xếp lượt vào hàng đợi, chạy lại lượt lỗi, chạy thêm cho đủ kết luận, hủy | kịch bản và cách đi | phương án cùng các lượt đang chờ |
| [`services/scenarios.py`](../backend/services/scenarios.py) | Nghiệp vụ kịch bản: mặt bằng, khán giả, lối bị chặn và sự cố của một tình huống | thông tin người dùng đặt | kịch bản, danh sách khách kèm lối đề xuất, và gói dữ liệu đưa cho engine (engine_input.py) |
| [`services/simulation.py`](../backend/services/simulation.py) | Nối web với engine: kiểm mặt bằng và yêu cầu chạy, đọc bản vẽ, gộp kết quả nhiều lượt | mô tả mặt bằng, file DXF, các lượt đã chạy | hình vẽ, phiếu đề xuất, phương án mới, số liệu gộp |
| [`services/situation.py`](../backend/services/situation.py) | Kiểm vùng cháy, nguồn và các mốc khói, khí độc, nhiệt, vật rơi, cửa mở một phần và thứ tự ra | sự cố, số liệu cháy nếu có, độ mở cửa, mức ưu tiên | tình huống cho lõi, thứ tự ra và số người chưa thoát do sự cố |
| [`services/stands.py`](../backend/services/stands.py) | Nghiệp vụ mặt bằng: sân, khu khán đài, các phiên bản mặt bằng, và cả tầng gồm nhiều khu | mô tả mặt bằng hoặc mã khu | mặt bằng đang dùng, hình vẽ để hiện trên web, lượt kín ghế để chiếu ở trang cả tầng |
| [`services/tier.py`](../backend/services/tier.py) | Ghép khu, xếp lượt chạy chung trên web vào hàng đợi, kiểm lại dữ liệu trước khi chạy và gộp kết quả | mặt bằng và khán giả từng khu, lối đóng, sự cố, số lượt | phương án cả tầng, số liệu từng khu và từng lối, file chiếu lại |
| [`services/workflow.py`](../backend/services/workflow.py) | Cửa vào chung của các nghiệp vụ | người dùng, khu đang xem, lời gọi từ API | kết quả của nghiệp vụ tương ứng |

**Khi đọc lại phương án cũ**, `runs.py` kiểm mã băm của gói đầu vào. Phương án chưa có `chairs` vẫn chạy đầy khoang. Ghi `chairs = 0` thì khoang trống. Khi không nhập số liệu cháy, gói đầu vào bỏ trường `air`. Nhờ vậy các trường mới để trống không làm đổi mã băm cũ.

## API: `backend/api`

| File | Chức năng | Đầu vào | Đầu ra |
|---|---|---|---|
| [`api/admin.py`](../backend/api/admin.py) | Lệnh tạo tài khoản quản trị đầu tiên, chạy trên máy chủ | email và mật khẩu gõ tay | tài khoản mới trong database |
| [`api/feeds.py`](../backend/api/feeds.py) | API nhận dữ liệu trận đấu | yêu cầu HTTP kèm khóa hoặc phiên đăng nhập | JSON hoặc lỗi kèm câu báo |
| [`api/intakes.py`](../backend/api/intakes.py) | API đầu vào chuẩn | yêu cầu HTTP kèm khóa hoặc phiên đăng nhập | JSON hoặc lỗi kèm câu báo |
| [`api/main.py`](../backend/api/main.py) | Mọi địa chỉ của web | yêu cầu HTTP kèm phiên đăng nhập | JSON, CSV, hoặc lỗi có câu báo cho người dùng |

## Giao diện: `frontend/src`

| File | Chức năng | Đầu vào | Đầu ra |
|---|---|---|---|
| [`App.tsx`](../frontend/src/App.tsx) | Đăng nhập, chọn khu và chuyển trang | địa chỉ trang đang mở | trang tương ứng |
| [`App.css`](../frontend/src/App.css) | Dàn trang, bảng, biểu mẫu và bản chiếu | thành phần trên trang, chiều rộng màn hình | bố cục từng trang |
| [`components/Acceptance.tsx`](../frontend/src/components/Acceptance.tsx) | Kết luận của một kịch bản | các phương án đã chạy | đạt hay chưa, dùng phiếu nào, nút chạy thêm lượt khi thiếu |
| [`components/Compare.tsx`](../frontend/src/components/Compare.tsx) | Chiếu lại và so các phương án của một kịch bản trên 2D hoặc 3D | các phương án, mặt bằng, mốc, phương án lúc chưa cháy nếu có | hình chuyển động, chênh lệch từng cặp lượt cùng seed |
| [`components/Fire.tsx`](../frontend/src/components/Fire.tsx) | Vùng cháy: ô chọn vùng, kết quả trước và sau khi cháy, hành vi từng nhóm người | vùng đang chọn, các phương án có và không có cháy | vùng mới, các bảng so sánh |
| [`components/Hazards.tsx`](../frontend/src/components/Hazards.tsx) | Danh sách các vùng cháy và chỗ vật rơi đã đặt, sửa ngay trên từng dòng | mặt bằng, các chỗ đã đặt | các chỗ sau khi sửa |
| [`components/Lazy3D.tsx`](../frontend/src/components/Lazy3D.tsx) | Tải Stand3D khi cần, vì thư viện 3D nặng | giống Stand3D | bản 3D hoặc dòng chờ |
| [`components/Leds.tsx`](../frontend/src/components/Leds.tsx) | Vật rơi và đèn chỉ dẫn | phương án, sự cố, thời điểm đang chiếu | kết quả có và không có đèn, hướng đèn, ô nhập chỗ vật rơi |
| [`components/Orders.tsx`](../frontend/src/components/Orders.tsx) | Thứ tự cho ra và kết quả theo từng khu vé | thứ tự đang chọn, các phương án | ô chọn thứ tự, bảng thời gian từng khu |
| [`components/Player.tsx`](../frontend/src/components/Player.tsx) | Thanh phát lại dùng chung cho mọi bản chiếu | đồng hồ từ lib/player.ts và giây cuối | nút phát, tốc độ, thanh kéo thời gian |
| [`components/Smoke.tsx`](../frontend/src/components/Smoke.tsx) | Nhập nguồn và số liệu cháy theo thời gian, hiện kết quả cho một khu hoặc cả tầng | từng mốc khói, khí độc, nhiệt và kết quả các lượt | số liệu gửi đi, số người bị ảnh hưởng |
| [`components/Stand3D.tsx`](../frontend/src/components/Stand3D.tsx) | Bản 3D của một khu | mặt bằng, vị trí từng người, camera, điểm chết, sự cố | khung 3D xoay được |
| [`components/StandMap.tsx`](../frontend/src/components/StandMap.tsx) | Mặt bằng 2D nhìn từ trên của một khu | mặt bằng, vị trí từng người, bản đồ nóng, phiếu | hình 2D, bấm cửa để đóng mở |
| [`components/Tier3D.tsx`](../frontend/src/components/Tier3D.tsx) | Bản 3D cả tầng | các khu kèm vị trí trên mặt bằng chung, khung hình của từng khu | khung 3D xoay được, nút góc nhìn từng khu |
| [`components/TierRuns.tsx`](../frontend/src/components/TierRuns.tsx) | Tạo phương án chạy chung các khu và hiện kết quả | lối đóng, sự cố, tỷ lệ khán giả, số lượt, phương án đang xem | yêu cầu chạy, bảng từng khu, số ra từng lối và số người bị ảnh hưởng |
| [`components/TimeBar.tsx`](../frontend/src/components/TimeBar.tsx) | Thanh thời gian thoát hết so với mốc | kết quả các lượt, mốc | một thanh ngang có vạch mốc |
| [`components/Twin.tsx`](../frontend/src/components/Twin.tsx) | Số liệu đi kèm bản chiếu | lượt đang chiếu, điểm chết, phương án camera, số đếm trực tiếp | các bảng số ở từng lối, điểm chết, camera, thử tình huống |
| [`index.css`](../frontend/src/index.css) | Đặt màu, kiểu chữ và cách hiện các ô điều khiển | phần tử trên trang | kiểu dùng chung cho toàn web |
| [`lib/api.ts`](../frontend/src/lib/api.ts) | Gọi API, kiểu dữ liệu API trả về, và cách ghi các số thành chữ | đường dẫn, dữ liệu gửi | dữ liệu có kiểu, hoặc lỗi kèm câu báo |
| [`lib/hazard3d.ts`](../frontend/src/lib/hazard3d.ts) | Vẽ sự cố cho một khu và cả tầng | vùng bị chặn, đèn, thời điểm đang chiếu, độ cao mặt sàn | vùng cháy, vật rơi và mũi tên LED trên bản 3D |
| [`lib/hazards.ts`](../frontend/src/lib/hazards.ts) | Đặt, bỏ, vẽ nhiều vùng cháy và chỗ vật rơi | mặt bằng, các chỗ đã đặt, điểm bấm hoặc khung kéo | các chỗ sau khi bấm, tên từng chỗ |
| [`lib/placing.ts`](../frontend/src/lib/placing.ts) | Bấm, kéo, bỏ, đặt lại, dùng chung ở mọi trang có hình khán đài | mặt bằng, các chỗ đã đặt, đang đặt loại nào | các hàm thao tác |
| [`lib/heat.ts`](../frontend/src/lib/heat.ts) | Bản đồ nóng | các khung hình của một lượt, mặt bằng | số giây người đứng chờ ở từng ô |
| [`lib/Load.tsx`](../frontend/src/lib/Load.tsx) | Tải dữ liệu và gửi biểu mẫu, có dòng chờ và dòng lỗi | đường dẫn API hoặc hàm lưu | nội dung trang khi đã có dữ liệu |
| [`lib/pairs.ts`](../frontend/src/lib/pairs.ts) | So hai cách đi theo từng cặp lượt cùng seed | hai phương án | số giây chênh của từng cặp |
| [`lib/player.ts`](../frontend/src/lib/player.ts) | Đồng hồ phát lại | giây cuối của lượt dài nhất | giây đang chiếu và các hàm điều khiển |
| [`lib/scale.ts`](../frontend/src/lib/scale.ts) | Màu lối ra, thang thời gian, khu của một điểm, vùng vật rơi | mặt bằng, kết quả, tọa độ mét | màu, số, mã khu |
| [`lib/scene3d.ts`](../frontend/src/lib/scene3d.ts) | Dựng khán đài và người trong three.js, dùng chung cho bản một khu và cả tầng | mặt bằng và vị trí tính bằng mét | vật thể 3D |
| [`lib/sheet.ts`](../frontend/src/lib/sheet.ts) | Tên các trạng thái của phiếu | mã trạng thái | chữ tiếng Việt |
| [`main.tsx`](../frontend/src/main.tsx) | Gắn ứng dụng vào trang HTML | thẻ root | giao diện |
| [`pages/Audience.tsx`](../frontend/src/pages/Audience.tsx) | Trang chốt số người từ vé, cổng, camera, sự kiện ở ghế | các lần chốt đã có | lần chốt mới, danh sách dòng sai |
| [`pages/Import.tsx`](../frontend/src/pages/Import.tsx) | Trang nhập bản vẽ DXF | file DXF | bản nháp mặt bằng |
| [`pages/Scenario.tsx`](../frontend/src/pages/Scenario.tsx) | Trang một kịch bản: chọn cách đi, sửa phiếu, chạy, xem kết quả | dữ liệu kịch bản và các phương án | phương án mới, phần xem kết quả |
| [`pages/Scenarios.tsx`](../frontend/src/pages/Scenarios.tsx) | Trang danh sách kịch bản và ô tạo kịch bản mới | các kịch bản, các lần chốt số người | kịch bản mới, bảng so với mốc |
| [`pages/Sheets.tsx`](../frontend/src/pages/Sheets.tsx) | Trang phiếu phân luồng và phiếu hỗ trợ của một phương án | phương án, mặt bằng | hai phiếu để in, nút gửi duyệt và duyệt |
| [`pages/StandPage.tsx`](../frontend/src/pages/StandPage.tsx) | Trang mặt bằng của khu đang chọn | mặt bằng, nguồn, mốc | bản 2D và 3D, nút xác nhận mặt bằng |
| [`pages/WholeTier.tsx`](../frontend/src/pages/WholeTier.tsx) | Trang Cả tầng, chọn chiếu các lượt riêng cùng lúc hoặc xem một lượt chạy chung | các khu, lượt kín ghế từng khu, phương án cả tầng | bản 3D, tiến độ, kết quả và điểm chết từng khu |

## Các file khác của giao diện

| File | Chức năng |
|---|---|
| [`index.html`](../frontend/index.html) | Tạo chỗ gắn ứng dụng và nạp main.tsx |
| [`vite.config.ts`](../frontend/vite.config.ts) | Nạp React và chuyển yêu cầu API tới backend khi phát triển |
| [`scripts/positions-3d.mjs`](../frontend/scripts/positions-3d.mjs) | Dựng bản 3D rồi trả tọa độ ghế, người và lối ra cho measure_offset.py |
| [`scripts/places.mjs`](../frontend/scripts/places.mjs) | Chạy thử việc đặt chỗ cháy, vật rơi cho test_places.py |

## Chạy nền và lưu dữ liệu

| File | Chức năng |
|---|---|
| [`worker.py`](../backend/worker.py) | Nhận lượt từ hàng đợi, giao cho tiến trình chạy và trả lại lượt dở khi dừng |
| [`db/__init__.py`](../backend/db/__init__.py) | Khai báo các bảng và kết nối PostgreSQL hoặc SQLite |
| [`db/migrations/env.py`](../backend/db/migrations/env.py) | Nối Alembic với database để cập nhật các bảng |

## Các lần đổi bảng trong `backend/db/migrations/versions`

| File | Chức năng |
|---|---|
| [`0001_options_and_runs.py`](../backend/db/migrations/versions/0001_options_and_runs.py) | Tách phương án và lượt chạy, giữ mã lượt cũ để đọc khung hình |
| [`0002_workflow.py`](../backend/db/migrations/versions/0002_workflow.py) | Thêm tài khoản, sân và quy trình duyệt phiếu |
| [`0003_product.py`](../backend/db/migrations/versions/0003_product.py) | Lưu khán đài và các lần chốt số người |
| [`0004_data.py`](../backend/db/migrations/versions/0004_data.py) | Tách ghế, vé, số camera và khán giả thành bảng riêng |
| [`0005_led.py`](../backend/db/migrations/versions/0005_led.py) | Giữ lệnh đèn mới nhất của kịch bản |
| [`0006_queue.py`](../backend/db/migrations/versions/0006_queue.py) | Ghi ai đang giữ lượt, lúc báo còn chạy và số lần thử |
| [`0007_events.py`](../backend/db/migrations/versions/0007_events.py) | Lưu sự kiện từng vé và thời điểm chốt danh sách |
| [`0008_feed.py`](../backend/db/migrations/versions/0008_feed.py) | Lưu đợt nhận và từng dòng dữ liệu trận đấu gửi qua API |
| [`0009_intake.py`](../backend/db/migrations/versions/0009_intake.py) | Nhận chung các khu trong một đợt, cho sửa vé và số camera, nhận sự kiện qua nửa đêm |

## Các lệnh trong `backend/scripts`

| File | Chức năng |
|---|---|
| [`calibrate.py`](../backend/scripts/calibrate.py) | Đo lưu lượng qua lối hẹp khi thay thông số đi bộ |
| [`check_restore.py`](../backend/scripts/check_restore.py) | So từng dòng của database gốc với bản khôi phục, báo chỗ lệch |
| [`join_tier.py`](../backend/scripts/join_tier.py) | Ghép các khu thành một mặt bằng kín ghế, mở mọi lối, chưa chạy mô phỏng |
| [`library.py`](../backend/scripts/library.py) | Tạo kịch bản theo mức khán giả và lối đóng, xem tình trạng hoặc xếp lượt chạy |
| [`load_stand.py`](../backend/scripts/load_stand.py) | Đọc cấu hình, bản vẽ, khu vé và khoang xe lăn để nạp mặt bằng |
| [`make_dxf.py`](../backend/scripts/make_dxf.py) | Tạo bản vẽ DXF mẫu |
| [`match.py`](../backend/scripts/match.py) | Mở đợt nhận dữ liệu trận đấu, xem tình trạng, chốt số người, chạy và đóng đợt |
| [`measure_offset.py`](../backend/scripts/measure_offset.py) | Đo độ lệch giữa mặt bằng ghép, vị trí ban đầu trong mô phỏng và bản 3D |
| [`measure_stairs.py`](../backend/scripts/measure_stairs.py) | Tính tốc độ xuống cầu thang từ quỹ đạo thực nghiệm HERMES |
| [`move_to_postgres.py`](../backend/scripts/move_to_postgres.py) | Chuyển dữ liệu từ SQLite sang PostgreSQL và so lại từng dòng |
| [`run_demo.py`](../backend/scripts/run_demo.py) | Chạy ba phương án trên khán đài mẫu và tạo trang xem lại |
| [`send_cameras.py`](../backend/scripts/send_cameras.py) | Giả lập camera gửi số người đã ra từng lối từ một lượt chạy |
| [`send_match.py`](../backend/scripts/send_match.py) | Gửi vé, quét cổng, camera và sự kiện ở ghế của trận giả lập theo giờ |
| [`send_tables.py`](../backend/scripts/send_tables.py) | Đọc bảng dữ liệu khách, đối chiếu ghế và gửi dữ liệu vào đợt nhận |
| [`validate.py`](../backend/scripts/validate.py) | Đối chiếu ca 300 người trên mặt bằng dựng gần đúng |
| [`validate_doors.py`](../backend/scripts/validate_doors.py) | KB-05 chia nhóm tuổi và KB-06 đóng một cánh cửa, mặt bằng KB-06 dựng theo hình trong tài liệu HERMES |
| [`validate_esprit.py`](../backend/scripts/validate_esprit.py) | So thời gian KB-01 đến KB-04 với từng lần đo thực tế và kiểm số người còn lại |

## Bài thử trong `backend/tests`

[`conftest.py`](../backend/tests/conftest.py) đặt nơi lưu tạm trước khi các bài thử nạp phần kết nối database.

| File | Kiểm tra gì |
|---|---|
| [`test_acceptance.py`](../backend/tests/test_acceptance.py) | Số lượt cần chạy, kết luận, chỗ nghẽn lâu và camera |
| [`test_api.py`](../backend/tests/test_api.py) | Từ yêu cầu tới khung hình, quyền thao tác, duyệt phiếu và hủy lượt |
| [`test_ask.py`](../backend/tests/test_ask.py) | Số trả lời có khớp dữ liệu đã lưu, thiếu dữ liệu có báo rõ không |
| [`test_ask_20.py`](../backend/tests/test_ask_20.py) | Đối chiếu 20 câu trả lời với CSV và dữ liệu đã nạp |
| [`test_crossing.py`](../backend/tests/test_crossing.py) | Đổi lối giữa các khu, hành lang nối, cặp đi cùng và xe lăn |
| [`test_dataset.py`](../backend/tests/test_dataset.py) | Từ file đầu vào qua các bảng tới gói dữ liệu đưa cho lõi |
| [`test_doors.py`](../backend/tests/test_doors.py) | Mặt bằng KB-06 đủ 300 người có đường ra, KB-05 đúng số người từng nhóm |
| [`test_drawing.py`](../backend/tests/test_drawing.py) | Đọc DXF, phát hiện ghế chồng nhau hoặc bị chặn |
| [`test_events.py`](../backend/tests/test_events.py) | Dùng sự kiện theo giờ để xác định ai có mặt lúc xảy ra sự cố |
| [`test_export.py`](../backend/tests/test_export.py) | Tính lại kết luận từ CSV |
| [`test_exposure.py`](../backend/tests/test_exposure.py) | Công thức khói, khí độc, bức xạ và trường hợp không nhập số liệu |
| [`test_feed.py`](../backend/tests/test_feed.py) | Nhận dữ liệu qua API, đối chiếu với CSV và tránh đếm trùng khi gửi lại |
| [`test_fire.py`](../backend/tests/test_fire.py) | Chặn vùng cháy và đổi lối sau khi chặn |
| [`test_incident.py`](../backend/tests/test_incident.py) | Vật rơi và đèn LED chỉ đường vòng |
| [`test_intake.py`](../backend/tests/test_intake.py) | Nhận dữ liệu nhiều khu trong một trận, từ bảng khách tới kết quả |
| [`test_join.py`](../backend/tests/test_join.py) | Ghép các khu thành một mặt bằng |
| [`test_offset.py`](../backend/tests/test_offset.py) | Đối chiếu vị trí trên bản 3D với mặt bằng |
| [`test_params.py`](../backend/tests/test_params.py) | Nguồn thông số, tỷ lệ nhóm và mốc 480 giây |
| [`test_place.py`](../backend/tests/test_place.py) | Đổi mặt bằng sang Place, ghi và đọc lại qua JSON |
| [`test_product.py`](../backend/tests/test_product.py) | Chốt số người, tạo kịch bản, xem kết luận và phiếu hỗ trợ |
| [`test_queue.py`](../backend/tests/test_queue.py) | Giữ lượt khi tắt web, chạy lại đúng seed khi tiến trình dừng |
| [`test_rerouting.py`](../backend/tests/test_rerouting.py) | Đổi cửa theo hàng chờ và tránh đổi qua đổi lại |
| [`test_restore.py`](../backend/tests/test_restore.py) | Phát hiện dòng thiếu hoặc khác sau khi khôi phục |
| [`test_signs.py`](../backend/tests/test_signs.py) | Vật rơi và hướng đèn ở khu có cầu thang giữa hàng ghế |
| [`test_several.py`](../backend/tests/test_several.py) | Nhiều vùng cháy và vật rơi trong một lượt, ở một khu và cả tầng |
| [`test_places.py`](../backend/tests/test_places.py) | Bấm, kéo để đặt nhiều chỗ, máy chủ nhận được mọi chỗ đặt ra |
| [`test_situation.py`](../backend/tests/test_situation.py) | Thứ tự ra, cửa hẹp, so trước và sau cháy, số xe theo vé và dữ liệu cũ |
| [`test_smoke.py`](../backend/tests/test_smoke.py) | Kiểm tra nhanh các thư viện bằng một phòng nhỏ |
| [`test_stairwell.py`](../backend/tests/test_stairwell.py) | Đường ra từng ghế qua cầu thang nằm giữa hàng ghế |
| [`test_stand.py`](../backend/tests/test_stand.py) | Vị trí ghế, đóng lối ra và đối chiếu khi đổi tỷ lệ mặt bằng |
| [`test_structure.py`](../backend/tests/test_structure.py) | Chú thích đầu file và quy tắc tách lõi khỏi web, database |
| [`test_tier.py`](../backend/tests/test_tier.py) | Chọn các khu cùng sân, chiếu lượt riêng, xem camera và điểm chết |
| [`test_tier_run.py`](../backend/tests/test_tier_run.py) | Xếp lượt chung cả tầng, dùng vé từng khu, đặt sự cố, đổi lối và hủy lượt |
| [`test_tunnels.py`](../backend/tests/test_tunnels.py) | Hầm riêng từng lối bậc, tốc độ nhóm, cặp đi cùng và lách chỗ kẹt |
| [`test_wheelchair.py`](../backend/tests/test_wheelchair.py) | Số chỗ, số xe có mặt, thứ tự xếp khoang và lối phẳng bị đóng |
| [`test_zones.py`](../backend/tests/test_zones.py) | Chia khu, chia tải giữa các cửa và loại lối đã đóng |

Các file `__init__.py` trong [`evac`](../backend/evac/__init__.py), [`services`](../backend/services/__init__.py), [`api`](../backend/api/__init__.py), [`scripts`](../backend/scripts/__init__.py), [`tests`](../backend/tests/__init__.py) để trống, chỉ đánh dấu gói Python.
