"""So ghế trong lakehouse với mat-bang.json của Quang: từng ghế phải trùng khu, hạng ghế và vị trí."""
import json
from pathlib import Path

from kho import open_store, read

file = Path(__file__).parents[2] / "mat_bang" / "mat-bang.json"
theirs = {(s["area"], s["seat_class"], s["block"], s["row"], s["seat_number"]) for s in json.loads(file.read_text(encoding="utf-8"))["seats"]}
store = open_store()
area_name = {a["area_id"]: a["name"] for a in read(store, "areas")}
ours = {(area_name[s["area_id"]], s["seat_class"], s["block"], s["row"], s["seat_number"]) for s in read(store, "seats")}
print(f"Quang {len(theirs)} ghế, mình {len(ours)} ghế")
print("Quang có mà mình thiếu:", len(theirs - ours), "| mình có mà Quang không có:", len(ours - theirs))
print("KHỚP" if theirs == ours else "LỆCH")
raise SystemExit(theirs != ours)
