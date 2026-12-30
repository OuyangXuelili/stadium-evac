# Chạy lakehouse trên máy khác

Dữ liệu khách, vé, sự kiện và số đếm camera đều là **giả lập**. Nguồn từng con số ở [NGUON-THONG-SO.md](NGUON-THONG-SO.md), thiết kế bảng ở [bang.sql](../bang.sql).

Cần có Docker Desktop, [uv](https://docs.astral.sh/uv/) và file `mat_bang/mat-bang.json` ở gốc dự án. File mặt bằng không có trên Git, nhận riêng từ nhóm. Mọi lệnh dưới đây gõ trong PowerShell, ở thư mục `du_lieu/lakehouse`.

**1. Tạo khóa riêng cho máy này.** Lệnh chép `s3config.mau.json` thành `s3config.json` với khóa ngẫu nhiên, đã có file rồi thì báo lỗi chứ không ghi đè. Không đưa `s3config.json` lên Git.

```powershell
uv run --no-project --python 3.12 python -c "import json, secrets; c = json.load(open('s3config.mau.json')); k = c['identities'][0]['credentials'][0]; k.update(accessKey=secrets.token_hex(10), secretKey=secrets.token_hex(20)); json.dump(c, open('s3config.json', 'x'), indent=1)"
```

**2. Bật kho.** Chờ khoảng 10 giây sau khi lệnh chạy xong.

```powershell
docker compose up -d
```

**3. Tạo dữ liệu, đúng thứ tự này.** File sau đọc bảng của file trước, nên chạy lại một file thì chạy lại cả các file đứng sau nó.

```powershell
foreach ($f in 'ghe', 'doi_chieu', 've', 'su_kien', 'camera') { uv run --no-project --python 3.12 --with-requirements requirements.txt python -X utf8 "$f.py"; if ($LASTEXITCODE) { break } }
```

Đạt khi `doi_chieu.py` in `KHỚP`, và `camera.py` in ba khu lệch không quá 5%. Dòng `Delete operation did not match any records` ở lần chạy đầu là bình thường.

**4. Gửi sang engine.** Engine phải đang mở và đã mở một đợt nhận cho ngày 2026-12-31. Bỏ `--that` thì chỉ gửi thử. Engine ở địa chỉ khác `http://127.0.0.1:8080` thì đặt `$env:EVAC_MAY` trước.

```powershell
uv run --no-project --python 3.12 --with-requirements requirements.txt python -X utf8 gui.py <mã đợt> --that
```

Lệnh sẽ hỏi khóa ghi. Đạt khi dòng cuối là `ĐẠT`.

Thử các luật kiểm tra dữ liệu: chạy `kiem_tra.py`, `kiem_su_kien.py`, `kiem_camera.py` theo cách ở bước 3. Ba file này không cần bật kho.
