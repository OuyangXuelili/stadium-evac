"""Chuyển toàn bộ dữ liệu từ SQLite sang PostgreSQL: uv run --env-file .env python -m scripts.move_to_postgres [file .db]

DATABASE_URL phải trỏ tới một database PostgreSQL chưa có dữ liệu. File SQLite chỉ được đọc: việc nâng cấp
bảng làm trên một bản chép tạm. Mọi bảng được so lại từng dòng trước khi ghi hẳn; có một chỗ lệch thì hủy hết."""
import os
import sqlite3
import subprocess
import sys
import tempfile
from contextlib import closing
from datetime import UTC, datetime
from pathlib import Path

from sqlalchemy import create_engine, func, insert, select

from db import DATA, Base, Organization, engine, migrate

UPGRADE = "from db import migrate, session\nfrom services import dataset\nmigrate()\nwith session() as s:\n    dataset.prepare(s)\n    s.commit()"


def copy_of(source: Path, folder: Path) -> Path:
    """Bản chép đã nâng lên bảng mới nhất."""
    with closing(sqlite3.connect(f"{source.resolve().as_uri()}?mode=ro", uri=True)) as a, closing(sqlite3.connect(folder / "evac.db")) as b:
        a.backup(b)
    env = {k: v for k, v in os.environ.items() if k != "DATABASE_URL"} | {"EVAC_DATA": str(folder)}
    subprocess.run([sys.executable, "-c", UPGRADE], env=env, check=True, cwd=Path(__file__).parents[1])
    return folder / "evac.db"


def read(connection, table) -> list[dict]:
    rows = [dict(r) for r in connection.execute(select(table).order_by(*table.primary_key)).mappings()]
    for r in rows:
        for k, v in r.items():
            if isinstance(v, datetime):  # SQLite không giữ múi giờ, dữ liệu luôn là UTC
                r[k] = v.replace(tzinfo=UTC) if v.tzinfo is None else v.astimezone(UTC)
    return rows


def lost_users(tables: dict[str, list[dict]]) -> list[dict]:
    """Tài khoản đã xóa nhưng nhật ký còn nhắc tới. Giữ chỗ cho chúng để không phải bỏ dòng nhật ký nào."""
    known, lost = {u["id"] for u in tables["user"]}, set()
    for table in Base.metadata.sorted_tables:
        for column in table.columns:
            if any(f.column.table.name == "user" for f in column.foreign_keys):
                lost |= {r[column.name] for r in tables[table.name] if r[column.name] and r[column.name] not in known}
    return [{"id": k, "email": f"da-xoa-{k}@invalid", "password_hash": "!"} for k in sorted(lost)]


def refuse_filled(c, order) -> None:
    filled = [t.name for t in order if t is not Organization.__table__ and c.scalar(select(func.count()).select_from(t))]
    if filled:
        raise SystemExit(f"Database đích đã có dữ liệu ở bảng: {', '.join(filled)}. Không ghi đè.")


def move(source: Path) -> dict:
    if engine.dialect.name != "postgresql":
        raise SystemExit("DATABASE_URL chưa trỏ tới PostgreSQL")
    if not source.is_file():
        raise SystemExit(f"Không có file {source}")
    migrate()
    order = Base.metadata.sorted_tables
    with engine.connect() as c:
        refuse_filled(c, order)
    with tempfile.TemporaryDirectory(prefix="evac-move-", ignore_cleanup_errors=True) as folder:
        old = create_engine(f"sqlite:///{copy_of(source, Path(folder)).as_posix()}")
        with old.connect() as c:
            tables = {t.name: read(c, t) for t in order}
        old.dispose()
    ghosts = lost_users(tables)
    tables["user"] = sorted(tables["user"] + ghosts, key=lambda u: u["id"])
    with engine.begin() as c:
        refuse_filled(c, order)  # xem lại, phòng khi có ai ghi vào trong lúc chép
        c.execute(Organization.__table__.delete())  # dòng do bước tạo bảng thêm sẵn, bản thật nằm trong SQLite
        for table in order:
            if rows := tables[table.name]:
                c.execute(insert(table), rows)
        for table in order:
            key = lambda r: tuple(str(r[k.name]) for k in table.primary_key)  # noqa: B023, E731
            if sorted(read(c, table), key=key) != sorted(tables[table.name], key=key):
                raise RuntimeError(f"Bảng {table.name} không khớp sau khi chép, đã hủy")
    return {"tables": {n: len(r) for n, r in tables.items()}, "ghosts": len(ghosts)}


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    done = move(Path(sys.argv[1]) if len(sys.argv) > 1 else DATA / "evac.db")
    for name, n in done["tables"].items():
        print(f"{name:15} {n:7} dòng, khớp")
    if done["ghosts"]:
        print(f"{done['ghosts']} tài khoản đã xóa được giữ chỗ (không đăng nhập được) vì nhật ký còn nhắc tới.")
