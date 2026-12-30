"""Năm kịch bản chọn lọc cho cả khán đài: các khu chạy chung trên một mặt bằng.

  python -m scripts.five_wide                                    xem năm kịch bản, chưa xếp lượt
  python -m scripts.five_wide --chay 1                           xếp 1 lượt cho mỗi cách đi chưa chạy bằng lõi hiện tại
  python -m scripts.five_wide --chi 2,4 --khu B --chay 1         chỉ kịch bản 2 và 4, sự cố ở khu B
  python -m scripts.five_wide --chan A-1 --bac 3 --giay 120      biến đổi: chặn lối khác, vật rơi và cháy ở chỗ khác, giờ khác
  python -m scripts.five_wide --chi 2 --muc 45 --chay 1          giải pháp khi chặn lối mà không kịp mốc: khu đó chỉ cho vào 45% số ghế
  python -m scripts.five_wide --bot 0.1 --chay 1                 chỉ lấy 10% khán giả, để thử nhanh, không trích số

Giới hạn khán giả (--muc) chỉ áp cho khu có lối bị chặn ở kịch bản 2, các khu khác vẫn kín ghế. Kịch bản xe lăn cần một sân đã nạp có khoang xe lăn, vì mặt bằng khác. Lệnh này chỉ xếp hàng, mở worker.py thì mới chạy.

Nhận: chỗ muốn đổi. Trả: phương án chạy chung trong hàng đợi, giống phương án tạo trên web."""
import argparse
import sys
from dataclasses import replace
from types import SimpleNamespace

from fastapi import HTTPException
from pydantic import ValidationError
from sqlalchemy import select

from db import Member, Option, StandVersion, migrate, session
from evac.layout.wheelchair import places
from runs.request import CORE
from runs.tier import TierInput, _hash
from stands.spec import stand_of
from workflow import Workflow

from .five import AT, CODES, HEAD_START, Change, crowd, plans, rows_of


def code_of(stand) -> str:
    return stand.facts["place"]["code"]


def homes(w: Workflow, area: str) -> tuple:
    """(khu có sự cố ở sân thường, khu bất kỳ ở sân có khoang xe lăn). Không có thì None."""
    plain = bays = None
    groups: dict[str, list] = {}
    for stand in w.product_stands():
        if (stand.facts or {}).get("place"):
            groups.setdefault(stand.venue_id, []).append(stand)
    for group in groups.values():
        if any(places(stand_of(w.find(StandVersion, s.current_id).spec)) for s in group):
            bays = bays or group[0]
        else:
            plain = plain or next((s for s in group if code_of(s) == area), None)
    return plain, bays


def bodies(w: Workflow, area: str, change: Change) -> list[tuple]:
    """[(số, tên, [phần khác nhau giữa các cách], phần chung, lý do không dựng được)]. w phải đang mở khu có sự cố."""
    version, stand, found = plans(w, replace(change, level=100))
    shut = list(change.blocked) or [f"{area}-{d}" for d in found[1][2]["blocked"]]
    walk, sheet, less, few = {}, {"plan": True}, {}, ""
    if change.level < 100:
        less, few = {"headcounts": {area: crowd(w, version, stand, change.level, False)}}, f", khu {area} chỉ cho vào {change.level}% số ghế"
    doors = f"chặn lối {', '.join(shut)}"
    known = {f"{code_of(s)}-{d}" for s in w.tier_stands() for d in stand_of(w.find(StandVersion, s.current_id).spec).exits}
    lost = f"không có lối {', '.join(sorted(set(shut) - known))}" if set(shut) - known else ""
    return [(1, "mở mọi lối", [walk, sheet], {}, ""),
            (2, doors + few, [walk, sheet], {"shut": shut} | less, lost),
            (3, "có người dùng xe lăn" + (f", {doors}" if change.blocked else ""), [walk, sheet], {"shut": list(change.blocked)}, lost),
            *((number, f"{name[0].lower()}{name[1:]}, khu {area}", [walk, way], sudden | {"where": area}, why)
              for (number, name, sudden, *_, why), way in zip(found[3:], ({"led": True}, {"first": [area], "head_start": HEAD_START})))]


def queued(w: Workflow, body: TierInput) -> bool:
    """Đã có đúng phương án này bằng lõi hiện tại. So nội dung chứ không so tên."""
    mark = _hash(w.tier_request(body.model_copy(update={"name": ""})))
    for o in w.s.scalars(select(Option).where(Option.organization_id == w.org, Option.scenario_id.is_(None))):
        if o.request.get("tier") and o.runs and all(r.engine_version == CORE and r.status not in ("canceled", "failed") for r in o.runs):
            try:
                if _hash(w.tier_job(o) | {"name": ""}) == mark:
                    return True
            except HTTPException:  # mặt bằng đã đổi từ lúc tạo phương án đó
                continue
    return False


def main(org_id: str = "initial") -> None:
    ask = argparse.ArgumentParser(description="Năm kịch bản chọn lọc cho cả khán đài")
    ask.add_argument("--chay", type=int, default=0, help="số lượt cho mỗi cách đi, 0 là chỉ xem")
    ask.add_argument("--chi", default="1,2,3,4,5", help="chỉ các kịch bản này, ví dụ 2,4")
    ask.add_argument("--khu", default="A", help="mã khu có lối bị chặn, có vật rơi, có cháy")
    ask.add_argument("--chan", default="", help="lối bị chặn kèm mã khu, ví dụ A-1,B-2; dùng cho kịch bản 2 và 3")
    ask.add_argument("--bac", type=int, help="lối bậc có vật rơi, có cháy")
    ask.add_argument("--hang", type=rows_of, help="các hàng bị chặn, ví dụ 5-7")
    ask.add_argument("--giay", type=float, default=AT, help="giây xảy ra sự cố, tính từ hiệu lệnh")
    ask.add_argument("--muc", type=int, default=100, choices=range(1, 101), metavar="1..100", help="kịch bản 2: phần trăm số ghế có người ở khu có lối bị chặn")
    ask.add_argument("--bot", type=float, default=1.0, help="phần khán giả lấy để chạy thử, 1 là kín ghế")
    args = ask.parse_args()
    change = Change(tuple(d for d in args.chan.split(",") if d), args.bac, args.hang, args.giay, args.muc)
    wanted, total = {int(n) for n in args.chi.split(",")}, 0
    with session() as s:
        author = s.scalar(select(Member).where(Member.organization_id == org_id, Member.role == "engineer"))
        if not author:
            raise SystemExit("Chưa có tài khoản kỹ sư nào")
        actor = SimpleNamespace(organization_id=org_id, user_id=author.user_id, role="engineer")
        plain, bays = homes(Workflow(s, actor), args.khu)
        if not plain:
            raise SystemExit(f"Chưa có khu {args.khu} nào đặt trên mặt bằng chung")
        for number, name, ways, common, why in bodies(Workflow(s, actor, plain.id), args.khu, change):
            if number not in wanted:
                continue
            home, label = bays if number == 3 else plain, f"{CODES[number]}, cả khán đài, {name}"
            why, new, people = why or ("" if home else "chưa nạp sân có khoang xe lăn"), 0, None
            for way in [] if why else ways:
                w = Workflow(s, actor, home.id)
                try:
                    body = TierInput(name=label[:120], share=args.bot, repeats=max(1, args.chay), **{"shut": []} | common | way)
                    if args.chay and not queued(w, body):
                        people = w.run_tier(body)["people"]
                        new += args.chay
                    else:
                        w.tier_request(body)
                except HTTPException as e:
                    why = str(e.detail)
                except ValidationError as e:
                    why = e.errors()[0]["msg"].removeprefix("Value error, ")
            total += new
            print(f"{label}: " + (f"không dựng được, {why}" if why else f"{len(ways)} cách đi" + (f", {people} người, xếp thêm {new} lượt" if new else "")))
        s.commit()
    print(f"Đã xếp {total} lượt. Mở worker.py để chạy." if total else "Không có lượt mới.")


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    migrate()
    main()
