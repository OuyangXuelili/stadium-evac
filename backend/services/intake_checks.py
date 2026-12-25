"""Kiểm mọi vé, sự kiện, camera của một đợt cùng lúc: hai vé một ghế, đi kèm vé không có, khoảng đếm chồng giờ, ghép cặp, dòng thời gian.

Nhận: các dòng sạch từ intake_rows.py. Trả: chỗ cần sửa, các cặp đi cùng, việc của từng vé theo phút. Không đọc database."""
from collections import Counter, defaultdict
from datetime import datetime

from db import Intake

from . import headcount as counting
from .intake_rows import LOCAL, minute


def label(t: dict) -> str:
    return f"khối {t['khoi']}, hàng {t['hang']}, ghế {t['so_ghe']}"


def live(tickets: dict[str, dict]) -> dict[str, dict]:
    return {k: t for k, t in tickets.items() if not t.get("huy")}


def trouble(tickets: dict[str, dict]) -> list[tuple[str, str, str]]:
    """[(khóa của vé, cột, lý do)]: hai vé một ghế, hoặc vé đi kèm không tồn tại."""
    found, taken = [], {}
    for k, t in live(tickets).items():
        if taken.setdefault((t["khoi"], t["hang"], t["so_ghe"]), k) != k:
            found.append((k, "so_ghe", f"{label(t)} đang có hai vé"))
        if t["di_kem"] == k:
            found.append((k, "ma_ve_di_kem", f"vé ở {label(t)} ghi đi kèm với chính nó"))
        elif t["di_kem"] and t["di_kem"] not in tickets:
            found.append((k, "ma_ve_di_kem", f"vé ở {label(t)} ghi đi kèm một vé không có trong danh sách"))
    return found


def overlaps(counts: list[dict]) -> list[str]:
    """Hai khoảng đếm chồng giờ ở cùng một lối sẽ tính người hai lần. Khoảng đã sửa về 0 thì bỏ qua."""
    found, last = [], {}
    for c in sorted((c for c in counts if c["vao"] or c["ra"]), key=lambda c: c["tu"]):
        before = last.get(c["loi_ra"])
        if before and c["tu"] < before["den"]:
            found.append(f"Lối {c['loi_ra']}: khoảng bắt đầu {hour(c['tu'])} chồng lên khoảng bắt đầu {hour(before['tu'])}")
        if not before or c["den"] > before["den"]:
            last[c["loi_ra"]] = c
    return found


def hour(at: str) -> str:
    return f"{datetime.fromisoformat(at).astimezone(LOCAL):%H:%M:%S ngày %d/%m}"


def pairs(tickets: dict[str, dict], area) -> tuple[dict[str, str], list[str]]:
    """Mô phỏng chỉ ghép được hai người một cặp, ngồi cùng khu. Ưu tiên người cần hỗ trợ, rồi trẻ em. Phần còn lại ghi thành ghi chú."""
    mate, left = {}, Counter()
    here = live(tickets)
    order = sorted((k for k, t in here.items() if t["di_kem"]), key=lambda k: (
        not here[k]["ho_tro"], here[k]["loai_ve"] != "tre_em", here[k]["khoi"], here[k]["hang"], here[k]["so_ghe"]))
    for k in order:
        other = here[k]["di_kem"]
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
    for e in sorted(events, key=lambda e: (e["thoi_gian"], counting.EVENTS.index(e["loai"]))):
        one, at = found[e["ve"]], minute(item, e["thoi_gian"])
        if e["loai"] == "quet_ve":
            one["gate"] = one["gate"] or (e["diem"] or None, at)
        elif e["loai"] == "quet_mat":
            one["events"].add((at, "quet_mat"))
        else:
            one["seat"][at] = one["last"] = e["loai"]
    return {k: {"gate": v["gate"], "last": v["last"], "events": sorted({*v["events"], *v["seat"].items()})} for k, v in found.items()}


def problems(tickets: dict[str, dict], counts: list[dict]) -> list[str]:
    return [m[0].upper() + m[1:] for _, _, m in trouble(tickets)] + overlaps(counts)
