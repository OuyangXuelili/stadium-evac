# Kết quả kiểm chứng

Cập nhật 02/01/2027. Trung bình được tính từ số đã lưu của từng lượt, chưa làm tròn.

**Đang dùng:** lõi `355aa298137e`, mặt bằng 3.717 ghế (khu A 1.560, khu VIP 951, khu B 1.206), năm kịch bản KB-01 đến KB-05. Số để trích nằm ở phần [Kiểm chứng độc lập](#kiểm-chứng-độc-lập) và [mục 8](#8-năm-kịch-bản-trên-cả-khán-đài). Chỗ nào ghi "lõi cũ" hoặc "mặt bằng cũ" thì chỉ để đối chiếu, không trích làm kết quả.

## Tên kịch bản

Đánh số lại ngày 31/12/2026. Lượt chạy, video và tài liệu trước ngày này còn ghi mã cũ. Nội dung và kết quả không đổi.

| Tên mới | Mã cũ | Nội dung |
|---|---|---|
| KB-01 | KB-11 | Mở mọi lối |
| KB-02 | KB-12 | Chặn một lối |
| KB-03 | KB-08 | Có người dùng xe lăn |
| KB-04 | KB-13 | Có vật rơi |
| KB-05 | KB-14 | Có cháy |
| Thí nghiệm 1 đến 4 | KB-01 đến KB-04 | So với thí nghiệm ESPRIT arena |
| Không đánh số | KB-05, KB-06, KB-07, KB-10 | Chia nhóm tuổi, đóng một cánh cửa, ghép cả tầng, người cần đi kèm |

Các hình trong `docs/hinh` vẽ trước ngày này nên còn ghi mã cũ.

Phạm vi của Sprint 2 và 3 là năm kịch bản trên. Trong bảng giao việc, KB-10 (người cần đi kèm) và KB-14 (khu nào ra trước) ngoài phạm vi. Hai mã này là số của bảng giao việc, không phải mã cũ trong bảng đổi tên.

Các bảng trong khung `SPRINT` do lệnh `python -m scripts.check_sprint` dựng từ database và so lại từng chữ. Ngưỡng của từng mục chốt trước ở [`sprint_limits.json`](../backend/scripts/sprint_limits.json).

## 1. So với thực nghiệm

Thí nghiệm ở ESPRIT arena (Đức) có 300 người rời khán đài qua cầu thang rộng 1,2 m và cửa hầm rộng 2,4 m. Thí nghiệm này chạy hai lần: **TU21 mất 188 giây, TU25 mất 179 giây** ([HERMES, trang 12](http://ped.fz-juelich.de/experiments/2009.05.12_Duesseldorf_Messe_Hermes/docu/VersuchsdokumentationHERMES.pdf#page=15)).

Số đang dùng là bảng 10 lượt ở phần Kiểm chứng độc lập. Bảng ngay dưới đây chạy ngày 22/12 với **thông số cũ** (đi 1,2 m/s, trên bậc bằng một nửa), giữ lại để đối chiếu. Mỗi seed là một lượt, với tốc độ và lúc đứng dậy riêng của từng người:

| Seed | Mặt bằng cũ (giây) | Mặt bằng ESPRIT, thí nghiệm 1 (giây) | Thí nghiệm 1 so với TU21 | Thí nghiệm 1 so với TU25 |
|---|---|---|---|---|
| 1 | 186 | 194,8 | +4% | +9% |
| 2 | 188 | 195,8 | +4% | +9% |
| 3 | 188 | 193,5 | +3% | +8% |

Đây là số chạy lại chiều 22/12, sau khi sửa phần mềm cho chạy nhanh hơn. Trước đó mặt bằng ESPRIT ra 191,5, 192,2 và 192,5 giây.

- **Mặt bằng cũ** có 12 hàng, ghế chia đều hai bên cầu thang. So với ảnh chụp thí nghiệm thì bố trí này **không giống thực tế**.
- **Mặt bằng ESPRIT** dựng theo ảnh và Hình 6 của luận văn. Ngày 24/12 nhóm sửa khối ghế thành 19 × 14 và 10 × 4 theo bản vẽ HERMES. Từ nay chỉ dùng số của mặt bằng này.

Chạy lại trong thư mục `backend`:

    uv run python -m scripts.validate
    uv run python -m scripts.validate_esprit

Nhóm đã chỉnh bán kính người và khoảng cách với người phía trước cho khớp mốc 185 giây trong [luận văn Lund, trang 44](https://lup.lub.lu.se/student-papers/record/9159312/file/9159313.pdf#page=44). Mốc đó lấy từ chính thí nghiệm này, nên thí nghiệm 1 chỉ cho thấy mô hình lặp lại được một ca đã biết trước. Lệnh `validate` vẫn so với 185 giây, còn `validate_esprit` so với 188 và 179 giây.

### Kiểm chứng độc lập

Ngày 24/12 nhóm đổi mặt bằng và tốc độ. Bảng dưới là 40 lượt chạy lại ngày 31/12 bằng lõi `355aa298137e`, mỗi ca 10 lượt. Số giống lõi trước, `9843c9dc2b5f`, vì bốn ca này không có cặp đi cùng nên không gặp phần vừa sửa. Người đi 1,05 ± 0,23 m/s trên đường phẳng và 0,71 m/s khi xuống bậc, đều là số đo trên khán giả ở Canada ([Chin và cộng sự, trang 12](https://utoronto.scholaris.ca/bitstreams/ed80310d-0bfe-4a4e-a6a5-7a34ef143237/download#page=13), [SFPE Europe số 19, bảng 2](https://higherlogicdownload.s3.amazonaws.com/SFPE/93e7d31c-6432-4991-b440-97a413556197/UploadedImages/SFPE_Europe_Digital/Issue19/ANTHROPOMETRIC_DATA_AND_MOVE.pdf#page=4)). Không ai bị kẹt.

**Thí nghiệm 2, 3, 4 không còn là kiểm chứng độc lập**, vì nhóm đã xem kết quả ba ca này trước khi chọn bộ tốc độ. Muốn kiểm chứng độc lập thì phải tìm một thí nghiệm khác chưa dùng.

<!--DOICHIEU-->
| Kịch bản | Người | Đo thực tế (giây) | Mô hình, trung bình (giây) | Nhanh nhất đến chậm nhất | Số lượt | Mô hình so với thực tế | Trong 10% |
|---|---|---|---|---|---|---|---|
| Thí nghiệm 1 | 300 | 188 và 179 | 195,8 | 193,3 đến 198,8 | 10 | chậm hơn 4,2%, chậm hơn 9,4% | Đạt |
| Thí nghiệm 2 | 150 | 107 | 103,2 | 101,5 đến 105,5 | 10 | nhanh hơn 3,6% | Đạt |
| Thí nghiệm 3 | 100 | 79 | 75,2 | 74,0 đến 77,3 | 10 | nhanh hơn 4,8% | Đạt |
| Thí nghiệm 4 | 75 | 64 | 64,6 | 60,5 đến 67,3 | 10 | chậm hơn 0,9% | Đạt |
<!--/DOICHIEU-->

- **Thí nghiệm 1 đạt nhưng sát ngưỡng:** trung bình chậm hơn TU25 9,4%, ngưỡng là 10%. Riêng lượt chậm nhất đã chậm hơn TU25 11,0%.
- Thí nghiệm 2 và 3 ra nhanh hơn thực tế. Vậy khi khán đài vắng, mô hình có thể cho thời gian ngắn hơn thực tế.
- Người tham gia thí nghiệm trẻ và đi nhanh hơn, 1,55 m/s ([Burghardt, trang 42](https://elekpub.bib.uni-wuppertal.de/ubwhsmig/download/pdf/3553853#page=55)). Nhập đúng tốc độ đó thì thí nghiệm 2, 3, 4 nhanh hơn thực tế 13,9 đến 17,3%, không đạt (đo bằng lõi cũ, chưa chạy lại). Vậy tổng thời gian khớp được một phần là do các sai lệch bù cho nhau.

**Laptop của nhóm chạy lại đủ 40 lượt ngày 02/01/2027, cùng lõi và cùng seed.** Kết luận không đổi, nhưng thí nghiệm 1 sát ngưỡng hơn. Không trộn số của hai máy trong một bảng; các tài liệu khác trích bảng trên.

<!--SPRINT:nguoi-that-->
| Kịch bản | Đo thực tế (giây) | Mô hình, trung bình (giây) | Nhanh nhất đến chậm nhất | Số lượt | Mô hình so với thực tế | Trong 10% |
|---|---|---|---|---|---|---|
| Thí nghiệm 1 | 188 và 179 | 196,6 | 192,5 đến 199,5 | 10 | chậm hơn 4,6%, chậm hơn 9,8% | Đạt |
| Thí nghiệm 2 | 107 | 103,1 | 100,5 đến 105,3 | 10 | nhanh hơn 3,7% | Đạt |
| Thí nghiệm 3 | 79 | 74,8 | 73,3 đến 75,8 | 10 | nhanh hơn 5,3% | Đạt |
| Thí nghiệm 4 | 64 | 64,9 | 60,5 đến 67,3 | 10 | chậm hơn 1,4% | Đạt |
<!--/SPRINT-->

- Trên laptop, 6 trên 10 lượt của thí nghiệm 1 chậm hơn TU25 quá 10%, lượt chậm nhất chậm hơn 11,5%. So với TU21 thì không lượt nào quá 10%.
- Bảng trên laptop có file số từng lượt. Bảng của máy đám mây hiện chỉ còn số từng lượt của lần chạy ngày 30/12 bằng lõi trước, ra cùng trung bình.

![Mô phỏng so với thực tế, thí nghiệm 1 đến 4](hinh/so-voi-thuc-te.png)

Hình vẽ từ số của lõi cũ, khác bảng trên không quá 1 giây ở mỗi ca.

Phiên bản lõi mô phỏng: `355aa298137e`, 12 ký tự đầu của mã SHA-256 tính từ toàn bộ mã nguồn và thông số trong `backend/evac`. So với lõi `9843c9dc2b5f`, hai người đi cùng ở sát nhau thì đi thành một khối tới cửa ([`companions.py`](../backend/evac/movement/companions.py)), và hai ghế cách nhau quá 2 m không còn được xếp thành cặp ([`audience.py`](../backend/evac/audience.py)). Lõi `9843c9dc2b5f` khóa ngày 30/12. So với lõi `21f017193be7`, khi cả khán đài tự đi thì mỗi người so lối trái và lối phải trong hàng ghế rồi chọn lối nhanh hơn ([`choosing.py`](../backend/evac/movement/choosing.py)). Bốn ca trên không dùng phần này.

**Lõi cũ `21f017193be7`, kiểm ngày 29/12, giữ lại để biết đã sửa gì:**

- **Lõi này sửa hai lỗi.** Vài người chèn nhau ở miệng hàng ghế đứng yên mãi thì nay nhường từng người một. Người bị ép qua mép tường thì được giữ lại sát tường, trước đây JuPedSim dừng cả lượt. Ngoài ra, người ở khối ghế không nối sang khối bên thì xuống hầm của mình rồi đi hành lang.
- 40 lượt thí nghiệm 1 đến 4 chạy lại từ đầu bằng lõi này: 40 trên 40 lượt ra đúng thời gian của lõi trước, `e7485201e00f`. Bốn ca này không gặp hai lỗi vừa sửa, nên đây chỉ cho thấy bản sửa không làm hỏng chỗ khác, không phải bằng chứng mới.
- Không lượt nào còn người kẹt.
- Lượt từng còn 18 người kẹt (KB-02, chặn lối 3, tự đi, seed 7): đặt lại 18 người đúng thế đứng ở giây 990 rồi chạy tiếp, lõi `e7485201e00f` vẫn kẹt cả 18, lõi này ra hết. Chạy đủ 1.454 người bằng lõi này cũng không còn ai kẹt, ra hết ở giây 989,5. Mới thử trên một lượt này.
- Ca 300 người trên mặt bằng cũ (`scripts.validate`), 3 lượt: lệch từ nhanh hơn 1,5% đến chậm hơn 1,8% so với mốc 185 giây.
- 299 bài thử đạt, 1 bài bỏ qua vì chỉ chạy trên PostgreSQL.

**Chia nhóm tuổi và đóng một cánh cửa, lõi `355aa298137e`, chạy ngày 31/12 trên máy đám mây, mỗi ca 10 lượt.** Hai ca này không nằm trong năm kịch bản của khán đài Đông. Bốn ca mở và đóng cánh cửa cùng một khán đài, cùng một cửa hầm, chỉ khác chỗ người ngồi:

| Kịch bản | Người | Đo thực tế (giây) | Mô hình, trung bình (giây) | Nhanh nhất đến chậm nhất | Mô hình so với thực tế | Trong 10% | Lõi cũ `e7485201e00f` |
|---|---|---|---|---|---|---|---|
| Chia nhóm tuổi | 300 | không có | 210,1 | 204,0 đến 214,5 | chậm hơn thí nghiệm 1 7,3% | không so được | 206,9 |
| Có người ở hàng dưới, mở cả cửa (MU11) | 300 | 94 | 88,0 | 86,3 đến 90,8 | nhanh hơn 6,4% | Đạt | 87,7 |
| Có người ở hàng dưới, đóng một cánh (MU16) | 300 | 138 | 126,4 | 123,3 đến 127,8 | nhanh hơn 8,4% | Đạt, 9 lượt; 1 lượt còn 2 người kẹt | 126,4 |
| Không có người ở hàng dưới, mở cả cửa (MU21) | 300 | 113 | 105,0 | 102,5 đến 107,3 | nhanh hơn 7,1% | Đạt | 105,0 |
| Không có người ở hàng dưới, đóng một cánh (MU24) | 300 | 143 | 128,5 | 126,8 đến 129,8 | nhanh hơn 10,1% | **Không đạt**, 3 trên 10 lượt lệch quá 10% | 129,2 |

- **MU24 không đạt ngưỡng 10%.** Trên máy đám mây ca này nhanh hơn thực tế 10,1%.
- **Laptop chạy lại đủ 40 lượt ngày 02/01, cùng lõi và cùng seed,** ra 87,7; 126,4; 105,0 và 129,2 giây cho MU11, MU16, MU21, MU24, không ai kẹt. MU24 lệch 9,7%, nhưng có 6 trên 10 lượt lệch quá 10%, và trung bình được một lượt chậm bất thường 140,3 giây kéo lên. Bỏ lượt đó thì lệch 10,5%. Hai máy ra hai phía của ngưỡng nên nhóm giữ kết luận không đạt. Số của laptop trùng với lõi cũ ở cột cuối, vậy chênh lệch trong bảng là do máy, không phải do lõi mới.
- **MU16 seed 5 trên máy đám mây còn 2 người kẹt, là lỗi mô hình.** Hai người đi lẻ, ngược chiều trong cùng một hàng ghế, đứng đẩy qua lại tới khi chương trình dừng ở giây 153,75. Đây là lỗi hai người đẩy nhau ở mục 8, chưa sửa. Lượt này không tính vào trung bình.
- **Khi đóng một cánh cửa, thời gian tăng gần như thực tế, thấp hơn một chút:** có người ở hàng dưới thì tăng 44% (thực tế 47%), không có thì tăng 22% (thực tế 27%).
- **Cả bốn ca mở và đóng cánh cửa đều ra nhanh hơn thực tế.** Tin vào số này thì dễ tưởng là đủ thời gian, nên khi dùng phải cộng thêm phần dự phòng.
- Nhóm không chỉnh thông số nào cho vừa các ca này.
- **Bề rộng cửa có nguồn:** cửa hai cánh rộng 2,4 m, đóng một cánh thì còn 1,2 m ([Thomas, trang 21](https://asim.uni-wuppertal.de/fileadmin/bauing/asim/Thesen/Master_Thesis_Maike_Thomas.pdf#page=27) và [22](https://asim.uni-wuppertal.de/fileadmin/bauing/asim/Thesen/Master_Thesis_Maike_Thomas.pdf#page=28); [Burghardt, trang 59](https://elekpub.bib.uni-wuppertal.de/ubwhsmig/download/pdf/3553853#page=72) và [97](https://elekpub.bib.uni-wuppertal.de/ubwhsmig/download/pdf/3553853#page=110)). Hàng ghế sâu 0,8 m và lối bậc rộng 1,2 m cũng khớp Thomas, trang 21.
- **Chỗ ngồi vẫn là giả định và có chỗ khác tài liệu.** Bốn ca cùng ở khán đài dưới ([HERMES, trang 6](http://ped.fz-juelich.de/experiments/2009.05.12_Duesseldorf_Messe_Hermes/docu/VersuchsdokumentationHERMES.pdf#page=9) và [7](http://ped.fz-juelich.de/experiments/2009.05.12_Duesseldorf_Messe_Hermes/docu/VersuchsdokumentationHERMES.pdf#page=10)). Thomas ghi giữa lối bậc và cửa hầm có sáu hàng, mỗi hàng hai ghế. Mặt bằng của nhóm để lối bậc cách cửa hầm 0,3 m và không có các ghế này. Số trong bảng trên theo mặt bằng của nhóm, nên đây chưa phải kiểm chứng độc lập trọn vẹn. Kết quả trên mặt bằng đã sửa ở bảng dưới.
- **Thời gian thực tế có hai số.** HERMES ghi 94, 138, 113 và 143 giây, không nói đo từ lúc nào. Burghardt đo từ người đầu tới người cuối qua cửa hầm, ra 79, 127, 104 và 133 giây cho bốn lần thử có cùng mô tả ([trang 61](https://elekpub.bib.uni-wuppertal.de/ubwhsmig/download/pdf/3553853#page=74)). Ghép từng cặp như vậy là nhóm suy ra. Nhóm vẫn so với số của HERMES, không đổi mốc sau khi đã xem kết quả.

Chạy lại bảng này: `python -m scripts.validate_doors 10` trong thư mục `backend`.

**Chạy lại bốn ca trên mặt bằng sửa theo tài liệu, cùng lõi `355aa298137e`, ngày 02/01 trên máy đám mây, mỗi ca 20 lượt.** So với mặt bằng ở bảng trên có ba chỗ khác: cửa hầm rộng 2,6 m rồi thu về cửa 2,4 m; giữa lối bậc và cửa hầm có sáu hàng, mỗi hàng hai ghế, nên lối bậc cách cửa hầm 1,0 m; các hàng ngay trên cửa hầm có chín ghế giữa hai lối bậc. Hai chỗ đầu theo [Thomas, trang 21](https://asim.uni-wuppertal.de/fileadmin/bauing/asim/Thesen/Master_Thesis_Maike_Thomas.pdf#page=27), số chín ghế là suy ra từ bề rộng.

| Kịch bản | Đo thực tế (giây) | Mô hình, trung bình (giây) | Nhanh nhất đến chậm nhất | Mô hình so với thực tế | Trong 10% |
|---|---|---|---|---|---|
| Có người ở hàng dưới, mở cả cửa (MU11) | 94 | 87,80 | 84,50 đến 93,25 | nhanh hơn 6,6% | Đạt, 1 trên 20 lượt lệch quá 10% |
| Có người ở hàng dưới, đóng một cánh (MU16) | 138 | 125,25 | 122,50 đến 127,25 | nhanh hơn 9,2% | Đạt, 4 trên 20 lượt lệch quá 10% |
| Không có người ở hàng dưới, mở cả cửa (MU21) | 113 | 108,25 | 103,25 đến 113,75 | nhanh hơn 4,2% | Đạt |
| Không có người ở hàng dưới, đóng một cánh (MU24) | 143 | 127,48 | 124,50 đến 130,75 | nhanh hơn 10,9% | **Không đạt**, 15 trên 20 lượt lệch quá 10% |

- **MU24 vẫn không đạt, còn lệch nhiều hơn bảng trên.** Dựng lối bậc đúng tài liệu không làm bớt lệch, nên nguyên nhân chính không nằm ở chỗ này. MU16 đạt sát mức. Không lượt nào còn người kẹt.
- **Đóng một cánh thì thời gian tăng ít hơn thực tế:** tăng 43% khi có người ở hàng dưới (thực tế 47%), 18% khi không có (thực tế 27%). Nhóm nghi mô hình cho người qua cửa hẹp nhanh hơn thực tế, chưa đo riêng ở cửa để chắc. Muốn sửa phải chỉnh lõi, nhóm chưa làm.
- **Mặt bằng này vẫn chưa khớp hết:** phải rộng 16 đến 17 m mới đủ chỗ cho 300 người, còn Thomas ghi hai khối ghế rộng tổng cộng 10 m.
- **Mức kiểm tra:** mặt bằng chốt trước khi chạy lần này, nhưng trước đó đã thử vài cách dựng khác. Script dựng mặt bằng chưa có trong repo nên người ngoài chưa chạy lại được. Nhóm mới tính lại trung bình từ số từng lượt dưới đây.

<details><summary>Thời gian từng lượt, seed 1 đến 20 (giây)</summary>

- MU11: 87,25; 87,25; 86,50; 88,00; 91,75; 89,50; 90,50; 85,50; 85,50; 85,75; 87,00; 87,00; 87,00; 93,25; 86,25; 87,50; 84,50; 89,00; 90,25; 86,75
- MU16: 125,75; 126,00; 127,25; 123,75; 125,00; 124,75; 125,75; 127,00; 122,50; 124,50; 125,00; 125,50; 123,50; 127,00; 124,75; 127,00; 124,50; 123,25; 127,00; 125,25
- MU21: 113,75; 109,50; 106,75; 105,50; 107,75; 105,25; 108,25; 105,25; 105,50; 112,00; 103,25; 105,75; 111,75; 111,50; 109,50; 108,25; 109,75; 106,75; 109,50; 109,50
- MU24: 130,00; 129,00; 127,75; 125,75; 126,75; 128,00; 129,00; 126,50; 124,50; 127,25; 127,50; 127,00; 126,00; 130,75; 125,00; 128,25; 126,00; 129,25; 128,00; 127,25

</details>

Cách đọc các số này và giới hạn của chúng: xem [phương pháp luận](phuong-phap-luan.md#kết-quả-bước-2-và-3).

## 2. Tốc độ xuống cầu thang

Đo từ đường đi của từng người trong thí nghiệm [HERMES](https://doi.org/10.34735/ped.2009.5), trên 4 m giữa cầu thang, bỏ lúc đứng chờ:

| Lượt | Mật độ | Số người đo được | Tốc độ theo phương ngang (m/s) | Độ lệch chuẩn |
|---|---|---|---|---|
| TU14 | Rất thấp | 6 | 1,02 | 0,08 |
| TU13 | Thấp | 12 | 0,82 | 0,03 |
| TU12 | Vừa | 15 | 0,52 | 0,03 |
| TU11 | Cao | 21 | 0,61 | 0,05 |

Từ 24/12, mỗi nhóm khán giả có tốc độ lên bậc và xuống bậc riêng. Người lớn xuống bậc 0,71 m/s, **chậm hơn** mức 1,02 m/s đo được ở đây lúc vắng, vì khán giả Canada đi chậm hơn người tham gia HERMES.

Số của TU14 chỉ lấy từ 6 người, nên chỉ để tham khảo. Muốn đo lại thì tải gói đường đi dạng txt từ trang Jülich rồi chạy trong thư mục `backend`:

    uv run python -m scripts.measure_stairs <đường dẫn file zip> <file csv ghi ra>

### Tốc độ theo mật độ

Đo ngày 29/12 bằng [PedPy](https://pedpy.readthedocs.io) từ cùng bốn lượt trên: mỗi giây lấy mật độ và tốc độ trung bình trong ô rộng 1,2 m, dài 3 m ở giữa cầu thang. Chỉ tính từ lúc những người đứng sẵn trên bậc chờ hiệu lệnh đã ra khỏi ô. Còn 56 giây đo, số từng giây ở [toc-do-bac.csv](so-lieu/toc-do-bac.csv).

![Tốc độ xuống bậc theo mật độ](hinh/toc-do-bac.png)

| Mật độ (người/m²) | Số giây đo | Tốc độ trung bình theo phương ngang (m/s) | Độ lệch chuẩn | Lượt |
|---|---|---|---|---|
| dưới 0,5 | 6 | 0,80 | 0,24 | cả bốn |
| 0,5 đến 1,0 | 12 | 0,88 | 0,18 | cả bốn |
| 1,0 đến 1,5 | 12 | 0,74 | 0,13 | TU11, TU12, TU13 |
| 1,5 đến 2,0 | 18 | 0,61 | 0,09 | TU11, TU12, TU13 |
| 2,0 đến 2,5 | 8 | 0,54 | 0,07 | TU11, TU12 |

- Từ khoảng 0,6 người/m² trở lên, càng đông thì đi càng chậm: từ 0,88 còn 0,54 m/s.
- Dưới 0,5 người/m² chỉ có 6 giây đo, phần lớn là những người cuối của mỗi lượt, nên chưa kết luận được. Các giây liền nhau trong một lượt không độc lập với nhau.
- Mô hình không dùng trực tiếp bảng này. Mô hình đặt tốc độ tự do trên bậc là 0,71 m/s cho người lớn, còn khi đông thì người ta chậm lại do giữ khoảng cách với người phía trước. Chưa so đường mật độ và tốc độ của mô hình với bảng này.

## 3. Chặn một cửa

**Đây là khán đài tự dựng, không có số đo thực tế.** Kết quả chỉ dùng để thử phần mềm, không dùng làm số liệu cho sân ESPRIT.

Khán đài giả định có 480 ghế, kín chỗ: 10 hàng, 4 cầu thang rộng 1,2 m, 4 cửa rộng 1,2 m, hành lang sâu 5 m. Cửa 1 bị chặn. Hai cách đi dùng cùng bộ seed, nên lượt nào so được với lượt đó.

| Seed | Đi cửa gần nhất (giây) | Theo phiếu (giây) | Nhanh hơn (giây) | Mật độ cao nhất, cửa gần nhất (người/m²) | Mật độ cao nhất, theo phiếu (người/m²) |
|---|---|---|---|---|---|
| 1 | 129,25 | 113,50 | 15,75 | 5,40 | 3,80 |
| 2 | 133,75 | 118,00 | 15,75 | 5,30 | 3,75 |
| 3 | 131,00 | 119,25 | 11,75 | 5,00 | 3,35 |
| 4 | 131,00 | 117,25 | 13,75 | 5,15 | 3,05 |
| 5 | 132,75 | 115,75 | 17,00 | 5,40 | 3,50 |
| 6 | 132,00 | 114,75 | 17,25 | 5,40 | 3,65 |
| 7 | 130,75 | 114,00 | 16,75 | 5,40 | 3,55 |
| 8 | 130,00 | 116,75 | 13,25 | 4,80 | 3,15 |
| 9 | 128,00 | 115,50 | 12,50 | 5,00 | 3,15 |
| 10 | 130,75 | 114,00 | 16,75 | 5,40 | 3,05 |
| **Trung bình** | **130,9** | **115,9** | **15,1** | **5,2** | **3,4** |

Đi theo phiếu nhanh hơn ở cả 10 cặp, không lượt nào còn người kẹt. Mật độ đo trong ô 2 m x 2 m ngay trước cửa đông nhất, lấy trung bình 1 giây.

Phiếu đã dùng:

| Khu (cầu thang) | Nửa dưới | Nửa trên |
|---|---|---|
| 1 | Cửa 2 | Cửa 2 |
| 2 | Cửa 3 | Cửa 2 |
| 3 | Cửa 3 | Cửa 3 |
| 4 | Cửa 4 | Cửa 4 |

Kết quả này chỉ đúng cho khán đài giả định này, khi một cửa bị chặn và mọi người đều làm theo phiếu.

## 4. Thời gian chạy

Một lượt 2.000 người trên khán đài tự dựng mất khoảng 28 phút trên máy của nhóm, đo ngày 19/12.

Khu phía Nam khán đài Đông, 1.400 người, một lượt mất 37 phút khi máy đang chạy cả việc khác. Ước tính cho 20 lượt nằm ở [cấu hình máy](cau-hinh-may.md).

## 5. Chạy thử khán đài Đông, lõi cũ

Số đang dùng cho khán đài này ở [mục 8](#8-năm-kịch-bản-trên-cả-khán-đài).

**Lượt cũ ngày 22/12, thông số cũ, seed 1, mở cả 3 lối ra:** 1.400 người ra hết tới hành lang trong **443 giây (7,4 phút)**, không ai kẹt. Mốc của thiết kế là 8 phút.

**Chưa được kết luận là đạt**, vì:
- Mới có một lượt, cần ít nhất 10.
- Tốc độ đi và tốc độ trên cầu thang lúc đó còn là giả định, chưa chỉnh theo số đo thực tế.
- Mọi người đi cùng một nhóm tốc độ, chưa chia 6 nhóm.
- Mới có 1.400 người, chưa kín ghế.

## 6. Dữ liệu đặt lên bản 3D có lệch không

Đo ngày 24/12/2026 bằng [`scripts/measure_offset.py`](../backend/scripts/measure_offset.py). Gốc để so là tọa độ ghế và lối ra trên mặt bằng. Nhóm so gốc này với vị trí sau khi ghép ba khu, vị trí phần mô phỏng đặt người ở giây 0 và vị trí vẽ trên bản 3D. Bản 3D dùng đúng code chạy trên web lúc đo. **Bảng này đo trên mặt bằng cũ 3.621 ghế**, chưa đo lại trên mặt bằng 3.717 ghế.

| Khu | Ghế | Lối ra | Ghép tầng, engine, ghế và lối ra 3D | Người trên bản 3D |
|---|---|---|---|---|
| A | 1.454 | 3 | dưới 0,1 mm | lệch nhiều nhất 5 mm |
| VIP | 951 | 2 | dưới 0,1 mm | lệch nhiều nhất 5 mm |
| B | 1.216 | 2 | dưới 0,1 mm | lệch nhiều nhất 5 mm |

Lệch 5 mm là do vị trí gửi lên web được làm tròn tới xentimét. Bài thử `tests/test_offset.py` sẽ báo lỗi nếu có khu bị đặt sai chỗ.

Phép đo này chỉ cho biết bản 3D và phần mô phỏng khớp với mặt bằng đã nhập. Nó không cho biết mặt bằng đã nhập có khớp với sân ngoài đời hay không. Độ cao trên 3D chỉ để hiển thị.

## 7. Chưa kiểm chứng

- Bộ thông số hiện tại chưa được kiểm chứng độc lập, xem mục 1.
- Ca đóng một cánh cửa: bề rộng cửa đã có nguồn, số ghế mỗi hàng là giả định. Khoảng cách từ lối bậc tới cửa hầm ở bảng thứ hai theo tài liệu, ở bảng đầu thì không. Xem mục 1.
- Hai người đi cùng: từ lõi `355aa298137e` họ đi thành một khối nên gần như không tách, còn 1 trên 12.680 cặp ở 50 lượt, xem [mục 8](#8-năm-kịch-bản-trên-cả-khán-đài). Đây là giả định, chưa có số đo thực tế về cách các cặp đi với nhau lúc đông. Các ý thụt vào dưới đây là số của những lõi cũ, giữ lại để biết đã sửa gì.
  - Thử 550 người ở một lối bậc, 23 trên 39 cặp có lúc cách nhau quá 5 m.
  - Bản sửa ngày 24/12 (lõi `e8ad712dc46f`) giảm được nhưng chưa hết. Khi khu phía Nam khán đài Đông kín ghế, 71 trên 303 cặp ở 3 lượt vẫn có lúc cách nhau quá 5 m.
  - Xem lại hai lượt 400 người thì cả 4 lần tách quá 5 m đều ở miệng hầm hoặc trong hầm, vì người đi trước không chờ khi có người ngay sau lưng. Lõi `8cc6e75e035f` sửa chỗ này: người đi trước vẫn đi nhưng chậm lại và nép vào.
  - Sau khi sửa, cùng khu kín ghế có 101 cặp: seed 1 từ 25 cặp tách còn 0, seed 2 từ 26 còn 4. Thời gian thoát từ 483,5 thành 485,8 giây và từ 476,2 thành 484,8 giây. Mới có 2 lượt, chưa đủ để kết luận về mốc thời gian.
- Ở lõi cũ, khi chặn lối các cặp vẫn bị tách. Bảng dưới là số của lõi cũ, khu A trên mặt bằng cũ kín 1.454 ghế, 101 cặp, mỗi ca 1 lượt, seed 1. Hai ca này chưa đo lại trên lõi đang dùng. Bản sửa đầu ngày 26/12 (lõi `7134fbfa3fb2`) có lỗi: người đã ra lối bậc đứng đợi mãi, vài người đứng ngang nhau là nghẽn cả lối. Vì vậy nhóm không dùng số của lõi đó cho ca chặn lối. Lõi `e7485201e00f` chỉ cho đợi trên bậc nhiều nhất 30 giây, con số này là giả định.

| Ca | Trước khi sửa: cặp tách, giây ra hết | Lõi `7134fbfa3fb2` | Lõi `e7485201e00f` |
|---|---|---|---|
| Chặn lối 2, theo phiếu | 19, 609 | 7, 604 | 11, 602 |
| Chặn lối 3, tự chọn lối | 24, 927 | 25, 1.121 | 24, 916 |

Khi chặn lối 3, người đi trước thường ra tới lối bậc lúc người kia còn cách khoảng 1,5 đến 4,7 m. Dòng người kín chỗ nên người đi sau kẹt lại ở miệng hàng ghế. Kết quả đủ 10 lượt của lõi cũ nằm ở mục 9.

- **20 câu thử agent hỏi trên database thử 180 ghế, số trong đó do nhóm đặt sẵn.** Trả lời đúng cả 20 câu cho thấy agent đọc và nói lại đúng số trong database, không cho thấy số của cả khán đài 3.717 ghế là đúng.
- **Vé và quét cổng đã nạp thử là dữ liệu giả lập**, 1.452 vé trên một khán đài mẫu, không phải khách thật. Engine nhận đủ 484 người ở mỗi khối, khớp file nguồn. File cũ còn tên cột tiếng Việt nên phải đổi sang [tên cột engine nhận](data-flow-ky-thuat.md) trước khi nạp, nạp thẳng thì bị từ chối.
- Số người ra theo từng giây: nhóm chưa đếm từ video.
- Tốc độ trên bậc của người trẻ, trẻ em và người cần hỗ trợ: chưa có số đo, đang lấy bằng người lớn.
- Thời gian phản ứng 5 đến 70 giây, trung vị 26, lấy từ [Aucoin, 2019, bảng 4.1, trang 51](https://yorkspace.library.yorku.ca/server/api/core/bitstreams/6f2b1fa2-899a-4ec1-b03d-9989fca3bdb8/content#page=62). Số này đo lúc hết trận, không phải lúc sơ tán. Riêng các ca so với HERMES thì đặt bằng 0.
- Khoảng cách giữa các hàng ghế của khán đài ESPRIT.

## 8. Năm kịch bản trên cả khán đài

<!--SPRINT-LOI-->
50 lượt chạy ngày 31/12/2026 bằng lõi `355aa298137e`, mỗi kịch bản 10 lượt, seed 1 đến 10, trên hai máy. Một lượt nhỏ chạy trước để đối chiếu ra trùng số ở cả hai máy. Ba khu chạy chung, kín 3.717 ghế, khán giả tự chọn lối. Riêng KB-03 có 3.350 người, gồm 16 người dùng xe lăn, vì hai khoang xe lăn chiếm chỗ ghế. Vị trí hai khoang do nhóm đề xuất.

Thời gian tính tới lúc người cuối ra tới hành lang. Mốc của thiết kế là 480 giây với khu A và khu B. Khu VIP có mốc riêng 360 giây, tính tới hành lang ngoài, xem bảng thứ hai.

<!--SPRINT:tong-->
| Kịch bản | Tình huống | Lượt tính giờ | Trung bình (giây) | Nhanh nhất | Chậm nhất | Lượt quá 480 giây | Còn lại vì sự cố (người) | Lượt có người kẹt | Cặp bị tách |
|---|---|---|---|---|---|---|---|---|---|
| KB-01 | Mở mọi lối | 9 | 413,7 | 404,0 | 422,0 | 0 trên 9 | không có sự cố | 1 (83 người) | 0 trên 2.590 |
| KB-02 | Chặn lối 3 của khu A | 10 | 596,3 | 537,2 | 682,0 | 10 trên 10 | không có sự cố | 0 | 0 trên 2.590 |
| KB-03 | Có người dùng xe lăn | 10 | 422,3 | 400,5 | 505,8 | 1 trên 10 | không có sự cố | 0 | 0 trên 2.320 |
| KB-04 | Vật rơi ở khu A | 10 | 473,6 | 441,6 | 523,3 | 3 trên 10 | 15 đến 20 | 0 | 1 trên 2.590 |
| KB-05 | Cháy ở khu A | 9 | 496,4 | 475,1 | 537,1 | 6 trên 9 | 21 đến 29 | 1 (2 người) | 0 trên 2.590 |
<!--/SPRINT-->

Ở KB-04 và KB-05, sự cố xảy ra từ giây 60, ở hàng 10 đến 12 của lối bậc 2 khu A.

Hai lượt còn người kẹt (KB-01 seed 6 và KB-05 seed 8) không tính vào trung bình, nhanh nhất và chậm nhất. Ở KB-04 và KB-05, giờ người cuối ra không gồm những người còn lại vì sự cố.

**Từng khu, trung bình (nhanh nhất đến chậm nhất), giây:**

<!--SPRINT:khu-->
| Kịch bản | Khu A | Khu B | Khu VIP, tới chân cầu thang | Khu VIP, ước tính tới hành lang ngoài |
|---|---|---|---|---|
| KB-01 | 399,1 (390,4 đến 418,4) | 411,0 (396,0 đến 421,6) | 376,8 (350,4 đến 403,6) | 466,5 (443,3 đến 483,6) |
| KB-02 | 596,0 (537,2 đến 681,6) | 419,7 (402,4 đến 463,6) | 503,5 (422,0 đến 645,2) | 570,1 (506,7 đến 693,7) |
| KB-03 | 362,7 (336,0 đến 505,6) | 412,2 (400,0 đến 431,2) | 366,4 (341,6 đến 416,4) | 449,9 (425,9 đến 480,4) |
| KB-04 | 468,5 (431,2 đến 523,2) | 415,6 (400,4 đến 479,6) | 382,8 (356,8 đến 413,6) | 473,0 (444,4 đến 496,0) |
| KB-05 | 484,6 (443,2 đến 506,4) | 423,1 (400,4 đến 536,8) | 398,2 (357,2 đến 515,6) | 479,4 (455,8 đến 516,1) |
<!--/SPRINT-->

**Khu nào đi cửa nào, số người trung bình mỗi lượt.** Cộng ngang bằng số khán giả của khu. Cột cuối là người chưa ra khi lượt chạy dừng, gồm cả người kẹt và người còn lại vì sự cố. Bảng đọc lại từ file chiếu của từng lượt, mỗi lượt lệch nhiều nhất 2 người so với số lõi đếm ở cửa:

<!--SPRINT:cua-->
| Kịch bản | Khu ngồi | Khán giả | Cửa A-1 | Cửa A-2 | Cửa A-3 | Cửa A-xe-lan-1 | Cửa A-xe-lan-2 | Cửa B-1 | Cửa B-2 | Cửa VIP-1 | Cửa VIP-2 | Chưa ra |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| KB-01 | A | 1.560 | 391,7 | 508,0 | 506,1 | 0 | 0 | 0 | 0 | 0 | 154,2 | 0 |
| KB-01 | B | 1.206 | 0 | 0 | 0 | 0 | 0 | 522,4 | 531,3 | 152,3 | 0 | 0 |
| KB-01 | VIP | 951 | 0 | 0 | 4,3 | 0 | 0 | 2,7 | 0 | 461,5 | 474,2 | 8,3 |
| KB-02 | A | 1.560 | 408,5 | 721,7 | 0 | 0 | 0 | 0 | 0 | 0,1 | 429,7 | 0 |
| KB-02 | B | 1.206 | 0 | 0 | 0 | 0 | 0 | 530,3 | 536,0 | 139,7 | 0 | 0 |
| KB-02 | VIP | 951 | 0 | 0,4 | 0 | 0 | 0 | 5,8 | 0 | 531,6 | 413,2 | 0 |
| KB-03 | A | 1.193 | 279,6 | 394,1 | 423,0 | 10,0 | 6,0 | 0 | 0 | 0 | 80,3 | 0 |
| KB-03 | B | 1.206 | 0 | 0 | 0 | 0 | 0 | 519,6 | 525,5 | 160,9 | 0 | 0 |
| KB-03 | VIP | 951 | 0 | 0 | 13,5 | 0 | 0 | 4,1 | 0 | 441,1 | 492,3 | 0 |
| KB-04 | A | 1.560 | 484,9 | 310,9 | 596,6 | 0 | 0 | 0 | 0 | 0 | 150,5 | 17,1 |
| KB-04 | B | 1.206 | 0 | 0 | 0 | 0 | 0 | 521,2 | 530,3 | 154,4 | 0 | 0,1 |
| KB-04 | VIP | 951 | 0 | 0 | 5,0 | 0 | 0 | 2,7 | 0 | 471,7 | 471,5 | 0,1 |
| KB-05 | A | 1.560 | 456,7 | 310,0 | 618,2 | 0 | 0 | 0 | 0 | 0 | 150,8 | 24,3 |
| KB-05 | B | 1.206 | 0 | 0 | 0 | 0 | 0 | 521,2 | 530,4 | 154,3 | 0 | 0,1 |
| KB-05 | VIP | 951 | 0 | 0 | 4,5 | 0 | 0 | 2,7 | 0 | 473,1 | 470,4 | 0,3 |
<!--/SPRINT-->

- **Chưa kịch bản nào đạt cho cả khán đài**, vì khu VIP ước tính quá mốc 360 giây ở cả 50 lượt. Ước tính này lấy tốc độ riêng của từng người, chưa tính chỗ đông trên đoạn từ chân cầu thang tới hành lang ngoài.
- **KB-01:** khu A và khu B kịp mốc 480 giây ở cả 10 lượt.
- **KB-02:** kín ghế mà mất lối 3 của khu A thì khu A quá mốc ở cả 10 lượt. Khu B vẫn kịp.
- **KB-04 còn 15 đến 20 người chưa ra ở mỗi lượt, KB-05 còn 21 đến 29 người.** Ở giây 60 họ đang đứng đúng chỗ vật rơi hoặc chỗ cháy. Mô phỏng đưa họ ra khỏi lượt chạy và đếm là chưa ra, không mô phỏng việc cứu họ. Không ai khác bị cắt hết đường ở cả 20 lượt. Nhóm này đếm riêng với người kẹt. Riêng KB-05 seed 8 còn thêm 2 người kẹt do lỗi mô hình.
- Trong bảng cửa, 0,1 đến 0,3 người "chưa ra" của khu B và khu VIP ở KB-04 và KB-05 là sai số khi đọc file chiếu. Kết quả gốc của các lượt này ghi mọi người chưa ra đều ngồi ở khu A.
- **KB-01 seed 6, 83 người kẹt ở khu VIP, là lỗi mô hình.** Một cặp đi cùng dừng hẳn từ giây 83 ở góc lỗ cầu thang. Sau đó phía trước đã trống mà cặp này vẫn không đi, nên chặn những người phía sau. Lõi trước không kẹt ở seed này. Nhóm đã dựng lại được cảnh này trên một khán đài giả định: khối hai người to hơn một người nên bị tường giữ lại ở góc. Bản sửa chạy tốt trên khán đài giả định, chưa chạy trên khán đài này nên chưa dùng.
- **Lỗi hai người đẩy nhau trong hàng ghế vẫn còn từ lõi trước.** Hai người ngược chiều ép sát nhau và trôi dọc hàng ghế vài xăng-ti-mét mỗi giây. Quy tắc nhường đường ở [`passing.py`](../backend/evac/movement/passing.py) không nhận ra cảnh này. Lõi này có cảnh giống vậy ở KB-05 seed 8 (2 người chưa ra khi chương trình dừng) và KB-03 seed 3 (hai người ra trễ, kéo cả lượt lên 505,8 giây trong khi những người khác của khu A đã ra ở giây 341). Chưa rà các lượt còn lại. Lượt KB-03 seed 3 vẫn được tính vào bảng, không bỏ lượt nào cho đẹp số.
- **KB-01 seed 6 và KB-05 seed 8 đang chờ chạy lại trên máy khác bằng bản sửa.** Chưa có kết quả nên mục "không ai kẹt" của hai kịch bản này vẫn là không đạt.
- Các kịch bản này không có số đo thực tế để so, nên chưa biết lệch bao nhiêu phần trăm.
<!--/SPRINT-LOI-->

**So với lõi trước, `9843c9dc2b5f`** (50 lượt ngày 30/12, cùng seed 1 đến 10). Cặp tách là hai người đi cùng có lúc cách nhau quá 5 m khi cả hai còn trên khán đài. Mỗi lượt có 259 cặp, riêng KB-03 có 232 cặp. Mỗi lõi chỉ bỏ lượt có người kẹt của chính nó khi tính giờ.

| Kịch bản | Cặp tách trong 10 lượt, lõi trước | Lõi đang dùng | Cách nhau xa nhất (m), lõi trước | Lõi đang dùng | Người cuối ra, trung bình (giây), lõi trước | Lõi đang dùng | Số người kẹt, lõi trước | Lõi đang dùng |
|---|---|---|---|---|---|---|---|---|
| KB-01 | 40 | 0 | 25,7 | 2,0 | 413,1 | 413,7 | 2 | 83 |
| KB-02 | 98 | 0 | 25,1 | 2,0 | 651,5 | 596,3 | 0 | 0 |
| KB-03 | 94 | 0 | 27,2 | 1,9 | 407,6 | 422,3 | 2 | 0 |
| KB-04 | 63 | 1 | 29,7 | 27,9 | 462,9 | 473,6 | 0 | 0 |
| KB-05 | 56 | 0 | 29,7 | 3,5 | 490,9 | 496,4 | 0 | 2 |
| Cộng | 351 trên 12.680 | 1 trên 12.680 | | | | | 4 | 85 |

- **Hai người đi cùng không tách là do cách mô phỏng**, không phải phát hiện về hành vi: khi đã đứng dậy và ở sát nhau, họ được cho đi thành một khối tới cửa.
- Cặp duy nhất còn tách là người lớn và trẻ em ở khu A, KB-04 seed 4, từ giây 179, kéo dài 118 giây. Hai người chưa kịp nhập khối.
- Lõi trước đo từ phim 1,25 hình mỗi giây, lõi đang dùng đo từ đường đi 2,5 hình mỗi giây. Lõi trước có thể sót lần tách rất ngắn.
- Không nói được lõi này cho ra nhanh hơn: trong cùng một kịch bản có seed nhanh hơn, có seed chậm hơn.

Xem và chạy lại: `python -m scripts.five_wide` trong thư mục `backend`.

## 9. Số của lõi cũ và mặt bằng cũ, chỉ để đối chiếu

**Không trích các số trong mục này làm kết quả.** Các ca chạy từ đêm 26/12/2026 bằng lõi cũ `e7485201e00f`, seed 1 đến 10, trên mặt bằng cũ 3.621 ghế. Ca ghép cả tầng và ca người cần đi kèm không còn trong năm kịch bản đang dùng. Trừ ca ghi khác, khu A kín 1.454 ghế và chạy riêng. Thời gian tính tới lúc người cuối ra tới hành lang, mốc của thiết kế là 480 giây. Bảng chỉ ghi ca đã đủ 10 lượt. Lượt còn người kẹt được ghi riêng, không tính vào trung bình, nhanh nhất và chậm nhất.

<!--KQ-->
| Ca | Người | Lượt | Trung bình (giây) | Nhanh nhất | Chậm nhất | Lượt quá 480 giây | Lượt còn người kẹt | Cặp tách quá 5 m |
|---|---|---|---|---|---|---|---|---|
| Từng khu chạy riêng, khu VIP | 951 | 10 | 289,4 | 285,0 | 293,2 | 0 trên 10 | 0 | không đo |
| Từng khu chạy riêng, khu B | 1.216 | 10 | 488,6 | 474,5 | 506,2 | 9 trên 10 | 0 | không đo |
| Cả tầng cùng ra | 3.621 | 10 | 503,9 | 495,5 | 530,8 | 10 trên 10 | 0 | không đo |
| KB-03, xe lăn | 1.170 | 10 | 428,7 | 419,8 | 435,0 | 0 trên 10 | 0 | 0,7 trên 81 (0 đến 2) |
| 7 người cần đi kèm | 1.454 | 10 | 492,4 | 481,2 | 503,0 | 10 trên 10 | 0 | 2,3 trên 94 (0 đến 4) |
| 14 người cần đi kèm | 1.454 | 10 | 487,4 | 481,0 | 497,5 | 10 trên 10 | 0 | 2,7 trên 100 (1 đến 5) |
| 35 người cần đi kèm | 1.454 | 10 | 493,4 | 480,5 | 505,0 | 10 trên 10 | 0 | 2,1 trên 120 (0 đến 4) |
| KB-01, mở 3 lối, tự đi | 1.454 | 10 | 494,0 | 479,2 | 516,8 | 9 trên 10 | 0 | 1,9 trên 101 (0 đến 4) |
| KB-01, mở 3 lối, theo phiếu | 1.454 | 10 | 401,3 | 390,0 | 413,5 | 0 trên 10 | 0 | 5,1 trên 101 (3 đến 8) |
| KB-02, chặn lối 1, tự đi và theo phiếu | 1.454 | 10 | 584,3 | 574,8 | 591,5 | 10 trên 10 | 0 | 2,7 trên 101 (1 đến 5) |
| KB-02, chặn lối 2, tự đi | 1.454 | 10 | 660,1 | 649,2 | 672,5 | 10 trên 10 | 0 | 8,0 trên 101 (3 đến 12) |
| KB-02, chặn lối 2, theo phiếu | 1.454 | 10 | 618,9 | 591,8 | 690,5 | 10 trên 10 | 0 | 15,5 trên 101 (8 đến 20) |
| KB-02, chặn lối 3, tự đi | 1.454 | 10 | 962,2 | 913,5 | 1.012,8 | 9 trên 9 | 1 (18 người) | 24,5 trên 101 (17 đến 31) |
| KB-02, chặn lối 3, theo phiếu | 1.454 | 10 | 769,7 | 727,5 | 849,5 | 10 trên 10 | 0 | 17,4 trên 101 (13 đến 21) |
<!--/KQ-->

**Ghép cả tầng: từng khu chạy riêng so với cả tầng cùng ra** (cùng seed 1 đến 10, không có khoang xe lăn, không ai kẹt):

| Khu | Người | Chạy riêng, trung bình (giây) | Cả tầng cùng ra, trung bình (giây) | Nhanh nhất đến chậm nhất khi cùng ra | Mốc (giây) | Lượt quá mốc, riêng và chung |
|---|---|---|---|---|---|---|
| Khu A | 1.454 | 494,0 | 500,5 | 476,8 đến 530,4 | 480 | 9 và 9 trên 10 |
| Khu VIP | 951 | 289,4 | 288,2 | 280,0 đến 291,6 | 360 | 0 và 0 trên 10 |
| Khu B | 1.216 | 488,6 | 494,2 | 479,6 đến 506,8 | 480 | 9 và 9 trên 10 |

- **Ghép cả tầng: khu A và khu B quá mốc 480 giây ở 9 trên 10 lượt, chạy riêng hay chung đều vậy.** Khu VIP kịp mốc 360 giây ở cả 10 lượt. Khi cả tầng cùng ra, trung bình khu A lâu hơn 6,5 giây, khu B lâu hơn 5,6 giây. Nhưng chỉ 7 và 8 trên 10 lượt lâu hơn, nên chưa kết luận được là ra chung làm chậm. Không ai chuyển sang khu khác.
- **KB-03: cả 16 người dùng xe lăn ra được lối không bậc ở cả 10 lượt.** Người dùng xe lăn cuối cùng ra trung bình ở giây 109,0, chậm nhất 133,6. Cả khu 1.170 người ra hết trước mốc 480 giây ở mọi lượt. Khu này ít người hơn vì hai khoang xe lăn (10 và 6 xe) chiếm chỗ ghế. Vị trí hai khoang do nhóm đề xuất, sân hiện chưa có.
- **Ca người cần đi kèm chưa đạt tiêu chí "không ai tách khỏi người đi kèm".** Với 7, 14 và 35 người cần đi kèm, có 5, 4 và 6 trên 10 lượt xảy ra cảnh họ cách người đi cùng quá 5 m. Nhiều nhất là 3 người trong một lượt. Cả 30 lượt đều quá mốc 480 giây, trung bình 487 đến 493 giây, gần bằng KB-01 cùng số người (494 giây).
- **Ba mức người cần đi kèm ra gần bằng nhau, nhưng chưa nói được là nhóm này không ảnh hưởng tới thời gian.** Chưa có số đo tốc độ trên bậc của họ nên mô hình lấy bằng người lớn. Trên đường phẳng, họ đi theo người chậm hơn trong cặp.
- Các ca này không có số đo thực tế để so, nên chưa biết lệch bao nhiêu phần trăm.
- **KB-01: đi theo phiếu thì kịp mốc 480 giây ở cả 10 lượt, tự đi thì 9 trên 10 lượt quá mốc.** Phiếu nhanh hơn ở cả 10 cặp cùng seed, trung bình 92,7 giây.
- **KB-02: kín ghế mà mất một lối thì cả 50 lượt đều không kịp mốc 480 giây**, kể cả khi đi theo phiếu. Khi chặn lối 1, phiếu giống hệt cách tự đi nên chỉ chạy một cách.
- **KB-02, chặn lối 2: chưa nói được phiếu nhanh hơn.** Phiếu nhanh hơn ở 9 trên 10 cặp cùng seed, riêng seed 2 chậm hơn 41 giây (690,5 so với 649,2). Số cặp bị tách cũng nhiều hơn, 15,5 so với 8,0.
- **KB-02, chặn lối 3: phiếu nhanh hơn ở cả 9 cặp so được**, trung bình 195,1 giây. Seed 7 không so vì cách tự đi còn người kẹt.
- **Các cặp đi cùng vẫn bị tách, nhiều nhất khi chặn lối 3.** Bản sửa ngày 26/12 chỉ giảm được một phần, xem mục 7.
- **Chặn lối 3, tự đi, seed 7: còn 18 người kẹt** ở hàng ghế cạnh lối bậc 2, chương trình dừng ở giây 1.069. Đây là lỗi của mô hình, không phải do đông. Ba người chèn nhau ở miệng hàng ghế rộng 0,55 m rồi đứng yên mãi, kể cả khi lối bậc đã vắng. Nhóm đã sửa lỗi này ngày 29/12. Chạy lại đúng lượt đó thì mọi người ra hết ở giây 989,5. Mới thử lại một lượt. Bảng trên vẫn là số của lõi `e7485201e00f`, trước khi sửa.
