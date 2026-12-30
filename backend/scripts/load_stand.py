"""Nap khan dai cua san pham tu file cau hinh: python -m scripts.load_stand <file .json>

File gom: venue, name, drawing (duong dan DXF hoac file .json mo ta cau thang giua hang ghe, tinh tu cho dat file), facts (limit tinh bang giay,
limit_source, design_seats, source, url, notes), areas neu co chia khu: [{"name", "class": vip | standard | wheelchair,
"blocks": [1, 2], "rows": [1, 3], "doors": ["1"], "step_free": false, "time_limit": 360}],
bays neu dat khoang xe lan (chi cho ban ve DXF, xem evac/wheelchair.py): ghe trong khoang bi bo khoi mat bang.
old_names: cac ten cu cua khu nay, de doi ten ma khong tao khu moi.
default: false neu chi them khu nay vao danh sach, khong doi khu mac dinh. Chay lai thi chi tao ban moi khi ban ve hoac cach chia khu thay doi.
"""
import json
import sys
from pathlib import Path
from time import time

from pydantic import ValidationError
from sqlalchemy import select

from db import Organization, Stand, StandVersion, Venue, migrate, session
from audience import dataset
from stands.spec import Drawing, Wells, import_drawing


def read_spec(drawing: Path, bays: list[dict] | None = None) -> dict:
    if drawing.suffix == ".json":  # mô tả sẵn: khu có hầm riêng (Drawing) hoặc cầu thang giữa hàng ghế (Wells)
        try:
            plan = json.loads(drawing.read_bytes())
            kind = Drawing if "concourse" in plan else Wells
            return kind.model_validate(plan | ({"bays": bays} if bays else {})).model_dump(mode="json")
        except ValidationError as e:
            raise SystemExit(f"Mô tả mặt bằng chưa dùng được: {e.errors()[0]['msg']}")
    read = import_drawing(drawing.name, drawing.read_bytes(), None, None)
    if read["error"]:
        raise SystemExit(f"Bản vẽ chưa dùng được: {read['error']}")
    spec = json.loads(json.dumps(read["drawing"]))
    if not bays:
        return spec
    try:
        return Drawing.model_validate(spec | {"bays": bays}).model_dump(mode="json")
    except ValidationError as e:
        raise SystemExit(f"Khoang xe lăn chưa dùng được: {e.errors()[0]['msg']}")


def load(path: Path, org_id: str = "initial") -> dict:
    config = json.loads(path.read_text(encoding="utf-8"))
    spec, names = read_spec(path.parent / config["drawing"], config.get("bays")), [config["name"], *config.get("old_names", [])]
    with session() as s:
        org = s.get(Organization, org_id)
        venue = s.scalar(select(Venue).where(Venue.organization_id == org_id, Venue.name == config["venue"]))
        venue = venue or Venue(organization_id=org_id, name=config["venue"])
        s.add(venue)
        s.flush()
        stand = s.get(Stand, org.stand_id) if org.stand_id else None
        if not stand or stand.name not in names:
            # đã nạp trước đây thì dùng lại, không tạo khu trùng tên
            stand = s.scalar(select(Stand).where(Stand.venue_id == venue.id, Stand.name.in_(names), Stand.facts.is_not(None)))
        if not stand:
            stand = Stand(organization_id=org_id, venue_id=venue.id, name=config["name"])
            s.add(stand)
            s.flush()
        stand.name, stand.facts = config["name"], config["facts"]
        current = s.get(StandVersion, stand.current_id) if stand.current_id else None
        areas = config.get("areas")
        if current:
            dataset.fill_seats(s, current)
        wanted = dataset.layout_of(StandVersion(spec=spec), areas)
        fresh = not current or current.spec != spec or [(r.area, r.seat_class, r.doors, r.step_free, r.time_limit) for r in dataset.seats(s, current.id)] != wanted
        if fresh:
            version = StandVersion(organization_id=org_id, stand_id=stand.id, spec=spec, created=time(), confirmed_at=time())
            s.add(version)
            s.flush()
            dataset.fill_seats(s, version, areas)
            stand.current_id = version.id
        if config.get("default", True) or not org.stand_id:
            org.stand_id = stand.id
        s.commit()
        return {"stand": stand.id, "seats": len(spec["seats"]), "new_version": fresh}


if __name__ == "__main__":
    if len(sys.argv) != 2:
        raise SystemExit(__doc__)
    sys.stdout.reconfigure(encoding="utf-8")
    migrate()
    done = load(Path(sys.argv[1]))
    print(f"Đã nạp khán đài, {done['seats']} ghế. " + ("Tạo bản mặt bằng mới." if done["new_version"] else "Mặt bằng không đổi."))
