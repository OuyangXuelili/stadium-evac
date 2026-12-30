"""Các luật kiểm tra số đếm camera, chạy trước khi ghi vào kho và trước khi gửi.
Chạy riêng file này để thử: mỗi bảng số cố tình làm sai phải bị bắt."""
from collections import Counter, defaultdict
from datetime import datetime, timedelta

from kiem_su_kien import VN

TOLERANCE = 0.05  # engine chỉ tự nhận số camera khi lệch không quá 5% so với số người đã vào


def net_by_area(rows, area_of_exit):
    """Tổng vào trừ tổng ra của từng khu."""
    net = Counter()
    for r in rows:
        net[area_of_exit[r["exit_id"]]] += r["count_in"] - r["count_out"]
    return net


def check_camera(rows, area_of_exit, entered, match_day):
    """Trả về danh sách (lối hoặc khu, lý do). Danh sách trống là đạt.
    area_of_exit: {"A-1": "A"}; entered: {"A": số người đã vào}; match_day: ngày diễn ra trận, dạng 2026-12-31."""
    start = datetime.fromisoformat(match_day).replace(tzinfo=VN)
    end = start + timedelta(days=2)  # engine nhận tới hết ngày hôm sau
    errors, by_exit = [], defaultdict(list)
    for r in rows:
        door, first, last = r["exit_id"], r["start_time"], r["end_time"]
        if door not in area_of_exit:
            errors.append((door, "lối ra không có trong mặt bằng"))
        if any(type(r[c]) is not int or r[c] < 0 for c in ("count_in", "count_out")):
            errors.append((door, "số đếm phải là số nguyên từ 0 trở lên"))
        if first.tzinfo is None or last.tzinfo is None:
            errors.append((door, "giờ thiếu múi giờ"))
        elif last <= first:
            errors.append((door, "giờ kết thúc không sau giờ bắt đầu"))
        elif first < start or last >= end:
            errors.append((door, "giờ nằm ngoài trận"))
        else:
            by_exit[door].append((first, last))
    for door, spans in by_exit.items():
        spans.sort()
        if any(after[0] < before[1] for before, after in zip(spans, spans[1:])):
            errors.append((door, "hai khoảng đếm chồng giờ"))
    errors += [(door, "lối ra chưa có số đếm") for door in area_of_exit if door not in {r["exit_id"] for r in rows}]
    if errors:
        return errors  # số còn sai thì chưa cộng theo khu được
    net = net_by_area(rows, area_of_exit)
    return [(area, f"lệch quá 5%: camera {net[area]}, đã vào {count}") for area, count in entered.items()
            if abs(net[area] - count) > TOLERANCE * count]


if __name__ == "__main__":
    day, doors, entered = "2026-12-31", {"A-1": "A", "A-2": "A"}, {"A": 100}

    def row(door, first, last, into, out=0):
        first, last = (datetime.fromisoformat(f"{day}T{t}:00+07:00") for t in (first, last))
        return {"exit_id": door, "start_time": first, "end_time": last, "count_in": into, "count_out": out}

    one, two, other = row("A-1", "18:00", "18:15", 40), row("A-1", "18:15", "18:30", 20, 2), row("A-2", "18:00", "18:15", 41)
    must_catch = {
        "lối ra không có trong mặt bằng": [one, two, other | {"exit_id": "C-1"}],
        "số đếm phải là số nguyên từ 0 trở lên": [one, two, other | {"count_out": -1}],
        "giờ thiếu múi giờ": [one, two, other | {"start_time": other["start_time"].replace(tzinfo=None)}],
        "giờ kết thúc không sau giờ bắt đầu": [one, two, other | {"end_time": other["start_time"]}],
        "giờ nằm ngoài trận": [one, two, other | {"end_time": other["end_time"] + timedelta(days=5)}],
        "hai khoảng đếm chồng giờ": [one, two | {"start_time": two["start_time"] - timedelta(minutes=5)}, other],
        "lối ra chưa có số đếm": [one, two],
        "lệch quá 5%": [one, two, other | {"count_in": 30}],
    }
    must_pass = {
        "số đúng, hai khoảng liền nhau": [one, two, other],
        "lệch đúng 5%": [one, two, other | {"count_in": 37}],
        "khoảng không có ai đi qua": [one, two, other, row("A-2", "18:15", "18:30", 0)],
    }
    failed = 0
    for name, rows in must_catch.items():
        ok = any(name in reason for _, reason in check_camera(rows, doors, entered, day))
        failed += not ok
        print("ĐẠT " if ok else "TRƯỢT", "bắt được:", name)
    for name, rows in must_pass.items():
        ok = check_camera(rows, doors, entered, day) == []
        failed += not ok
        print("ĐẠT " if ok else "TRƯỢT", "cho qua:", name)
    raise SystemExit(bool(failed))
