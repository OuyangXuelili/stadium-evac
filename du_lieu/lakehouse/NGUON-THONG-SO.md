# Nguồn thông số của dữ liệu khách

Cập nhật 29/12/2026. Ghi rõ mỗi con số trong `ghe.py`, `ve.py`, `su_kien.py` lấy từ đâu. Khách, vé và sự kiện đều là **giả lập**, không phải người thật.

## 1. Số có nguồn

| Thông số | Giá trị | Nguồn | Giới hạn |
|---|---|---|---|
| Nhóm tuổi | Trẻ em (`child`) 6%, người trẻ (`young`) 29%, người lớn (`adult`) 53%, người già (`older`) 12% | Aucoin và cộng sự 2018, trang 7 [1]. Engine của Quang dùng cùng bộ số, dẫn theo Chin và cộng sự, trang 12 [2] | Hai trận ở **một sân tại Canada**, xem lại 20% khán giả qua hình quay. Chính tác giả lưu ý không nên áp cho mọi trận đấu |
| Khoảng tuổi | Trẻ em dưới 18, người trẻ 19 đến 36, người lớn 37 đến 65, người già trên 65 | Như trên [1], theo cách chia của Ando | Nhóm "người trẻ" rộng hơn cách hiểu thông thường |
| Người cần người đi kèm | 1% số ghế, ra 36 người | Maulik và cộng sự 2011 [3]: tỉ lệ khuyết tật trí tuệ là 10,37 trên 1.000 người, gộp 52 nghiên cứu | Là tỉ lệ trong **dân số**, không phải khán giả. Không phải ai trong số này cũng cần người đi kèm |
| Số ghế | A 1.454, VIP 951, B 1.216, tổng 3.621 | Mặt bằng Quang dựng từ bản vẽ xin phép xây dựng năm 2015 [4]. `doi_chieu.py` so từng ghế, khớp hết | Bản vẽ không vẽ từng ghế, xem mục 2 |
| Thứ tự sự kiện, khoảng ngày nhận | Quét vé, vào ghế, rời ghế, vào lại. Từ 0 giờ ngày diễn ra trận tới hết ngày hôm sau | File "Dữ liệu đầu vào của engine mô phỏng" của Quang, bản tiếng Anh 29/12/2026, mục 2 và 5 | |

Trừ 36 người cần đi kèm ra trước, 3.585 người còn lại chia theo tỉ lệ nhóm tuổi: 215 trẻ em, 1.040 người trẻ, 430 người già, 1.900 người lớn. 36 người cần đi kèm được ghi là người lớn, nên bảng vé có 1.936 người lớn.

## 2. Số ghế so với thiết kế

| Khu | Thiết kế 2015 | Trong lakehouse | Chênh lệch |
|---|---|---|---|
| A (Thường A) | 1.560 | 1.454 | Ít hơn 6,8% |
| VIP | 951 | 951 | 0 |
| B (Thường B) | 1.206 | 1.216 | Nhiều hơn 0,8% |
| Tổng | 3.717 | 3.621 | Ít hơn 2,6% |

Khu nào cũng nằm trong mức cho phép 10%. Khu A và B lệch vì ghế được rải cách đều 0,46 m, không theo vị trí từng ghế thật. Ranh giới khu VIP là suy ra từ bản vẽ. Mặt bằng chưa có chỗ xe lăn nên chưa có vé `wheelchair`.

## 3. Số giả định, chưa có nguồn

Các số này do nhóm tự đặt để có dữ liệu chạy thử. **Không dùng làm kết luận về sân Tottenham.** Có số thật từ sân thì thay vào.

| Thông số | Giá trị | Ở đâu |
|---|---|---|
| Số vé bán ra | Kín ghế, 3.621 vé, mỗi khách một vé | `ve.py` |
| Chỗ ngồi của trẻ em và người cần đi kèm | Ngay cạnh một người lớn, mỗi người một người đi cùng | `ve.py` |
| Ngày và giờ bóng lăn | 19:00 ngày 31/12/2026 | `kho.py`, `MATCH_DAY`; `su_kien.py`, `kick_off` |
| Tỉ lệ khách tới sân | 95% | `ATTENDANCE` |
| Giờ quét vé | Từ 90 phút trước tới 10 phút sau khi bóng lăn, đông nhất lúc còn 30 phút | `GATES_OPEN`, `BUSIEST`, `LAST_ENTRY` |
| Số cổng | 4 cổng C1 đến C4, khách chia ngẫu nhiên | `gate` |
| Quét mặt | Sau quét vé 5 đến 20 giây | `chain` |
| Từ cổng tới ghế | 3 đến 12 phút | `sit` |
| Tỉ lệ rời ghế trong trận | 8%, lúc trận đã đá 25 đến 40 phút | `LEAVE_SEAT`, `leave` |
| Trong số đó đã quay lại | 70%, sau 3 đến 10 phút | `COME_BACK` |
| Hai người đi cùng | Tới cùng lúc, cùng cổng, rời ghế cùng lúc | `groups` |

`random.seed(2026)` không phải thông số của sân. Nó giữ cho mỗi lần chạy lại ra đúng bộ dữ liệu cũ.

## 4. Nguồn

1. Aucoin, Young, Gales, Kinsey, Mouat. *Variability of Behavioural Parameters in Egress Simulations of Stadiums*. FEMTC 2018. [Bản PDF](https://files.thunderheadeng.com/femtc/2018_d1-05-aucoin-paper.pdf). **Đã mở và đối chiếu** ngày 29/12.
2. Chin và cộng sự, trang 12. [Bản PDF](https://utoronto.scholaris.ca/bitstreams/ed80310d-0bfe-4a4e-a6a5-7a34ef143237/download#page=13). Dẫn theo tài liệu của Quang, **chưa tự đối chiếu** được khi viết file này vì trang chặn truy cập tự động.
3. Maulik, Mascarenhas, Mathers, Dua, Saxena. *Prevalence of intellectual disability: a meta-analysis of population-based studies*. Research in Developmental Disabilities 32(2), 2011, trang 419 đến 436. [DOI](https://doi.org/10.1016/j.ridd.2010.12.018). **Đã đọc tóm tắt** trên PubMed. Bài có một bản đính chính năm 2013, chưa xem.
4. Hồ sơ quy hoạch HGY/2015/3000, [cổng công khai của quận Haringey](https://publicregister.haringey.gov.uk/pr/s/planning-application/a0i8d000002GB1NAAW/hgy20153000?c__r=Arcus_BE_Public_Register). Số ghế thiết kế lấy theo file mặt bằng Quang gửi. Bản vẽ thuộc bản quyền Populous nên chỉ dẫn link, không đưa hình vào repo.
