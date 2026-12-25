"""So database gốc với bản vừa khôi phục, từng bảng, từng dòng:
uv run python -m scripts.check_restore <URL gốc> <URL bản khôi phục> [file biên bản .md]

Chỉ đọc cả hai bên. Có một dòng lệch thì thoát với mã 1. Tên và mật khẩu trong URL không được in ra."""
import hashlib
import sys
from datetime import datetime
from pathlib import Path

from sqlalchemy import MetaData, create_engine, select
from sqlalchemy.engine import make_url


def fingerprint(url: str) -> dict[str, tuple[int, str]]:
    """Mỗi bảng: số dòng và mã băm mọi dòng, xếp theo nội dung nên không phụ thuộc thứ tự lưu."""
    engine = create_engine(url)
    try:
        with engine.connect() as c:
            c.execution_options(postgresql_readonly=True) if engine.dialect.name == "postgresql" else None
            tables = MetaData()
            tables.reflect(c)
            found = {}
            for table in tables.sorted_tables:
                rows = sorted(hashlib.sha256(repr(tuple(r)).encode()).digest() for r in c.execute(select(table)))
                found[table.name] = len(rows), hashlib.sha256(b"".join(rows)).hexdigest()[:16]
            return found
    finally:
        engine.dispose()


def report(old: dict, new: dict, names: tuple[str, str]) -> tuple[str, bool]:
    lines = [f"# Biên bản khôi phục thử, {datetime.now():%d/%m/%Y %H:%M}", "", f"Gốc: {names[0]}. Bản khôi phục: {names[1]}.", "",
             "| Bảng | Số dòng gốc | Số dòng khôi phục | Nội dung |", "|---|---|---|---|"]
    ok = bool(old)
    for name in sorted(old | new):
        a, b = old.get(name), new.get(name)
        ok &= a == b
        lines.append(f"| {name} | {a[0] if a else 'không có'} | {b[0] if b else 'không có'} | {'khớp' if a == b else 'LỆCH'} |")
    total = sum(n for n, _ in old.values())
    lines += ["", f"{'ĐẠT' if ok else 'KHÔNG ĐẠT'}: {len(old)} bảng, {total} dòng.", ""]
    return "\n".join(lines), ok


if __name__ == "__main__":
    urls = sys.argv[1:3]
    if len(urls) != 2 or urls[0] == urls[1]:
        raise SystemExit(__doc__)
    text, ok = report(*map(fingerprint, urls), tuple(make_url(u).database for u in urls))
    print(text)
    if len(sys.argv) > 3:
        Path(sys.argv[3]).write_text(text, encoding="utf-8")
    sys.exit(not ok)
