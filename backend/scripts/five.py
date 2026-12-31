"""Nam kich ban chon loc cua mot khu, va cac ban bien doi cua chung.

  python -m scripts.five                                 tao nam kich ban goc con thieu, in tinh trang
  python -m scripts.five --chay 10                       xep 10 luot cho moi cach di chua chay bang loi hien tai
  python -m scripts.five --bac 3 --hang 5-7 --giay 120   them ban bien doi: vat roi va chay o cho khac
  python -m scripts.five --chan 1,2 --muc 75             them ban bien doi: chan loi khac, 75% so ghe

Moi kich ban chi khac kich ban 1 mot dieu nen so duoc voi no. Kich ban nao khong dinh toi thu vua doi thi giu nguyen,
khong tao ban trung. Cho dat su co tinh tu mat bang dang dung, nen doi ban ve thi chay lai lenh la du.
Lenh nay chi xep hang, mo worker.py thi moi chay."""
import argparse
import sys
from dataclasses import dataclass
from types import SimpleNamespace

from fastapi import HTTPException
from pydantic import ValidationError
from sqlalchemy import select

from audience import dataset
from db import Headcount, Member, Scenario, migrate, session
from evac.audience import split
from evac.layout.stairwell import levels_of
from evac.layout.wheelchair import places
from evac.layout.zones import suggest_plan, zone_sizes
from stands.spec import stand_of
from workflow import ScenarioInput, Workflow

from .library import order

# Giả định, chưa có nguồn: giây xảy ra sự cố, bề rộng vùng cháy, số giây đợt sau được báo chậm hơn
AT, FIRE_HALF, HEAD_START = 60, 1.0, 30.0
CODES = {1: "KB-01", 2: "KB-02", 3: "KB-03", 4: "KB-04", 5: "KB-05"}
FIRST = [["nguy_hiem", "khuyet_tat"]]  # khu có cháy và người khó đi lại ra trước, nguồn ở scenarios/situation.py


@dataclass(frozen=True)
class Change:
    """Thứ muốn đổi so với bản gốc. Bỏ trống thì tính từ mặt bằng."""
    blocked: tuple[str, ...] = ()
    aisle: int | None = None
    rows: tuple[int, int] | None = None
    at: float = AT
    level: int = 100  # phần trăm số ghế có người


def middle(stand) -> tuple[int, tuple[int, int]]:
    """Lối bậc giữa khán đài và ba hàng ở khoảng giữa lối đó: người ở trên lẫn dưới chỗ chặn đều có mặt."""
    rows = len(levels_of(stand.seats))
    start = max(1, round(rows * 0.4))
    return (len(stand.lanes) + 1) // 2, (start, min(rows, start + 2))


def hardest(stand) -> str:
    """Lối mà mất nó thì một lối còn lại phải gánh nhiều người nhất, tính theo phiếu đề xuất."""
    size = zone_sizes(stand)

    def crush(shut):
        load = dict.fromkeys(stand.exits, 0)
        for zone, door in suggest_plan(stand, [d for d in stand.exits if d != shut]).items():
            load[door] += size[zone]
        return max(load.values())
    return max(stand.exits, key=crush) if len(stand.exits) > 1 else next(iter(stand.exits))


def crowd(w: Workflow, version, stand, level: int, chairs: bool) -> str:
    """Mã lần chốt số người, đã có thì dùng lại. Khu có khoang xe lăn thì chỉ kịch bản 3 có xe lăn."""
    bay = places(stand)
    name = f"Bộ tính sẵn, {level}% số ghế" + ((f", {bay} xe lăn" if chairs else ", không xe lăn") if bay else "")
    head = w.s.scalar(w.query(Headcount).where(Headcount.version_id == version.id, Headcount.name == name))
    if head:
        return head.id
    if level == 100 and not bay:
        return w.create_headcount(name, "full")["id"]
    counts = split(len(stand.seats) * level // 100)
    if bay:  # người đi cùng xe lăn được trừ khỏi số người lớn, nên cộng thêm để khán giả trên ghế không đổi
        counts |= {"wheelchair": bay * chairs, "adult": counts["adult"] + bay * chairs}
    return w.create_headcount(name, "mix", counts=counts)["id"]


def plans(w: Workflow, change: Change):
    """Năm kịch bản của khu đang chọn: (số, tên, dữ liệu kịch bản, các cách chạy, lý do nếu khu này không thử được)."""
    _, version = w.product_stand()
    stand = stand_of(version.spec)
    lane, rows = middle(stand)
    lane, (low, high) = lane if change.aisle is None else change.aisle, change.rows or rows
    shut = list(change.blocked) or [hardest(stand)]
    where = f"lối bậc {lane}, hàng {low} đến {high}, giây {change.at:g}"
    full = "" if change.level == 100 else f", {change.level}% số ghế"
    vip = any(a["seat_class"] == "vip" for a in dataset.areas(w.s, version.id))
    x = stand.lanes[lane - 1] if 0 < lane <= len(stand.lanes) else 0.0
    spot = {"row_from": low, "row_to": high, "at": change.at}
    burning = {"kind": "fire", "left": x - FIRE_HALF, "right": x + FIRE_HALF} | spot
    both, orders = ["nearest", "plan"], [None, FIRST, *([[["vip"]]] if vip else [])]
    lanes = "" if 0 < lane <= len(stand.lanes) else f"mặt bằng không có lối bậc {lane}"
    hazards = lanes or ("" if stand.tunnels else "mỗi lối bậc phải có hầm hoặc cầu thang riêng mới thử được cháy, vật rơi")
    return version, stand, [
        (1, f"Mở mọi lối{full}", {}, False, [(m, None) for m in both], ""),
        (2, f"Chặn lối {', '.join(shut)}{full}", {"blocked": shut}, False, [(m, None) for m in both],
         "" if len(stand.exits) > 1 else "khu này chỉ có một lối ra"),
        (3, "Có người dùng xe lăn" + (f", chặn lối {', '.join(change.blocked)}" if change.blocked else "") + full,
         {"blocked": list(change.blocked)}, True, [("nearest", None)], "" if places(stand) else "mặt bằng chưa có khoang xe lăn"),
        (4, f"Vật rơi ở {where}{full}", {"incident": {"aisle": lane} | spot}, False, [("nearest", None), ("led", None)], hazards),
        (5, f"Cháy ở {where}, so thứ tự ra{full}", {"incident": burning}, False,
         [("nearest", o and {"order": o, "head_start": HEAD_START}) for o in orders], hazards)]


def prepare(w: Workflow, change: Change = Change()):
    """Tạo kịch bản còn thiếu. Trả (số, tên, kịch bản hoặc None, các cách chạy, lý do không tạo được)."""
    version, stand, found = plans(w, change)
    for number, name, extra, chairs, ways, why in found:
        name = f"{CODES[number]}, {name[0].lower()}{name[1:]}"  # tên cũ và mới ở docs/kiem-chung.md, hiện trên màn chiếu và video
        scenario = None
        if not why:
            try:
                body = ScenarioInput(name=name, headcount_id=crowd(w, version, stand, change.level, chairs), **extra)
                scenario = same(w, version.id, body) or w.find(Scenario, made(w, version.id, body))
            except HTTPException as e:
                why = str(e.detail)
            except ValidationError as e:
                why = e.errors()[0]["msg"].removeprefix("Value error, ")
        yield number, scenario.name if scenario else name, scenario, ways, why


def made(w: Workflow, version_id: str, body: ScenarioInput) -> str:
    scenario = w.create_scenario(version_id, body)
    w.s.flush()
    return scenario.id


def same(w: Workflow, version_id: str, body: ScenarioInput) -> Scenario | None:
    """Kịch bản đã có với đúng nội dung này. So nội dung chứ không so tên, vì tên người dùng đặt sao cũng được."""
    hazard = body.incident and body.incident.model_dump()
    for s in w.s.scalars(w.query(Scenario).where(Scenario.version_id == version_id, Scenario.headcount_id == body.headcount_id)):
        if sorted(s.blocked) == sorted(body.blocked) and s.incident == hazard and not s.narrowed:
            return s
    return None


def rows_of(text: str) -> tuple[int, int]:
    low, _, high = text.partition("-")
    return int(low), int(high or low)


def main(org_id: str = "initial") -> None:
    ask = argparse.ArgumentParser(description="Năm kịch bản chọn lọc và các bản biến đổi")
    ask.add_argument("--chay", type=int, default=0, help="số lượt cho mỗi cách đi, 0 là chỉ tạo kịch bản")
    ask.add_argument("--khu", help="tên khu, bỏ trống là khu mặc định")
    ask.add_argument("--chan", default="", help="lối bị chặn ở kịch bản 2 và 3, ví dụ 1,2")
    ask.add_argument("--bac", type=int, help="lối bậc có vật rơi, có cháy")
    ask.add_argument("--hang", type=rows_of, help="các hàng bị chặn, ví dụ 5-7")
    ask.add_argument("--giay", type=float, default=AT, help="giây xảy ra sự cố, tính từ hiệu lệnh")
    ask.add_argument("--muc", type=int, default=100, choices=range(1, 101), metavar="1..100", help="phần trăm số ghế có người")
    args = ask.parse_args()
    change = Change(tuple(d for d in args.chan.split(",") if d), args.bac, args.hang, args.giay, args.muc)
    with session() as s:
        author = s.scalar(select(Member).where(Member.organization_id == org_id, Member.role == "engineer"))
        if not author:
            raise SystemExit("Chưa có tài khoản kỹ sư nào")
        actor = SimpleNamespace(organization_id=org_id, user_id=author.user_id, role="engineer")
        stands = Workflow(s, actor).product_stands()
        stand = next((x for x in stands if x.name == args.khu), None) if args.khu else None
        if args.khu and not stand:
            raise SystemExit("Không có khu tên này. Các khu đang có: " + ", ".join(x.name for x in stands))
        w, total = Workflow(s, actor, stand.id if stand else None), 0
        for _, name, scenario, ways, why in prepare(w, change):
            new = sum(order(w, scenario, mode, args.chay, first) for mode, first in ways) if scenario and args.chay else 0
            total += new
            print(f"{name}: " + (f"không tạo được, {why}" if why else f"{scenario.people} người" + (f", xếp thêm {new} lượt" if new else "")))
        s.commit()
        print(f"Đã xếp {total} lượt. Mở worker.py để chạy." if total else "Không có lượt mới.")


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    migrate()
    main()
