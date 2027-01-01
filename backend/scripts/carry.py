"""Mang lượt chạy chung của cả khán đài sang máy khác, rồi nạp kết quả về.

  python -m scripts.carry --xuat goi.zip --luot 10      đóng gói seed 1 đến 10 của các phương án cả khán đài đang có lượt chờ
  python -m scripts.carry --nhap ket-qua.zip            nạp kết quả về, lượt đã có thì bỏ qua

Gói có đúng code của sản phẩm và dữ liệu đầu vào của từng phương án, không có database, tài khoản hay mật khẩu. Gói có mặt bằng của sân, không đưa lên mạng.
Lúc nạp về phải khớp mã lõi, mã băm đầu vào và seed; lượt nào lệch thì không nạp và ghi rõ lý do.

Nhận: phương án trong hàng đợi. Trả: gói zip, hoặc các lượt đã xong trong database."""
import argparse
import gzip
import json
import sys
import uuid
import zipfile
from pathlib import Path
from types import SimpleNamespace

from sqlalchemy import select

from db import Option, Run, migrate, session
from runs.request import CORE
from runs.tier import film_of, title
from workflow import Workflow

HOME = Path(__file__).parents[1]
CODE = ("accounts", "api", "audience", "db", "evac", "results", "runs", "scenarios", "scripts", "stands")
KINDS = {".py", ".json", ".html", ".mako"}
TOP = "chay-khan-dai"


def export(s, out: Path, repeats: int, codes: tuple = (), seeds: range | None = None) -> tuple[int, int]:
    """Trả (số phương án, số lượt). seeds: chỉ các seed này, khi chia cho nhiều máy."""
    jobs = []
    for option in s.scalars(select(Option).where(Option.scenario_id.is_(None)).order_by(Option.created)):
        if not option.request.get("tier") or not any(r.status == "queued" and r.engine_version == CORE for r in option.runs):
            continue
        if codes and not title(option.request).startswith(tuple(f"{c}," for c in codes)):
            continue
        done = {r.seed for r in option.runs if r.status == "done" and r.engine_version == CORE}
        w = Workflow(s, SimpleNamespace(organization_id=option.organization_id, user_id=None, role="engineer"))
        jobs.append({"option": option.id, "input_hash": option.input_hash, "core": CORE, "name": title(option.request),
                     "way": "phiếu" if option.request.get("plan") else "khu cháy ra trước" if option.request.get("first") else "LED" if option.request["led"] else "tự đi",
                     "seeds": [n for n in seeds or range(1, repeats + 1) if n not in done], "request": w.tier_job(option)})
    write(out, jobs)
    return len(jobs), sum(len(j["seeds"]) for j in jobs)


def write(out: Path, jobs: list[dict]) -> None:
    """Gói chạy được một mình: code của sản phẩm, thư viện cần cài, và các việc được giao."""
    with zipfile.ZipFile(out, "w", zipfile.ZIP_DEFLATED) as z:
        for folder in CODE:
            for p in sorted((HOME / folder).rglob("*")):
                if p.suffix in KINDS and "__pycache__" not in p.parts:
                    z.write(p, f"{TOP}/loi/{p.relative_to(HOME).as_posix()}")
        z.write(HOME / "workflow.py", f"{TOP}/loi/workflow.py")
        for name in ("pyproject.toml", "uv.lock"):
            z.write(HOME / name, f"{TOP}/{name}")
        for p in sorted((Path(__file__).parent / "may_khac").iterdir()):
            z.write(p, f"{TOP}/{p.name}")
        for i, job in enumerate(jobs):
            z.writestr(f"{TOP}/viec/{i:02}.json", json.dumps(job, ensure_ascii=False))


def bring(s, source: Path) -> tuple[int, list[str]]:
    """Trả (số lượt đã nạp, [lý do của lượt không nạp])."""
    added, skipped = 0, []
    with zipfile.ZipFile(source) as z:
        if "doi-chieu.json" in z.namelist() and not json.loads(z.read("doi-chieu.json"))["same"]:
            return 0, ["cả gói: lượt đối chiếu ra số khác máy này, để kết quả riêng, không trộn hai máy"]
        for name in sorted(n for n in z.namelist() if n.endswith(".kq.json")):
            r = json.loads(z.read(name))
            option = s.get(Option, r["option"])
            film = name.removesuffix(".kq.json") + ".frames.json.gz"
            why = ("không có phương án này trong database" if not option else "khác lõi mô phỏng" if r["core"] != CORE
                   else "đầu vào khác lúc đóng gói" if r["input_hash"] != option.input_hash else "thiếu file chiếu lại" if film not in z.namelist() else "")
            run = option and next((x for x in option.runs if x.seed == r["seed"] and x.engine_version == CORE), None)
            if not why and run and run.status in ("running", "done"):
                why = "lượt này đã xong hoặc đang chạy trên máy này"
                if run.status == "done" and name.startswith("doi-chieu-"):  # lượt nhỏ mọi máy đều chạy, xem more_wide.add_twin
                    same = all(run.summary[k] == r["summary"][k] for k in ("total_time", "remaining", "areas", "exits"))
                    why = "hai máy ra cùng số" if same else "HAI MÁY RA KHÁC SỐ, đừng gộp kết quả của máy này vào chung bảng"
            if why:
                skipped.append(f"{name}: {why}")
                continue
            if not run:
                run = Run(id=uuid.uuid4().hex, engine_version=CORE, seed=r["seed"], remaining=option.people)
                option.runs.append(run)
            frames = z.read(film)
            json.loads(gzip.decompress(frames))  # file hỏng thì dừng ở đây, chưa ghi gì
            film_of(run.id).write_bytes(frames)
            run.status, run.error, run.owner = "done", None, None
            run.sim_time, run.remaining, run.summary = r["summary"]["total_time"], r["summary"]["remaining"], r["summary"] | {"machine": r["machine"]}
            added += 1
    return added, skipped


def main() -> None:
    ask = argparse.ArgumentParser(description="Mang lượt cả khán đài sang máy khác và nạp kết quả về")
    ask.add_argument("--xuat", type=Path, help="file zip sẽ tạo")
    ask.add_argument("--luot", type=int, default=10, help="chạy seed 1 đến số này")
    ask.add_argument("--ma", default="", help="chỉ các kịch bản này, ví dụ KB-01,KB-02; bỏ trống là tất cả")
    ask.add_argument("--nhap", type=Path, help="file kết quả gửi về")
    args = ask.parse_args()
    if bool(args.xuat) == bool(args.nhap):
        ask.error("Chọn một trong hai: --xuat hoặc --nhap")
    with session() as s:
        if args.xuat:
            options, runs = export(s, args.xuat, args.luot, tuple(c for c in args.ma.split(",") if c))
            print(f"Đã đóng gói {options} phương án, {runs} lượt, lõi {CORE.split('/')[-1][:12]}: {args.xuat}")
        else:
            added, skipped = bring(s, args.nhap)
            s.commit()
            print(f"Đã nạp {added} lượt." + "".join(f"\nKhông nạp {x}" for x in skipped))


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    migrate()
    main()
