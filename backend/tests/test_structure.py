"""Quy tac chia phan: file nao cung co chu thich dau file, engine khong biet gi ve web va database."""
import ast
from pathlib import Path

ROOT = Path(__file__).parents[1]


def test_every_file_says_what_it_does():
    files = [f for d in ("evac", "services", "api", "scripts") for f in (ROOT / d).glob("*.py") if f.stat().st_size]
    assert len(files) > 40 and [f.name for f in files if not ast.get_docstring(ast.parse(f.read_text(encoding="utf-8")))] == []


def test_engine_knows_nothing_about_web_and_database():
    for f in (ROOT / "evac").glob("*.py"):
        for n in ast.walk(ast.parse(f.read_text(encoding="utf-8"))):
            names = [a.name for a in n.names] if isinstance(n, ast.Import) else [n.module or ""] if isinstance(n, ast.ImportFrom) else []
            assert not {x.split(".")[0] for x in names} & {"services", "api", "db", "fastapi", "sqlalchemy"}, f.name
