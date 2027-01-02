# Kiến trúc hệ thống

Cập nhật 30/12/2026. Trang này dành cho mọi người, không cần biết lập trình. Người làm phần mềm đọc [kiến trúc kỹ thuật](kien-truc-ky-thuat.md). Dữ liệu đi thế nào nằm ở [data flow](data-flow.md), việc nào đã xong nằm ở [tiến độ](workflow.md#tiến-độ-sản-phẩm).

## Hệ thống gồm những gì

**Phạm vi đang làm:** cả tầng dưới khán đài Đông, gồm Khu A (phía Nam, 1.560 ghế, 3 lối ra), Khu VIP (ở giữa, 951 ghế, 2 lối ra) và Khu B (phía Bắc, 1.206 ghế, 2 lối ra). Tổng 3.717 ghế trong mô phỏng, 7 lối ra, chưa trừ chỗ làm khoang xe lăn. Mặt bằng tham khảo bản vẽ. [Năm kịch bản đang dùng](kiem-chung.md#8-năm-kịch-bản-trên-cả-khán-đài) chạy chung cả ba khu.

**Ý chính:** web xếp lượt vào hàng đợi. Máy chạy mô phỏng lấy lượt ra làm, ghi tiến độ và trả kết quả. Một lượt kín ghế trước đây mất khoảng 12 phút trên máy chạy thử. Để kết luận một phương án của một khu đạt, cần ít nhất 10 lượt.

![Bốn phần của hệ thống: trang web, bộ điều phối, kho dữ liệu, phần mô phỏng](hinh/kien-truc.png)

**Cách đọc:** đi theo số từ 1 đến 6. Hàng mũi tên trên là yêu cầu đi vào, hàng dưới là kết quả trả về.

1. Kỹ sư chọn một khu hoặc cả tầng, chọn cửa bị chặn và sự cố nếu có.
2. Bộ điều phối kiểm mặt bằng, khán giả và lối ra rồi ghi các lượt cần chạy vào kho dữ liệu.
3. Phần mô phỏng lấy từng lượt ra chạy.
4. Chạy xong lượt nào thì ghi kết quả lượt đó. Lượt nào dở thì chỉ chạy lại lượt đó.
5. Với một khu, bộ điều phối gộp các lượt, tính kết quả từng nhóm và xem đã đủ lượt để kết luận chưa.
6. Kỹ sư gửi phiếu phân luồng. Người khác có quyền duyệt hoặc trả lại kèm lý do.

## Chạy chung cả tầng

Trang **Cả tầng** có hai cách xem. Mặc định, web chiếu cùng lúc các lượt kín ghế chạy riêng từng khu, mở mọi lối. Người ở hai khu không gặp nhau trong các lượt này.

Chọn **Chạy chung các khu** để ghép ít nhất hai khu đã có vị trí trên cùng mặt bằng. Người đi bộ có thể sang lối ra khu bên cạnh nếu có đường nối. Lượt chung dùng cùng hàng đợi với lượt riêng. Bảng kết quả tính theo khu ghế ban đầu. Bản 3D và chỗ ùn tính theo nơi người đó đang đứng.

**Đã nối:** [lakehouse](data-flow.md#nối-với-lakehouse), gửi vé, sự kiện và số đếm camera qua API vào PostgreSQL. Cả ba đều là số giả lập.

**Chưa nối với bên ngoài:** hệ thống vé và camera thật của sân. Trang **Hỏi số liệu** đã có, cần khóa Gemini mới trả lời được.

## Phạm vi

**Làm:** mô phỏng một khu hoặc nhiều khu cùng tầng. Xe lăn có khoang và lối phẳng riêng nếu mặt bằng có bố trí. Có thể thử vật rơi, đèn LED chỉ đường vòng hoặc [vùng cháy](vung-chay.md). Khói, khí độc và nhiệt bức xạ chỉ tính khi người dùng nhập số liệu cháy. Mức 15.000 người là mục tiêu thiết kế.

**Không làm ở giai đoạn này:** mô phỏng cả sân, tính lửa lan và đường đi của khói, tự điều khiển sơ tán tại sân hay nhận diện khuôn mặt.
