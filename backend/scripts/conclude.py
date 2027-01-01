"""Kết luận của các kịch bản cả khán đài: có ra hết trong mốc không, khối ghế nào ra cửa nào. Đọc lượt đã xong, không chạy mô phỏng.

  python -m scripts.conclude                       in ra màn hình
  python -m scripts.conclude --ma KB-01,KB-02      chỉ các kịch bản này
  python -m scripts.conclude --ra ket-luan         ghi thêm ket-luan.md và ket-luan.csv
  python -m scripts.conclude --phieu               gồm cả các cách đi theo phiếu và theo đèn LED

Mỗi kịch bản lấy lần chạy nhiều lượt nhất bằng lõi hiện tại. Lượt chạy trước khi có mục zones thì đọc lại từ file chiếu:
đã so với quỹ đạo gốc, sai cửa không quá 1 trong 100 người (tests/test_tracks.py). Lượt còn người kẹt vẫn được đếm và ghi rõ.

Nhận: các lượt đã xong trong database và file chiếu. Trả: bảng kết luận."""
import argparse
import csv
import sys
from collections import Counter, defaultdict
from pathlib import Path
from statistics import fmean
from types import SimpleNamespace

import numpy as np
from sqlalchemy import select

from db import Option, migrate, session
from evac.tier import prepare
from results.acceptance import MIN_RUNS
from results.tier_sheet import times_of
from results.tracks import read
from runs.request import CORE
from runs.tier import film_of, joined, title
from scenarios.situation import accounted
from workflow import Workflow

STAY = "chưa ra"


def way(request: dict) -> str:
    return "theo phiếu" if request.get("plan") else "khu cháy ra trước" if request.get("first") else "theo LED" if request.get("led") else "tự chọn lối"


def latest(s, codes: tuple, sheets: bool) -> list[Option]:
    """Mỗi kịch bản và cách đi: phương án có nhiều lượt xong nhất, bằng nhau thì lấy cái mới hơn."""
    best = {}
    for o in s.scalars(select(Option).where(Option.scenario_id.is_(None)).order_by(Option.created)):
        name = title(o.request)
        if not o.request.get("tier") or o.request.get("share", 1) < 1 or codes and not name.startswith(codes):
            continue
        if not sheets and way(o.request) in ("theo phiếu", "theo LED"):
            continue
        n = len(done(o))
        if n and n >= len(done(best.get((name, way(o.request))))):
            best[name, way(o.request)] = o
    return [o for _, o in sorted(best.items())]


def done(option) -> list:
    return [r for r in option.runs if r.status == "done" and r.summary and r.engine_version == CORE] if option else []


def flows(job, run) -> dict[str, Counter]:
    """{khối ghế: {cửa: số người}} của một lượt. job: hàm trả yêu cầu đầy đủ, chỉ gọi khi phải đọc file chiếu."""
    found = defaultdict(Counter)
    if zones := run.summary.get("zones"):
        for zone, exits in zones.items():
            found["-".join(zone.split("-")[:2])].update(exits)
        return found
    request = job()
    place, _ = joined(request["tier"], run.seed)
    _, used = prepare(place, np.random.default_rng(run.seed), request["share"], request["shut"])
    for p in read(film_of(run.id), used, run.remaining):
        found["-".join(p["zone"].split("-")[:2])][p["exit"] or STAY] += 1
    return found


def conclude(option, job, say=print) -> tuple[dict, list[dict]]:
    """(kết luận, các dòng khối ghế ra cửa nào, gộp mọi lượt)."""
    runs, total = done(option), defaultdict(Counter)
    for r in runs:
        try:
            for block, exits in flows(job, r).items():
                total[block].update(exits)
        except (FileNotFoundError, ValueError) as e:
            say(f"  bỏ qua seed {r.seed} khi tính lối ra: {e}")
    stuck = [r.remaining - (accounted(r.summary["incident"]) if r.summary.get("incident") else 0) for r in runs]
    areas = {}
    for code, first in runs[0].summary["areas"].items():
        clear = [times_of(r.summary)[code] for r, k in zip(runs, stuck) if not k and r.summary["areas"][code]["people"]]
        if clear:
            areas[code] = {"limit": first["limit"], "mean": fmean(clear), "min": min(clear), "max": max(clear), "runs": len(clear),
                           "over": sum(t > first["limit"] for t in clear) if first["limit"] else None}
    head = {"name": title(option.request), "way": way(option.request), "people": option.people, "runs": len(runs), "stuck_runs": sum(k > 0 for k in stuck), "stuck": sum(stuck),
            "left": fmean(r.remaining - k for r, k in zip(runs, stuck)), "areas": areas,
            "state": "Không đạt" if any(stuck) or any(a["over"] for a in areas.values()) else
            f"Chưa kết luận, cần ít nhất {MIN_RUNS} lượt" if len(runs) < MIN_RUNS else "Trong mốc"}
    extra = [r.summary for r, k in zip(runs, stuck) if r.summary.get("groups") and not k]
    if extra:  # chỉ lượt chạy từ khi có runs/people.py
        head["helped"] = {g: {"people": extra[0]["groups"][g]["people"], "last": [e["groups"][g]["total_time"] for e in extra], "apart": [e["groups"][g]["apart"] for e in extra]}
                          for g in ("assisted", "wheelchair") if g in extra[0]["groups"]}
        head["pairs"] = {"count": extra[0]["pairs"]["count"], "apart": sum(e["pairs"]["apart"] for e in extra), "runs": len(extra)} if extra[0].get("pairs") else None
        head["waves"] = [[e["waves"][i] for e in extra] for i in range(len(extra[0]["waves"]))] if all(e.get("waves") for e in extra) else []
    rows = [{"block": b, "people": sum(c.values()) / len(runs), "exits": [(d, n / sum(c.values())) for d, n in c.most_common()]} for b, c in sorted(total.items())]
    return head, rows


def text(head: dict, rows: list[dict]) -> str:
    n = lambda v: f"{v:.1f}".replace(".", ",")  # noqa: E731
    out = [f"## {head['name']}, {head['way']}", "", f"{head['runs']} lượt, {head['people']} người. **{head['state']}**"
           + (f", {head['stuck_runs']} lượt còn {head['stuck']} người kẹt" if head["stuck"] else ", không ai kẹt")
           + (f", trung bình {n(head['left'])} người không ra được vì chính sự cố" if head["left"] else "") + ".", "",
           "| Khu | Mốc (giây) | Người cuối ra, trung bình | Nhanh nhất đến chậm nhất | Lượt quá mốc |", "|---|---|---|---|---|"]
    out += [f"| {c} | {a['limit'] or 'không có'} | {n(a['mean'])} | {n(a['min'])} đến {n(a['max'])} | {a['over']} trên {a['runs']} |" for c, a in head["areas"].items()]
    for g, v in head.get("helped", {}).items():
        out += ["", f"- {'Người cần đi kèm' if g == 'assisted' else 'Người dùng xe lăn'}: {v['people']} người, người cuối ra ở giây {n(fmean(v['last']))}, chậm nhất {n(max(v['last']))}."
                + (f" Tổng {sum(v['apart'])} lần bị tách quá 5 m khỏi người đi cùng trong {len(v['apart'])} lượt." if g == "assisted" else "")]
    if head.get("pairs"):
        out += [f"- Mọi cặp đi cùng: {head['pairs']['count']} cặp mỗi lượt, {head['pairs']['apart']} cặp bị tách trong {head['pairs']['runs']} lượt."]
    for i, each in enumerate(head.get("waves", []), 1):
        out += [f"- Đợt {i}, được báo {'ngay' if not each[0]['wait'] else 'chậm ' + format(each[0]['wait'], 'g') + ' giây'}: {each[0]['people']} người, người cuối ra ở giây {n(fmean(e['last_out'] for e in each))}."]
    out += ["", "| Khối ghế | Người | Đi cửa nào |", "|---|---|---|"]
    out += [f"| {r['block'].replace('-xe', ', khoang xe lăn')} | {r['people']:.0f} | {', '.join(f'{d} {share:.0%}' if share >= .01 else f'{d} dưới 1%' for d, share in r['exits'] if share >= .01 or d == STAY)} |" for r in rows]
    return "\n".join(out) + "\n"


def main() -> None:
    ask = argparse.ArgumentParser(description="Kết luận từng kịch bản cả khán đài")
    ask.add_argument("--ma", default="", help="chỉ các kịch bản có tên bắt đầu như vầy, cách nhau dấu phẩy")
    ask.add_argument("--ra", type=Path, help="ghi thêm file .md và .csv với tên này")
    ask.add_argument("--phieu", action="store_true", help="gồm cả cách đi theo phiếu và theo LED")
    args = ask.parse_args()
    pages, table = [], []
    with session() as s:
        for o in latest(s, tuple(c for c in args.ma.split(",") if c), args.phieu):
            w, kept = Workflow(s, SimpleNamespace(organization_id=o.organization_id, user_id=None, role="engineer")), []
            job = lambda: kept[0] if kept else kept.append(w.tier_job(o)) or kept[0]  # noqa: B023, E731
            head, rows = conclude(o, job)
            pages.append(text(head, rows))
            print(pages[-1], flush=True)
            table += [{"kich_ban": head["name"], "cach_di": head["way"], "luot": head["runs"], "khoi_ghe": r["block"], "nguoi": round(r["people"]), "cua": d, "phan_tram": round(100 * share, 1)}
                      for r in rows for d, share in r["exits"]]
    if not pages:
        print("Chưa có lượt cả khán đài nào xong bằng lõi hiện tại.")
    elif args.ra:
        args.ra.with_suffix(".md").write_text("# Kết luận từng kịch bản, cả khán đài\n\nLõi " + CORE.split("/")[-1][:12] + ". Đọc từ các lượt đã chạy.\n\n" + "\n".join(pages), encoding="utf-8")
        with args.ra.with_suffix(".csv").open("w", encoding="utf-8-sig", newline="") as f:
            out = csv.DictWriter(f, table[0])
            out.writeheader()
            out.writerows(table)


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    migrate()
    main()
