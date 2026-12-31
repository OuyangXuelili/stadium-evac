# Phương pháp luận

**Câu hỏi:** với số khán giả này và lối ra này bị chặn, mọi người có ra tới hành lang trong 480 giây không, và phiếu phân luồng có giúp nhanh hơn không?

**Cách trả lời:** mô phỏng từng người nhiều lần, rồi kết luận theo một quy tắc cố định.

**Quy tắc được chốt khi nào:** tối 22/12/2026, và chốt **sau khi** đã xem 40 lượt của trận 153 người và vài lượt đầu của KB-01. Trong ngày, nhóm đổi quy tắc hai lần: bỏ cách dừng khi trung bình đổi dưới 1%, rồi đổi hệ số 1,6 và 59 lượt thành 2,4 và 65 lượt. Vì vậy 40 lượt đó chỉ là dữ liệu để chỉnh quy tắc, không phải bằng chứng độc lập rằng quy tắc đúng. Từ đây quy tắc giữ nguyên; nếu phải đổi thì ghi ngày, lý do và xét lại mọi kịch bản.

## 1. Sáu bước

| Bước | Trả lời câu gì | Cách làm | Đạt khi | Hiện trạng |
|---|---|---|---|---|
| 1. Kiểm tra code | Code có chạy đúng ý không | Bài thử tự động trong `backend/tests` | Tất cả đạt | Đạt |
| 2. Chỉnh mô hình | Mô hình có tái hiện được một lượt thực nghiệm không | Thí nghiệm 1: 300 người, so với 188 và 179 giây | Mỗi lượt còn 0 người, trung bình lệch không quá 10% | Xem bảng dưới |
| 3. Kiểm chứng độc lập | Mô hình có đúng với ca chưa dùng để chỉnh không | Thí nghiệm 2, 3, 4: 150, 100, 75 người, so với 107, 79, 64 giây. **Không chỉnh lại thông số** | Mỗi ca lệch không quá 10% | Trong ngưỡng 10%, nhưng **không còn độc lập** từ 24/12, xem bên dưới |
| 4. Chạy kịch bản | Khán đài này ra mất bao lâu | Hai cách đi, cùng bộ seed, từ 10 đến 65 lượt | Theo mục 3 | Xong 50 lượt tự đi của [năm kịch bản](kiem-chung.md#8-năm-kịch-bản-trên-cả-khán-đài). Chưa đủ lượt theo phiếu |
| 5. Thử độ nhạy | Kết luận có đổi khi giả định sai không | Đổi từng giả định ở mục 5 | Ghi rõ giả định nào làm đổi kết luận | Chưa làm, hạn 21/01 |
| 6. Kết luận | Đạt, không đạt hay chưa rõ | Quy tắc ở mục 4 | Người khác chạy lại ra đúng số đó | Phần mềm tự làm |

### Kết quả bước 2 và 3

<!--DOICHIEU-->
| Kịch bản | Người | Đo thực tế (giây) | Mô hình, trung bình (giây) | Nhanh nhất đến chậm nhất | Số lượt | Mô hình so với thực tế | Trong 10% |
|---|---|---|---|---|---|---|---|
| Thí nghiệm 1 | 300 | 188 và 179 | 195,8 | 193,3 đến 198,8 | 10 | chậm hơn 4,2%, chậm hơn 9,4% | Đạt |
| Thí nghiệm 2 | 150 | 107 | 103,2 | 101,5 đến 105,5 | 10 | nhanh hơn 3,6% | Đạt |
| Thí nghiệm 3 | 100 | 79 | 75,2 | 74,0 đến 77,3 | 10 | nhanh hơn 4,8% | Đạt |
| Thí nghiệm 4 | 75 | 64 | 64,6 | 60,5 đến 67,3 | 10 | chậm hơn 0,9% | Đạt |
<!--/DOICHIEU-->

Số ngày 31/12, lõi `355aa298137e`, chạy trên máy đám mây, giống số của lõi trước vì bốn ca này không có cặp đi cùng. Mặt bằng và tốc độ như bản đổi ngày 24/12. Thí nghiệm 1 dùng để chỉnh mô hình. Ba ca còn lại không dùng để chỉnh từng thông số, nhưng nhóm đã xem kết quả trước khi chọn bộ tốc độ. Chạy lại: `python -m scripts.validate_esprit 10` trong thư mục `backend`.

**Điều cần dè chừng:**

- Thí nghiệm 1 chậm hơn TU25 9,4%, chỉ cách ngưỡng 0,6 điểm phần trăm.
- Ở thí nghiệm 2 và 3, mô hình **nhanh hơn thực tế**. Đây là chiều bất lợi, vì thời gian thực tế có thể dài hơn thời gian mô hình đưa ra.
- Mỗi ca chỉ có một lần đo thực tế, nên chưa biết số đo đó dao động bao nhiêu.
- Tài liệu gốc không ghi ghế nào bỏ trống. Nhóm giả định đếm lần lượt theo từng hàng.
- Đây là khán đài khác, người tham gia trẻ, đi **xuống** cầu thang. Khán đài đang làm có nhiều nhóm tuổi và người phải leo **lên**. Vì vậy bước 3 cho thấy mô hình dùng được cho việc rời ghế và chờ ở lối ra, chưa cho thấy nó đúng với khán đài này.
- Bộ tốc độ hiện tại được chọn sau khi đã xem ba ca này, nên cần một thí nghiệm khác để kiểm chứng độc lập.

## 2. Thiết kế thí nghiệm

| Yếu tố | Giá trị |
|---|---|
| Thay đổi có chủ ý | Số khán giả, lối ra bị chặn, cách đi (tự đi hoặc theo phiếu) |
| Giữ nguyên | Mặt bằng, thông số đi bộ, bước thời gian 0,05 giây |
| Ngẫu nhiên, do seed quyết định | Tốc độ từng người, lúc đứng dậy |
| Đo | Thời gian người cuối ra tới hành lang. Phụ: từng nhóm, hàng chờ, mật độ, cặp bị tách |
| Đơn vị mẫu | Một lượt chạy, không phải một người, vì người trong cùng lượt ảnh hưởng lẫn nhau |

**So hai cách đi theo cặp.** Lượt seed 7 của hai cách có cùng khán giả, cùng tốc độ, cùng lúc đứng dậy. Chênh lệch trong cặp vì vậy là do phiếu, không do ngẫu nhiên. Chỉ nói phiếu nhanh hơn khi nhanh hơn ở **mọi** cặp và có ít nhất 10 cặp. Nếu phiếu thực ra không có tác dụng, khả năng thắng cả 10 cặp do ngẫu nhiên là 1 trên 1.024.

## 3. Bao nhiêu lượt là đủ

Đủ lượt khi thỏa **cả hai** điều kiện:

1. **Trung bình đủ chắc:** `t(0,975; n−1) × s ÷ √n ≤ 5% × trung bình`. Lấy 5% vì hai lượt thực nghiệm cùng điều kiện cũng lệch 5% (188 và 179 giây).
2. **Mức xấu cũng trong mốc:** thời gian nghiệm thu không quá 480 giây.

```
T_nghiệm_thu = max(lượt lâu nhất, trung bình + 2,4 × k(n) × s)     khi 10 ≤ n < 65
T_nghiệm_thu = lượt lâu nhất                                       khi n = 65
k(n) = t'(0,95; n−1; z(0,95) × √n) ÷ √n                            t' là phân bố t không trung tâm
```

`s` là độ lệch chuẩn giữa các lượt. `k(n)` là hệ số giới hạn dung sai một phía 95%/95% trong [sổ tay của NIST, mục 7.2.6.3](https://itl.nist.gov/div898/handbook/prc/section2/prc263.htm). Thời gian nghiệm thu trả lời câu: *mức nào mà 95% số lần sơ tán không vượt?*

| Số lượt | 10 | 15 | 20 | 30 | 64 |
|---|---|---|---|---|---|
| 2,4 × k(n) | 6,99 | 6,16 | 5,75 | 5,33 | 4,82 |

**Ví dụ:** 10 lượt, trung bình 400 giây, s = 8 giây. Thời gian nghiệm thu là 400 + 6,99 × 8 = 456 giây, trong mốc 480 nên đạt. Nếu s = 15 giây thì ra 505 giây, chưa kết luận được và phải chạy thêm.

### Vì sao bắt đầu ở 10 lượt

Mỗi lượt là một lần sơ tán với tốc độ và lúc đứng dậy khác nhau, nên vài lượt đầu có thể tình cờ nhanh hoặc chậm. NIST không quy định số lượt ít nhất. Nhóm chọn 10 vì hai lý do:

- **Ít hơn 10 thì chưa biết các lượt chênh nhau bao nhiêu.** Khi đó công thức phải cộng phần dự phòng rất lớn: 5 lượt là 10,09 lần độ lệch chuẩn, 10 lượt còn 6,99 lần.
- **Đủ cặp để so hai cách đi.** Phiếu phải nhanh hơn ở cả 10 cặp cùng seed. Nếu phiếu không có tác dụng, chuyện này chỉ xảy ra do may rủi 1 lần trên 1.024.

**10 lượt là mức bắt đầu xét, thường chưa đủ để kết luận.** Trong 40 lượt của trận 153 người, 10 lượt đầu còn sai số 6,7%, đến lượt 14 mới xuống dưới 5% (lượt 13 là 5,3%). Cả 10 lượt cùng trong mốc cũng chưa nói được nhiều: một phương án có 5% số lần vượt mốc vẫn qua trót lọt 10 lượt với xác suất 60% (0,95^10).

### Vì sao dừng ở 65 lượt

Phải có mức dừng, vì phương án sát mốc có thể chạy thêm mãi mà vẫn chưa rõ. Tới mức này, nhóm bỏ công thức và nhìn thẳng vào lượt lâu nhất, không cần giả định thời gian phân bố thế nào.

- Nếu phương án có từ 5% số lần vượt mốc trở lên, xác suất cả 65 lượt đều trong mốc chỉ còn tối đa 3,6% (0,95^65).
- Tính riêng lần xét cuối thì 59 lượt đã xuống dưới 5% (4,8%). Nhưng quy tắc còn xét lại từ lượt 10, mỗi lần xét thêm một cơ hội đạt nhầm. Với hệ số 2,4 và dãy lệch 1,5, trần 59 cho đạt nhầm 6,0%, trần 62 là 5,2%, trần 65 là 4,5%.

65 không phải con số duy nhất dùng được: trần 64 cũng cho 4,7%. Nhóm giữ 65 vì đó là mức đã đem thử và còn dư một chút.

### Vì sao có số 2,4 và 65

NIST chỉ cho công thức `k(n)`. **2,4 và 65 là do nhóm tự chọn**, bằng phép thử sau: tạo 6.000 phương án có mức 95% nằm **đúng ở mốc**, tức là chưa đáng đạt, rồi xét lại sau từng lượt từ lượt 10. Đếm xem bao nhiêu phương án bị kết luận đạt sai.

Nhóm thử 7 cặp hệ số và số lượt tối đa, giữ các cặp có xác suất sai dưới 5% khi dãy lệch tới 1,5, rồi chọn cặp ít tốn lượt khi phương án còn dư nhiều. Ví dụ cặp 3 và 62 cũng dưới 5%, nhưng phương án dư 4 độ lệch chuẩn phải chạy trung bình 37 lượt thay vì 18. Bảng dưới ghi 3 trong 7 cặp, và thêm dòng đầu là k của NIST để so. Số tính lại ngày 25/12 trên 40 lượt chạy bằng lõi đã sửa:

| Hệ số, số lượt tối đa | Như 40 lượt đã chạy (dùng để chọn) | Lệch 0,5 | Lệch 1,0 | Lệch 1,5 | Lệch 2,0 |
|---|---|---|---|---|---|
| 1,0 và 65 (dùng thẳng k của NIST) | 48,6% | 32,4% | 43,0% | 49,0% | 52,8% |
| 1,6 và 59 | 13,4% | 6,2% | 8,6% | 15,4% | 23,7% |
| 2,0 và 59 | 7,3% | 5,2% | 5,5% | 8,0% | 12,8% |
| **2,4 và 65 (đang dùng)** | **4,4%** | **3,8%** | **3,5%** | **4,5%** | 6,8% |

"Lệch" là độ lệch về phía chậm (skewness): số càng lớn thì càng hay có lượt chậm bất thường.

**Cái giá:** phương án dư 1 độ lệch chuẩn cần trung bình 60 lượt, dư 4 độ lệch chuẩn cần 18 lượt. Càng sát mốc càng tốn máy.

### Vì sao dùng cách này, không dùng hai cách kia

Câu cần trả lời là *hầu hết các lần sơ tán có kịp mốc không*, và nhóm vừa chạy vừa xét để đỡ tốn máy. Cách nghiệm thu phải chịu được cả hai điều đó.

**Cách 1, đã bỏ: dừng khi trung bình đổi dưới 1%.**

- **Đo nhầm thứ.** Càng nhiều lượt thì một lượt mới càng ít kéo được trung bình, nên "đổi dưới 1%" không có nghĩa là trung bình đã đúng. Trong 40 lượt đã chạy, cách này dừng ngay ở lượt 6, lúc sai số còn 12,5%. Xáo thứ tự 40 lượt đó 6.000 lần thì 88% số lần dừng khi sai số vẫn trên 5%.
- **Không trả lời câu hỏi.** Trung bình ổn định chỉ cho biết một lần sơ tán điển hình, không cho biết những lần chậm có vượt mốc không.

**Cách 2, đã bỏ: dùng thẳng k của NIST.** Công thức hỏi đúng câu, nhưng ở đây có hai điều kiện không khớp:

- **Thời gian không phân bố chuẩn.** Trang của NIST viết cho phân bố chuẩn. 40 lượt của trận 153 người lệch về phía chậm: skewness 0,86, kiểm định Shapiro cho p = 0,02. Với dãy như vậy, chỉ xét một lần ở lượt 10 đã đạt nhầm 25%, thay vì 5%.
- **Xét nhiều lần.** Trang của NIST không nói tới việc chạy thêm rồi xét lại. Càng xét nhiều lần càng dễ gặp lúc tình cờ đạt: ngay cả khi thời gian phân bố chuẩn, xét lại sau từng lượt tới lượt 65 cũng đưa đạt nhầm từ 5% lên 18%.

Hai điều cộng lại thành 48,6% ở dòng đầu bảng trên. **Cách đang dùng** giữ công thức của NIST, nhân thêm 2,4 để bù cho cả hai, và ở lượt 65 chuyển sang lượt lâu nhất.

### Chỗ yếu của cách này

- **Chỉ giữ xác suất kết luận sai dưới 5% khi độ lệch không quá 1,5.** Lệch 2,0 thì lên 6,8%. Mỗi kịch bản phải xem lại hình dạng của dãy thời gian.
- **10 lượt thường chưa đủ**, nên đừng trích kết quả 10 lượt như kết luận nếu web còn báo thiếu lượt.
- **2,4 được chọn trên chính 40 lượt của một trận 153 người.** Dãy đó không phải bằng chứng độc lập cho quy tắc, và trận đông hơn có thể có dãy thời gian khác.
- **5% là xác suất sai của phép thống kê, trong phạm vi mô hình.** Mô hình lệch với thực tế bao nhiêu là chuyện khác, xem mục 1 và mục 5.

Bài thử `test_whole_procedure_rarely_passes_a_bad_option` trong [`test_acceptance.py`](../backend/tests/test_acceptance.py) chạy lại phép thử cho cặp đang dùng, với độ lệch 0,1, 1,0 và 1,5, và báo hỏng nếu đạt nhầm từ 5,5% trở lên (chừa 0,5 điểm cho dao động của phép thử). Các dòng còn lại trong bảng và số của hai cách đã bỏ tính bằng script riêng, chưa có trong repo.

## 4. Quy tắc kết luận

```mermaid
flowchart TD
  A[Chạy 10 lượt] --> B{Có người kẹt hoặc<br/>có lượt quá 480 giây?}
  B -->|có| X[Không đạt, dừng]
  B -->|không| C{Sai số trung bình ≤ 5% và<br/>thời gian nghiệm thu ≤ 480 giây?}
  C -->|có| D{Còn chỗ ùn, hoặc cặp<br/>đi cùng cách nhau quá 5 m?}
  D -->|không| Y[Đạt]
  D -->|có| Z[Đạt, có việc cần xem lại]
  C -->|không| E[Tính số lượt còn thiếu,<br/>chạy thêm, tối đa 65]
  E --> B
```

Một lượt vượt mốc là loại. Quy tắc này nghiêng về phía an toàn: phương án tốt nhưng dư ít có thể bị loại oan, khoảng 5 đến 6% khi chỉ dư 1 độ lệch chuẩn.

## 5. Giả định nào có thể làm đổi kết luận

| Giả định | Đang dùng | Vì sao đáng ngờ | Sẽ thử |
|---|---|---|---|
| Tốc độ trên lối bậc | Người lớn lên 0,77, xuống 0,71 m/s; người già lên 0,55, xuống 0,50 | Đo ở một sân Canada lúc vắng. HERMES đo xuống bậc 1,02 m/s | Giảm 20%, tăng 20% |
| Lúc đứng dậy | Trung vị 26 giây, từ 5 đến 70 | Lấy từ một sân, nguồn cần đọc kỹ lại | Trung vị 13; 26; 52 |
| Tốc độ từng nhóm | Người lớn 1,05 m/s, người già 0,92 m/s | Đo ở một sân Canada | Giảm 20%, tăng 20% |
| Lách khi bị khóa | Đứng đầu hàng mà yên 10 giây thì thu người còn bán kính 0,12 m, đi thẳng tới đích | Thêm vào tối 22/12, xem mục 7 | Tắt; 20 giây |
| Tỷ lệ làm theo phiếu | 100% | Thực tế sẽ có người đi lối quen | 50%; 80%; 100% |
| Vị trí từng ghế | 3.717 ghế, 24 hàng, cách nhau 0,46 m | Số ghế từng khu đúng thiết kế, nhưng bản vẽ không vẽ từng ghế | Sơ đồ ghế thật nếu có |

Mỗi mức chạy 10 lượt, đổi từng giả định một, các giả định khác giữ nguyên.

## 6. Chỗ ùn và camera

| | Định nghĩa đo được | Vì sao chọn |
|---|---|---|
| Đứng chờ | Đi chậm hơn 0,2 m/s, sau khi đã đứng dậy | Tách người chờ với người đi chậm. Người chậm nhất vẫn đi 0,25 m/s trên lối bậc |
| Chỗ ùn | Lối bậc có từ 5 người đứng chờ liên tục 60 giây, ở ít nhất 80% số lượt | Chỗ nghẽn do mặt bằng, không phải do một lượt cá biệt |
| Số camera đếm | Bề rộng hầm chia bề rộng một camera đếm được, làm tròn lên | Hầm 1,45 m, camera đếm được 3,06 m, nên mỗi hầm một cái |
| Số camera bao quát | Thêm từng cái ở chỗ thấy thêm nhiều ghế nhất, dừng khi thấy ít nhất 99,5% ghế | 3 cái, thấy 99,6% |

Các ngưỡng 5 người, 60 giây và 80% do nhóm đề xuất, cần mentor duyệt.

## 7. Người kẹt là do mặt bằng hay do mô hình

"Còn người kẹt" làm phương án bị loại ngay, nên trước khi kết luận phải mở vị trí lúc cuối ra xem. Phía trước còn đông thì là nghẽn thực sự. Phía trước trống mà người vẫn đứng yên thì là lỗi mô hình.

**Đã gặp ngày 22/12.** Lượt đầu của KB-02 báo 380 người kẹt khi tự đi và 106 người kẹt khi theo phiếu, trong khi lối bậc phía trước trống hẳn. Nguyên nhân: hai người đứng hai bên miệng hàng ghế nhường nhau mãi. Nhóm thêm quy tắc: người đứng đầu, phía trước trống, mà yên quá 10 giây thì xoay vai lách qua. Bản đầu cho mọi người cùng lách thì có người bị đẩy qua lưng ghế nên bỏ. Nhóm cũng thêm bài thử tái hiện đúng thế kẹt này, rồi **chạy lại mọi kịch bản và so lại với thực tế**. Hai kết quả cũ bị bỏ, không dùng làm kết luận về mặt bằng.

Quy tắc này thêm vào sau khi đã thấy kết quả, nên được liệt kê ở mục 5 như một giả định cần thử độ nhạy.

## 8. Chạy lại để kiểm tra

Mỗi lượt lưu mặt bằng, danh sách khán giả, phiếu, seed và phiên bản lõi. Cùng năm thứ này thì ra đúng thời gian cũ. Lệnh đối chiếu với thực nghiệm, chạy trong `backend`: `python -m scripts.validate`.

## Nguồn

- Thứ tự kiểm tra code, kiểm chứng, đánh giá sai số: [NIST TN 1822](https://doi.org/10.6028/nist.tn.1822).
- Chạy nhiều lượt vì hành vi con người ngẫu nhiên: [Ronchi, Reneke và Peacock, 2013](https://doi.org/10.1007/s10694-013-0352-7). Bài này không đưa ra con số 10, 65 hay 5%, đó là lựa chọn của nhóm.
- Số đo thực tế: [HERMES, trang 12](http://ped.fz-juelich.de/experiments/2009.05.12_Duesseldorf_Messe_Hermes/docu/VersuchsdokumentationHERMES.pdf#page=15).
