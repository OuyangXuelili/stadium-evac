"""Chạy lại năm kịch bản cả khán đài bằng lõi mới ở máy khác, đúng đầu vào và đúng seed của các lượt đã có.

  python -m scripts.rerun --luot KB-01:6,KB-03:3,KB-04:4,KB-05:8 --goi thu-lai    chỉ vài lượt từng lỗi, để thử bản sửa
  python -m scripts.rerun --chay 10 --goi nam-kich-ban --may 2                    cả năm kịch bản, seed 1 đến 10, chia hai máy

Chạy lệnh này trong thư mục code có lõi mới. Gói mang theo lõi đó. Lệnh không xếp lượt nào vào hàng đợi và không đổi kết quả đã có;
kết quả gửi về nạp bằng scripts.carry --nhap, ghi riêng theo mã lõi nên số của lõi cũ vẫn còn. Lượt lõi này đã chạy xong thì không đóng lại.
Chia nhiều máy thì mỗi gói có thêm một lượt nhỏ giống nhau để đối chiếu các máy.

Nhận: các phương án đã chạy trong database. Trả: các gói zip. Gói có mặt bằng của sân, không đưa lên mạng."""
import argparse
import sys
from pathlib import Path
from types import SimpleNamespace

from fastapi import HTTPException
from sqlalchemy import select, update

from db import Member, Option, Run, StandVersion, migrate, session
from runs.request import CORE
from runs.tier import TierInput, title
from workflow import Workflow

from .carry import write
from .conclude import way
from .five import CODES
from .more_wide import TWIN, add_twin

FIVE = tuple(CODES.values())


def originals(s, codes: set[str]) -> dict[str, Option]:
    """{mã kịch bản: phương án kín ghế, khán giả tự chọn lối, có nhiều lượt xong nhất bằng bất kỳ lõi nào}. Bằng nhau thì lấy cái mới hơn."""
    best = {}
    for o in s.scalars(select(Option).where(Option.scenario_id.is_(None)).order_by(Option.created)):
        code = title(o.request).split(",")[0]
        if not o.request.get("tier") or o.request.get("share", 1) < 1 or code not in codes or way(o.request) != "tự chọn lối":
            continue
        if finished(o) and finished(o) >= finished(best.get(code)):
            best[code] = o
    return best


def finished(option) -> int:
    return sum(r.status == "done" for r in option.runs) if option else 0


def desk_of(s, option) -> Workflow:
    return Workflow(s, SimpleNamespace(organization_id=option.organization_id, user_id=None, role="engineer"))


def packs(s, wanted: dict[str, list[int]], out: Path, machines: int) -> list[tuple[Path, list[str]]]:
    """wanted: {mã kịch bản: các seed}. Trả [(file, các lượt trong đó)]."""
    found = originals(s, set(wanted))
    if missing := sorted(set(wanted) - set(found)):
        raise SystemExit(f"Chưa có lượt nào đã xong của {', '.join(missing)}, không biết chạy lại đầu vào nào")
    jobs, todo = {}, []
    for code, option in sorted(found.items()):
        try:
            request = desk_of(s, option).tier_job(option)
        except HTTPException as e:
            raise SystemExit(f"{code}: {e.detail}")
        jobs[code] = {"option": option.id, "input_hash": option.input_hash, "core": CORE, "name": title(option.request), "way": "tự đi", "request": request}
        have = {r.seed for r in option.runs if r.status == "done" and r.engine_version == CORE}
        todo += [(seed, code) for seed in wanted[code] if seed not in have]
    todo.sort()  # seed nhỏ của mọi kịch bản chạy trước, và hai máy nhận phần nặng nhẹ như nhau
    twin, made = small(s, next(iter(found.values()))) if machines > 1 else None, []
    for k in range(machines):
        mine = todo[k::machines]
        file = out.with_name(f"{out.stem}-{k + 1}.zip" if machines > 1 else f"{out.stem}.zip")
        write(file, [job | {"seeds": [n for n, c in mine if c == code]} for code, job in jobs.items() if any(c == code for _, c in mine)])
        if twin:
            add_twin(twin[0], file, twin[1])
        made.append((file, [f"{c} seed {n}" for n, c in mine]))
    return made


def small(s, option) -> tuple[Workflow, str]:
    """Lượt nhỏ để đối chiếu các máy, trên cùng khán đài với kịch bản này. Đánh dấu hủy nên máy này không lấy ra chạy."""
    stand = s.get(StandVersion, option.request["tier"]["areas"][0]["version_id"]).stand_id
    author = s.scalar(select(Member).where(Member.organization_id == option.organization_id, Member.role == "engineer"))
    w = Workflow(s, SimpleNamespace(organization_id=option.organization_id, user_id=author.user_id, role="engineer"), stand)
    key = w.run_tier(TierInput(name=f"{TWIN}, 10% khán giả, mở mọi lối", share=0.1))["id"]
    s.execute(update(Run).where(Run.option_id == key, Run.status == "queued").values(status="canceled"))
    return w, key


def chosen(text: str) -> dict[str, list[int]]:
    """"KB-01:6,KB-05:8" thành {"KB-01": [6], "KB-05": [8]}."""
    found: dict[str, list[int]] = {}
    for part in filter(None, text.split(",")):
        code, _, seed = part.strip().partition(":")
        if code not in FIVE or not seed.isdigit():
            raise argparse.ArgumentTypeError(f"không hiểu '{part}', viết như KB-01:6")
        found.setdefault(code, []).append(int(seed))
    return found


def main() -> None:
    ask = argparse.ArgumentParser(description="Đóng gói năm kịch bản để chạy lại bằng lõi mới ở máy khác")
    ask.add_argument("--luot", type=chosen, default={}, help="chỉ các lượt này, ví dụ KB-01:6,KB-05:8")
    ask.add_argument("--chay", type=int, default=0, help="cả năm kịch bản, seed 1 đến số này")
    ask.add_argument("--goi", type=Path, required=True, help="tên gói zip sẽ tạo")
    ask.add_argument("--may", type=int, default=1, help="chia cho mấy máy")
    args = ask.parse_args()
    if bool(args.luot) == bool(args.chay):
        ask.error("Chọn một trong hai: --luot hoặc --chay")
    with session() as s:
        made = packs(s, args.luot or {c: list(range(1, args.chay + 1)) for c in FIVE}, args.goi, args.may)
        s.commit()
    print(f"Lõi trong gói: {CORE.split('/')[-1][:12]}. Gói có mặt bằng của sân, không đưa lên mạng.")
    for file, runs in made:
        print(f"{file}: {len(runs)} lượt{' và một lượt đối chiếu' if args.may > 1 else ''}. {', '.join(runs)}")


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    migrate()
    main()
