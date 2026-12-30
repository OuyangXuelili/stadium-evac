"""Nhận: một phương án cả khán đài đang chờ. Trả: kiểm tra gói mang sang máy khác tự chạy được, và chỉ nạp về kết quả khớp đầu vào."""
import json
import os
import subprocess
import sys
import zipfile

import pytest

from db import Option
from runs.tier import TierInput, film_of
from scripts.carry import TOP, bring, export
from workflow import Workflow

from .test_api import client  # noqa: F401
from .test_five import desk
from .test_tier_run import venue  # noqa: F401


def order(w, venue):  # noqa: F811
    w = Workflow(w.s, w.actor, venue["headers"]["x-stand"])
    return w, w.run_tier(TierInput(name="Mang đi", shut=["A-1"], share=0.2, repeats=1))["id"]


def pack(folder, out, **changed):
    """Gom kết quả như chay.py, có thể sửa vài mục để thử gói không khớp."""
    with zipfile.ZipFile(folder / "ket-qua.zip") as good, zipfile.ZipFile(out, "w") as new:
        for n in good.namelist():
            data = good.read(n)
            new.writestr(n, json.dumps(json.loads(data) | changed) if n.endswith(".kq.json") else data)
    return out


@pytest.mark.skipif(os.name != "nt", reason="gói chỉ chạy trên Windows")
def test_package_runs_alone_and_comes_back(client, venue, tmp_path):  # noqa: F811
    with desk() as w:
        w, key = order(w, venue)
        for option in w.s.query(Option).filter(Option.id != key, Option.scenario_id.is_(None)):
            for r in option.runs:  # chỉ đóng gói phương án của bài này; phiên này bỏ hết khi xong
                r.status = "canceled" if r.status == "queued" else r.status
        w.s.flush()
        assert export(w.s, tmp_path / "goi.zip", 2) == (1, 2)
    with zipfile.ZipFile(tmp_path / "goi.zip") as z:
        assert not [n for n in z.namelist() if ".env" in n or n.endswith((".sqlite", ".db", ".gz"))]
        z.extractall(tmp_path)
    # chạy khi không giữ phiên nào, để hàng đợi của các bài khác vẫn ghi được database
    home = tmp_path / TOP
    (home / "ket-qua").mkdir()
    env = {k: v for k, v in os.environ.items() if k not in ("PYTHONPATH", "DATABASE_URL", "EVAC_DATA")}
    for args in (["mot", "00.json", "2"], ["gom"]):
        ran = subprocess.run([sys.executable, "-B", "-X", "utf8", home / "chay.py", *args], cwd=home, env=env, capture_output=True, text=True, encoding="utf-8")
        assert ran.returncode == 0, ran.stderr
    with desk() as w:
        w, key = order(w, venue)  # cùng đầu vào, mã phương án mới
        assert bring(w.s, pack(home, tmp_path / "sai.zip", option=key, input_hash="x"))[0] == 0
        assert bring(w.s, pack(home, tmp_path / "cu.zip", option=key, core="cu/0"))[0] == 0
        other = pack(home, tmp_path / "khac-may.zip", option=key)
        with zipfile.ZipFile(other, "a") as z:  # lượt đối chiếu ra số khác: không trộn hai máy
            z.writestr("doi-chieu.json", json.dumps({"same": False}))
        assert bring(w.s, other)[0] == 0
        good = pack(home, tmp_path / "dung.zip", option=key)
        assert bring(w.s, good) == (1, [])
        w.s.flush()
        runs = {r.seed: r for r in w.s.get(Option, key).runs}
        try:
            assert runs[2].status == "done" and runs[2].remaining == 0 and runs[2].summary["total_time"] == runs[2].sim_time > 0
            assert film_of(runs[2].id).exists() and runs[1].status == "queued"
            assert bring(w.s, good)[0] == 0  # nạp lần nữa không trùng
        finally:
            film_of(runs[2].id).unlink(missing_ok=True)
