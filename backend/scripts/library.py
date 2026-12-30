"""Bo tinh huong tinh san cua moi khu: moi loi ra mo het hoac chan mot loi, ba muc khan gia.

  python -m scripts.library                    tao kich ban con thieu, in bang tinh trang
  python -m scripts.library --chay 10          xep 10 luot cho moi tinh huong chua chay bang loi hien tai
  python -m scripts.library --chay 10 --cach nearest,plan --khu "ten khu"

Lenh nay chi xep hang. Mo worker.py thi moi chay; cac luot nay nhuong luot nguoi dung vua bam tren web.
Chay lai lenh bao nhieu lan cung duoc, cai da co thi bo qua."""
import argparse
import sys
from types import SimpleNamespace

from sqlalchemy import select, update

from db import Headcount, Member, Option, Run, Scenario, StandVersion, migrate, session
from evac.audience import SHARES
from runs.request import CORE
from stands.spec import stand_of
from workflow import RunInput, ScenarioInput, Workflow

LEVELS = (100, 75, 50)  # phần trăm số ghế, lựa chọn của nhóm


def counts(total: int) -> dict[str, int]:
    """Chia nhóm tuổi cùng tỷ lệ với lúc kín ghế, phần lẻ cộng vào người lớn."""
    each = {g: int(total * share) for g, share in SHARES.items()}
    return each | {"adult": each["adult"] + total - sum(each.values())}


def situations(w: Workflow):
    """Các tình huống của khu đang chọn: (mức khán giả, lối bị chặn, kịch bản). Thiếu thì tạo."""
    _, version = w.product_stand()
    stand = stand_of(version.spec)
    doors, seats = list(stand.exits), len(stand.seats)
    blocked = [[], *([d] for d in doors)] if len(doors) > 1 else [[]]
    for level in LEVELS:
        crowd = f"Bộ tính sẵn, {level}% số ghế"
        head = w.s.scalar(w.query(Headcount).where(Headcount.version_id == version.id, Headcount.name == crowd))
        key = head.id if head else (w.create_headcount(crowd, "full") if level == 100 else
                                    w.create_headcount(crowd, "mix", counts=counts(seats * level // 100)))["id"]
        for shut in blocked:
            name = f"Tính sẵn {level}%, " + (f"chặn lối {shut[0]}" if shut else "mở mọi lối")
            find = w.query(Scenario).where(Scenario.version_id == version.id, Scenario.name == name)
            if not w.s.scalar(find):
                w.create_scenario(version.id, ScenarioInput(name=name, headcount_id=key, blocked=shut))
                w.s.flush()
            yield level, shut, w.s.scalar(find)


def order(w: Workflow, scenario: Scenario, mode: str, repeats: int, priority: dict | None = None) -> int:
    """Xếp hàng các lượt cho một tình huống. Đã có lượt bằng lõi hiện tại thì thôi, trả về 0."""
    done = w.s.scalars(select(Option).where(Option.scenario_id == scenario.id))
    if any(o.request["mode"] == mode and o.request.get("priority") == priority and o.runs
           and all(r.engine_version == CORE and r.status != "canceled" for r in o.runs) for o in done):
        return 0
    made = w.run(scenario.id, RunInput(mode=mode, repeats=repeats, priority=priority))
    w.s.execute(update(Run).where(Run.option_id == made["id"]).values(later=True))
    return repeats


def main(org_id: str = "initial") -> None:
    ask = argparse.ArgumentParser(description="Bộ tình huống tính sẵn")
    ask.add_argument("--chay", type=int, default=0, help="số lượt cho mỗi tình huống, 0 là chỉ tạo kịch bản")
    ask.add_argument("--cach", default="nearest", help="nearest, plan, hoặc cả hai cách nhau dấu phẩy")
    ask.add_argument("--khu", help="tên khu, bỏ trống là mọi khu đã nạp")
    args = ask.parse_args()
    with session() as s:
        author = s.scalar(select(Member).where(Member.organization_id == org_id, Member.role == "engineer"))
        if not author:
            raise SystemExit("Chưa có tài khoản kỹ sư nào")
        actor = SimpleNamespace(organization_id=org_id, user_id=author.user_id, role="engineer")
        stands = [x for x in Workflow(s, actor).product_stands() if args.khu in (None, x.name)]
        if not stands:
            raise SystemExit("Không có khu nào khớp tên")
        total = 0
        for stand in stands:
            w = Workflow(s, actor, stand.id)
            print(f"{stand.name}: {len(stand_of(s.get(StandVersion, stand.current_id).spec).seats)} ghế")
            for level, shut, scenario in situations(w):
                new = sum(order(w, scenario, mode, args.chay) for mode in args.cach.split(",")) if args.chay else 0
                total += new
                print(f"  {scenario.name}: {scenario.people} người" + (f", xếp thêm {new} lượt" if new else ""))
        s.commit()
        print(f"Đã xếp {total} lượt. Mở worker.py để chạy." if total else "Không có lượt mới.")


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    migrate()
    main()
