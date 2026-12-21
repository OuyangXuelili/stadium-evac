# Data flow

Cập nhật 21/12/2026, sau buổi mentor xem data flow. Trạng thái: **bản nháp chờ mentor duyệt**. Ô nét đứt trong hình là phần chưa làm.

![Data flow](hinh/data-flow.png)

Hình trên là bản cũ, chưa có bước 0 (chốt đầu vào) và bước 8 (nghiệm thu). Vẽ lại sau khi mentor chốt các mục ở phần 1 và 2.

Sơ đồ các thành phần của hệ thống nằm ở [so-do-khoi.md](so-do-khoi.md).

## 1. Chốt trước khi vẽ lại data flow

Mentor yêu cầu chốt mặt bằng trước data flow, và đối tượng là việc quan trọng nhất. Thứ tự:

| # | Cần chốt | Hiện trạng | Việc cần làm |
|---|---|---|---|
| 1 | Đối tượng trong kịch bản | Chưa có: một nhóm khán giả giống nhau | Phần 2 |
| 2 | Mặt bằng chung | Khán đài giả định dựng từ kích thước; chưa có khán đài thật | Chọn một khán đài cụ thể của một sân bên Đức, lấy bản vẽ hoặc số đo |
| 3 | Kịch bản nghiệm thu | Chưa có tên, tài liệu, đường link | Phần 3 |
| 4 | Hạ tầng | Mới biết cấu hình máy phát triển | Phần 4 |
| 5 | Giả lập camera và số đếm thật | Chưa có | Phần 5 |

Xong cả năm mục thì mới sửa data flow, rồi mới đẩy thành kiến trúc ([kien-truc.md](kien-truc.md)).

## 2. Đối tượng (quan trọng nhất)

Câu hỏi mentor cần trả lời: kịch bản có tổng bao nhiêu người, chia được thành mấy nhóm, mỗi nhóm bao nhiêu người.

Số liệu đầy đủ, kèm nguồn và mức độ đã kiểm, nằm ở [so-lieu.md](so-lieu.md). Dưới đây là bản tóm tắt.

Code hiện tại ([`simulate.py`](../backend/evac/simulate.py)) chỉ có **một nhóm**: tốc độ đi trung bình 1,2 m/s lệch 0,15, chia đôi trên cầu thang, thời gian phản ứng 5 đến 70 giây. Người lớn, trẻ nhỏ, người già, người đi cùng nhau đều chưa phân biệt. Tài liệu Weidmann (1993) cho tốc độ trung bình 1,34 m/s lệch 0,26, nên code đang chậm hơn khoảng 10% và ít phân tán hơn nhiều.

| Nhóm | Tỷ lệ trong khán đài Đức | Tốc độ mặt phẳng | Tốc độ cầu thang |
|---|---|---|---|
| Người lớn, 16 đến 64 tuổi | 95,0% số người từ 16 tuổi trở lên | 1,34 m/s (lệch 0,26); nam 1,41, nữ 1,27 | Khoảng 0,65 m/s (đi xuống 0,694, đi lên 0,610) |
| Người từ 65 tuổi | 5,0% | 70 tuổi khoảng 72% mức trung bình, 80 tuổi khoảng 50% (khoảng 0,96 và 0,67 m/s, tôi tính từ tỷ lệ) | Nhân hệ số cầu thang khoảng 0,49 |
| Trẻ nhỏ | **Chưa có số**: khảo sát không hỏi người dưới 14 tuổi | Khoảng 50% mức trung bình cho trẻ 5 tuổi (khoảng 0,67 m/s) | Chưa có |
| Người khó đi lại | Khoảng 5% dân số Đức có thẻ; xe lăn 0,3 đến 0,5% | Xe lăn khoảng 0,5 m/s | 0,11 đến 0,29 m/s (NIST, người ở nhà dưỡng lão, không đại diện cho khán giả) |

Nguồn: Weidmann 1993 (tốc độ), BEMA 2017 (tỷ lệ tuổi, 2.501 người trả lời, 17 sân Đức), NIST 2013. NIST mới đọc tóm tắt. Chi tiết và số bảng ở [so-lieu.md](so-lieu.md).

Trả lời các câu hỏi cần chốt:

- **Tổng số người A.** Ca nghiệm thu: 300 người (thí nghiệm có số đo thật, xem phần 3). Các lượt ít người hơn là 150, 100 và 75. Khán đài thật: do ban quản lý sân cho. ESPRIT arena có 51.500 chỗ ngồi có mái, tối đa 66.500 người khi có hòa nhạc. API hiện giới hạn 5.000 chỗ.
- **Tỷ lệ các nhóm.** Có hai bộ số, khác nguồn và khác cách đo. Bộ BEMA (bảng trên) là khán giả sân Đức nhưng không có trẻ em. Bộ thứ hai nằm trong bảng 5 của luận văn Lund, lấy từ một sân vận động ở Canada (Chin và cộng sự 2022): **77% người lớn, 12% người già, 11% trẻ em**, tốc độ trung bình 1,05; 0,92 và 1,15 m/s (độ lệch 0,23; 0,30; 0,23). Nhóm định làm theo luận văn Lund nên bảng 5 là mặc định tự nhiên; mentor quyết. Tôi mới đọc bảng này qua luận văn, chưa mở bài gốc của Chin.
- **Có nhóm đi cùng nhau không.** Có. 91,4% khán giả ở sân Đức đi cùng người khác, chỉ 8,6% đi một mình (BEMA). Ngoài đời, 55% đến 70% người đi bộ đi theo nhóm 2 đến 4 người, nhóm càng lớn đi càng chậm (Moussaïd 2010, đo ở phố mua sắm chứ không phải sân vận động). JuPedSim chưa có khái niệm nhóm, phải tự cài, ví dụ cả nhóm đi theo tốc độ của người chậm nhất.
- **Dữ liệu thật có phân biệt tuổi không.** Thí nghiệm ở ESPRIT arena dùng tình nguyện viên được trả tiền và không ghi tuổi trong tài liệu mô tả. Nên nghiệm thu chỉ có nhóm "người lớn". Các nhóm còn lại chạy theo số liệu trong bảng, ghi rõ là chưa nghiệm thu.

## 3. Kịch bản nghiệm thu

Mỗi kịch bản phải có đủ ba thứ: tên cụ thể, tài liệu mô tả, đường link.

Cả ba kịch bản dưới đây lấy từ thí nghiệm thật ở **ESPRIT arena, Düsseldorf, ngày 29 và 30/4/2009**, dự án HERMES. Tài liệu mô tả: [Versuchsdokumentation HERMES](http://ped.fz-juelich.de/experiments/2009.05.12_Duesseldorf_Messe_Hermes/docu/VersuchsdokumentationHERMES.pdf), dữ liệu quỹ đạo: [kho dữ liệu Jülich](https://ped.fz-juelich.de/da/), giấy phép CC BY 4.0 (ghi nguồn khi dùng).

| | Kịch bản 1: hiệu chỉnh (đã làm) | Kịch bản 2: nghiệm thu theo tải (đề xuất) | Kịch bản 3: chặn cửa (đề xuất) |
|---|---|---|---|
| Tên | Cầu thang tầng dưới, đủ chỗ: TU21 và TU25 | Cầu thang tầng dưới, ít người hơn: TU22, TU23, TU24 | Lối ra khán đài đóng một cánh cửa: MU11 so với MU16 |
| Dữ liệu | [stairslower](https://ped.fz-juelich.de/da/doku.php?id=stairslower) | [stairslower](https://ped.fz-juelich.de/da/doku.php?id=stairslower) | [mouthholelower](https://ped.fz-juelich.de/da/doku.php?id=mouthholelower) |
| Số người | 300 | 150, 100, 75 | 300 |
| Thời gian thật | 188 giây và 179 giây | 107, 79 và 64 giây | 94 giây (mở) và 138 giây (đóng một cánh), chậm hơn khoảng 47% |
| Cách dùng | Đã dùng để chỉnh thông số | Giữ nguyên thông số, chạy 150, 100, 75 người rồi so | Cần dựng hình học lối ra khán đài; tài liệu mô tả không ghi độ rộng |
| Độc lập với hiệu chỉnh | Không | Một phần: cùng hình học và cùng nhóm tình nguyện viên, khác tải | Có, nhưng cần dựng thêm hình học |

Lưu ý:

- Luận văn Lund (tr. 44) ghi 185 giây cho 300 người, tài liệu Jülich ghi 188 và 179 giây cho hai lượt. Hai nguồn khớp nhau; [validate.py](../backend/validate.py) dùng đúng 185 giây.
- Luận văn còn có số để nghiệm thu thêm ngoài thời gian thoát: lưu lượng ra khỏi cầu thang khoảng 2 người/giây, mật độ cầu thang khoảng 4 người/m², mật độ lối ra 4,5 (mở 1 cánh cửa) so với 3,5 người/m² (mở 2 cánh). Ca mở 1 so với 2 cánh cửa gần nhất với "chặn một cửa". Chi tiết ở [so-lieu.md](so-lieu.md), mục 9.2.
- Trang stairslower ghi bốn lượt ít người (57, 42, 28, 14) là "published" còn năm lượt 300, 150, 100, 75 là "data prepared", và tệp quỹ đạo chỉ nặng 658 KB. Có thể quỹ đạo của các lượt 300 người chưa công khai; cần tải tệp về kiểm tra trước khi hứa với mentor.
- Các lượt 150, 100 và 75 người trong thí nghiệm là xếp cách một, hai, ba ghế. Code đang chọn ngẫu nhiên ghế, nên cần đổi cách chọn cho giống mới so sánh công bằng.
- Hình học theo luận văn Lund (tr. 35): cầu thang rộng 1,2 m, lối ra khán đài rộng 2,4 m, lối đi giữa các hàng ghế rộng 0,6 m. Số bậc và độ dốc chưa có; luận án Burghardt (2013) có thể có. Code đang dùng lối đi hàng ghế 0,55 m, không phải 0,6 m.
- Tên sân và ngày giờ ở đây là sự thật của thí nghiệm công khai. Sân và khán đài mà mentor nói "đã có dữ liệu" có thể là sân khác; điền vào đây nếu vậy.

Các nguồn công khai dùng trong tài liệu này:

| Nguồn | Dùng cho | Link |
|---|---|---|
| Jülich, thí nghiệm HERMES, ESPRIT arena 2009 | Số đo thời gian thoát, quỹ đạo thật, nghiệm thu | [Tài liệu](http://ped.fz-juelich.de/experiments/2009.05.12_Duesseldorf_Messe_Hermes/docu/VersuchsdokumentationHERMES.pdf), [kho dữ liệu](https://ped.fz-juelich.de/da/) |
| Weidmann 1993 | Tốc độ đi bộ, theo tuổi, trên cầu thang | [PDF](https://www.asim.uni-wuppertal.de/fileadmin/bauing/asim/Datenbank/Data_from_literature/Fundamental_Diagrams/weidmann-1993_01.pdf) |
| BEMA, Đại học Münster, 2017 | Cơ cấu tuổi khán giả sân Đức | [PDF](https://www.uni-muenster.de/imperia/md/content/soziologie/bema/berichte/working_paper_bema_2017_3.pdf) |
| Moussaïd và cộng sự, PLoS ONE 2010 | Nhóm đi cùng nhau | [Bài báo](https://journals.plos.org/plosone/article?id=10.1371/journal.pone.0010047) |
| BayVStättV § 7 | Độ rộng lối thoát sân vận động | [Văn bản](https://www.gesetze-bayern.de/Content/Document/BayVStaettV-7) |
| Elsharkawi, luận văn Lund 2024 | 185 giây, hình học, mật độ và lưu lượng đo thật, bảng nhóm đối tượng | [PDF](https://lup.lub.lu.se/student-papers/record/9159312/file/9159313.pdf) |

## 4. Hạ tầng

Cấu hình máy đang dùng để phát triển và chạy thử:

| Thành phần | Cấu hình |
|---|---|
| CPU | Intel Core i5-11400H, 6 nhân, 12 luồng |
| RAM | 15,8 GB |
| GPU | NVIDIA GeForce RTX 3050 Laptop 4 GB, và Intel UHD Graphics |
| Hệ điều hành | Windows 10 Pro |

- JuPedSim chạy **bằng CPU**, không dùng GPU. Theo ghi chú phát hành bản 1.0 (đọc qua tìm kiếm, chưa mở bản gốc), một lượt chạy trên một luồng, nên thêm nhân CPU chỉ giúp chạy nhiều lượt cùng lúc. GPU chỉ có ích nếu sau này có phần xử lý hình ảnh.
- Một lượt 2.000 người mất khoảng 28 phút trên máy này. Hai phương án, mỗi phương án 10 lượt, mất khoảng 9 giờ công máy.
- Máy chạy nghiệm thu: dùng chính máy trên, vì kịch bản 200 đến 300 người nhỏ hơn nhiều so với ca 2.000 người đã đo. Thời gian chạy ca 200 đến 300 người chưa đo, đo bằng `validate.py`.
- Cấu hình tối thiểu để chạy khán đài thật: **chưa đo**, không có con số để điền. Chỉ biết thời gian tăng theo số người và số hàng ghế; mức dùng RAM chưa được đo.

## 5. Camera và đếm người

Mentor hỏi cần thiết bị gì để giả lập, đã có người thật và camera thật, và đề xuất dùng camera nào của khán đài để đếm người. Mục này **phải có input và output nghiệm thu**.

Cách đếm người ngoài thực tế: khán giả mua vé, qua cổng thì quét vé hoặc quét mặt, dữ liệu được lưu. Số đếm này là dữ liệu thật để đối chiếu với mô phỏng.

Hai điều đã tìm được (chi tiết ở [so-lieu.md](so-lieu.md), mục 6):

- Dự án HERMES, chính là nơi có các thí nghiệm ở phần 3, đặt mục tiêu nối mô phỏng với **hệ thống đếm người tự động** để biết tình trạng sơ tán, và có hãng đếm người Vitracom trong nhóm đối tác. Đã đọc tài liệu gốc.
- Ở Đức, **quét mặt tại cổng sân bóng có rủi ro pháp lý** (dữ liệu sinh trắc thuộc nhóm đặc biệt theo DSGVO). Mới đọc qua một văn phòng luật, chưa kiểm bản gốc, cần luật sư hoặc cán bộ bảo vệ dữ liệu xác nhận. Nên dùng số lượt quét vé qua cổng.

Đề xuất, cần mentor xác nhận:

| | Nội dung |
|---|---|
| Input nghiệm thu | Số người vào từng khu (từ vé), vị trí cổng và camera cần dùng |
| Output nghiệm thu | Số người qua từng cổng theo thời gian, đo từ camera hoặc cổng quét; so với số người qua từng cửa trong mô phỏng |
| Tiêu chí đạt | ? |
| Camera dùng | ? |

Lưu ý mâu thuẫn với tài liệu hiện có: [kien-truc.md](kien-truc.md) ghi **không làm** nhận diện người qua camera. Hướng đề xuất chỉ dùng số đếm qua cổng làm dữ liệu thật, hệ thống không tự nhận diện mặt. Cần mentor xác nhận cách hiểu này, rồi sửa lại một trong hai tài liệu.

"Giả lập cam" là việc riêng: nếu chưa có camera thật thì cần dựng nguồn số đếm giả (lấy từ chính mô phỏng) để thử đường đi dữ liệu. Chưa làm.

## 6. Đối chiếu với code

| Bước | Dữ liệu vào | Dữ liệu ra | Code |
|---|---|---|---|
| 0 | Mặt bằng, đối tượng, kịch bản, hạ tầng (phần 1 đến 4) | Bộ đầu vào đã chốt, có nguồn trích dẫn | Chưa làm, đang chờ mentor |
| 1 | Kích thước từng khán đài, hoặc file `.dxf` và tên layer | Vùng đi được, tọa độ ghế, cửa | [`stand.py`](../backend/evac/stand.py); phần đọc `.dxf` đang làm |
| 2 | Mặt bằng, cửa bị chặn, số khán giả | Phiếu: khu ghế nào đi cửa nào | [`zones.py`](../backend/evac/zones.py) |
| 3 | Chỗ cháy, tốc độ khói lan | Vùng khói theo thời gian, cửa phải đóng | Chưa làm |
| 4 | Mặt bằng, phiếu, vùng khói, các nhóm đối tượng, seed | Quỹ đạo từng người (`.sqlite`, file tạm) | [`simulate.py`](../backend/evac/simulate.py), chưa có khói, chưa có nhóm đối tượng |
| 5 | Quỹ đạo | Thời gian thoát, mật độ cao nhất, thời gian chờ | [`viewer.py`](../backend/evac/viewer.py); chưa có T95/T100 |
| 6 | Số liệu của 4 khán đài | Kết quả cả sân, bảng so các cửa bị chặn | Chưa làm |
| 7 | Số liệu các lượt, vị trí từng người | Bảng so sánh, bản đồ chỗ ùn, phiếu, `.csv` | [`Compare.tsx`](../frontend/src/Compare.tsx) |
| 8 | Số liệu mô phỏng, số đếm thật qua cổng, paper | Báo cáo nghiệm thu: lệch bao nhiêu so với thật | [`validate.py`](../backend/validate.py) mới so được một thí nghiệm |

Mỗi khán đài có cửa riêng nên được mô phỏng riêng, rồi gộp ở bước 6. Cách này không đúng khi các khán đài dùng chung hành lang. Nếu không có cháy thì bỏ qua bước 3.

| Nơi lưu | Nội dung | Chỗ lưu |
|---|---|---|
| Khán đài | Mặt bằng theo từng phiên bản | Cơ sở dữ liệu |
| Phương án | Đầu vào của phương án, kèm mặt bằng và phiếu | Cơ sở dữ liệu |
| Kết quả | Số liệu từng lượt; vị trí từng người | Cơ sở dữ liệu; file `.frames.json.gz` |

## 7. Phương pháp nghiệm thu

- **Nhiều seed.** Mỗi seed đổi tốc độ đi và thời gian phản ứng của từng người. Code đã chạy được 1 đến 20 lượt cho mỗi phương án, các phương án dùng chung bộ seed để so từng cặp; giao diện đang đặt sẵn 3 lượt, tài liệu khuyên 10 lượt. Cần mentor chốt số lượt tối thiểu cho nghiệm thu.
- **Chỉ số so sánh.** Thời gian thoát hết, thời gian một nửa đã ra, mật độ cao nhất trước cửa. Chưa có T95/T100 như trong tài liệu ban đầu, cần thêm.
- **Báo cáo.** Ghi trung bình, nhanh nhất, chậm nhất, số lượt bị kẹt. Lượt kẹt không tính vào trung bình. Không viết "đã chứng minh đúng" hay "an toàn".
- **Mức lệch cho phép.** Hiện đặt 10% so với thí nghiệm thật ([kien-truc.md](kien-truc.md)). Cần mentor xác nhận.
- **Trích dẫn.** Mọi con số tốc độ, thời gian phản ứng và số liệu thật phải có nguồn kèm link.

## 8. Chưa xong

- Chốt đối tượng, mặt bằng, kịch bản, hạ tầng, camera (phần 1 đến 5). Số liệu đã gom ở [so-lieu.md](so-lieu.md); còn thiếu tỷ lệ trẻ nhỏ, camera cụ thể và tiêu chí đạt.
- Nhóm đối tượng: trẻ nhỏ, người già, nhóm đi cùng nhau chưa có trong mô phỏng.
- Tham số đi bộ trong code (1,2 m/s, lệch 0,15) khác tài liệu (1,34 m/s, lệch 0,26). Đổi thì phải chạy lại `validate.py` và các con số trong [kiem-chung.md](kiem-chung.md).
- Chọn ghế khi có ít người: code chọn ngẫu nhiên, thí nghiệm thật xếp cách một, hai hoặc ba ghế.
- Dựng hình học lối ra khán đài (vomitory) để nghiệm thu ca chặn cửa; cần độ rộng từ luận án Burghardt.
- Đọc luận án Burghardt 2013 và bài NIST đầy đủ (xem [so-lieu.md](so-lieu.md), mục 8).
- Đọc bản vẽ `.dxf`, bản đồ chỗ ùn và xuất `.csv` đã chạy trên máy phát triển, chưa có trên nhánh `main`.
- Mới chạy từng khán đài. Phần gộp cả sân và so các cửa bị chặn chưa làm.
- Vùng khói chỉ là khói lan dần từ chỗ cháy, không tính lửa cháy lan. Mức đi chậm trong khói lấy theo [nghiên cứu của Đại học Lund](https://lup.lub.lu.se/record/4249321). Tốc độ khói lan do người dùng nhập.
- AI agent đổi câu hỏi thành tình huống ở bước 2. Số liệu vẫn lấy từ mô phỏng.
- T95/T100 chưa có trong phân tích.
- Gửi paper vào nhóm cho mentor.
