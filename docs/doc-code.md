# Bảng file code

Bảng này ghi việc của từng file, dữ liệu nhận vào và kết quả trả về. Bấm tên file để đọc code.

Chiều gọi: `frontend` → `api` → thư mục nghiệp vụ → `evac`. `evac` là engine, không biết gì về web và database; `tests/test_structure.py` giữ quy tắc này.

## Engine: `backend/evac`

### Chạy một lượt

Nơi khác chỉ gọi các file này: nhận mặt bằng và khán giả, trả kết quả.

| File | Chức năng | Đầu vào | Đầu ra |
|---|---|---|---|
| [`evac/audience.py`](../backend/evac/audience.py) | Đánh số ghế, chia 5 nhóm đi bộ theo tỷ lệ, ghép cặp khi có ghế cạnh nhau, không quá 2 m | mặt bằng, ghế có người, seed | danh sách Person gồm ghế, nhóm và người đi cùng |
| [`evac/params.py`](../backend/evac/params.py) | Đọc file thông số trong thong_so/ | tên file trong thong_so/ | thông số và nguồn |
| [`evac/simulate.py`](../backend/evac/simulate.py) | Chạy một phương án sơ tán khán đài: đổi khán đài sang định dạng chung rồi giao cho lõi (core.py) | Stand, phương án, seed | file quỹ đạo của một lượt |
| [`evac/tier.py`](../backend/evac/tier.py) | Chạy chung cả tầng từ web hoặc dòng lệnh | Place đã ghép, tỷ lệ khán giả, lối đóng, cháy hoặc vật rơi, seed | quỹ đạo, kết quả theo khu ghế ban đầu và số ra từng lối |

### Đi đứng: `evac/movement`

Từng người đi thế nào sau mỗi bước.

| File | Chức năng | Đầu vào | Đầu ra |
|---|---|---|---|
| [`evac/movement/blocking.py`](../backend/evac/movement/blocking.py) | Bỏ phần sàn bị cháy hoặc có vật rơi, cho người còn đường đi vòng | Walkers, sự cố | ai ở ngay chỗ bị chặn, ai bị cô lập, ai đổi đường |
| [`evac/movement/companions.py`](../backend/evac/movement/companions.py) | Cho người đi trước chờ, người đi sau lách theo, ở sát nhau thì nhập thành một khối | Walkers, các cặp đi cùng | ai đi chậm, đứng đợi, nép sang bên hoặc đã nhập khối |
| [`evac/movement/core.py`](../backend/evac/movement/core.py) | Lõi mô phỏng chung: đọc một nơi ở định dạng chung (place.py), cho mọi người đi ra, ghi quỹ đạo | một Place, một seed | file quỹ đạo và ghi chú của lượt |
| [`evac/movement/engine.py`](../backend/evac/movement/engine.py) | Chỗ duy nhất gọi JuPedSim. Ai bị ép qua mép tường thì giữ lại sát tường và ghi vào kết quả | vùng đi được, người, đích, tính bằng mét và giây | vị trí từng người sau mỗi bước |
| [`evac/movement/passing.py`](../backend/evac/movement/passing.py) | Hai người ngược chiều vướng nhau trong hàng ghế, một người nép vào ghế cho người kia qua | Walkers, người đang lách | ai nép, ai xoay vai đi qua, khi nào đi tiếp |
| [`evac/movement/squeezing.py`](../backend/evac/movement/squeezing.py) | Cho người kẹt lâu ở đầu hàng xoay vai lách qua khi phía trước trống. Vài người chèn nhau đứng yên thì nhường từng người đi trước | Walkers, người đang nép chờ bạn | ai đang lách, ai đã qua chỗ kẹt |
| [`evac/movement/walkers.py`](../backend/evac/movement/walkers.py) | Rút tốc độ và lúc xuất phát, theo dõi đường đi, điều chỉnh tốc độ từng người | Place, đám đông, bộ sinh số ngẫu nhiên | Walkers lưu đoạn đang đi, đích, quãng đường còn lại và tốc độ |

### Mặt bằng: `evac/layout`

Từ bản vẽ hoặc thông số ra chỗ đi được, ghế và đường ra.

| File | Chức năng | Đầu vào | Đầu ra |
|---|---|---|---|
| [`evac/layout/drawing.py`](../backend/evac/layout/drawing.py) | Đọc bản vẽ DXF một khán đài thẳng, một tầng, thành mặt bằng mô phỏng | file DXF, layer nào là gì | Stand |
| [`evac/layout/from_stand.py`](../backend/evac/layout/from_stand.py) | Bộ chuyển khán đài: mặt bằng khán đài và danh sách khán giả -> định dạng chung (place.py) | Stand, khán giả, phiếu, lối mở | Place |
| [`evac/layout/join.py`](../backend/evac/layout/join.py) | Ghép nhiều khu của cùng một tầng thành một nơi để mô phỏng chung | Place của từng khu, vị trí trên mặt bằng chung | một Place cho cả tầng |
| [`evac/layout/place.py`](../backend/evac/layout/place.py) | Định dạng chung cho mọi nơi cần sơ tán | dữ liệu của bộ chuyển | Place: vùng, điểm, đoạn, đích, người |
| [`evac/layout/rows.py`](../backend/evac/layout/rows.py) | Hàng ghế có nối từ khối này sang khối kia không, để biết đi ngang được hay phải xuống hành lang | Stand, hai lối bậc, độ cao hàng ghế | đi ngang được hay không |
| [`evac/layout/stairwell.py`](../backend/evac/layout/stairwell.py) | Khán đài có cầu thang đi xuống nằm giữa các hàng ghế, mỗi lối bậc một cầu thang | vị trí và kích thước cầu thang | điểm, đoạn và đường đi của từng ghế |
| [`evac/layout/stand.py`](../backend/evac/layout/stand.py) | Tạo mặt bằng 2D của một khán đài từ thông số (đơn vị: mét) | số hàng, số lối, bề rộng | Stand: vùng đi được, ghế, lối bậc, cửa |
| [`evac/layout/wheelchair.py`](../backend/evac/layout/wheelchair.py) | Thay một phần ghế bằng khoang và lối phẳng. Gộp xe và người đi kèm thành một khối | Stand, khoang, số xe có chỗ, lối mở | mặt bằng, đường đi từng xe, số xe chờ vì lối đóng |
| [`evac/layout/zones.py`](../backend/evac/layout/zones.py) | Chia khán đài thành khu và đề xuất khu nào đi lối ra nào | Stand, lối mở, ghế có người | khu của từng ghế, phiếu đề xuất |

### Sự cố: `evac/incidents`

Cháy, vật rơi, đèn LED và đường đi vòng.

| File | Chức năng | Đầu vào | Đầu ra |
|---|---|---|---|
| [`evac/incidents/crossing.py`](../backend/evac/incidents/crossing.py) | Người khu này sang lối ra của khu khác khi các khu đã ghép: đi ngang hàng ghế liền nhau hoặc đi dọc hành lang | Place đã ghép, đoạn hành lang nối khu, lối bị đóng hoặc vùng bị chặn | Place đã đổi lối, ai phải đi vòng |
| [`evac/incidents/detour.py`](../backend/evac/incidents/detour.py) | Tìm đường khác khi một vùng sàn không đi qua được nữa, trên mạng điểm và đoạn | Place, vùng bị chặn | đường đang đi có bị cắt không, đường mới của một người |
| [`evac/incidents/exposure.py`](../backend/evac/incidents/exposure.py) | Tính ảnh hưởng của khói, khí độc và nhiệt bức xạ khi người dùng nhập số liệu cháy | Walkers, vùng cháy, số liệu từng mốc | tốc độ còn lại, liều tích lũy, số người bị ảnh hưởng, mức bức xạ cao nhất |
| [`evac/incidents/fire.py`](../backend/evac/incidents/fire.py) | Vùng cháy trên khán đài: từ giây đã chọn không ai đi qua được, người chưa ra phải tìm lối khác | vùng cháy trên mặt bằng, lúc bắt đầu chặn | ai phải đổi sang lối nào, và vùng bị chặn để vẽ |
| [`evac/incidents/incident.py`](../backend/evac/incidents/incident.py) | Vật rơi từ trên cao chặn một khoảng lối bậc, và đèn LED chỉ đường đi vòng | chỗ vật rơi, lúc rơi, hướng đèn | đoạn lối bậc bị chặn, đường đi vòng |
| [`evac/incidents/rerouting.py`](../backend/evac/incidents/rerouting.py) | Quy tắc tự đổi sang cửa ít đông hơn | vị trí người, hàng chờ ở từng cửa | người nào đổi sang cửa nào |
| [`evac/incidents/several.py`](../backend/evac/incidents/several.py) | Nhiều vùng cháy, nhiều chỗ vật rơi trong một lượt, mỗi chỗ một giờ | Place, các chỗ bị chặn kèm giờ | ai đổi đường, từng chỗ và từng chặng để vẽ và báo cáo |
| [`evac/incidents/signs.py`](../backend/evac/incidents/signs.py) | Chọn đường vòng sau khi vật rơi ở khu có cầu thang giữa hàng ghế hoặc trên cả tầng | mạng lối đi, chỗ và lúc vật rơi, có dùng LED hay không | đường mới của từng người, hướng từng đèn |

### Đọc kết quả: `evac/analysis`

Từ quỹ đạo ra chỗ ùn, camera và hình chiếu lại.

| File | Chức năng | Đầu vào | Đầu ra |
|---|---|---|---|
| [`evac/analysis/cameras.py`](../backend/evac/analysis/cameras.py) | Khán đài này cần bao nhiêu camera, đặt ở đâu, và số camera sẽ đếm được khi mô phỏng | mặt bằng, quỹ đạo | số camera, chỗ đặt, số đếm được theo thời gian |
| [`evac/analysis/hotspots.py`](../backend/evac/analysis/hotspots.py) | Tìm chỗ ùn của mặt bằng | quỹ đạo của các lượt | chỗ ùn, số người, thời gian ùn |
| [`evac/analysis/tier_view.py`](../backend/evac/analysis/tier_view.py) | Đổi tọa độ chung về từng khu theo chỗ đang đứng. Ở hành lang nối thì lấy khu gần nhất | Place đã ghép, quỹ đạo, mặt bằng từng khu | khung hình, chỗ ùn, vùng bị chặn và đèn từng khu |
| [`evac/analysis/viewer.py`](../backend/evac/analysis/viewer.py) | Phân tích quỹ đạo bằng PedPy và tạo một trang HTML tự chứa để xem | file quỹ đạo | số liệu của lượt và từng khung hình |

Thông số đi bộ, tỷ lệ nhóm và nguồn của từng số ở [`evac/thong_so/khan_dai.json`](../backend/evac/thong_so/khan_dai.json).

## Tài khoản: `backend/accounts`

| File | Chức năng | Đầu vào | Đầu ra |
|---|---|---|---|
| [`accounts/access.py`](../backend/accounts/access.py) | Nền chung của mọi nghiệp vụ: chỉ đọc và ghi dữ liệu trong đơn vị của người đang dùng, theo đúng vai trò | phiên database, người dùng, khu đang xem | đối tượng tìm được, hoặc lỗi 403, 404, 409, 422 bằng câu cho người dùng đọc |
| [`accounts/auth.py`](../backend/accounts/auth.py) | Tài khoản, đăng nhập, vai trò và nhật ký thao tác | email và mật khẩu, hoặc mã phiên | người dùng đang thao tác, hoặc lỗi 401, 403, 429 |
| [`accounts/routes.py`](../backend/accounts/routes.py) | Địa chỉ đăng nhập và tài khoản | yêu cầu HTTP kèm phiên đăng nhập | JSON |

## Mặt bằng: `backend/stands`

| File | Chức năng | Đầu vào | Đầu ra |
|---|---|---|---|
| [`stands/layout.py`](../backend/stands/layout.py) | Hình mặt bằng để web vẽ, phiếu đề xuất, chỗ đặt camera | mặt bằng, các lối đang mở | tọa độ và danh sách để vẽ |
| [`stands/routes.py`](../backend/stands/routes.py) | Địa chỉ sân, khu, bản vẽ, mặt bằng | yêu cầu HTTP kèm phiên đăng nhập | JSON |
| [`stands/service.py`](../backend/stands/service.py) | Nghiệp vụ mặt bằng: sân, khu khán đài, các phiên bản mặt bằng, và cả tầng gồm nhiều khu | mô tả mặt bằng hoặc mã khu | mặt bằng đang dùng, hình vẽ để hiện trên web, lượt kín ghế để chiếu ở trang cả tầng |
| [`stands/spec.py`](../backend/stands/spec.py) | Kiểm mô tả mặt bằng: nhập kích thước, đọc DXF, cầu thang giữa hàng ghế | mô tả mặt bằng hoặc file DXF | mô tả đã kiểm, mặt bằng dựng sẵn |

## Số người: `backend/audience`

| File | Chức năng | Đầu vào | Đầu ra |
|---|---|---|---|
| [`audience/crowds.py`](../backend/audience/crowds.py) | Nghiệp vụ chốt số người: tạo lần chốt từ file, từ sự kiện tại một thời điểm, hoặc kín ghế; chọn nguồn khi vé và camera lệch nhau | file vé, quét cổng, camera, sự kiện | lần chốt và danh sách khán giả đã lưu |
| [`audience/dataset.py`](../backend/audience/dataset.py) | Kho dữ liệu đầu vào: ghế của từng mặt bằng, vé, số camera và khán giả đã chốt | ghế, vé, số camera, khán giả đã kiểm | các dòng đã lưu, đọc lại đúng như lúc chốt |
| [`audience/feed.py`](../backend/audience/feed.py) | Nhận vé, quét cổng, camera và sự kiện ở ghế qua API trong lúc trận đấu diễn ra | vé, lượt quét, số camera, sự kiện gửi bằng khóa | các dòng đã lưu, số người hiện tại, dòng sai kèm lý do |
| [`audience/feed_routes.py`](../backend/audience/feed_routes.py) | API nhận dữ liệu trận đấu | yêu cầu HTTP kèm khóa hoặc phiên đăng nhập | JSON hoặc lỗi kèm câu báo |
| [`audience/headcount.py`](../backend/audience/headcount.py) | Đối chiếu vé với camera, tách người đi bộ và xe lăn. Vé ghi 0 xe thì khoang trống, chốt kín ghế thì đầy khoang | vé, quét cổng, camera, sự kiện ở ghế, số chỗ trong khoang | danh sách đã chốt, số xe có chỗ, người chờ nhân viên vì hết chỗ |
| [`audience/intake.py`](../backend/audience/intake.py) | Đợt nhận dữ liệu của một trận: mở đợt, cấp khóa, nhận dòng gửi tới, xem tình trạng | vé, sự kiện, camera kèm khóa | số dòng đã ghi, dòng sai kèm lý do |
| [`audience/intake_checks.py`](../backend/audience/intake_checks.py) | Kiểm giữa các dòng: hai vé một ghế, camera chồng giờ, ghép cặp | các dòng sạch | chỗ cần sửa, cặp đi cùng, dòng thời gian từng vé |
| [`audience/intake_results.py`](../backend/audience/intake_results.py) | Chốt số người từng khu, trả kết quả cho bên gửi | mã đợt | số người đã chốt, kịch bản, kết quả từng lượt |
| [`audience/intake_routes.py`](../backend/audience/intake_routes.py) | API đầu vào chuẩn | yêu cầu HTTP kèm khóa hoặc phiên đăng nhập | JSON hoặc lỗi kèm câu báo |
| [`audience/intake_rows.py`](../backend/audience/intake_rows.py) | Kiểm từng dòng, băm mã vé | một dòng thô, danh sách ghế và lối ra | dòng sạch hoặc các ô sai kèm lý do |
| [`audience/routes.py`](../backend/audience/routes.py) | Địa chỉ chốt số người | yêu cầu HTTP kèm phiên đăng nhập | JSON, CSV mẫu |

## Kịch bản: `backend/scenarios`

| File | Chức năng | Đầu vào | Đầu ra |
|---|---|---|---|
| [`scenarios/engine_input.py`](../backend/scenarios/engine_input.py) | Kiểm và đóng gói dữ liệu cho một khu, tính mã băm đầu vào | mặt bằng, khán giả đã chốt, số xe trong khoang, kịch bản | EngineInput có phiên bản, danh sách đi bộ, số xe và người chờ hỗ trợ |
| [`scenarios/live.py`](../backend/scenarios/live.py) | Nghiệp vụ lúc đang sơ tán: số người camera đếm được ở từng lối, và hướng của đèn chỉ dẫn | số đếm camera, chỗ vật rơi | số mới nhất, lệnh đèn chờ xác nhận |
| [`scenarios/routes.py`](../backend/scenarios/routes.py) | Địa chỉ kịch bản, camera trực tiếp, đèn | yêu cầu HTTP kèm phiên đăng nhập | JSON, CSV |
| [`scenarios/service.py`](../backend/scenarios/service.py) | Nghiệp vụ kịch bản: mặt bằng, khán giả, lối bị chặn và sự cố của một tình huống | thông tin người dùng đặt | kịch bản, danh sách khách kèm lối đề xuất, và gói dữ liệu đưa cho engine (engine_input.py) |
| [`scenarios/situation.py`](../backend/scenarios/situation.py) | Kiểm vùng cháy, nguồn và các mốc khói, khí độc, nhiệt, vật rơi, cửa mở một phần và thứ tự ra | sự cố, số liệu cháy nếu có, độ mở cửa, mức ưu tiên | tình huống cho lõi, thứ tự ra và số người chưa thoát do sự cố |

## Chạy mô phỏng: `backend/runs`

| File | Chức năng | Đầu vào | Đầu ra |
|---|---|---|---|
| [`runs/jobs.py`](../backend/runs/jobs.py) | Chạy một lượt mô phỏng trong tiến trình riêng, ghi tiến độ vào cơ sở dữ liệu | mã lượt đang giữ | file chuyển động và số liệu của lượt đó |
| [`runs/queue.py`](../backend/runs/queue.py) | Hàng đợi các lượt mô phỏng, nằm ngay trong database | các lượt trạng thái queued | lượt được giao cho tiến trình chạy, lượt mất thì trả lại hàng đợi |
| [`runs/request.py`](../backend/runs/request.py) | Kiểm yêu cầu chạy, tạo phương án và các lượt. Giữ mã lõi `CORE` | mặt bằng, cách đi, số lượt | phương án mới, chưa chạy |
| [`runs/routes.py`](../backend/runs/routes.py) | Địa chỉ xếp lượt, chạy lại, hủy, chạy cả tầng | yêu cầu HTTP kèm phiên đăng nhập | JSON |
| [`runs/service.py`](../backend/runs/service.py) | Nghiệp vụ chạy mô phỏng: xếp lượt vào hàng đợi, chạy lại lượt lỗi, chạy thêm cho đủ kết luận, hủy | kịch bản và cách đi | phương án cùng các lượt đang chờ |
| [`runs/tier.py`](../backend/runs/tier.py) | Ghép khu, xếp lượt chạy chung trên web vào hàng đợi, kiểm lại dữ liệu trước khi chạy và gộp kết quả | mặt bằng và khán giả từng khu, lối đóng, sự cố, số lượt | phương án cả tầng, số liệu từng khu và từng lối, file chiếu lại |

## Kết quả và duyệt: `backend/results`

| File | Chức năng | Đầu vào | Đầu ra |
|---|---|---|---|
| [`results/acceptance.py`](../backend/results/acceptance.py) | Từ nhiều lượt chạy ra một kết luận nghiệm thu, và cho biết đã chạy đủ lượt chưa | kết quả từng lượt, mốc thời gian | đạt, không đạt hoặc chưa đủ lượt, kèm số lượt cần thêm |
| [`results/approvals.py`](../backend/results/approvals.py) | Nghiệp vụ duyệt phiếu phân luồng: người soạn gửi, người khác duyệt hoặc trả lại kèm lý do | mã phương án và thao tác | phương án với trạng thái phiếu mới |
| [`results/export.py`](../backend/results/export.py) | Xuất kết quả từng lượt ra CSV để người khác tự tính lại kết luận | các lượt đã chạy, danh sách khách | nội dung file CSV |
| [`results/routes.py`](../backend/results/routes.py) | Địa chỉ kết quả, so sánh, duyệt phiếu | yêu cầu HTTP kèm phiên đăng nhập | JSON, CSV |
| [`results/service.py`](../backend/results/service.py) | Nghiệp vụ kết quả: đọc các lượt đã chạy thành thời gian, kết luận, bảng so sánh, phiếu hỗ trợ và bản ghi chuyển động | mã phương án hoặc mã lượt | số liệu để hiện lên web hoặc xuất CSV |
| [`results/summary.py`](../backend/results/summary.py) | Gộp các lượt thành số liệu và một kết luận | các lượt đã chạy | trung bình, từng nhóm, kết luận |
| [`results/tier_sheet.py`](../backend/results/tier_sheet.py) | Kết luận và phiếu cho nhân viên của cả khán đài: xét từng khu theo cùng tiêu chí với kịch bản một khu, khu kém nhất quyết định | các lượt đã chạy, mặt bằng, khán giả | kết luận, dòng phân luồng, dòng hỗ trợ |

## Agent: `backend/agent`

| File | Chức năng | Đầu vào | Đầu ra |
|---|---|---|---|
| [`agent/ask.py`](../backend/agent/ask.py) | Các hàm để agent tra số liệu và soạn kịch bản nháp | câu hỏi đã tách thành tham số | số liệu có nguồn, hoặc lý do chưa có |
| [`agent/language_model.py`](../backend/agent/language_model.py) | Nối tới mô hình ngôn ngữ, đổi nhà cung cấp bằng biến môi trường | lời dặn, các tin đã có, danh sách hàm | câu trả lời hoặc hàm mô hình muốn gọi |
| [`agent/routes.py`](../backend/agent/routes.py) | Địa chỉ để hỏi đáp bằng lời | câu hỏi kèm phiên đăng nhập | câu trả lời có nguồn, hoặc lý do chưa trả lời được |
| [`agent/spoken.py`](../backend/agent/spoken.py) | Soát câu trả lời của mô hình: số nào không có trong kết quả tra thì không cho qua | câu trả lời, kết quả tra | các chỗ sai |
| [`agent/talk.py`](../backend/agent/talk.py) | Trả lời câu hỏi bằng lời, số liệu chỉ lấy từ `ask.py` | câu hỏi và các câu hỏi đáp trước | câu trả lời, nguồn, cảnh báo, bản nháp nếu có |

## API: `backend/api`

| File | Chức năng | Đầu vào | Đầu ra |
|---|---|---|---|
| [`api/admin.py`](../backend/api/admin.py) | Lệnh tạo tài khoản quản trị đầu tiên, chạy trên máy chủ | email và mật khẩu gõ tay | tài khoản mới trong database |
| [`api/deps.py`](../backend/api/deps.py) | Kiểm phiên đăng nhập, mở nghiệp vụ cho đúng người | yêu cầu HTTP | đối tượng `Workflow` |
| [`api/main.py`](../backend/api/main.py) | Ghép địa chỉ các nghiệp vụ thành một web, chạy hàng đợi, đổi lỗi thành câu | các file `routes.py` | ứng dụng web |
| [`workflow.py`](../backend/workflow.py) | Cửa vào chung của các nghiệp vụ | người dùng, khu đang xem, lời gọi từ API | kết quả của nghiệp vụ tương ứng |

## Giao diện: `frontend/src`

| File | Chức năng | Đầu vào | Đầu ra |
|---|---|---|---|
| [`App.css`](../frontend/src/App.css) | Dàn trang, bảng, biểu mẫu và bản chiếu | thành phần trên trang, chiều rộng màn hình | bố cục từng trang |
| [`App.tsx`](../frontend/src/App.tsx) | Đăng nhập, chọn khu và chuyển trang | địa chỉ trang đang mở | trang tương ứng |
| [`index.css`](../frontend/src/index.css) | Đặt màu, kiểu chữ và cách hiện các ô điều khiển | phần tử trên trang | kiểu dùng chung cho toàn web |
| [`main.tsx`](../frontend/src/main.tsx) | Gắn ứng dụng vào trang HTML | thẻ root | giao diện |
| [`features/ask/Ask.tsx`](../frontend/src/features/ask/Ask.tsx) | Trang hỏi đáp bằng lời, chưa có khóa thì chỉ cách bật | người đang dùng | ô hỏi, các câu trả lời kèm nguồn |
| [`features/ask/talk.ts`](../frontend/src/features/ask/talk.ts) | Gửi câu hỏi kèm các câu hỏi đáp trước | câu hỏi, các câu đã hỏi | câu trả lời hoặc câu báo lỗi |
| [`features/audience/Audience.tsx`](../frontend/src/features/audience/Audience.tsx) | Trang chốt số người từ vé, cổng, camera, sự kiện ở ghế | các lần chốt đã có | lần chốt mới, danh sách dòng sai |
| [`features/flow/draft.ts`](../frontend/src/features/flow/draft.ts) | Phương án đang lập dở ở luồng chính, giữ lại khi chuyển trang | lựa chọn từng bước | bản nháp, tên kịch bản |
| [`features/flow/Flow.tsx`](../frontend/src/features/flow/Flow.tsx) | Luồng chính: chọn khu, tình huống, số người, chạy, xem kết quả | người dùng, bước đang mở | kịch bản đã chạy, hình người thoát ra |
| [`features/flow/launch.ts`](../frontend/src/features/flow/launch.ts) | Đưa bản nháp của luồng chính vào chạy | khu, bản nháp, số người | mã kịch bản, các lượt đã xếp |
| [`features/flow/Steps.tsx`](../frontend/src/features/flow/Steps.tsx) | Phần bên cạnh khán đài ở từng bước của luồng chính | dữ liệu của bước, bản nháp | lựa chọn mới |
| [`features/flow/WholeSteps.tsx`](../frontend/src/features/flow/WholeSteps.tsx) | Phần bên cạnh khán đài ở từng bước, khi chạy chung cả khán đài. Cùng thứ tự và cùng kiểu với luồng một khu | dữ liệu của luồng cả khán đài, bản nháp | lựa chọn mới của người dùng |
| [`features/audience/Arrived.tsx`](../frontend/src/features/audience/Arrived.tsx) | Dữ liệu của một trận đã tới những gì, xem trước khi chốt số người. Tự hỏi lại khi trận còn mở | đợt nhận, khu cần xem (trống là mọi khu), tên gọi của khu | bảng vé, cổng, camera theo khu và những dòng phải sửa |
| [`features/audience/Intakes.tsx`](../frontend/src/features/audience/Intakes.tsx) | Đợt nhận dữ liệu của một trận: hệ thống vé, máy quét cổng và camera tự gửi số qua API, không ai gõ số | các đợt đã mở, người dùng | đợt mới kèm khóa hiện một lần, lần chốt mới, đợt đã đóng |
| [`features/incidents/Fire.tsx`](../frontend/src/features/incidents/Fire.tsx) | Vùng cháy: ô chọn vùng, kết quả trước và sau khi cháy, hành vi từng nhóm người | vùng đang chọn, các phương án có và không có cháy | vùng mới, các bảng so sánh |
| [`features/incidents/Hazards.tsx`](../frontend/src/features/incidents/Hazards.tsx) | Danh sách các vùng cháy và chỗ vật rơi đã đặt, sửa ngay trên từng dòng | mặt bằng, các chỗ đã đặt | các chỗ sau khi sửa |
| [`features/incidents/Leds.tsx`](../frontend/src/features/incidents/Leds.tsx) | Vật rơi và đèn chỉ dẫn | phương án, sự cố, thời điểm đang chiếu | kết quả có và không có đèn, hướng đèn, ô nhập chỗ vật rơi |
| [`features/incidents/Smoke.tsx`](../frontend/src/features/incidents/Smoke.tsx) | Nhập nguồn và số liệu cháy theo thời gian, hiện kết quả cho một khu hoặc cả tầng | từng mốc khói, khí độc, nhiệt và kết quả các lượt | số liệu gửi đi, số người bị ảnh hưởng |
| [`features/incidents/Drawn.tsx`](../frontend/src/features/incidents/Drawn.tsx) | Dòng nói rõ phần nào của hình 3D là minh họa, bấm vào thì đọc đủ phần nào là số của mô phỏng | các chỗ đã xảy ra, giây đang chiếu | một dòng mở ra được |
| [`features/incidents/Duty.tsx`](../frontend/src/features/incidents/Duty.tsx) | Màn của người trực khi có vật rơi thật: chỉ chỗ, xem đèn sẽ đổi ra sao, xác nhận | khu đang trực, lượt mô phỏng làm nền | lệnh đổi hướng đèn đã được người trực xác nhận |
| [`features/results/Acceptance.tsx`](../frontend/src/features/results/Acceptance.tsx) | Kết luận của một kịch bản | các phương án đã chạy | đạt hay chưa, dùng phiếu nào, nút chạy thêm lượt khi thiếu |
| [`features/results/chosen.ts`](../frontend/src/features/results/chosen.ts) | Chọn cách đi để kết luận cho một kịch bản | các phương án đã chạy | phương án kèm lý do, chữ Đạt hay Không đạt |
| [`features/results/Compare.tsx`](../frontend/src/features/results/Compare.tsx) | Chiếu lại và so các phương án của một kịch bản trên 2D hoặc 3D | các phương án, mặt bằng, mốc, phương án lúc chưa cháy nếu có | hình chuyển động, chênh lệch từng cặp lượt cùng seed |
| [`features/results/Orders.tsx`](../frontend/src/features/results/Orders.tsx) | Thứ tự cho ra và kết quả theo từng khu vé | thứ tự đang chọn, các phương án | ô chọn thứ tự, bảng thời gian từng khu |
| [`features/results/Scenario.tsx`](../frontend/src/features/results/Scenario.tsx) | Trang một kịch bản: chọn cách đi, sửa phiếu, chạy, xem kết quả | dữ liệu kịch bản và các phương án | phương án mới, phần xem kết quả |
| [`features/results/sheet.ts`](../frontend/src/features/results/sheet.ts) | Tên các trạng thái của phiếu | mã trạng thái | chữ tiếng Việt |
| [`features/results/Sheets.tsx`](../frontend/src/features/results/Sheets.tsx) | Trang phiếu phân luồng và phiếu hỗ trợ của một phương án | phương án, mặt bằng | hai phiếu để in, nút gửi duyệt và duyệt |
| [`features/results/Twin.tsx`](../frontend/src/features/results/Twin.tsx) | Số liệu đi kèm bản chiếu | lượt đang chiếu, chỗ ùn, phương án camera, số đếm trực tiếp | các bảng số ở từng lối, chỗ ùn, camera, thử tình huống |
| [`features/runs/TierRuns.tsx`](../frontend/src/features/runs/TierRuns.tsx) | Tạo phương án chạy chung các khu và hiện kết quả | lối đóng, sự cố, tỷ lệ khán giả, số lượt, phương án đang xem | yêu cầu chạy, bảng từng khu, số ra từng lối và số người bị ảnh hưởng |
| [`features/runs/WholeTier.tsx`](../frontend/src/features/runs/WholeTier.tsx) | Trang Cả tầng, chọn chiếu các lượt riêng cùng lúc hoặc xem một lượt chạy chung | các khu, lượt kín ghế từng khu, phương án cả tầng | bản 3D, tiến độ, kết quả và chỗ ùn từng khu |
| [`features/scenarios/Scenarios.tsx`](../frontend/src/features/scenarios/Scenarios.tsx) | Trang danh sách kịch bản và ô tạo kịch bản mới | các kịch bản, các lần chốt số người | kịch bản mới, bảng so với mốc |
| [`features/stands/Import.tsx`](../frontend/src/features/stands/Import.tsx) | Trang nhập bản vẽ DXF | file DXF | bản nháp mặt bằng |
| [`features/stands/StandPage.tsx`](../frontend/src/features/stands/StandPage.tsx) | Trang mặt bằng của khu đang chọn | mặt bằng, nguồn, mốc | bản 2D và 3D, nút xác nhận mặt bằng |
| [`components/Guide.tsx`](../frontend/src/components/Guide.tsx) | Chỉ việc nên làm tiếp và tài khoản này làm được gì | người dùng, các kịch bản, các khu | một dòng chỉ dẫn kèm nút |
| [`components/Lazy3D.tsx`](../frontend/src/components/Lazy3D.tsx) | Tải Stand3D khi cần, vì thư viện 3D nặng | giống Stand3D | bản 3D hoặc dòng chờ |
| [`components/Player.tsx`](../frontend/src/components/Player.tsx) | Thanh phát lại dùng chung cho mọi bản chiếu | đồng hồ từ lib/player.ts và giây cuối | nút phát, tốc độ, thanh kéo thời gian |
| [`components/Stand3D.tsx`](../frontend/src/components/Stand3D.tsx) | Bản 3D của một khu | mặt bằng, vị trí từng người, camera, chỗ ùn, sự cố | khung 3D xoay được |
| [`components/StandMap.tsx`](../frontend/src/components/StandMap.tsx) | Mặt bằng 2D nhìn từ trên của một khu | mặt bằng, vị trí từng người, bản đồ nóng, phiếu | hình 2D, bấm cửa để đóng mở |
| [`components/Tier3D.tsx`](../frontend/src/components/Tier3D.tsx) | Bản 3D cả tầng | các khu kèm vị trí trên mặt bằng chung, khung hình của từng khu | khung 3D xoay được, nút góc nhìn từng khu |
| [`components/TimeBar.tsx`](../frontend/src/components/TimeBar.tsx) | Thanh thời gian thoát hết so với mốc | kết quả các lượt, mốc | một thanh ngang có vạch mốc |
| [`components/Icon.tsx`](../frontend/src/components/Icon.tsx) | Bộ biểu tượng nét mảnh dùng chung | tên hình | hình SVG lấy màu chữ xung quanh |
| [`components/Trouble.tsx`](../frontend/src/components/Trouble.tsx) | Hỏng cái gì và sửa thế nào, dùng chung cho mọi trang. Nhận: câu lỗi, cách tải lại; page: chưa có gì để hiện nên chiếm cả trang |  |  |
| [`lib/api.ts`](../frontend/src/lib/api.ts) | Gọi API, kiểu dữ liệu API trả về, và cách ghi các số thành chữ | đường dẫn, dữ liệu gửi | dữ liệu có kiểu, hoặc lỗi kèm câu báo |
| [`lib/hazard3d.ts`](../frontend/src/lib/hazard3d.ts) | Vẽ sự cố cho một khu và cả tầng | vùng bị chặn, đèn, thời điểm đang chiếu, độ cao mặt sàn | vùng cháy, vật rơi và mũi tên LED trên bản 3D |
| [`lib/hazards.ts`](../frontend/src/lib/hazards.ts) | Đặt, bỏ, vẽ nhiều vùng cháy và chỗ vật rơi | mặt bằng, các chỗ đã đặt, điểm bấm hoặc khung kéo | các chỗ sau khi bấm, tên từng chỗ |
| [`lib/heat.ts`](../frontend/src/lib/heat.ts) | Bản đồ nóng | các khung hình của một lượt, mặt bằng | số giây người đứng chờ ở từng ô |
| [`lib/Load.tsx`](../frontend/src/lib/Load.tsx) | Tải dữ liệu và gửi biểu mẫu, có dòng chờ và dòng lỗi | đường dẫn API hoặc hàm lưu | nội dung trang khi đã có dữ liệu |
| [`lib/motion.ts`](../frontend/src/lib/motion.ts) | Làm mượt chuyển động giữa hai khung hình | các khung hình, giây đang chiếu | vị trí từng người lúc đó |
| [`lib/pairs.ts`](../frontend/src/lib/pairs.ts) | So hai cách đi theo từng cặp lượt cùng seed | hai phương án | số giây chênh của từng cặp |
| [`lib/placing.ts`](../frontend/src/lib/placing.ts) | Bấm, kéo, bỏ, đặt lại, dùng chung ở mọi trang có hình khán đài | mặt bằng, các chỗ đã đặt, đang đặt loại nào | các hàm thao tác |
| [`lib/film.ts`](../frontend/src/lib/film.ts) | Quay video ngay trong trình duyệt từ khung 3D đang chiếu, ghi tên kịch bản, đồng hồ, số người còn lại, mã lượt lên hình | khung vẽ 3D, chữ ở từng lúc | file mp4 hoặc webm |
| [`lib/useFilm.ts`](../frontend/src/lib/useFilm.ts) | Quay một lượt từ đầu tới hết rồi tự lưu | đồng hồ phát lại, giây cuối, chữ trên hình | đang quay hay không, nút bật tắt |
| [`lib/player.ts`](../frontend/src/lib/player.ts) | Đồng hồ phát lại | giây cuối của lượt dài nhất | giây đang chiếu và các hàm điều khiển |
| [`lib/ready.ts`](../frontend/src/lib/ready.ts) | Xét kịch bản đã có kết quả chưa, lần chốt còn dùng được không | kịch bản, lần chốt | đúng hoặc sai |
| [`lib/roles.ts`](../frontend/src/lib/roles.ts) | Tên vai của người dùng | mã vai | tên để hiện, các vai được chọn |
| [`lib/scale.ts`](../frontend/src/lib/scale.ts) | Màu lối ra, thang thời gian, khu của một điểm, vùng vật rơi | mặt bằng, kết quả, tọa độ mét | màu, số, mã khu |
| [`lib/scene3d.ts`](../frontend/src/lib/scene3d.ts) | Dựng khán đài và người trong three.js, dùng chung cho bản một khu và cả tầng | mặt bằng và vị trí tính bằng mét | vật thể 3D |
| [`lib/roam3d.ts`](../frontend/src/lib/roam3d.ts) | Bay tự do trong hình 3D: đi bằng phím W A S D, nhìn bằng chuột. Chỉ đổi chỗ đứng nhìn, không đụng tới mô phỏng | máy quay, khung vẽ, cao độ mặt sàn | hàm vào, hàm thoát |
| [`lib/useLoad.ts`](../frontend/src/lib/useLoad.ts) | Tải dữ liệu của một đường dẫn và tự tải lại | đường dẫn, khoảng tải lại | dữ liệu, câu báo lỗi, hàm tải lại |
| [`lib/devices3d.ts`](../frontend/src/lib/devices3d.ts) | Thiết bị trên khán đài: camera đếm người ở miệng hầm, camera bao quát, đèn LED chỉ đường. Vị trí, hướng, vùng nhìn và trạng thái lấy từ mô phỏng; hình thân máy chỉ để nhận ra thiết bị | danh sách thiết bị, mặt sàn | vật thể 3D, hàm ghi số và hàm cho nó chuyển động |
| [`lib/effects3d.ts`](../frontend/src/lib/effects3d.ts) | Ngọn lửa, khói, mảnh vỡ cho hình 3D. Chỉ để nhìn cho ra sự việc: vùng bị chặn, giờ bắt đầu và bán kính khói lấy từ mô phỏng, còn dáng lửa, cột khói, hình từng mảnh vỡ là minh họa. Lửa không lan ra ngoài vùng đã chọn | các chỗ trên mặt sàn, mét | vật thể 3D, kèm hàm cho nó chuyển động |
| [`lib/labels3d.ts`](../frontend/src/lib/labels3d.ts) | Nhãn chữ nổi trong hình 3D, có thứ bậc: sự cố to và đậm nhất, lối ra và camera nhỏ hơn, chỗ nghẽn chỉ là số trong vòng tròn | chữ, màu, hạng | nhãn luôn giữ một cỡ trên màn hình; rê chuột vào nhãn thu gọn thì hiện đủ chữ |
| [`lib/people3d.ts`](../frontend/src/lib/people3d.ts) | Khán giả trong hình 3D: dáng ngồi, đứng, bước đi; áo tô theo trạng thái trong mô phỏng | vị trí, trạng thái, hướng đi của từng người | vật thể 3D. Dáng người, màu da, màu tóc là minh họa. Vị trí, trạng thái lấy từ mô phỏng |
| [`lib/pick3d.ts`](../frontend/src/lib/pick3d.ts) | Bấm vào khán đài 3D trúng lối ra nào, chỗ nào trên hàng ghế. Dùng chung cho bản một khu và cả khán đài | khán đài đã dựng, tia từ mắt qua con trỏ | tên lối ra, hoặc tọa độ mét trên mặt bằng của khu |
| [`lib/scenes.ts`](../frontend/src/lib/scenes.ts) | Sự cố đang ở giai đoạn nào tại giây đang chiếu. Không dính tới three.js, để trang mở nhanh khi chưa cần 3D | sự cố trong kết quả, giây đang chiếu | từng chỗ để vẽ, giai đoạn, mốc khói |
| [`lib/stand3d.ts`](../frontend/src/lib/stand3d.ts) | Dựng khán đài từ mặt bằng: bậc, lối bậc, ghế, tường và lan can hành lang, khung cửa lối ra, chỗ cho khán giả | mặt bằng tính bằng mét, độ dốc | vật thể 3D. Tường và lan can đặt đúng đường viền trên mặt bằng. Cột, dầm đỡ, kiểu ghế, màu bê tông là minh họa |
| [`lib/tween.ts`](../frontend/src/lib/tween.ts) | Chạy một chuyển động ngắn theo nhịp màn hình | mili giây, hàm vẽ ứng với phần đã đi từ 0 đến 1 | hàm dừng giữa chừng |
| [`lib/useFrames.ts`](../frontend/src/lib/useFrames.ts) | Các khung hình của một lượt. Không đổi được nên tải một lần, chỉ giữ vài lượt vì bản ghi nặng | mã lượt | khung hình, câu báo lỗi |
| [`lib/useWhole.ts`](../frontend/src/lib/useWhole.ts) | Dữ liệu và lựa chọn của luồng năm bước khi chạy chung cả khán đài | các khu, bản nháp, bước đang mở | số người đem chạy, phương án đã có, lượt đang chiếu, vị trí từng người ở từng khu |
| [`lib/whole.ts`](../frontend/src/lib/whole.ts) | Chạy chung cả khán đài: các khu nằm liền nhau, người khu này sang được lối của khu bên | các khu, bản nháp, các phương án đã chạy | tên lối có mã khu, câu tình huống, phương án trùng, kết luận từng khu |

## Các file khác của giao diện

| File | Chức năng |
|---|---|
| [`index.html`](../frontend/index.html) | Tạo chỗ gắn ứng dụng và nạp main.tsx |
| [`vite.config.ts`](../frontend/vite.config.ts) | Nạp React và chuyển yêu cầu API tới backend khi phát triển |
| [`scripts/positions-3d.mjs`](../frontend/scripts/positions-3d.mjs) | Dựng bản 3D rồi trả tọa độ ghế, người và lối ra cho measure_offset.py |
| [`scripts/ask.mjs`](../frontend/scripts/ask.mjs) | Dựng trang hỏi đáp với máy chủ giả cho test_ask_web.py |
| [`scripts/places.mjs`](../frontend/scripts/places.mjs) | Chạy thử việc đặt chỗ cháy, vật rơi cho test_places.py |

## Chạy nền và lưu dữ liệu

| File | Chức năng |
|---|---|
| [`worker.py`](../backend/worker.py) | Nhận lượt từ hàng đợi, giao cho tiến trình chạy và trả lại lượt dở khi dừng |
| [`db/__init__.py`](../backend/db/__init__.py) | Kết nối PostgreSQL hoặc SQLite, nâng cấp cấu trúc, gom các bảng để nơi khác gọi |
| [`db/base.py`](../backend/db/base.py) | Lớp nền của mọi bảng |
| [`db/tables/accounts.py`](../backend/db/tables/accounts.py) | Đơn vị, tài khoản, phiên đăng nhập, nhật ký |
| [`db/tables/stands.py`](../backend/db/tables/stands.py) | Sân, khu, bản mặt bằng, ghế |
| [`db/tables/audience.py`](../backend/db/tables/audience.py) | Số khán giả đã chốt, vé, cổng, camera |
| [`db/tables/scenarios.py`](../backend/db/tables/scenarios.py) | Kịch bản, số camera trực tiếp |
| [`db/tables/runs.py`](../backend/db/tables/runs.py) | Phương án, lượt chạy, tiến trình chạy, phiếu duyệt |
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
| [`0010_english_names.py`](../backend/db/migrations/versions/0010_english_names.py) | Đổi tên cột vé, sự kiện, camera và hạng ghế sang tiếng Anh, dữ liệu đã nhận đổi theo |

## Các lệnh trong `backend/scripts`

| File | Chức năng |
|---|---|
| [`calibrate.py`](../backend/scripts/calibrate.py) | Đo lưu lượng qua lối hẹp khi thay thông số đi bộ |
| [`carry.py`](../backend/scripts/carry.py) | Đóng gói lượt cả khán đài để chạy trên máy khác, nạp kết quả về sau khi đối chiếu mã lõi và đầu vào |
| [`check_restore.py`](../backend/scripts/check_restore.py) | So từng dòng của database gốc với bản khôi phục, báo chỗ lệch |
| [`five.py`](../backend/scripts/five.py) | Tạo năm kịch bản chọn lọc theo mặt bằng đang dùng và các bản biến đổi, xếp lượt chạy |
| [`five_wide.py`](../backend/scripts/five_wide.py) | Năm kịch bản chọn lọc cho cả khán đài và các bản biến đổi, xếp lượt chạy |
| [`film.py`](../backend/scripts/film.py) | Quay mp4 từ đúng một lượt đã chạy, cần ffmpeg |
| [`join_tier.py`](../backend/scripts/join_tier.py) | Ghép các khu thành một mặt bằng kín ghế, mở mọi lối, chưa chạy mô phỏng |
| [`library.py`](../backend/scripts/library.py) | Tạo kịch bản theo mức khán giả và lối đóng, xem tình trạng hoặc xếp lượt chạy |
| [`load_stand.py`](../backend/scripts/load_stand.py) | Đọc cấu hình, bản vẽ, khu vé và khoang xe lăn để nạp mặt bằng |
| [`make_dxf.py`](../backend/scripts/make_dxf.py) | Tạo bản vẽ DXF mẫu |
| [`match.py`](../backend/scripts/match.py) | Mở đợt nhận dữ liệu trận đấu, xem tình trạng, chốt số người, chạy và đóng đợt |
| [`may_khac/chay.py`](../backend/scripts/may_khac/chay.py) | Đi trong gói của carry.py: tự chọn số lượt theo RAM, tắt giữa chừng thì chạy tiếp, gom kết quả thành một file |
| [`measure_offset.py`](../backend/scripts/measure_offset.py) | Đo độ lệch giữa mặt bằng ghép, vị trí ban đầu trong mô phỏng và bản 3D |
| [`measure_stairs.py`](../backend/scripts/measure_stairs.py) | Tính tốc độ xuống cầu thang, chung và theo mật độ, từ quỹ đạo thực nghiệm HERMES |
| [`move_to_postgres.py`](../backend/scripts/move_to_postgres.py) | Chuyển dữ liệu từ SQLite sang PostgreSQL và so lại từng dòng |
| [`question.py`](../backend/scripts/question.py) | Hỏi đáp bằng lời trong cửa sổ lệnh, qua API đang mở |
| [`run_demo.py`](../backend/scripts/run_demo.py) | Chạy ba phương án trên khán đài mẫu và tạo trang xem lại |
| [`send_cameras.py`](../backend/scripts/send_cameras.py) | Giả lập camera gửi số người đã ra từng lối từ một lượt chạy |
| [`send_match.py`](../backend/scripts/send_match.py) | Gửi vé, quét cổng, camera và sự kiện ở ghế của trận giả lập theo giờ |
| [`send_tables.py`](../backend/scripts/send_tables.py) | Đọc bảng dữ liệu khách, đối chiếu ghế và gửi dữ liệu vào đợt nhận |
| [`twenty.py`](../backend/scripts/twenty.py) | Hỏi mô hình thật 20 câu có đáp án, in đúng bao nhiêu câu |
| [`validate.py`](../backend/scripts/validate.py) | Đối chiếu ca 300 người trên mặt bằng dựng gần đúng |
| [`validate_doors.py`](../backend/scripts/validate_doors.py) | Hai ca chia nhóm tuổi và đóng một cánh cửa, mặt bằng ca đóng cánh dựng theo hình trong tài liệu HERMES, chưa có mặt bằng sửa theo luận văn Thomas |
| [`validate_esprit.py`](../backend/scripts/validate_esprit.py) | So thời gian thí nghiệm 1 đến 4 với từng lần đo thực tế và kiểm số người còn lại |
| [`check_sprint.py`](../backend/scripts/check_sprint.py) | Một lệnh chấm từng mục của Sprint 2, 3, in đạt hay không đạt kèm số, không chạy lượt mô phỏng nào trên khán đài |
| [`sprint_rules.py`](../backend/scripts/sprint_rules.py) | Luật đạt hay không đạt của từng mục, ngưỡng đọc từ [`sprint_limits.json`](../backend/scripts/sprint_limits.json) |
| [`sprint_drill.py`](../backend/scripts/sprint_drill.py) | Diễn tập tắt API khi đang có lượt chạy và lượt chờ |
| [`sprint_tables.py`](../backend/scripts/sprint_tables.py) | Dựng bảng số trong tài liệu từ database và so với bảng đang có |
| [`demo.py`](../backend/scripts/demo.py) | Soạn sẵn một trận giả lập cho buổi demo cả khán đài: gửi vé, quét cổng, camera qua API rồi chạy bốn tình huống tới khi có kết luận |

## Bài thử trong `backend/tests`

[`conftest.py`](../backend/tests/conftest.py) đặt nơi lưu tạm trước khi các bài thử nạp phần kết nối database.

| File | Kiểm tra gì |
|---|---|
| [`test_acceptance.py`](../backend/tests/test_acceptance.py) | Số lượt cần chạy, kết luận, chỗ nghẽn lâu và camera |
| [`test_api.py`](../backend/tests/test_api.py) | Từ yêu cầu tới khung hình, quyền thao tác, duyệt phiếu và hủy lượt |
| [`test_ask.py`](../backend/tests/test_ask.py) | Số trả lời có khớp dữ liệu đã lưu, thiếu dữ liệu có báo rõ không |
| [`test_ask_20.py`](../backend/tests/test_ask_20.py) | Đối chiếu 20 câu trả lời với CSV và dữ liệu đã nạp |
| [`test_ask_web.py`](../backend/tests/test_ask_web.py) | Trang hỏi đáp trên web: chưa có khóa, có trả lời, có lỗi |
| [`test_check_sprint.py`](../backend/tests/test_check_sprint.py) | Bộ kiểm Sprint có bắt được dữ liệu cố ý làm sai không |
| [`test_companions.py`](../backend/tests/test_companions.py) | Hai người đi cùng chờ nhau, nhập khối, đủ hai người trong quỹ đạo và ra cùng lúc |
| [`test_crossing.py`](../backend/tests/test_crossing.py) | Đổi lối giữa các khu, hành lang nối, cặp đi cùng và xe lăn |
| [`test_dataset.py`](../backend/tests/test_dataset.py) | Từ file đầu vào qua các bảng tới gói dữ liệu đưa cho lõi |
| [`test_doors.py`](../backend/tests/test_doors.py) | Mặt bằng ca đóng cánh cửa đủ 300 người có đường ra, ca chia nhóm tuổi đúng số người từng nhóm |
| [`test_drawing.py`](../backend/tests/test_drawing.py) | Đọc DXF, phát hiện ghế chồng nhau hoặc bị chặn |
| [`test_english_names.py`](../backend/tests/test_english_names.py) | Đổi tên trường mà dữ liệu cũ vẫn đọc được, hạ cấp thì về như cũ |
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
| [`test_talk.py`](../backend/tests/test_talk.py) | Số bịa có bị chặn không, khóa Gemini có đi đúng chỗ không, hai kiểu nối gửi và đọc đúng dạng không |
| [`test_talk_20.py`](../backend/tests/test_talk_20.py) | 20 câu hỏi về KB-01 đến KB-05 có đáp án, thử được cả mô hình thật |
| [`test_stuck.py`](../backend/tests/test_stuck.py) | Vài người chèn nhau đứng yên, người bị ép qua mép tường, hàng ghế không nối sang khối bên |
| [`test_tier.py`](../backend/tests/test_tier.py) | Chọn các khu cùng sân, chiếu lượt riêng, xem camera và chỗ ùn |
| [`test_tier_run.py`](../backend/tests/test_tier_run.py) | Xếp lượt chung cả tầng, dùng vé từng khu, đặt sự cố, đổi lối và hủy lượt |
| [`test_tunnels.py`](../backend/tests/test_tunnels.py) | Hầm riêng từng lối bậc, tốc độ nhóm, cặp đi cùng và lách chỗ kẹt |
| [`test_tier_sheet.py`](../backend/tests/test_tier_sheet.py) | Kết luận, phiếu, gửi duyệt và chạy thêm lượt của cả khán đài |
| [`test_arrived.py`](../backend/tests/test_arrived.py) | Kỹ sư xem dữ liệu đã tới của đợt nhận, vai khác thì không |
| [`test_demo.py`](../backend/tests/test_demo.py) | Trận giả lập của demo gửi qua API được và chốt được số người |
| [`test_sprint_drill.py`](../backend/tests/test_sprint_drill.py) | Tắt API giữa chừng thì các lượt đã xếp vẫn xong, chỉ chạy trên GitHub |
| [`test_wheelchair.py`](../backend/tests/test_wheelchair.py) | Số chỗ, số xe có mặt, thứ tự xếp khoang và lối phẳng bị đóng |
| [`test_zones.py`](../backend/tests/test_zones.py) | Chia khu, chia tải giữa các cửa và loại lối đã đóng |

Các file `__init__.py` trong [`evac`](../backend/evac/__init__.py), [`api`](../backend/api/__init__.py), [`scripts`](../backend/scripts/__init__.py), [`tests`](../backend/tests/__init__.py) và trong từng thư mục nghiệp vụ để trống, chỉ đánh dấu gói Python.
