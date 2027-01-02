"""Bộ kiểm Sprint 2 và 3: một lệnh, in từng mục đạt hay không đạt kèm số đo. Chỉ đọc database, không xếp lượt mô phỏng nào.

  python -m scripts.check_sprint --ra kiem-sprint --agent "agent-*.txt" --agent-ma "ma-code-*.txt" --nguoi-that nguoi-that.csv
  python -m scripts.check_sprint ... --chay-bai-thu      chạy thêm bài thử, lint, build khi code này chưa có kết quả
  python -m scripts.check_sprint ... --ghi-tai-lieu      ghi các bảng số từ database vào docs rồi mới kiểm

Ngưỡng ở sprint_limits.json, chốt trước khi có kết quả. Mục nào thiếu số thì ghi CHƯA CÓ SỐ và tính là chưa đạt, không bỏ qua.
Không đạt mốc thời gian vẫn là kết quả hợp lệ: mục đó chỉ đòi có kết luận. Cách tính từng mục ở sprint_rules.py.

Nhận: database, file so với người thật, log của agent, code và tài liệu. Trả: bảng đạt hay không đạt; mã thoát 0 khi mọi mục đạt."""
import argparse
import csv
import glob
import json
import logging
import os
import re
import shutil
import subprocess
import sys
import tempfile
import xml.etree.ElementTree as ET
from datetime import datetime
from pathlib import Path

from . import sprint_drill, sprint_rules as rules, sprint_tables as tables
from .sprint_rules import Item

HOME = Path(__file__).parents[1]
ROOT = HOME.parent
LIMITS = json.loads((Path(__file__).parent / "sprint_limits.json").read_text(encoding="utf-8"))


def load_runs(core: str, codes: list[str]) -> dict[str, list[dict]]:
    """{mã kịch bản: các lượt đã xong của phương án có nhiều lượt xong bằng lõi này nhất}. Chỉ lấy lượt kín ghế, khán giả tự chọn lối."""
    from sqlalchemy import select

    from db import Option, session
    best: dict[str, list[dict]] = {}
    with session() as s:
        for o in s.scalars(select(Option).where(Option.scenario_id.is_(None)).order_by(Option.created)):
            r = o.request
            code = (r.get("label") or r["name"]).split(",")[0]
            if code not in codes or not r.get("tier") or r.get("share", 1) < 1 or r.get("plan") or r.get("led") or r.get("first"):
                continue
            mine = [{"id": x.id, "code": code, "seed": x.seed, "core": x.engine_version.split("/")[-1][:12], "people": o.people, "option": o.id,
                     "remaining": x.remaining, "summary": x.summary} for x in o.runs if x.status == "done" and x.summary]
            count = lambda rows: sum(x["core"] == core for x in rows)  # noqa: E731
            if mine and count(mine) >= count(best.get(code, [])):
                best[code] = mine
    return {c: best[c] for c in codes if c in best}


def fill_pairs(runs: list[dict], pattern: str | None) -> None:
    """Lượt chạy bằng code cũ không ghi cặp tách vào database. Lấy từ file kết quả của chính lượt đó, khớp phương án, seed, lõi, thời gian và số người còn lại mới nhận."""
    found = {}
    for file in glob.glob(pattern or ""):
        k = json.loads(Path(file).read_text(encoding="utf-8"))
        found[k["option"], int(k["seed"]), k["core"].split("/")[-1][:12], k["summary"]["total_time"], k["summary"]["remaining"]] = k["pairs"]
    for r in runs:
        got = found.get((r["option"], r["seed"], r["core"], r["summary"].get("total_time"), r["remaining"]))
        if got and not r["summary"].get("pairs"):
            r["summary"] = r["summary"] | {"pairs": {"count": got["count"], "apart": got["apart"], "max_gap": got["most"]}}


def exits_of(runs: list[dict], cache: Path) -> dict[str, dict]:
    """{mã lượt: {khối ghế: {cửa: số người}}}. Lượt cũ không ghi mục zones thì đọc lại từ file chiếu, vài giây một lượt, nên giữ lại kết quả."""
    saved = json.loads(cache.read_text(encoding="utf-8")) if cache.exists() else {}
    found = {}
    for r in runs:
        if zones := r["summary"].get("zones"):
            found[r["id"]] = rules.by_block(zones)
        elif r["id"] in saved:
            found[r["id"]] = saved[r["id"]]
        elif (got := _from_sheet(r)) is not None or (got := _from_film(r["id"])) is not None:
            found[r["id"]] = saved[r["id"]] = got
            cache.write_text(json.dumps(saved, ensure_ascii=False), encoding="utf-8")
    return found


def _from_sheet(run: dict) -> dict | None:
    """Bảng đã đọc sẵn từ file chiếu, để cạnh file đó: {mã lượt}.cua.json. Khớp seed và kịch bản mới nhận."""
    from db import DATA
    file = DATA / f"{run['id']}.cua.json"
    if not file.exists():
        return None
    got = json.loads(file.read_text(encoding="utf-8"))
    return rules.by_block(got["zones"]) if (got["seed"], got["kb"]) == (run["seed"], run["code"]) else None


def _from_film(run_id: str) -> dict | None:
    from types import SimpleNamespace

    from db import Option, Run, session
    from workflow import Workflow
    try:
        from .conclude import flows
    except ImportError:  # code chưa có lệnh đọc file chiếu
        return None
    with session() as s:
        run = s.get(Run, run_id)
        option = s.get(Option, run.option_id)
        w = Workflow(s, SimpleNamespace(organization_id=option.organization_id, user_id=None, role="engineer"))
        try:
            return {k: dict(v) for k, v in flows(lambda: w.tier_job(option), run).items()}
        except (FileNotFoundError, ValueError) as e:
            print(f"  không đọc được cửa ra của seed {run.seed}: {e}", file=sys.stderr)
            return None


def git(*args) -> str:
    return subprocess.run(["git", *args], cwd=ROOT, capture_output=True, text=True, encoding="utf-8", check=True).stdout.strip()


def code_key() -> str | None:
    """Mã của đúng phần backend và frontend đang kiểm. None khi còn sửa đổi chưa commit."""
    return None if git("status", "--porcelain", "--", "backend", "frontend") else " ".join(git("rev-parse", "HEAD:backend", "HEAD:frontend").split())


def code_tests(out: Path, run_now: bool) -> dict | None:
    """Kết quả bài thử, lint, build của đúng code này: lấy lần đã chạy, rồi tới CI của GitHub, rồi mới chạy tại chỗ."""
    key, file = code_key(), out / "bai-thu.json"
    saved = json.loads(file.read_text(encoding="utf-8")) if file.exists() else {}
    if key and saved.get("key") == key:
        return saved
    if key and (ci := from_github(key)):
        return ci
    if not run_now:
        return None
    junit = out / "bai-thu.xml"
    junit.unlink(missing_ok=True)
    subprocess.run([sys.executable, "-m", "pytest", "-q", f"--junitxml={junit}"], cwd=HOME)
    suite = next(ET.parse(junit).getroot().iter("testsuite")).attrib if junit.exists() else {"tests": 0, "errors": 1}
    npm = shutil.which("npm") or "npm"
    count = {k: int(suite.get(k, 0)) for k in ("tests", "failures", "errors", "skipped")}
    found = {"key": key, "where": "máy này", "at": datetime.now().isoformat(timespec="minutes"), "pytest": count,
             **{k: subprocess.run([npm, "run", k], cwd=ROOT / "frontend", capture_output=True).returncode for k in ("lint", "build")}}
    if key:  # code còn sửa dở thì không giữ lại cho lần sau
        file.write_text(json.dumps(found, ensure_ascii=False, indent=1), encoding="utf-8")
    return found


def from_github(key: str) -> dict | None:
    import httpx
    try:
        repo = re.search(r"github\.com[:/](.+?)(?:\.git)?$", git("remote", "get-url", "origin"))[1]
        api = f"https://api.github.com/repos/{repo}/actions"
        for r in httpx.get(f"{api}/runs", params={"per_page": 15}, timeout=15).raise_for_status().json()["workflow_runs"]:
            try:
                same = " ".join(git("rev-parse", f"{r['head_sha']}:backend", f"{r['head_sha']}:frontend").split()) == key
            except subprocess.CalledProcessError:  # commit đó chưa tải về máy này
                continue
            if same and r["status"] == "completed":
                jobs = httpx.get(f"{api}/runs/{r['id']}/jobs", timeout=15).raise_for_status().json()["jobs"]
                notes = [n for j in jobs if j["name"].startswith("backend")
                         for n in httpx.get(f"https://api.github.com/repos/{repo}/check-runs/{j['id']}/annotations", timeout=15).raise_for_status().json()]
                return {"where": f"GitHub, commit {r['head_sha'][:7]}", "jobs": {j["name"]: j["conclusion"] for j in jobs},
                        "drill": [n["message"] for n in notes if n.get("title") == sprint_drill.NAME]}
    except (httpx.HTTPError, TypeError, KeyError):
        return None
    return None


def read_people(file: Path | None) -> list[dict]:
    if not file or not file.exists():
        return []
    with file.open(encoding="utf-8-sig", newline="") as f:
        return [{"core": r["loi"], "case": r["ca"], "seed": int(r["seed"]), "time": float(r["giay"]), "left": int(r["con_lai"])} for r in csv.DictReader(f)]


def in_order(pattern: str | None) -> list[Path]:
    """Các log của agent, cũ trước mới sau, theo giờ ghi file."""
    return sorted(map(Path, glob.glob(pattern)), key=lambda p: p.stat().st_mtime) if pattern else []


def hashes_of(logs: list[Path], pattern: str | None) -> dict[str, str]:
    """{tên log: mã code của lần đó}. File ma-code-lan-15-16.txt ghi mã của lần 15 tới lần 16."""
    found = {}
    for file in map(Path, glob.glob(pattern or "")):
        if span := re.search(r"lan-(\d+)(?:-(\d+))?", file.stem):
            first, last = int(span[1]), int(span[2] or span[1])
            found |= {p.name: file.read_text(encoding="utf-8") for p in logs if (n := re.search(r"lan-(\d+)", p.stem)) and first <= int(n[1]) <= last}
    return found


PARTS = (("Yêu cầu trong bảng giao việc", "Theo tiêu chí hoàn thành của bảng. Số lượt tối thiểu, 10, là nhóm đặt.", True),
         ("Nhóm tự kiểm thêm", "Bảng giao việc không có tiêu chí \"không ai kẹt\". Bảng có giao chạy ca đóng một cánh cửa nhưng không đặt mức lệch cho ca này; mức 10% là nhóm tự áp.", False))


def report(items: list[Item], core: str, source: str) -> str:
    mark = {True: "ĐẠT", False: "KHÔNG ĐẠT", None: "CHƯA CÓ SỐ"}
    good, waiting = sum(i.ok is True for i in items), sum(i.waiting for i in items)
    lines = ["# Kết quả bộ kiểm Sprint 2 và 3", "", f"Chạy lúc {datetime.now():%H:%M ngày %d/%m/%Y}. Lõi `{core}`, {source}. Code `{git('rev-parse', '--short', 'HEAD')}`.",
             f"Ngưỡng chốt ngày {LIMITS['chot_ngay']}, ở `backend/scripts/sprint_limits.json`. {', '.join(LIMITS['ngoai_pham_vi'])} trong bảng giao việc: ngoài phạm vi.", "",
             f"**{good} trên {len(items)} mục đạt.**" + (f" Trong đó {waiting} mục đạt nhờ cách tính chờ xác nhận; theo yêu cầu gốc là {good - waiting} trên {len(items)}." if waiting else ""), "",
             "Bảng tách hai phần để biết mục nào là yêu cầu được giao, mục nào nhóm tự đặt thêm. Tách không đổi ngưỡng, không đổi số, không bỏ mục nào."]
    for title, why, given in PARTS:
        part = [i for i in items if bool(rules.GIVEN.match(i.name)) == given]
        lines += ["", f"## {title}: {sum(i.ok is True for i in part)} trên {len(part)} mục đạt", "", why, "", "| Mục | Kết quả | Số đo | Phiên cần sửa |", "|---|---|---|---|"]
        lines += [f"| {i.name} | {mark[i.ok]}{', chờ xác nhận' if i.waiting else ''} | {i.found} | {'' if i.ok else i.who} |" for i in part]
    return "\n".join(lines) + "\n"


def main() -> int:
    ask = argparse.ArgumentParser(description="Kiểm Sprint 2 và 3")
    ask.add_argument("--ra", type=Path, required=True, help="thư mục ghi kết quả")
    ask.add_argument("--loi", help="12 ký tự đầu của lõi khác lõi trong code này, chỉ để xem lại số cũ")
    ask.add_argument("--nguoi-that", type=Path, help="csv: loi, ca, seed, giay, con_lai")
    ask.add_argument("--cap", help="file kết quả từng lượt cũ có mục pairs, ví dụ KB-*.kq.json")
    ask.add_argument("--agent", help="các file log hỏi 20 câu, ví dụ agent-*.txt")
    ask.add_argument("--agent-ma", help="các file mã sha256 của code lúc hỏi, tên có lan-15-16 để biết của lần nào")
    ask.add_argument("--chay-bai-thu", action="store_true", help="chạy bài thử, lint, build tại máy này khi GitHub chưa có kết quả")
    ask.add_argument("--dien-tap", action="store_true", help="diễn tập tắt API tại máy này, có chạy 4 lượt mô phỏng nhỏ. Không ghi thì đọc kết quả trên GitHub")
    ask.add_argument("--ghi-tai-lieu", action="store_true")
    args = ask.parse_args()
    args.ra.mkdir(parents=True, exist_ok=True)
    logging.getLogger("httpx").setLevel(logging.WARNING)  # không in từng lần gọi lẫn vào bảng kết quả

    from runs.request import CORE
    here = CORE.split("/")[-1][:12]
    core = args.loi or here
    from db import engine
    runs = load_runs(core, LIMITS["kich_ban"])
    mine = {c: [r for r in rows if r["core"] == core] for c, rows in runs.items()}
    fill_pairs([r for rows in mine.values() for r in rows], args.cap)
    exits = exits_of([r for rows in mine.values() for r in rows], args.ra / f"cua-ra-{core}.json")
    people = [r for r in read_people(args.nguoi_that) if r["core"] == core]
    made = tables.build(LIMITS, core, mine, exits, people)
    docs = [ROOT / "docs" / n for n in ("kiem-chung.md", "nghiem-thu.md")]
    if args.ghi_tai_lieu:
        tables.write(docs, made)

    items = [Item("Lõi của lượt chạy là lõi trong code", core == here, f"lượt chạy {core}, code {here}", "Code")]
    for code in LIMITS["kich_ban"]:
        items += rules.scenario(code, runs.get(code, []), core, exits, LIMITS)
    items.append(rules.real_people(people, LIMITS))
    items.append(rules.doors_people(people, docs[0].read_text(encoding="utf-8"), core, LIMITS))
    tested = code_tests(args.ra, args.chay_bai_thu)
    if args.dien_tap:
        with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as tmp:
            items.append(sprint_drill.item(Path(tmp)))
    else:
        items.append(sprint_drill.from_ci(tested))
    logs = in_order(args.agent)
    items.append(rules.agent([(p.name, p.read_text(encoding="utf-8", errors="replace")) for p in logs], hashes_of(logs, args.agent_ma), HOME, LIMITS))
    items += rules.code(tested)
    items += tables.check({d.name: d.read_text(encoding="utf-8") for d in docs}, made, core, LIMITS)

    text = report(items, core, "PostgreSQL" if engine.dialect.name == "postgresql" else f"bản chép SQLite {os.environ.get('EVAC_DATA', '')}")
    (args.ra / "ket-qua.md").write_text(text, encoding="utf-8")
    (args.ra / "ket-qua.json").write_text(json.dumps([i._asdict() for i in items], ensure_ascii=False, indent=1), encoding="utf-8")
    for name, block in made.items():
        (args.ra / f"bang-{name}.md").write_text(block + "\n", encoding="utf-8")
    print(text)
    return 0 if all(i.ok is True and not i.waiting for i in items) else 1


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    raise SystemExit(main())
