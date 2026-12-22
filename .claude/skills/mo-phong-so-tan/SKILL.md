---
name: mo-phong-so-tan
description: Quy trình sửa, kiểm chứng và báo số liệu của lõi mô phỏng sơ tán (JuPedSim, PedPy). Dùng khi sửa bất cứ thứ gì trong backend/evac, đổi thông số đi bộ, gặp người bị kẹt, mô phỏng chậm, hoặc khi cần đưa thời gian sơ tán vào báo cáo.
---

# Mô phỏng sơ tán

## Sửa lõi `backend/evac`

Chạy trong `backend`, theo thứ tự:

1. `uv run pytest tests/test_stand.py tests/test_zones.py tests/test_rerouting.py`
2. `uv run python -m scripts.validate`: thí nghiệm thật 300 người, 185 giây. Đạt khi cả 3 lượt còn 0 người và lệch không quá 10%. Ngoài mức này thì không giữ thay đổi.
3. Nếu kết quả mô phỏng đổi, các con số cũ trong báo cáo và `docs/` đã lỗi thời. Chạy lại rồi mới dùng.

## Những điều đã thử, đừng lặp lại

- `DT` phải là 0,05 giây. Ở 0,1 giây có người bị đẩy ra ngoài mặt bằng và JuPedSim dừng.
- `WALL_PUSH` là 1. Mặc định 5 của JuPedSim làm hàng ghế kẹt cứng. Giảm lực đẩy giữa người với người thì kẹt nặng hơn.
- Người phải đi ra giữa lối đi trước, rồi mới hướng về cửa. Nhắm cửa ngay từ ghế sẽ kẹt ở góc hàng ghế.
- Mô phỏng chậm do số mép hàng ghế, không phải do code Python. Muốn nhanh thì chạy nhiều lượt song song.

## Báo số liệu

- So sánh hai phương án bằng cùng bộ seed, ít nhất 10 lượt. Ghi trung bình, nhanh nhất, chậm nhất.
- Chỉ nói "nhanh hơn" khi mọi cặp lượt cùng seed đều nhanh hơn.
- Lượt còn người kẹt phải báo riêng, không tính vào trung bình.
- Luôn ghi: khán đài giả định, thông số hiệu chỉnh theo một thí nghiệm. Không viết "đã chứng minh đúng" hay "an toàn".
