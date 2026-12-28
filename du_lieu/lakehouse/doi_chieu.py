"""So ghế trong lakehouse với mat-bang.json của Quang: từng ghế phải trùng khu, hạng vé và vị trí."""
import json
from pathlib import Path
from kho import mo_kho

file = Path(__file__).parents[2] / "mat_bang" / "mat-bang.json"
cua_quang = {(g["khu"], g["hang_ve"], g["khoi"], g["hang"], g["so_ghe"]) for g in json.loads(file.read_text(encoding="utf-8"))["ghe"]}
kho = mo_kho()
doc = lambda ten: kho.load_table(f"evac.{ten}").scan().to_arrow().to_pylist()
ten_khu = {k["khu_id"]: k["ten"] for k in doc("khu")}
cua_minh = {(ten_khu[g["khu_id"]], g["hang_ve"], g["khoi"], g["hang"], g["so_ghe"]) for g in doc("ghe")}
print(f"Quang {len(cua_quang)} ghế, mình {len(cua_minh)} ghế")
print("Quang có mà mình thiếu:", len(cua_quang - cua_minh), "| mình có mà Quang không có:", len(cua_minh - cua_quang))
print("KHỚP" if cua_quang == cua_minh else "LỆCH")