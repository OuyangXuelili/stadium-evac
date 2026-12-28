"""Chốt số người của một đợt nhận theo từng khu, và trả kết quả mô phỏng cho bên gửi.

Chốt xong thì đi tiếp như mọi lần chốt khác (headcount.py, dataset.py), nên engine không cần biết dữ liệu tới bằng đường nào.

Nhận: mã đợt. Trả: số người đã chốt từng khu, kịch bản, thời gian từng lượt, bản ghi chuyển động."""
from collections import Counter, defaultdict
from time import time
from types import SimpleNamespace

from fastapi import HTTPException

from db import Headcount, Intake, Option, Scenario, Stand, StandVersion

from . import headcount as counting
from accounts.access import check
from accounts.auth import audit, require
from .intake import everything
from .intake_checks import live, pairs, problems, timeline
from .intake_rows import Plan, minute
from stands.spec import stand_of
from workflow import Workflow


def settle(w, key: str, name: str) -> dict:
    """Chốt số người từng khu từ dữ liệu đã nhận tới lúc này. Đợt nhận vẫn mở, chốt được nhiều lần."""
    item = w.find(Intake, key)
    require(w.actor, "engineer")
    plan = Plan(w.s, item.areas)
    for a in item.areas:
        version = w.find(StandVersion, a["version_id"])
        check(w.find(Stand, version.stand_id).current_id == version.id, f"Mặt bằng khu {a['code']} đã đổi, hãy mở đợt nhận mới rồi gửi lại")
    tickets, events, counts = everything(w.s, item)
    counts = [c for c in counts if c["vao"] or c["ra"]]  # khoảng đã sửa về 0 là đã bỏ, không phải đếm được 0 người
    if not live(tickets):
        counting.bad("Chưa nhận được vé nào")
    if not events:
        counting.bad("Chưa nhận được sự kiện nào")
    if wrong := problems(tickets, counts):
        more = len(wrong) - counting.SHOWN
        counting.bad("; ".join(wrong[:counting.SHOWN]) + (f"; và {more} lỗi khác" if more > 0 else ""))

    def area(t):
        return plan.seats[t["khoi"], t["hang"], t["so_ghe"]].area
    seen, strange = timeline(item, events), len({e["ve"] for e in events} - live(tickets).keys())
    mate, notes = pairs(tickets, area)
    if strange:
        notes.append(f"{strange} mã trong sự kiện không có vé hoặc vé đã hủy, đã bỏ qua")
    done, empty = [], []
    for code, a in plan.areas.items():
        sold = {k: {"seat": plan.seats[t["khoi"], t["hang"], t["so_ghe"]].idx, "mate": mate.get(k),
                    "group": counting.NEEDS[t["ho_tro"]] or counting.KINDS[t["loai_ve"]]}
                for k, t in sorted(live(tickets).items(), key=lambda x: (x[1]["khoi"], x[1]["hang"], x[1]["so_ghe"])) if area(t) == code}
        table = counting.anonymous(sold, {k: v["gate"] for k, v in seen.items() if v["gate"]}, {k: v["events"] for k, v in seen.items()})
        if not any(t["scanned"] for t in table):
            empty.append(code)
            continue
        into, out = Counter(), Counter()
        for c in counts:
            if plan.doors[c["loi_ra"]][0] == code:
                cell = counting.clock(minute(item, c["tu"])), plan.doors[c["loi_ra"]][1]
                into[cell] += c["vao"]  # bảng lưu tính theo phút, cùng phút thì cộng lại
                out[cell] += c["ra"]
        seats = [{"at": at, "door": d, "count_in": n, "count_out": out[at, d]} for (at, d), n in into.items()]
        version = w.find(StandVersion, a["version_id"])
        built = stand_of(version.spec)
        try:
            found = counting.compare(built, table, seats, notes)
        except HTTPException as e:
            counting.bad(f"Khu {code}: {e.detail}")
        found["files"] = [{"kind": kind, "sha256": counting.fingerprint(rows), "lines": len(rows)} for kind, rows in (
            ("tickets", table), ("events", [e for e in events if e["ve"] in sold]), ("camera", seats)) if rows]
        head = Headcount(organization_id=w.org, version_id=version.id, author_id=w.actor.user_id, name=f"{name}, khu {code}"[:120],
                         source="api", created=time(), notes=[], chosen=None, intake_id=item.id)
        w.save_count(head, found, built)
        w.s.flush()
        audit(w.s, w.actor, "headcount", head.id)
        done.append({"khu": code} | w.headcount(head))
    if not done:
        counting.bad("Không có vé nào khớp với sự kiện đã nhận")
    return {"da_chot": done, "chua_co_nguoi": empty}


def heads_of(w, item: Intake) -> list[Headcount]:
    return list(w.s.scalars(w.query(Headcount).where(Headcount.intake_id == item.id).order_by(Headcount.created)))


def settled(w, key: str) -> list[dict]:
    item = w.find(Intake, key)
    code = {a["version_id"]: a["code"] for a in item.areas}
    return [{"khu": code[h.version_id]} | w.headcount(h) for h in heads_of(w, item)]


def reader(s, item: Intake) -> Workflow:
    """Xem như tài khoản chỉ đọc: phiếu phân luồng chưa duyệt thì không thấy."""
    return Workflow(s, SimpleNamespace(id=None, user_id=None, organization_id=item.organization_id, role="viewer"))


def results(s, item: Intake) -> list[dict]:
    """Mọi lần chốt của đợt này, kịch bản dùng nó, và kết quả từng phương án."""
    w, code = reader(s, item), {a["version_id"]: a["code"] for a in item.areas}
    heads = heads_of(w, item)
    scenarios = list(s.scalars(w.query(Scenario).where(Scenario.headcount_id.in_([h.id for h in heads])).order_by(Scenario.name)))
    options = defaultdict(list)
    for o in w.describe_many(w.query(Option).where(Option.scenario_id.in_([i.id for i in scenarios])).order_by(Option.created)):
        times = (o["stats"] or {}).get("total_time")
        options[o["scenario_id"]].append({
            "id": o["id"], "cach_di": o["request"]["mode"], "so_nguoi": o["people"], "ket_luan": o["verdict"]["state"],
            "loi_cu": o["old_core"], "thoi_gian": times and {"trung_binh": times["mean"], "nhanh_nhat": times["min"], "cham_nhat": times["max"]},
            "luot": [{"id": r["id"], "seed": r["seed"], "trang_thai": r["status"], "con_lai": r["remaining"],
                      "thoi_gian": (r["summary"] or {}).get("total_time")} for r in o["runs"]]})
    return [{"khu": code[h.version_id], "id": h.id, "ten": h.name, "so_nguoi": sum((h.groups or {}).values()) if h.chosen else None,
             "nhom": h.groups, "ghi_chu": h.notes,
             "kich_ban": [{"id": i.id, "ten": i.name, "cua_bi_chan": i.blocked, "so_nguoi": i.people, "phuong_an": options[i.id]}
                          for i in scenarios if i.headcount_id == h.id]} for h in heads]


def frames(s, item: Intake, run: str) -> bytes:
    mine = {r["id"] for h in results(s, item) for i in h["kich_ban"] for o in i["phuong_an"] for r in o["luot"]}
    if run not in mine:
        raise HTTPException(404, "Đợt nhận này không có lượt chạy đó")
    return reader(s, item).frames(run)
