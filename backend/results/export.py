"""Xuất kết quả từng lượt ra CSV để người khác tự tính lại kết luận.

Nhận: các lượt đã chạy, danh sách khách. Trả: nội dung file CSV."""
import csv
import io

COLUMNS = ("scenario", "mode", "engine_version", "input_hash", "seed", "status", "area", "people", "total_time_seconds", "remaining", "limit_seconds")


def text(value) -> str:
    """Tên do người dùng đặt: chặn Excel hiểu nhầm thành công thức."""
    value = str(value or "")
    return "'" + value if value.startswith(tuple("=+-@\t\r")) else value


def guests_csv(rows: list[dict]) -> bytes:
    """Danh sách khách của một kịch bản, mỗi người một dòng. Không có mã vé hay thông tin cá nhân."""
    out = io.StringIO()
    write = csv.DictWriter(out, ["area", "seat_class", "seat", "group", "companion_seat", "release_order", "suggested_exit", "staff_escort"], lineterminator="\r\n")
    write.writeheader()
    write.writerows({k: text(v) if isinstance(v, str) else v for k, v in r.items()} for r in rows)
    return ("\ufeff" + out.getvalue()).encode()


def runs_csv(option: dict, limit: float | None) -> bytes:
    """option: như Workflow.describe trả về. Mỗi lượt một dòng area = all, thêm một dòng cho từng khu nếu có chia khu.
    Lượt còn người kẹt thì thời gian là lúc dừng, không phải lúc ra hết: xem cột remaining."""
    out = io.StringIO()
    write = csv.writer(out, lineterminator="\r\n")
    write.writerow(COLUMNS)
    head = [text(option.get("context")), option["request"]["mode"]]
    for r in sorted(option["runs"], key=lambda r: r["seed"]):
        done = r["summary"] if r["status"] == "done" and r["summary"] and "total_time" in r["summary"] else None
        row = [*head, r["engine_version"], option["input_hash"] or "", r["seed"], r["status"]]
        write.writerow([*row, "all", option["people"], *([done["total_time"], done.get("remaining", r["remaining"]), limit or ""] if done else ["", "", limit or ""])])
        for name, a in (done or {}).get("areas", {}).items():
            write.writerow([*row, text(name), a["people"], "" if a["total_time"] is None else a["total_time"], a["remaining"], a.get("limit") or limit or ""])
    return ("\ufeff" + out.getvalue()).encode()
