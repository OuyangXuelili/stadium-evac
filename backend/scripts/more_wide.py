"""Hai ca của bảng giao việc nằm ngoài năm kịch bản, chạy cho cả khán đài: người cần đi kèm, và ai ra trước khi cháy.

  python -m scripts.more_wide                          xem các ca, chưa xếp lượt
  python -m scripts.more_wide --chay 10                xếp 10 lượt cho mỗi ca chưa chạy bằng lõi hiện tại
  python -m scripts.more_wide --chi kem --kem 1,5      chỉ ca người cần đi kèm, 1% và 5% khán giả
  python -m scripts.more_wide --chi truoc --cho 30,60  chỉ ca khu cháy ra trước, khu khác chờ 30 hoặc 60 giây
  python -m scripts.more_wide --chay 10 --goi goi --may 2   không chạy ở máy này: đóng thành goi-1.zip, goi-2.zip cho hai máy khác

Ca cháy lấy đúng chỗ cháy của KB-05 nên so được với các lượt KB-05 đã có, cùng seed. Ca người cần đi kèm mở mọi lối như KB-01.
Không có --goi thì lệnh này xếp hàng, mở worker.py mới chạy. Có --goi thì lượt được đánh dấu hủy ở máy này, nên worker.py đang mở cũng
không lấy ra chạy; kết quả gửi về nạp bằng scripts.carry --nhap. Mỗi gói có thêm một lượt nhỏ giống nhau để đối chiếu các máy.

Nhận: phần trăm người cần đi kèm, số giây chờ. Trả: phương án chạy chung trong hàng đợi, hoặc các gói zip."""
import argparse
import json
import sys
import zipfile
from pathlib import Path
from types import SimpleNamespace

from fastapi import HTTPException
from sqlalchemy import select, update

from db import Headcount, Member, Run, StandVersion, migrate, session
from evac.audience import SHARES
from runs.request import CORE
from runs.tier import TierInput
from stands.spec import stand_of
from workflow import Workflow

from .carry import TOP, export
from .five import Change
from .five_wide import bodies, code_of, homes, queued

KINDS = {"kem": "Đi kèm", "truoc": "Ra trước"}
TWIN = "Đối chiếu máy"


def with_assisted(total: int, percent: float) -> dict[str, int]:
    """Kín ghế, chừng ấy phần trăm là người cần đi kèm, phần còn lại chia nhóm tuổi như thường. Phần lẻ cộng vào người lớn."""
    needy = max(1, round(total * percent / 100))
    each = {g: int((total - needy) * share) for g, share in SHARES.items()}
    return each | {"assisted": needy, "adult": each["adult"] + total - needy - sum(each.values())}


def crowds(w: Workflow, percent: float) -> dict[str, str]:
    """{mã khu: lần chốt số người} của cả khán đài. Đã có thì dùng lại."""
    found = {}
    for stand in w.tier_stands():
        here = Workflow(w.s, w.actor, stand.id)
        name = f"Đi kèm {percent:g}%, kín ghế"
        head = w.s.scalar(here.query(Headcount).where(Headcount.version_id == stand.current_id, Headcount.name == name))
        seats = len(stand_of(w.find(StandVersion, stand.current_id).spec).seats)
        found[code_of(stand)] = head.id if head else here.create_headcount(name, "mix", counts=with_assisted(seats, percent))["id"]
    return found


def cases(w: Workflow, area: str, kinds: set[str], shares: list[float], waits: list[float]) -> list[TierInput]:
    """w phải đang mở khu có cháy."""
    found = []
    if "kem" in kinds:
        found += [TierInput(name=f"{KINDS['kem']}, cả khán đài, {p:g}% người cần đi kèm, mở mọi lối", headcounts=crowds(w, p)) for p in shares]
    if "truoc" in kinds:
        _, name, (_, first), common, why = next(b for b in bodies(w, area, Change()) if b[0] == 5)
        if why:
            raise SystemExit(f"Không dựng được ca cháy: {why}")
        found += [TierInput(**{"shut": []} | common | first | {"head_start": s, "name": f"{KINDS['truoc']}, cả khán đài, {name}, khu khác chờ {s:g} giây"}) for s in waits]
    return found


def packs(w: Workflow, bodies: list[TierInput], repeats: int, out: Path, machines: int) -> list[tuple[Path, int]]:
    """Đóng các ca thành nhiều gói, mỗi máy một phần seed. Trả [(file, số lượt)]. Người gọi commit sau, nên không lượt nào kịp nằm trong hàng đợi."""
    keys = [w.run_tier(b.model_copy(update={"repeats": repeats}))["id"] for b in bodies]
    twin = w.run_tier(TierInput(name=f"{TWIN}, 10% khán giả, mở mọi lối", share=0.1))["id"]
    others = select(Run.id).where(Run.option_id.not_in([*keys, twin]), Run.status == "queued")
    waiting = list(w.s.scalars(others))  # lượt đang chờ của việc khác: để yên, không đóng gói
    w.s.execute(update(Run).where(Run.id.in_(waiting)).values(status="canceled"))
    made = []
    for k in range(machines):
        file = out.with_name(f"{out.stem}-{k + 1}.zip")
        _, main_runs = export(w.s, file, repeats, tuple(KINDS.values()), range(k + 1, repeats + 1, machines))
        made.append((file, main_runs))
        add_twin(w, file, twin)
    w.s.execute(update(Run).where(Run.id.in_(waiting)).values(status="queued"))
    w.s.execute(update(Run).where(Run.option_id.in_([*keys, twin])).values(status="canceled"))
    return made


def add_twin(w: Workflow, file: Path, key: str) -> None:
    """Lượt nhỏ chạy đầu tiên ở mọi máy: các máy phải ra cùng một số giây thì mới gộp kết quả được."""
    option = w.tier_find(key)
    job = {"option": key, "input_hash": option.input_hash, "core": CORE, "name": option.request["name"], "way": "tự đi", "seeds": [0], "request": w.tier_job(option)}
    with zipfile.ZipFile(file, "a", zipfile.ZIP_DEFLATED) as z:
        z.writestr(f"{TOP}/viec/doi-chieu.json", json.dumps(job, ensure_ascii=False))


def numbers(text: str) -> list[float]:
    return [float(x) for x in text.split(",") if x]


def main(org_id: str = "initial") -> None:
    ask = argparse.ArgumentParser(description="Các ca của bảng giao việc nằm ngoài năm kịch bản, cho cả khán đài")
    ask.add_argument("--chay", type=int, default=0, help="số lượt cho mỗi ca, 0 là chỉ xem")
    ask.add_argument("--chi", default="kem,truoc", help="kem, truoc, hoặc cả hai")
    ask.add_argument("--khu", default="A", help="mã khu có cháy")
    ask.add_argument("--kem", type=numbers, default=[1.0, 5.0], help="phần trăm người cần đi kèm, ví dụ 1,5")
    ask.add_argument("--cho", type=numbers, default=[30.0], help="số giây các khu khác chờ, ví dụ 30,60")
    ask.add_argument("--goi", type=Path, help="đóng gói cho máy khác thay vì xếp hàng ở máy này")
    ask.add_argument("--may", type=int, default=1, help="chia cho mấy máy, dùng cùng --goi")
    args = ask.parse_args()
    if args.goi and not args.chay:
        ask.error("--goi phải đi cùng --chay")
    kinds = set(args.chi.split(","))
    if kinds - set(KINDS):
        ask.error("--chi nhận kem, truoc")
    with session() as s:
        author = s.scalar(select(Member).where(Member.organization_id == org_id, Member.role == "engineer"))
        if not author:
            raise SystemExit("Chưa có tài khoản kỹ sư nào")
        actor, total = SimpleNamespace(organization_id=org_id, user_id=author.user_id, role="engineer"), 0
        home, _ = homes(Workflow(s, actor), args.khu)
        if not home:
            raise SystemExit(f"Chưa có khu {args.khu} nào đặt trên mặt bằng chung")
        w = Workflow(s, actor, home.id)
        found = cases(w, args.khu, kinds, args.kem, args.cho)
        if args.goi:
            for file, runs in packs(w, found, args.chay, args.goi, args.may):
                print(f"{file}: {runs} lượt và một lượt đối chiếu. Gói có mặt bằng của sân, không đưa lên mạng.")
            s.commit()
            return
        for body in found:
            new = 0
            try:
                if args.chay and not queued(w, body):
                    w.run_tier(body.model_copy(update={"repeats": args.chay}))
                    new = args.chay
            except HTTPException as e:
                raise SystemExit(f"{body.name}: {e.detail}")
            total += new
            print(body.name + (f": xếp thêm {new} lượt" if new else ""))
        s.commit()
    print(f"Đã xếp {total} lượt. Mở worker.py để chạy." if total else "Không có lượt mới.")


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    migrate()
    main()
