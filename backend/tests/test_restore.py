"""Khoi phuc thieu mot dong hoac sai mot chu la phai bao."""
import sqlite3
from contextlib import closing

from scripts.check_restore import fingerprint, report


def make(path, *rows):
    with closing(sqlite3.connect(path)) as c:
        c.execute("create table ve (so integer primary key, ghe text)")
        c.executemany("insert into ve values (?, ?)", rows)
        c.commit()
    return fingerprint(f"sqlite:///{path.as_posix()}")


def test_every_difference_is_reported(tmp_path):
    good = make(tmp_path / "a.db", (1, "A"), (2, "B"))
    assert report(good, make(tmp_path / "b.db", (2, "B"), (1, "A")), ("a", "b"))[1]
    for n, rows in enumerate(([(1, "A")], [(1, "A"), (2, "C")], [])):
        text, ok = report(good, make(tmp_path / f"c{n}.db", *rows), ("a", "c"))
        assert not ok and "LỆCH" in text and "KHÔNG ĐẠT" in text
    assert not report(good, {}, ("a", "b"))[1] and not report({}, {}, ("a", "b"))[1]
