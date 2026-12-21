# Số liệu đầu vào và nguồn

Cập nhật 21/12/2026. Gom số liệu mentor yêu cầu, mỗi số có nguồn. Cột **Đã kiểm** ghi rõ tôi đã mở bản gốc hay mới đọc qua kết quả tìm kiếm. Số nào chưa kiểm thì không đưa vào code.

Quy ước: **Đã đọc** là đã mở bản gốc và đối chiếu số. **Chưa đọc** là chỉ thấy qua tìm kiếm hoặc trích dẫn gián tiếp.

## 1. Tốc độ đi bộ

Nguồn chính: Weidmann, *Transporttechnik der Fussgänger*, IVT Nr. 90, Zürich 1993, [bản PDF](https://www.asim.uni-wuppertal.de/fileadmin/bauing/asim/Datenbank/Data_from_literature/Fundamental_Diagrams/weidmann-1993_01.pdf). Đây là bài tổng hợp từ nhiều nghiên cứu khác, không phải số đo gốc. Số mục ghi theo đề mục của tài liệu.

| Đại lượng | Giá trị | Nguồn, mục | Đã kiểm |
|---|---|---|---|
| Tốc độ đi trung bình trên mặt phẳng | 1,34 m/s (52 số liệu, từ 0,97 đến 1,65) | Weidmann 3.1 | Đã đọc |
| Độ lệch chuẩn | 0,26 m/s, bằng 19,3% giá trị trung bình | Weidmann 3.3 | Đã đọc |
| Nam, nữ | 1,41 m/s và 1,27 m/s | Weidmann 3.22.1 | Đã đọc |
| Theo tuổi | Cao nhất khoảng 20 tuổi. 70 tuổi còn khoảng 72% mức trung bình, 80 tuổi còn khoảng 50% | Weidmann 3.22.2 | Đã đọc |
| Trẻ nhỏ | Weidmann chỉ nói người 80 tuổi đi bằng đứa trẻ 5 tuổi, tức khoảng 50% mức trung bình (khoảng 0,67 m/s, tôi tính từ số trên). Không có bảng riêng cho trẻ em | Weidmann 5.12.2 | Đã đọc |
| Cầu thang, tốc độ ngang trung bình | 0,652 m/s (58 số liệu). Đi lên 0,610, đi xuống 0,694 m/s. Thấp hơn mặt phẳng khoảng 51% | Weidmann 3.24.2 | Đã đọc |
| Xe lăn | Khoảng 0,5 m/s | Weidmann 2.53.1 | Đã đọc |
| Tỷ lệ người đi lại khó khăn | Khoảng 5% dân số Đức có thẻ người khó đi lại. Xe lăn 0,3 đến 0,5% | Weidmann 2.52 | Đã đọc |
| Mật độ làm mọi người dừng hẳn | Trên khoảng 5,4 người/m², cả mặt phẳng lẫn cầu thang | Weidmann 3.25, 5.12.5 | Đã đọc |
| Người già và người khó đi lại, đi xuống cầu thang | 0,11 đến 0,29 m/s, "tốc độ trung bình tổng thể" ở một tòa nhà dưỡng lão 6 tầng bên bờ đông nước Mỹ. Bản tóm tắt không nói đây là tốc độ dọc đường đi hay tốc độ theo phương đứng, cũng không nói số người | Kuligowski và cộng sự, Fire Safety Journal 2013, [trang NIST](https://www.nist.gov/publications/stair-evacuation-older-adults-and-people-mobility-impairments) | Chỉ đọc tóm tắt, **chưa đọc bài đầy đủ** |

So với code hiện tại ([`simulate.py`](../backend/evac/simulate.py)):

| Tham số | Code | Tài liệu | Nhận xét |
|---|---|---|---|
| Tốc độ trung bình | 1,2 m/s | 1,34 m/s | Code chậm hơn khoảng 10%. Đã hiệu chỉnh cùng các tham số khác theo thí nghiệm 185 giây, nên đổi riêng một số sẽ làm lệch kết quả |
| Độ lệch chuẩn | 0,15 m/s | 0,26 m/s | Code ít phân tán hơn nhiều |
| Hệ số cầu thang | 0,5 | khoảng 0,49 (0,652 so với 1,34) | Khớp |

Chưa tìm được bản gốc cho các số khác đã thấy qua trích dẫn: 1,1 m/s cho trẻ 6 đến 10 tuổi (Tregenza 1976, qua [Fujiyama](https://discovery-pp.ucl.ac.uk/145191/1/Fujiyama_WalkingSpeed.pdf)), 1,45 m/s cho trẻ em và 0,52 m/s cho người già trên cầu thang (một nguồn thứ cấp không rõ gốc). Hai số về trẻ em mâu thuẫn nhau, **không dùng**.

## 2. Cơ cấu khán giả

Nguồn: Ziesmann và cộng sự, *Daten aus der Kurve*, BEMA Working Paper 3, Đại học Münster, [bản PDF](https://www.uni-muenster.de/imperia/md/content/soziologie/bema/berichte/working_paper_bema_2017_3.pdf). Đã đọc bản gốc.

Khảo sát 2.622 người trực tiếp tại sân của 17 câu lạc bộ thuộc ba giải đầu Đức, từ tháng 10/2014 đến tháng 5/2015, mỗi sân một ngày thi đấu cuối tuần, chọn ngẫu nhiên theo tuyến đi. Chỉ hỏi người nói tiếng Đức từ 14 tuổi trở lên, không hỏi khu khách và khu VIP, không hỏi người làm việc ở sân.

| Nhóm tuổi | Số người | Tỷ lệ | Bảng |
|---|---|---|---|
| 16 đến 29 | 844 | 33,7% | 3 |
| 30 đến 49 | 1.003 | 40,1% | 3 |
| 50 đến 64 | 530 | 21,2% | 3 |
| 65 trở lên | 124 | 5,0% | 3 |

Tỷ lệ tính trên 2.501 người trả lời có tuổi. Có thêm 34 người từ 15 tuổi trở xuống (1,3% mẫu) nhưng không được xếp nhóm.

| Chỉ tiêu | Giá trị | Bảng |
|---|---|---|
| Nữ | 21,7% | 2 |
| Đi một mình, đi cùng người khác | 8,6% và 91,4% | 18 |
| Trong số đi cùng người khác, có đem theo trẻ vị thành niên | 29,4% (648 trên 2.207 người) | 19 |
| Tuổi trung bình | 38,7 tuổi (theo [trang tóm tắt của dự án](https://www.uni-muenster.de/Soziologie/admin/websites/fussballundgesellschaft/node/33.html)) | Không có trong bản PDF tôi đọc |

**Không trả lời được:** tỷ lệ trẻ dưới 14 tuổi trong khán đài, vì khảo sát không hỏi nhóm này. Con số 29,4% chỉ cho biết trẻ có mặt, không cho biết bao nhiêu. Cần số liệu bán vé theo độ tuổi từ ban quản lý sân, hoặc phải giả định có ghi rõ. Một bộ số thay thế, từ một sân vận động ở Canada, có trong luận văn Lund (mục 9.2, bảng 5).

## 3. Nhóm đi cùng nhau

Nguồn: Moussaïd và cộng sự, *The Walking Behaviour of Pedestrian Social Groups and Its Impact on Crowd Dynamics*, PLoS ONE 2010, [bài báo](https://journals.plos.org/plosone/article?id=10.1371/journal.pone.0010047). Đã đọc bản gốc (phần chữ; hình và Bảng 1 không có trong bản đọc được).

| Chỉ tiêu | Giá trị |
|---|---|
| Tỷ lệ người đi theo nhóm | 55% ở mật độ thấp (0,03 người/m²), 70% ở mật độ vừa (0,25 người/m²) |
| Kích thước nhóm phân tích | 2 đến 4 người (260 nhóm ở mật độ thấp, 1.093 nhóm ở mật độ vừa) |
| Tốc độ theo kích thước nhóm | Giảm tuyến tính: mật độ thấp y = −0,04x + 1,26, mật độ vừa y = −0,08x + 1,24 (x là số người trong nhóm). Suy ra nhóm 2 người đi khoảng 1,08 đến 1,18 m/s, nhóm 4 người khoảng 0,92 đến 1,10 m/s (tôi tính từ công thức) |
| Nơi, thời điểm đo | Phố thương mại ở Toulouse, Pháp, mùa xuân 2006 và 2007; không phải sân vận động |
| Số người được theo dõi | 1.098 và 3.461 |

Bài báo không cho tỷ lệ phần trăm từng cỡ nhóm trong phần chữ, chỉ có trong hình. Phố mua sắm không phải khán đài, nên tỷ lệ 55 đến 70% chỉ là tham khảo. Khán đài có tỷ lệ đi nhóm cao hơn: 91,4% khán giả Đức đi cùng người khác (mục 2), dù "đi cùng" chưa chắc là cùng một nhóm khi di chuyển.

## 4. Thí nghiệm có số đo thật ở sân Đức

Tất cả diễn ra ở ESPRIT arena, Düsseldorf, ngày 29 và 30/4/2009, trong dự án HERMES do Bộ Giáo dục và Nghiên cứu Đức tài trợ. Dữ liệu công khai theo giấy phép CC BY 4.0, yêu cầu ghi nguồn. Đã đọc [tài liệu mô tả thí nghiệm của Jülich](http://ped.fz-juelich.de/experiments/2009.05.12_Duesseldorf_Messe_Hermes/docu/VersuchsdokumentationHERMES.pdf) và các trang trong [kho dữ liệu](https://ped.fz-juelich.de/da/).

Sân: 51.500 chỗ ngồi có mái che, tối đa 66.500 người khi có hòa nhạc dùng cả sân cỏ.

Các bộ dữ liệu trong kho có liên quan đến khán đài (trang web có đủ quỹ đạo dạng TXT và HDF5, video 16 khung hình/giây):

| Trang | Nội dung | DOI |
|---|---|---|
| [stairslower](https://ped.fz-juelich.de/da/doku.php?id=stairslower) | Cầu thang khán đài, tầng dưới | 10.34735/ped.2009.5 |
| [stairsupper](https://ped.fz-juelich.de/da/doku.php?id=stairsupper) | Cầu thang khán đài, tầng trên | 10.34735/ped.2009.4 |
| [hermes_outside_stairs](https://ped.fz-juelich.de/da/doku.php?id=hermes_outside_stairs) | Cầu thang ngoài khán đài | 10.34735/ped.2009.1 |
| [mouthholelower](https://ped.fz-juelich.de/da/doku.php?id=mouthholelower) | Lối ra khán đài (vomitory), tầng dưới | 10.34735/ped.2009.3 |
| [mouthholeupper](https://ped.fz-juelich.de/da/doku.php?id=mouthholeupper) | Lối ra khán đài, tầng trên | 10.34735/ped.2009.2 |

Số liệu từ tài liệu mô tả. Thời gian là thời gian cả nhóm rời hết.

**Cầu thang tầng dưới (thí nghiệm TU):**

| Lượt | Số người | Thời gian | Ghi chú |
|---|---|---|---|
| TU21 | 300 (đủ chỗ) | 3:08 (188 giây) | |
| TU25 | 300 | 2:59 (179 giây) | Lặp lại TU21 |
| TU22 | 150 (cách một ghế) | 1:47 (107 giây) | |
| TU23 | 100 | 1:19 (79 giây) | |
| TU24 | 75 | 1:04 (64 giây) | |

Hai lượt đủ 300 người cho 188 và 179 giây. [validate.py](../backend/validate.py) dùng 185 giây theo luận văn Lund (trang 44), nằm giữa hai số này, nên hai nguồn khớp nhau. Xem mục 9.

**Lối ra khán đài, đóng một cánh cửa (thí nghiệm MU, 300 người):**

| Lượt | Điều kiện | Thời gian |
|---|---|---|
| MU11 | Đủ chỗ, cửa mở | 1:34 (94 giây) |
| MU16 | Đủ chỗ, đóng cánh cửa trái | 2:18 (138 giây), chậm hơn khoảng 47% |
| MU24 | Đóng cánh cửa trái, không có ghế dưới | 2:23 |
| MU21 | Đủ chỗ, cửa mở, không có ghế dưới (đối chứng của MU24) | 1:53 (113 giây) |

Đây là số đo thật gần nhất với ca **chặn cửa**. Nhưng hình học lối ra khán đài (vomitory) khác với mặt bằng hiện tại của code, và tài liệu mô tả không ghi độ rộng, nên chưa dùng ngay được.

Độ rộng cầu thang (1,2 m), lối ra (2,4 m) và lối đi giữa hàng ghế (0,6 m) có trong luận văn Lund, xem mục 9. **Chưa tìm được:** số bậc, độ dốc, độ tuổi và thành phần người tham gia. Tài liệu chỉ nói người tham gia là tình nguyện viên được trả tiền, mặc áo phông chia màu. Bản luận án tiến sĩ của Burghardt (Wuppertal 2013) có thể có, nhưng tệp quá lớn nên tôi chưa đọc được.

## 5. Quy định về lối thoát ở Đức

Nguồn: Quy chuẩn nơi tụ họp đông người của bang Bayern ([§ 7](https://www.gesetze-bayern.de/Content/Document/BayVStaettV-7), áp dụng từ 01/09/2018) và Quy chuẩn mẫu của liên bang (Muster-VStättV § 7). Đã đọc, hai văn bản cùng quy tắc.

| Quy tắc | Giá trị |
|---|---|
| Bề rộng thông thủy tối thiểu của mọi đoạn lối thoát | 1,20 m |
| Sân vận động và nơi tụ họp ngoài trời | 1,20 m cho mỗi 600 người |
| Nơi tụ họp khác | 1,20 m cho mỗi 200 người |
| Bậc chia | Bayern: chỉ theo bước 0,60 m. Mẫu liên bang: cho phép giá trị trung gian |
| Khoảng cách từ chỗ ngồi đến lối ra gần nhất | Tối đa 30 m theo đường đi (Bayern, § 7 khoản 1) |
| Thời gian sơ tán yêu cầu | **Không có** trong điều này |

Dùng để tính sơ bộ: sân 30.000 chỗ cần lối thoát tổng rộng ít nhất 30.000 ÷ 600 × 1,20 = 60 m. Con số này tôi tính, quy chuẩn không nêu.

Chưa đọc: § 8 về cầu thang (độ rộng, độ dốc bậc ở khán đài), có tại [gesetze-bayern.de](https://www.gesetze-bayern.de/Content/Document/BayVStaettV-8).

## 6. Đếm người và camera

| Nội dung | Kết quả | Đã kiểm |
|---|---|---|
| Dự án HERMES | Mục tiêu là trợ lý sơ tán, mô phỏng nối với **hệ thống đếm người tự động** để biết tình trạng sơ tán. Có Vitracom AG (hãng đếm người) trong nhóm đối tác | Đã đọc, tài liệu HERMES mục 1 |
| Nhận diện mặt ở sân bóng Đức | Một văn phòng luật nhận định: không có luật riêng thì dùng nhận diện mặt ở sân là bất hợp pháp. Dữ liệu sinh trắc thuộc nhóm dữ liệu đặc biệt (Điều 9 DSGVO). CLB Karlsruhe dừng thử nghiệm sau khi cổ động viên phản đối | **Chưa đọc bản gốc**, chỉ qua tìm kiếm ([dr-datenschutz.de](https://www.dr-datenschutz.de/du-kommst-hier-nicht-rein-gesichtserkennung-im-fussball-stadion-rechtswidrig/)). Cần luật sư hoặc cán bộ bảo vệ dữ liệu xác nhận |
| Vé cá nhân hóa, đếm người bằng camera ở sân Bundesliga | Không tìm được nguồn đáng tin | Chưa có |

Hệ quả cho ghi chú "quét mặt" của mentor: nếu đối chiếu số đếm thật ở sân Đức thì nên dùng **số lượt quét vé qua cổng**, không dùng nhận diện mặt. Đây là ý kiến của tôi, cần mentor xác nhận.

## 7. Hạ tầng

| Nội dung | Giá trị | Đã kiểm |
|---|---|---|
| Máy phát triển | Intel Core i5-11400H (6 nhân, 12 luồng), 15,8 GB RAM, RTX 3050 Laptop 4 GB, Windows 10 Pro | Đã đo trên máy |
| Thời gian một lượt 2.000 người | Khoảng 28 phút | Số trong [kien-truc.md](kien-truc.md), chưa chạy lại |
| JuPedSim dùng GPU không | Không. Từ bản 1.0 chạy một luồng, phần nặng viết bằng C++ | **Chưa đọc bản gốc**, qua tìm kiếm ghi chú phát hành trên Zenodo. Thêm nhân CPU không làm một lượt nhanh hơn, chỉ chạy được nhiều lượt cùng lúc |
| Yêu cầu RAM, CPU tối thiểu | Không có tài liệu chính thức. Chưa đo | Chưa có |

## 8. Chưa lấy được

| Mục | Vì sao | Cách lấy |
|---|---|---|
| Luận án Burghardt 2013 (số đo cầu thang, thí nghiệm ESPRIT arena, khảo sát thực địa Borussia-Park) | [Tệp PDF](https://elekpub.bib.uni-wuppertal.de/ubwhsmig/download/pdf/3553853) lớn hơn 10 MB, công cụ đọc web không mở được | Tải về máy rồi đọc. Cần bạn đồng ý tải tệp |
| Bài NIST đầy đủ (số người, định nghĩa tốc độ) | Nằm sau trang Elsevier | Tải qua thư viện trường |
| SFPE Handbook, Fruin 1971, Tregenza 1976 | Không có bản mở | Thư viện |
| Tỷ lệ trẻ em trong khán đài Đức | Khảo sát BEMA không hỏi người dưới 14 tuổi | Số bán vé từ ban quản lý sân. Tạm dùng số sân Canada ở mục 9.2 |
| Chin và cộng sự 2022 (tốc độ và tỷ lệ theo nhóm, sân Canada), Korhonen và Hostikka 2021 (kích thước cơ thể) | Chỉ thấy qua bảng 5 của luận văn Lund | Đọc bản gốc trước khi đưa vào code |
| Tệp quỹ đạo của các lượt 300, 150, 100, 75 người trong stairslower | Siêu dữ liệu ghi các lượt này là "data prepared", tệp quỹ đạo của trang chỉ nặng 658 KB | Tải tệp về kiểm tra; xem thêm stairsupper (mục 9.1) |
| Camera cụ thể của khán đài | Phụ thuộc sân được chọn | Mentor và ban quản lý sân |
| Tiêu chí đạt của nghiệm thu | Là quyết định, không phải số liệu | Mentor |

## 9. Hai paper nhóm sẽ làm theo

Đã đọc bản gốc của cả hai (21/12/2026).

### 9.1 Kho dữ liệu Jülich, trang stairslower

[Trang stairslower](https://ped.fz-juelich.de/da/doku.php?id=stairslower), "Stairs in stadium, lower level". DOI 10.34735/ped.2009.5, giấy phép CC BY 4.0. Thí nghiệm ở ESPRIT arena ngày 29/4/2009, dự án HERMES do Bộ Giáo dục và Nghiên cứu Đức tài trợ. Người tham gia được xếp ghế theo màu áo, nghe lệnh thì rời ghế, đi qua cầu thang và lối ra khán đài về khu chờ. Mật độ và lối ra thay đổi giữa các lượt.

Trang **không có** số người, độ rộng cầu thang, chiều cao và chiều sâu bậc, số hàng ghế. Siêu dữ liệu có số người từng lượt (bảng bên dưới) nhưng cũng không có độ rộng, kích thước bậc hay số hàng ghế. Các số đó phải lấy từ nơi khác (luận văn Lund, mục 9.2).

Tệp trên trang (quỹ đạo ghi theo khung 16 hình/giây, mỗi dòng gồm mã người, số khung, x, y, z tính bằng cm):

| Tệp | Định dạng | Dung lượng |
|---|---|---|
| [Siêu dữ liệu](http://ped.fz-juelich.de/experiments/2009.04.29_Duesseldorf_Arena_Hermes/data/zip/2009lower_stairs_stadium_metadata.json) | JSON | 10,7 KB |
| [Quỹ đạo](http://ped.fz-juelich.de/experiments/2009.04.29_Duesseldorf_Arena_Hermes/data/zip/2009stairs_lower_trajectories_txt.zip) | TXT | 658 KB |
| [Quỹ đạo kèm siêu dữ liệu](http://ped.fz-juelich.de/experiments/2009.04.29_Duesseldorf_Arena_Hermes/data/zip/2009stairs_lower_trajectories_hdf5.zip) | HDF5 | 1,1 MB |
| [Video](http://ped.fz-juelich.de/experiments/2009.04.29_Duesseldorf_Arena_Hermes/export/converted/zip/tu.zip), hai camera trên cao | WMV | 207 MB |
| [Tài liệu thí nghiệm](http://ped.fz-juelich.de/experiments/2009.05.12_Duesseldorf_Messe_Hermes/docu/VersuchsdokumentationHERMES.pdf), tiếng Đức | PDF | 2,9 MB |

Chín lượt theo siêu dữ liệu (tất cả ngày 29/4/2009, tối đa 300 người):

| Lượt | Người | Điều kiện | Trạng thái |
|---|---|---|---|
| tu11 | 57 | Chỉ có người trên cầu thang, mật độ cao | published |
| tu12 | 42 | Như trên, mật độ vừa | published |
| tu13 | 28 | Như trên, mật độ thấp | published |
| tu14 | 14 | Như trên, mật độ rất thấp | published |
| tu21 | 300 | Đủ chỗ trong khu được giao | data prepared |
| tu22 | 150 | Cách một ghế | data prepared |
| tu23 | 100 | Cách hai ghế | data prepared |
| tu24 | 75 | Cách ba ghế | data prepared |
| tu25 | 300 | Lặp lại tu21 | data prepared |

**Cần kiểm tra trước khi hứa số liệu:** chỉ bốn lượt đầu ghi "published", còn năm lượt 300, 150, 100, 75 ghi "data prepared". Tệp quỹ đạo tầng dưới chỉ nặng 658 KB, trong khi tệp tầng trên (stairsupper) nặng 12,4 MB. Tôi **suy ra** là quỹ đạo của các lượt 300 người có thể chưa có trong tệp công khai của trang này. Chưa tải tệp về để xác nhận. Thời gian thoát của các lượt 300 người vẫn lấy được từ tài liệu thí nghiệm (mục 4).

Siêu dữ liệu cũng ghi: hai camera (Sony và Bumblebee XB3 của Point Grey), `wkt_geometry` để trống ở mọi lượt, vai trò người tham gia là "random". Tài liệu trích dẫn: Burghardt, Seyfried và Klingsch (2013), *Performance of stairs – fundamental diagram and topographical measurements*, Transportation Research Part C 37, tr. 268 đến 278; và luận án của Burghardt (2013).

### 9.2 Luận văn Lund

Ahmed Hamdy Elsharkawi, *Evacuation Safety and Local Crowd Density in Arenas*, luận văn thạc sĩ ngành Kỹ thuật an toàn cháy, Đại học Lund, năm học 2023 đến 2024, người hướng dẫn Enrico Ronchi. [Bản PDF](https://lup.lub.lu.se/student-papers/record/9159312/file/9159313.pdf). Dùng phần mềm Pathfinder, không dùng JuPedSim.

**Hình học thí nghiệm (tr. 35):** mọi đường thoát của khán đài, kể cả cầu thang, dẫn đến lối ra khán đài rộng 2,4 m đều rộng 1,2 m. Lối đi giữa các hàng ghế rộng 0,6 m. Số bậc và độ dốc không có trong văn bản.

**Năm tình huống đo (tr. 36),** tính mật độ bằng cách đếm tay từ video, cứ 5 giây một lần, trong một vùng kiểm soát:

| | Tình huống |
|---|---|
| A | 50 người nhập dòng ở cầu thang |
| B | 100 người nhập dòng ở cầu thang |
| C | 300 người nhập dòng ở cầu thang |
| D | 300 người nhập dòng ở lối ra, mở 2 cánh cửa |
| E | 300 người nhập dòng ở lối ra, mở 1 cánh cửa |

**Kết quả đo thật (tr. 42 đến 45):**

| Chỉ tiêu | Giá trị thật | Pathfinder |
|---|---|---|
| Thời gian thoát hết, 300 người | **185 giây** | 300 giây |
| Lưu lượng ra khỏi cầu thang | Khoảng 2 người/giây | Khoảng 1 người/giây |
| Mật độ lớn nhất ở cầu thang (300 người) | Khoảng 4 người/m² | 3,2 người/m² |
| Mật độ ở lối ra, 2 cánh cửa mở | 3,5 người/m² | 1,8 |
| Mật độ ở lối ra, 1 cánh cửa mở | 4,5 người/m² | 2,9 |
| Mật độ ở ghế, 50 và 100 người | 3,25 và 4,2 người/m² | không nêu |
| Mật độ ở cầu thang, 50 và 100 người | Khoảng 3 và 3,5 người/m² | không nêu |

Tác giả giả định 300 người trong thí nghiệm đều là người lớn (tr. 39) và kết luận Pathfinder cho dòng ra khỏi cầu thang quá thấp.

**Bảng 5 (tr. 39), tốc độ và tỷ lệ theo nhóm,** tác giả lấy từ một khảo sát ở sân vận động ở Canada (Chin và cộng sự 2022) và kích thước cơ thể từ Korhonen và Hostikka (2021), tốc độ theo phân phối chuẩn:

| Nhóm | Tỷ lệ | Tốc độ trung bình | Trung vị | Độ lệch | Nhỏ nhất đến lớn nhất |
|---|---|---|---|---|---|
| Người lớn | 77% | 1,05 m/s | 1,00 | 0,23 | 0,59 đến 1,86 |
| Người già | 12% | 0,92 m/s | 0,91 | 0,30 | 0,41 đến 1,30 |
| Trẻ em | 11% | 1,15 m/s | 1,00 | 0,23 | 0,62 đến 1,63 |

Kích thước cơ thể (m): người lớn 0,44 đến 0,58; người già 0,46 đến 0,54; trẻ em 0,39 đến 0,45.

Đây là bảng gần nhất với yêu cầu "nhóm đối tượng" của mentor, vì có đủ tỷ lệ và tốc độ của ba nhóm ở một sân vận động. Hai điều cần lưu ý: tôi mới đọc bảng này qua luận văn, chưa mở bài gốc của Chin; và tốc độ ở đây thấp hơn Weidmann (1,34 m/s) vì đo trong đám đông sân vận động.

**Hệ quả cho code:**

- Con số 185 giây trong [validate.py](../backend/validate.py) đúng là số ở tr. 44. Tài liệu Jülich cho 188 và 179 giây cho hai lượt 300 người, nên 185 nằm trong khoảng đó.
- Tốc độ trung bình 1,2 m/s của code nằm giữa luận văn (1,05) và Weidmann (1,34). Đổi sang con số nào thì phải chạy lại `validate.py` và hiệu chỉnh.
- Lối đi giữa hàng ghế: luận văn ghi 0,6 m, mặc định `row_clear` trong [`stand.py`](../backend/evac/stand.py) là 0,55 m. `validate.py` không đặt lại giá trị này, nên đang dùng 0,55. Cần xác nhận cố ý hay không.
- Luận văn có thêm các số để nghiệm thu ngoài thời gian thoát: lưu lượng ra khỏi cầu thang (khoảng 2 người/giây, tức khoảng 1,7 người/giây/m trên cầu thang rộng 1,2 m), mật độ ở cầu thang (khoảng 4 người/m²) và mật độ ở lối ra khi mở 1 so với 2 cánh cửa (4,5 so với 3,5 người/m²). Mật độ trong luận văn đo bằng đếm tay trong vùng kiểm soát; kích thước vùng nằm trong hình 7, không có trong văn bản. [`viewer.py`](../backend/evac/viewer.py) đo ô 2 m x 2 m trước cửa, trung bình 1 giây, nên chưa so trực tiếp được.
- Lưu lượng khoảng 1,7 người/giây/m cao hơn mức tối đa trên cầu thang trong Weidmann (0,85 đến 0,98 người/giây/m, bảng 9); phù hợp với ghi chú sẵn có trong `simulate.py` rằng thí nghiệm thật cao hơn mức thiết kế.
- Lối ra của ca "mở 1 so với 2 cánh cửa" tương ứng gần với "chặn một cửa" của hệ thống, đây là số đo thật gần nhất cho kịch bản chặn cửa.

**Ca nghiên cứu trong luận văn:** sân Pala Alpitour ở Turin (Ý), sức chứa khoảng 12.500 người, 8 khán đài (4 trên, 4 dưới), mỗi khán đài 3 đến 6 lối ra. Sức chứa từng khán đài (1.185 đến 1.965 người) là giả định của tác giả (bảng 6), không phải số thật.
