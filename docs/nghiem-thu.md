# Nghiệm thu một kịch bản

**Ý chính:** mỗi kịch bản ra đúng một kết luận: đạt, không đạt hoặc chưa kết luận. Kết luận dựa trên nhiều lượt chạy, và trang web tự báo còn thiếu bao nhiêu lượt. Cách tính nằm trong [`acceptance.py`](../backend/results/acceptance.py).

## 1. Chạy bao nhiêu lượt là đủ

Mỗi lượt đổi tốc độ và lúc đứng dậy của từng người, nên thời gian mỗi lượt một khác. Cách làm, theo thứ tự:

1. **Chạy 10 lượt**, seed 1 đến 10.
2. **Còn người kẹt hoặc có lượt vượt mốc thì không đạt**, dừng luôn. Chạy thêm không đổi được kết luận này.
3. **Sai số của trung bình phải trong 5%.** Hai lượt thực nghiệm HERMES cùng điều kiện cũng lệch 5% (188 và 179 giây).
4. **Thời gian nghiệm thu phải trong mốc.** Đây là mức mà 95% số lần sơ tán theo mô hình không vượt: trung bình + 2,4 × k × độ lệch chuẩn.
5. Chưa đủ thì web tính sẵn cần thêm bao nhiêu lượt. **Nhiều nhất 65 lượt**, tới đó lấy lượt lâu nhất làm thời gian nghiệm thu nên luôn có kết luận.

Công thức, vì sao có 2,4 và 65, xác suất kết luận đạt sai: xem [phương pháp luận](phuong-phap-luan.md#3-bao-nhiêu-lượt-là-đủ).

**Kiểm tra trên 40 lượt mô phỏng** của trận 153 người, chặn lối 2, khán giả tự đi:

<!--SOLUOT-->
| Số lượt đầu tiên | Trung bình | Sai số | Thời gian nghiệm thu | Kết luận được chưa |
|---|---|---|---|---|
| 5 | 158 giây | ±16,4% | 370 giây | Chưa đủ |
| 10 | 156 giây | ±6,7% | 257 giây | Chưa đủ |
| 15 | 157 giây | ±4,7% | 240 giây | Đủ |
| 20 | 156 giây | ±3,9% | 232 giây | Đủ |
| 30 | 158 giây | ±3,3% | 233 giây | Đủ |
| 40 | 157 giây | ±2,6% | 221 giây | Đủ |
<!--/SOLUOT-->

10 lượt chưa đủ vì sai số còn 6,7%. Đến lượt 14 mới đủ. Cách cũ của nhóm, dừng khi trung bình đổi dưới 1%, dừng ngay ở lượt 6 do tình cờ, lúc sai số còn 12,5%, nên đã bỏ.

## 2. Chỗ ùn của mặt bằng

**Chỗ ùn là lối bậc có từ 5 người đứng chờ liên tục 60 giây trở lên**, lặp lại ở ít nhất 8 trong 10 lượt, hoặc là chỗ có người kẹt lại. Đứng chờ nghĩa là đi chậm hơn 0,2 m/s. Hàng chờ tan ra dưới 5 giây rồi tụ lại thì vẫn tính là liên tục. Các ngưỡng này do nhóm đề xuất. Code ở [`hotspots.py`](../backend/evac/analysis/hotspots.py).

Hàng ghế phải chờ lâu được ghi riêng, vì đó là hậu quả của lối bậc bị nghẽn, không phải nguyên nhân.

<!--SPRINT-LOI-->
**Năm kịch bản đang dùng**, lõi `355aa298137e`, 3.717 ghế, 10 lượt mỗi kịch bản. Mọi lối bậc của cả ba khu đều thành chỗ ùn ở cả 10 lượt. Bảng ghi hai lối bậc có hàng chờ lâu nhất, trung bình các lượt không có người kẹt:

<!--SPRINT:cho-un-->
| Kịch bản | Tình huống | Lối bậc | Hàng chờ liên tục | Đông nhất, người |
|---|---|---|---|---|
| KB-01 | Mở mọi lối | Khu B, lối bậc 2 | 362 giây | 421 |
| KB-01 | Mở mọi lối | Khu B, lối bậc 1 | 358 giây | 442 |
| KB-02 | Chặn lối 3 của khu A | Khu VIP, lối bậc 2 | 546 giây | 629 |
| KB-02 | Chặn lối 3 của khu A | Khu A, lối bậc 2 | 468 giây | 532 |
| KB-03 | Có người dùng xe lăn | Khu B, lối bậc 2 | 359 giây | 424 |
| KB-03 | Có người dùng xe lăn | Khu B, lối bậc 1 | 358 giây | 442 |
| KB-04 | Vật rơi ở khu A | Khu A, lối bậc 3 | 408 giây | 530 |
| KB-04 | Vật rơi ở khu A | Khu B, lối bậc 2 | 360 giây | 419 |
| KB-05 | Cháy ở khu A | Khu A, lối bậc 3 | 426 giây | 548 |
| KB-05 | Cháy ở khu A | Khu B, lối bậc 2 | 362 giây | 419 |
<!--/SPRINT-->
<!--/SPRINT-LOI-->

**Lõi cũ, khu A trên mặt bằng cũ 1.454 ghế, chỉ để đối chiếu:**

<!--DIEMCHET-->
| Kịch bản | Chỗ ùn | Hàng chờ liên tục | Đông nhất, người | Cho qua | Lặp lại, lượt |
|---|---|---|---|---|---|
| KB-01, mở 3 lối, tự đi | Lối bậc 3 | 523 giây | 570 | 1,3 người/giây | 2 trong 2 |
| KB-01, mở 3 lối, tự đi | Lối bậc 2 | 433 giây | 464 | 1,3 người/giây | 2 trong 2 |
| KB-01, mở 3 lối, tự đi | Lối bậc 1 | 194 giây | 148 | 1,3 người/giây | 2 trong 2 |
| KB-01, mở 3 lối, theo phiếu | Lối bậc 3 | 412 giây | 493 | 1,2 người/giây | 65 trong 65 |
| KB-01, mở 3 lối, theo phiếu | Lối bậc 2 | 387 giây | 410 | 1,3 người/giây | 65 trong 65 |
| KB-01, mở 3 lối, theo phiếu | Lối bậc 1 | 367 giây | 380 | 1,3 người/giây | 65 trong 65 |
| KB-02, chặn lối 1, tự đi | Lối bậc 2 | 628 giây | 688 | 1,3 người/giây | 1 trong 1 |
| KB-02, chặn lối 1, tự đi | Lối bậc 3 | 515 giây | 575 | 1,3 người/giây | 1 trong 1 |
| KB-02, chặn lối 1, tự đi | Lối bậc 1 | 76 giây | 142 | 0,0 người/giây | 1 trong 1 |
| KB-02, chặn lối 1, theo phiếu | Lối bậc 2 | 628 giây | 688 | 1,3 người/giây | 1 trong 1 |
| KB-02, chặn lối 1, theo phiếu | Lối bậc 3 | 515 giây | 575 | 1,3 người/giây | 1 trong 1 |
| KB-02, chặn lối 1, theo phiếu | Lối bậc 1 | 76 giây | 142 | 0,0 người/giây | 1 trong 1 |
| KB-02, chặn lối 2, tự đi | Lối bậc 3 | 698 giây | 798 | 1,3 người/giây | 1 trong 1 |
| KB-02, chặn lối 2, tự đi | Lối bậc 1 | 437 giây | 440 | 1,3 người/giây | 1 trong 1 |
| KB-02, chặn lối 2, tự đi | Lối bậc 2 | 76 giây | 327 | 0,0 người/giây | 1 trong 1 |
| KB-02, chặn lối 2, theo phiếu | Lối bậc 3 | 648 giây | 656 | 1,2 người/giây | 1 trong 1 |
| KB-02, chặn lối 2, theo phiếu | Lối bậc 1 | 526 giây | 452 | 1,3 người/giây | 1 trong 1 |
| KB-02, chặn lối 2, theo phiếu | Lối bậc 2 | 512 giây | 369 | 0,0 người/giây | 1 trong 1 |
| KB-02, chặn lối 3, tự đi | Lối bậc 2 | 1.017 giây | 1.051 | 1,2 người/giây | 1 trong 1 |
| KB-02, chặn lối 3, tự đi | Lối bậc 3 | 126 giây | 442 | 0,0 người/giây | 1 trong 1 |
| KB-02, chặn lối 3, tự đi | Lối bậc 1 | 191 giây | 140 | 1,3 người/giây | 1 trong 1 |
| KB-02, chặn lối 3, theo phiếu | Lối bậc 2 | 800 giây | 841 | 1,2 người/giây | 1 trong 1 |
| KB-02, chặn lối 3, theo phiếu | Lối bậc 1 | 370 giây | 359 | 1,3 người/giây | 1 trong 1 |
| KB-02, chặn lối 3, theo phiếu | Lối bậc 3 | 109 giây | 441 | 0,0 người/giây | 1 trong 1 |
<!--/DIEMCHET-->

## 3. Camera

**Phần này tính trên khu A của mặt bằng cũ 1.454 ghế, chưa tính lại cho mặt bằng 3.717 ghế.**

Khu A cần **6 camera**: 3 camera đếm người và 3 camera bao quát. Code ở [`cameras.py`](../backend/evac/analysis/cameras.py) tự tính số lượng và vị trí từ mặt bằng.

| Camera | Việc | Vị trí (ngang, dọc) | Cao | Vì sao |
|---|---|---|---|---|
| D1, D2, D3 | Đếm người ra ở từng lối | 3,9; 17,3; 32,7 m, trong hầm cách khán đài 2 m | 3 m, nhìn thẳng xuống | Hầm rộng 1,41 đến 1,45 m. Treo cao 3 m thì một camera đếm được vùng rộng [3,06 m](https://help.axis.com/en/axis-p8815-2-3d-people-counter), nên mỗi hầm một cái |
| Q1, Q2 | Thấy chỗ ùn trên ghế | 19,0 m, mép dưới khán đài, quay về hai phía | 5,5 m, giả định | Góc 90°, thấy rõ tới 19,8 m |
| Q3 | Che phần ghế ngoài cùng bên phải | 39,0 m | 5,5 m, giả định | Q1 không tới được |

- **Input của camera đếm:** hình ảnh ở vạch đếm. **Output:** giờ, lối ra, số vào, số ra. Web chỉ nhận số, không nhận hình.
- Ba camera bao quát thấy 99,6% số ghế; 6 ghế không thấy được, đều ở hai hàng xa lối ra nhất. Mỗi mét có ít nhất 25 điểm ảnh, là mức phát hiện có người trong [IEC 62676-4:2014](https://whitepapers.axis.com/en/pixel-density-based-on-iec-62676-4-2014). Mức này không đủ để nhận ra mặt.
- Trong mô phỏng, camera đếm được giả định sót 1% số người. Con số này chỉ để thử phần mềm. Camera thực tế phải đếm thử, lệch không quá 5% so với đếm tay thì mới dùng.
- Hồ sơ sân không ghi độ cao trần, nên vị trí camera bao quát phải xem lại tại chỗ.

## 4. Kết luận

| Kết luận | Khi nào | Làm gì tiếp |
|---|---|---|
| Đạt | Mọi người ra hết, mọi lượt và thời gian nghiệm thu đều trong mốc, đủ lượt | Gửi duyệt phiếu |
| Đạt, có việc cần xem lại | Như trên, nhưng còn chỗ ùn hoặc có cặp đi cùng bị tách quá 5 m | Cử người đứng ở chỗ ùn |
| Không đạt | Còn người kẹt, hoặc có lượt vượt mốc | Đổi phiếu, hoặc bớt số khán giả |
| Chưa kết luận | Thiếu lượt, hoặc thời gian nghiệm thu vượt mốc dù chưa lượt nào vượt | Bấm chạy thêm đúng số lượt web báo |

Kịch bản có hai cách đi là khán giả tự đi và đi theo phiếu. Chỉ chọn phiếu khi tự đi không đạt, hoặc phiếu nhanh hơn ở **mọi** cặp lượt cùng seed.

## 5. Kết quả trên khán đài Đông

Phạm vi của Sprint 2 và 3 là năm kịch bản dưới đây. Trong bảng giao việc, KB-10 (người cần đi kèm) và KB-14 (khu nào ra trước) ngoài phạm vi. Hai mã này là số của bảng giao việc, khác với [mã cũ của các kịch bản](kiem-chung.md#tên-kịch-bản).

<!--SPRINT-LOI-->
**Năm kịch bản đang dùng**, lõi `355aa298137e`, 3.717 ghế, khán giả tự đi, 10 lượt mỗi kịch bản. Hai lượt còn người kẹt là do lỗi mô hình và không tính vào các cột thời gian. KB-04 còn 15 đến 20 người mỗi lượt, KB-05 còn 21 đến 29 người, vì họ đứng đúng chỗ vật rơi hoặc chỗ cháy lúc sự cố xảy ra. Họ không nằm trong cột "Người kẹt" và giờ người cuối ra, nhưng vẫn là người chưa ra, nên riêng điều này cũng đủ để hai kịch bản không đạt. Số từng khu ở [kiểm chứng, mục 8](kiem-chung.md#8-năm-kịch-bản-trên-cả-khán-đài).

<!--SPRINT:ket-luan-->
| Kịch bản | Tình huống | Người | Người cuối ra | Lượt quá mốc 480 giây | Lượt quá mốc 360 giây, ước tính | Người kẹt | Kết luận |
|---|---|---|---|---|---|---|---|
| KB-01 | Mở mọi lối | 3.717 | 404,0 đến 422,0 giây | khu A 0 trên 9; khu B 0 trên 9 | khu VIP 9 trên 9 | 83 người, 1 lượt | **Không đạt** |
| KB-02 | Chặn lối 3 của khu A | 3.717 | 537,2 đến 682,0 giây | khu A 10 trên 10; khu B 0 trên 10 | khu VIP 10 trên 10 | 0 | **Không đạt** |
| KB-03 | Có người dùng xe lăn | 3.350 | 400,5 đến 505,8 giây | khu A 1 trên 10; khu B 0 trên 10 | khu VIP 10 trên 10 | 0 | **Không đạt** |
| KB-04 | Vật rơi ở khu A | 3.717 | 441,6 đến 523,3 giây | khu A 3 trên 10; khu B 0 trên 10 | khu VIP 10 trên 10 | 0 | **Không đạt** |
| KB-05 | Cháy ở khu A | 3.717 | 475,1 đến 537,1 giây | khu A 5 trên 9; khu B 1 trên 9 | khu VIP 9 trên 9 | 2 người, 1 lượt | **Không đạt** |
<!--/SPRINT-->
<!--/SPRINT-LOI-->

### Số của lõi cũ, chỉ để đối chiếu

Từ đây tới hết trang là khu A chạy riêng trên mặt bằng cũ 1.454 ghế, trước ngày 23/12. Không trích làm kết quả.

<!--KETQUA-->
| Kịch bản | Người | Lượt | Thời gian ra hết | Thời gian nghiệm thu | Kết luận |
|---|---|---|---|---|---|
| KB-01, mở 3 lối, tự đi | 1.454 | 2 | 558 đến 574 giây | chưa đủ lượt | **Không đạt** |
| KB-01, mở 3 lối, theo phiếu | 1.454 | 65 | 444 đến 479 giây | 479 giây | **Đạt, có việc cần xem lại** |
| KB-02, chặn lối 1, tự đi | 1.454 | 1 | 673 giây | chưa đủ lượt | **Không đạt** |
| KB-02, chặn lối 1, theo phiếu | 1.454 | 1 | 673 giây | chưa đủ lượt | **Không đạt** |
| KB-02, chặn lối 2, tự đi | 1.454 | 1 | 750 giây | chưa đủ lượt | **Không đạt** |
| KB-02, chặn lối 2, theo phiếu | 1.454 | 1 | 696 giây | chưa đủ lượt | **Không đạt** |
| KB-02, chặn lối 3, tự đi | 1.454 | 1 | 1.082 giây | chưa đủ lượt | **Không đạt** |
| KB-02, chặn lối 3, theo phiếu | 1.454 | 1 | 845 giây | chưa đủ lượt | **Không đạt** |
| Trận vắng, chặn lối 2, tự đi | 153 | 40 | 131 đến 189 giây | 221 giây | **Đạt, có việc cần xem lại** |

KB-01 theo phiếu đạt rất sát: lượt lâu nhất chỉ thấp hơn mốc 1,5 giây. Mô hình chưa tính việc leo bậc lên hành lang, nên chưa nên coi mức kín ghế là còn dư thời gian.

Mọi số trong mục này chạy trước khi tách lõi ngày 23/12. Lõi mới cho quỹ đạo trùng từng điểm ở 9 lượt thử không có sự cố, nhưng web vẫn ghi các lượt cũ là lõi cũ và không cho trộn với lượt mới.

### Đông tới mức nào thì vượt mốc

Mở cả 3 lối, khán giả tự đi. Riêng mức 153 người chặn lối 2. Ghế chọn ngẫu nhiên.

| Người | Người lớn | Người trẻ | Người già | Trẻ em | Cần đi kèm | Lượt | Trung bình |
|---|---|---|---|---|---|---|---|
| 60 | 31 | 17 | 7 | 4 | 1 | 1 | 126 giây |
| 153 | 80 | 44 | 18 | 9 | 2 | 40 | 157 giây |
| 364 | 191 | 104 | 43 | 22 | 4 | 2 | 180 giây |
| 727 | 382 | 209 | 86 | 43 | 7 | 2 | 297 giây |
| 1.090 | 572 | 313 | 129 | 65 | 11 | 2 | 444 giây |
| 1.454 | 763 | 417 | 173 | 86 | 15 | 1 | 558 giây |

Nội suy giữa 1.090 và 1.454 người thì thời gian trung bình chạm mốc 480 giây ở khoảng **1.210 người**. Đây là ước tính từ ít lượt, và là trung bình chứ chưa phải thời gian nghiệm thu, nên mức cho phép phải thấp hơn.

### Chặn một lối thì cho vào bao nhiêu người

| Lối bị chặn | Người | Lượt | Ra hết | Thời gian nghiệm thu | Kết luận | Chạm mốc 480 giây ở |
|---|---|---|---|---|---|---|
| Lối 1 | 850 | 10 | 392 đến 417 giây | 454 giây | Đạt, có việc cần xem lại | khoảng 1.030 |
| Lối 2 | 850 | 10 | 407 đến 425 giây | 453 giây | Đạt, có việc cần xem lại | khoảng 1.000 |
| Lối 3 | 650 | 10 | 394 đến 418 giây | 460 giây | Đạt, có việc cần xem lại | khoảng 800 |

Việc cần xem lại là cả ba mức vẫn có người dồn lâu ở các lối bậc, và nhiều cặp đi cùng bị cách nhau quá 5 m. Mọi người đi theo phiếu, ghế chọn ngẫu nhiên. Mức người được chốt trước khi chạy đủ 10 lượt. Cột cuối chỉ là ước tính, nội suy từ hai mức, mỗi mức 1 lượt; không dùng làm số người cho vào. Mới thử một cách xếp chỗ ngồi, nên trận khác xếp khác có thể ra số khác.
<!--/KETQUA-->
