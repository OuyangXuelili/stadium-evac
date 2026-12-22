"""Nap khan dai cua san pham tu file cau hinh: python -m scripts.load_stand <file .json>

File gom: venue, name, drawing (duong dan DXF, tinh tu cho dat file), facts (limit tinh bang giay,
limit_source, design_seats, source, url, notes). Chay lai thi chi tao ban moi khi ban ve thay doi.
"""
import json
import sys
from pathlib import Path
from time import time

from sqlalchemy import select

from db import Organization, Stand, StandVersion, Venue, migrate, session
from services.simulation import import_drawing


def load(path: Path, org_id: str = "initial") -> dict:
    config = json.loads(path.read_text(encoding="utf-8"))
    drawing = path.parent / config["drawing"]
    read = import_drawing(drawing.name, drawing.read_bytes(), None, None)
    if read["error"]:
        raise SystemExit(f"Bản vẽ chưa dùng được: {read['error']}")
    spec = json.loads(json.dumps(read["drawing"]))
    with session() as s:
        org = s.get(Organization, org_id)
        stand = s.get(Stand, org.stand_id) if org.stand_id else None
        if not stand or stand.name != config["name"]:
            venue = s.scalar(select(Venue).where(Venue.organization_id == org_id, Venue.name == config["venue"]))
            venue = venue or Venue(organization_id=org_id, name=config["venue"])
            s.add(venue)
            s.flush()
            stand = Stand(organization_id=org_id, venue_id=venue.id, name=config["name"])
            s.add(stand)
            s.flush()
        stand.facts = config["facts"]
        current = s.get(StandVersion, stand.current_id) if stand.current_id else None
        fresh = not current or current.spec != spec
        if fresh:
            version = StandVersion(organization_id=org_id, stand_id=stand.id, spec=spec, created=time(), confirmed_at=time())
            s.add(version)
            s.flush()
            stand.current_id = version.id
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
