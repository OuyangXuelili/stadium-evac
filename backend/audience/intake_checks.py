"""Kiểm mọi vé, sự kiện, camera của một đợt cùng lúc: hai vé một ghế, đi kèm vé không có, khoảng đếm chồng giờ, ghép cặp, dòng thời gian.

Nhận: các dòng sạch từ intake_rows.py. Trả: chỗ cần sửa, các cặp đi cùng, việc của từng vé theo phút. Không đọc database."""
from collections import Counter, defaultdict
from datetime import datetime

from db import Intake

from . import headcount as counting
from .intake_rows import LOCAL, minute


def label(t: dict) -> str:
    return f"khối {t['block']}, hàng {t['row']}, ghế {t['seat_number']}"


def live(tickets: dict[str, dict]) -> dict[str, dict]:
    return {k: t for k, t in tickets.items() if not t.get("cancelled")}


def trouble(tickets: dict[str, dict]) -> list[tuple[str, str, str]]:
    """[(khóa của vé, cột, lý do)]: hai vé một ghế, hoặc vé đi kèm không tồn tại."""
    found, taken = [], {}
    for k, t in live(tickets).items():
        if taken.setdefault((t["block"], t["row"], t["seat_number"]), k) != k:
            found.append((k, "seat_number", f"{label(t)} đang có hai vé"))
        if t["companion_ticket_id"] == k:
            found.append((k, "companion_ticket_id", f"vé ở {label(t)} ghi đi kèm với chính nó"))
        elif t["companion_ticket_id"] and t["companion_ticket_id"] not in tickets:
            found.append((k, "companion_ticket_id", f"vé ở {label(t)} ghi đi kèm một vé không có trong danh sách"))
    return found


def overlaps(counts: list[dict]) -> list[str]:
    """Hai khoảng đếm chồng giờ ở cùng một lối sẽ tính người hai lần. Khoảng đã sửa về 0 thì bỏ qua."""
    found, last = [], {}
    for c in sorted((c for c in counts if c["count_in"] or c["count_out"]), key=lambda c: c["start_time"]):
        before = last.get(c["exit_id"])
        if before and c["start_time"] < before["end_time"]:
            found.append(f"Lối {c['exit_id']}: khoảng bắt đầu {hour(c['start_time'])} chồng lên khoảng bắt đầu {hour(before['start_time'])}")
        if not before or c["end_time"] > before["end_time"]:
            last[c["exit_id"]] = c
    return found


def hour(at: str) -> str:
    return f"{datetime.fromisoformat(at).astimezone(LOCAL):%H:%M:%S ngày %d/%m}"


def pairs(tickets: dict[str, dict], area) -> tuple[dict[str, str], list[str]]:
    """Mô phỏng chỉ ghép được hai người một cặp, ngồi cùng khu. Ưu tiên người cần hỗ trợ, rồi trẻ em. Phần còn lại ghi thành ghi chú."""
    mate, left = {}, Counter()
    here = live(tickets)
    order = sorted((k for k, t in here.items() if t["companion_ticket_id"]), key=lambda k: (
        not here[k]["support"], here[k]["age_group"] != "child", here[k]["block"], here[k]["row"], here[k]["seat_number"]))
    for k in order:
        other = here[k]["companion_ticket_id"]
        if mate.get(k) == other:
            continue
        if other not in here:
            left["đi kèm một vé đã hủy"] += 1
        elif area(here[k]) != area(here[other]):
            left["đi kèm một vé ở khu khác"] += 1
        elif k in mate or other in mate:
            left["đi kèm một người đã có cặp"] += 1
        else:
            mate[k], mate[other] = other, k
    return mate, [f"{n} vé {why}, mô phỏng như người đi một mình" for why, n in left.items()]


def timeline(item: Intake, events: list[dict]) -> dict[str, dict]:
    """{vé: {"gate": (cổng, phút) hoặc None, "events": [(phút, loại)], "last": sự kiện ở ghế mới nhất}}.
    Trong cùng một phút chỉ giữ việc cuối cùng ở ghế, vì bảng lưu tính theo phút."""
    found = defaultdict(lambda: {"gate": None, "events": set(), "seat": {}, "last": None})
    for e in sorted(events, key=lambda e: (e["occurred_at"], counting.EVENTS.index(e["event_type"]))):
        one, at = found[e["ticket_id"]], minute(item, e["occurred_at"])
        if e["event_type"] == "ticket_scan":
            one["gate"] = one["gate"] or (e["location"] or None, at)
        elif e["event_type"] == "face_scan":
            one["events"].add((at, "face_scan"))
        else:
            one["seat"][at] = one["last"] = e["event_type"]
    return {k: {"gate": v["gate"], "last": v["last"], "events": sorted({*v["events"], *v["seat"].items()})} for k, v in found.items()}


def problems(tickets: dict[str, dict], counts: list[dict]) -> list[str]:
    return [m[0].upper() + m[1:] for _, _, m in trouble(tickets)] + overlaps(counts)
