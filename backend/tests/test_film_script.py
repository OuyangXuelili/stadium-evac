"""Lệnh quay video phải ghi đúng lượt, đúng khán đài và đủ thời lượng. Nhận: một lượt chạy qua hàng đợi. Trả: báo sai khi chữ hoặc độ dài lệch."""
import shutil
import subprocess

import pytest

from db import Run, session
from runs.request import CORE
from scripts import film

from .test_api import client, engineer  # noqa: F401
from .test_tier_run import add, finish, venue  # noqa: F401


def test_film_says_which_run_it_shows(client, venue, tmp_path):  # noqa: F811
    done = finish(client, venue, add(client, venue, name="KB-02, thử", shut=["A-1"]).json()["id"])
    shown = done["runs"][0]
    assert shown["engine_version"] == CORE and shown["seed"] == 1  # màn chiếu đọc hai số này
    with session() as s:
        run = s.get(Run, shown["id"])
        info = film.told(s, run)
        assert info["name"] == "KB-02, thử" and info["mode"] == film.MODES["nearest"] and info["shut"] == ["A-1"]
        assert "Khu A" in info["where"] and "Khu B" in info["where"] and film.core_of(run) == CORE.split("/")[1][:12]
        fps, films = film.film_of(run)
        picture = film.Picture(run, info, "Khán đài giả định")
        assert picture.frame(films, 0, 0, 10).size == (film.WIDE, film.TALL) and sum(len(f[0]) for f in films.values()) == info["people"]
        if not shutil.which("ffmpeg"):
            pytest.skip("Máy không có ffmpeg")
        end = film.shoot(run, info, tmp_path / "a.mp4", 20)
    assert end == shown["total_time"]
    if probe := shutil.which("ffprobe"):
        long = float(subprocess.run([probe, "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", str(tmp_path / "a.mp4")], capture_output=True, text=True).stdout)
        assert abs(long - (end / 20 + 2)) < 0.2  # nhanh 20 lần, thêm hai giây hình cuối
