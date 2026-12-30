"""Ghép các khu của một tầng thành một mặt bằng, chưa chạy mô phỏng:

python -m scripts.join_tier <khu 1 .json> <khu 2 .json> ... <file ra .json>

File khu là file cấu hình của load_stand. Mục facts cần có place (chỗ đặt trên mặt bằng chung) và limit; links là các đoạn
sàn nối với khu khác, trong hệ tọa độ chung: [{"left", "near", "right", "far", "source"}]. Kín ghế, mở mọi lối.
"""
import json
import sys
from dataclasses import replace
from pathlib import Path

from evac.audience import by_share
from evac.layout.drawing import stand_from
from evac.layout.from_stand import to_place
from evac.layout.join import Part, join
from evac.layout.place import Place
from scripts.load_stand import read_spec


def join_files(paths: list[Path]) -> Place:
    parts, links = [], []
    for path in paths:
        config = json.loads(path.read_text(encoding="utf-8"))
        facts, stand = config["facts"], stand_from(read_spec(path.parent / config["drawing"], config.get("bays")))
        at = facts["place"]
        whole = replace(to_place(stand, list(stand.exits), by_share(stand)), moc=facts["limit"])
        parts.append(Part(at["code"], whole, at["x"], at["y"], at["turn"]))
        links += [(k["left"], k["near"], k["right"], k["far"]) for k in facts.get("links", [])]
    return join(parts, links)


if __name__ == "__main__":
    if len(sys.argv) < 4:
        raise SystemExit(__doc__)
    sys.stdout.reconfigure(encoding="utf-8")
    *files, out = map(Path, sys.argv[1:])
    place = join_files(files)
    out.write_text(json.dumps(place.to_dict(), ensure_ascii=False), encoding="utf-8")
    print(f"Đã ghép {len(files)} khu: {len(place.nguoi)} người, {len(place.dich)} lối ra, sàn {place.area.area:.0f} m². Mọi người đều có đường ra. Chưa chạy mô phỏng.")
