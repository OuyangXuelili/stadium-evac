"""Moi bai thu chay tren du lieu tam. Dat o day vi pytest nap file nay truoc moi file thu:
module db chon noi luu ngay luc duoc import, dat muon hon la ghi vao du lieu that."""
import os
import tempfile

_folder = tempfile.TemporaryDirectory(prefix="evac-test-", ignore_cleanup_errors=True)
os.environ["EVAC_DATA"] = _folder.name
os.environ.pop("DATABASE_URL", None)
# Chay ca bo bai thu tren PostgreSQL: dat EVAC_TEST_DATABASE_URL tro toi mot database trong, ten co chu "test"
if _url := os.environ.get("EVAC_TEST_DATABASE_URL"):
    assert "test" in _url.rsplit("/", 1)[1], "Chi thu tren database co chu test trong ten"
    os.environ["DATABASE_URL"] = _url


def pytest_configure():
    import db
    assert str(db.DATA) == _folder.name, "Bai thu dang tro vao du lieu that"
