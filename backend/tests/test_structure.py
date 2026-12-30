"""Quy tac chia phan: file nao cung co chu thich dau file, engine khong biet gi ve web va database."""
import ast
from pathlib import Path

ROOT = Path(__file__).parents[1]
FEATURES = ("accounts", "stands", "audience", "scenarios", "runs", "results", "agent")


def test_every_file_says_what_it_does():
    files = [f for d in ("evac", "api", "scripts", *FEATURES) for f in (ROOT / d).rglob("*.py") if f.stat().st_size]
    assert len(files) > 40 and [f.name for f in files if not ast.get_docstring(ast.parse(f.read_text(encoding="utf-8")))] == []


def test_engine_knows_nothing_about_web_and_database():
    for f in (ROOT / "evac").rglob("*.py"):
        for n in ast.walk(ast.parse(f.read_text(encoding="utf-8"))):
            names = [a.name for a in n.names] if isinstance(n, ast.Import) else [n.module] if isinstance(n, ast.ImportFrom) and not n.level else []
            assert not {x.split(".")[0] for x in names} & {*FEATURES, "workflow", "api", "db", "fastapi", "sqlalchemy"}, f.name
