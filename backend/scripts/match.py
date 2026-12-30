"""Điều khiển một đợt nhận dữ liệu của trận đấu: mở đợt, xem tình trạng, chốt số người, chạy mô phỏng, đóng đợt.

    uv run python -m scripts.match mo --ten "Trận thử" --ngay 2026-12-25   in địa chỉ, mã đợt, khóa ghi, khóa đọc
    uv run python -m scripts.match xem  --dot <mã đợt>                     số vé, số đã vào từng khu, chỗ cần sửa
    uv run python -m scripts.match chot --dot <mã đợt>                     chốt số người của từng khu
    uv run python -m scripts.match chay --dot <mã đợt> --luot 2            chạy lần chốt mới nhất của từng khu
    uv run python -m scripts.match khoa --dot <mã đợt> --loai ghi          cấp khóa mới, khóa cũ hết dùng được
    uv run python -m scripts.match dong --dot <mã đợt>                     không nhận thêm dữ liệu

API phải đang mở. Dùng tài khoản kỹ sư: tên đọc từ EVAC_USER, mật khẩu từ EVAC_PASSWORD, chưa đặt thì lệnh sẽ hỏi.
Khóa chỉ hiện một lần. Gửi riêng cho người cần, đừng đưa lên Git.
"""
import argparse
import os
import socket
import sys
from datetime import date
from getpass import getpass

import httpx


def answer(r) -> dict | list:
    """Câu trả lời của API; lỗi thì dừng và in lý do."""
    if r.is_success:
        return r.json()
    try:
        raise SystemExit(f"Chưa làm được: {r.json()['detail']}")
    except (ValueError, KeyError):
        raise SystemExit(f"API trả lỗi {r.status_code}") from None


def enter(c, user: str, password: str) -> None:
    c.headers["x-csrf-token"] = "login"
    c.headers["x-csrf-token"] = answer(c.post("auth/login", json={"email": user, "password": password}))["csrf"]


def lan_address() -> str | None:
    """Địa chỉ của máy này trong mạng nội bộ. Chỉ hỏi hệ điều hành sẽ đi ra bằng đường nào, không gửi gì đi."""
    with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as s:
        try:
            s.connect(("10.255.255.255", 1))
            return s.getsockname()[0]
        except OSError:
            return None


def open_match(c, name: str, day: str, say=print) -> dict:
    found = answer(c.post("intakes", json={"name": name, "match_date": day}))
    say(f"Mã đợt:   {found['id']}\nKhóa ghi: {found['write_key']}\nKhóa đọc: {found['read_key']}")
    say(f"Các khu:  {', '.join(found['areas'])}. Nhận sự kiện từ 0 giờ ngày {found['match_date']} tới hết ngày hôm sau, giờ Việt Nam.")
    return found


def show(c, key: str, submitted: str, say=print) -> dict:
    """Tình trạng đọc bằng khóa của đợt, giống như bên gửi nhìn thấy."""
    found = answer(c.get(f"intakes/{key}/status", headers={"X-API-Key": submitted}))
    say(f"{found['tickets']} vé, {found['events']} sự kiện, mới nhất {found['latest_event'] or 'chưa có'}")
    for k in found["by_area"]:
        say(f"  khu {k['area']}: {k['tickets']} vé, {k['entered']} đã vào, {k['in_seat']} ở ghế, {k['left_seat']} rời ghế")
    for wrong in found["must_fix"]:
        say(f"  cần sửa: {wrong}")
    return found


def settle(c, key: str, name: str, say=print) -> list[dict]:
    found = answer(c.post(f"intakes/{key}/headcounts", json={"name": name}))
    for h in found["headcounts"]:
        say(f"Khu {h['area']}: " + (f"{h['total']} người, lấy theo {'camera' if h['chosen'] == 'camera' else 'vé'}" if h["chosen"] else
            f"CHƯA CHỐT, vé {h['scanned']} và camera {h['camera']} lệch nhau quá 5%. Mở trang Khán giả của khu này để chọn nguồn"))
        for note in h["notes"]:
            say(f"  ghi chú: {note}")
    if found["empty_areas"]:
        say(f"Chưa có ai vào: khu {', '.join(found['empty_areas'])}")
    return found["headcounts"]


def play(c, key: str, repeats: int, say=print) -> list[str]:
    """Lập kịch bản mở hết lối cho lần chốt mới nhất của từng khu rồi xếp lượt vào hàng đợi. Trả về mã các phương án."""
    latest = {}
    for h in answer(c.get(f"intakes/{key}/headcounts")):  # cũ trước, mới sau
        latest[h["area"]] = h
    if not latest:
        raise SystemExit("Đợt này chưa chốt số người, hãy chạy lệnh chot trước")
    done = []
    for area, h in latest.items():
        if not h["chosen"]:
            say(f"Khu {area}: bỏ qua, vé và camera còn lệch nhau")
            continue
        scenario = answer(c.post(f"stand-versions/{h['version_id']}/scenarios", json={"name": h["name"], "headcount_id": h["id"]}))
        done.append(answer(c.post(f"scenarios/{scenario['id']}/runs", json={"mode": "nearest", "repeats": repeats}))["id"])
        say(f"Khu {area}: đã xếp {repeats} lượt, {scenario['people']} người")
    return done


def main():
    sys.stdout.reconfigure(encoding="utf-8")
    p = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    p.add_argument("viec", choices=["mo", "xem", "chot", "chay", "khoa", "dong"])
    p.add_argument("--may", default="http://127.0.0.1:8001")
    p.add_argument("--dot")
    p.add_argument("--ten", default="Trận thử")
    p.add_argument("--ngay", default=date.today().isoformat())
    p.add_argument("--luot", type=int, default=2)
    p.add_argument("--loai", choices=["ghi", "doc"], default="ghi")
    a = p.parse_args()
    if a.viec != "mo" and not a.dot:
        p.error("cần --dot <mã đợt>")
    with httpx.Client(base_url=a.may + "/api/v1/", timeout=120) as c:
        try:
            c.get("auth/me")
        except httpx.ConnectError:
            raise SystemExit(f"Chưa gọi được API ở {a.may}. Hãy mở run.cmd trước") from None
        if a.viec == "xem":
            return show(c, a.dot, os.environ.get("EVAC_KHOA_DOC") or getpass("Khóa đọc: "))
        enter(c, os.environ.get("EVAC_USER") or input("Tài khoản kỹ sư: "), os.environ.get("EVAC_PASSWORD") or getpass("Mật khẩu: "))
        if a.viec == "mo":
            open_match(c, a.ten, a.ngay)
            print(f"Địa chỉ cho máy cùng wifi: http://{lan_address() or '<địa chỉ máy này>'}:{httpx.URL(a.may).port}\n"
                  "Chỉ gọi được khi API mở bằng: run.cmd wifi")
        elif a.viec == "chot":
            settle(c, a.dot, a.ten)
        elif a.viec == "chay":
            play(c, a.dot, a.luot)
        elif a.viec == "khoa":
            name, kind = {"ghi": ("ghi", "write"), "doc": ("đọc", "read")}[a.loai]
            print(f"Khóa {name} mới: {answer(c.post(f'intakes/{a.dot}/keys/{kind}'))[f'{kind}_key']}")
        else:
            answer(c.post(f"intakes/{a.dot}/close"))
            print("Đã đóng đợt nhận")


if __name__ == "__main__":
    main()
