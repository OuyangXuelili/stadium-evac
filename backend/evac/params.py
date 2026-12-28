"""Đọc file thông số trong thong_so/. Mỗi con số trong file phải có nguồn, hoặc ghi rõ là giả định.

Nhận: tên file trong thong_so/. Trả: thông số và nguồn."""
import json
from functools import lru_cache
from pathlib import Path

FOLDER = Path(__file__).parent / "thong_so"


class ParamError(ValueError):
    """File thông số sai; nội dung viết cho người dùng đọc."""


def _check(node, where: str) -> None:
    if not isinstance(node, dict):
        return
    if "gia_tri" in node:
        if not str(node.get("nguon") or "").strip():
            raise ParamError(f"{where}: chưa ghi nguồn. Không có nguồn thì ghi là giả định.")
        return
    for key, child in node.items():
        if key != "ten":
            if not isinstance(child, dict):
                raise ParamError(f"{where}/{key}: phải ghi dạng gia_tri và nguon")
            _check(child, f"{where}/{key}")


def _plain(node):
    if isinstance(node, dict):
        return node["gia_tri"] if "gia_tri" in node else {k: _plain(v) for k, v in node.items()}
    return node


def parse(raw: dict, name: str) -> dict:
    """Giá trị đã bỏ phần nguồn. Dừng nếu thiếu nguồn hoặc tỷ lệ không cộng thành 1."""
    _check(raw, name)
    values = _plain(raw)
    total = sum(g.get("ty_le", 0) for g in values["nhom"].values())
    if abs(total - 1) > 1e-6:
        raise ParamError(f"{name}: tỷ lệ các nhóm cộng lại là {total:.0%}, phải là 100%")
    return values


@lru_cache
def load(name: str) -> dict:
    return parse(raw(name), name)


@lru_cache
def raw(name: str) -> dict:
    return json.loads((FOLDER / f"{name}.json").read_text(encoding="utf-8"))
