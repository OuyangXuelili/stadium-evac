"""Moi bai thu chay tren du lieu tam. Dat o day vi pytest nap file nay truoc moi file thu:
module db chon noi luu ngay luc duoc import, dat muon hon la ghi vao du lieu that."""
import os
import tempfile

_folder = tempfile.TemporaryDirectory(prefix="evac-test-", ignore_cleanup_errors=True)
os.environ["EVAC_DATA"] = _folder.name
os.environ.pop("DATABASE_URL", None)


def pytest_configure():
    import db
    assert str(db.DATA) == _folder.name, "Bai thu dang tro vao du lieu that"
