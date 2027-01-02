"""Diễn tập tắt ngang API khi đang có lượt chạy và lượt chờ. Chạy 4 lượt mô phỏng nhỏ nên chỉ làm trên máy của GitHub."""
import os

import pytest

from scripts import sprint_drill


@pytest.mark.skipif(not os.environ.get("GITHUB_ACTIONS"), reason="chỉ diễn tập trên máy của GitHub")
def test_runs_finish_without_the_api(tmp_path, capsys):
    found = sprint_drill.item(tmp_path)
    with capsys.disabled():  # GitHub giữ dòng này lại để check_sprint.py đọc
        print(f"\n::{'notice' if found.ok else 'error'} title={found.name.replace(',', '%2C')}::{found.found}")
    assert found.ok, found.found
