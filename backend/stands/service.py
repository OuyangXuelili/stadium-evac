"""Nghiệp vụ mặt bằng: sân, khu khán đài, các phiên bản mặt bằng, và cả tầng gồm nhiều khu.

Nhận: mô tả mặt bằng hoặc mã khu. Trả: mặt bằng đang dùng, hình vẽ để hiện trên web, lượt kín ghế để chiếu ở trang cả tầng."""
from time import time

from sqlalchemy import select, update

from db import Option, Organization, Scenario, Stand, StandVersion, Venue
from evac.audience import seat_labels
from evac.analysis.hotspots import combine

from audience import dataset
from accounts.access import Access, check
from accounts.auth import audit, require
from .spec import AnySpec, stand_of
from .layout import cameras_of, describe_layout


def along(stand):
    """Thứ tự dọc khán đài. Khu quay 180 độ nằm bên trái điểm gốc của nó, khu chưa có chỗ đặt xếp cuối."""
    at = (stand.facts or {}).get("place")
    return (0, at["x"], -at["turn"], stand.name) if at else (1, 0, 0, stand.name)


class Stands(Access):
    def venues(self):
        return self.s.scalars(self.query(Venue).order_by(Venue.name)).all()

    def venue(self, key):
        venue = self.find(Venue, key)
        stands = self.s.scalars(self.query(Stand).where(Stand.venue_id == key).order_by(Stand.name))
        return {"venue": venue, "stands": list(stands)}

    def product_stand(self):
        """Khán đài mà sản phẩm đang phục vụ, và mặt bằng đang dùng."""
        key = self.product_key()
        check(key, "Chưa nạp khán đài. Kỹ sư cần chạy lệnh nạp khán đài trước.")
        stand = self.find(Stand, key)
        check(stand.current_id, "Mặt bằng khán đài chưa được xác nhận")
        return stand, self.find(StandVersion, stand.current_id)

    def product_key(self):
        if self.chosen in [r.id for r in self.product_stands()]:
            return self.chosen
        return self.s.scalar(select(Organization.stand_id).where(Organization.id == self.org))

    def product_stands(self):
        """Các khu nạp bằng lệnh load_stand: có mặt bằng đang dùng và có thông tin nguồn. Xếp dọc theo khán đài."""
        rows = self.s.scalars(self.query(Stand).where(Stand.current_id.is_not(None), Stand.facts.is_not(None))).all()
        return sorted(rows, key=along)

    def product(self):
        stand, version = self.product_stand()
        built = stand_of(version.spec)
        labels = seat_labels(built)
        return {"venue": self.find(Venue, stand.venue_id).name, "stand": stand, "version_id": version.id,
                "stands": [{"id": r.id, "name": r.name} for r in self.product_stands()],
                "confirmed_at": version.confirmed_at, "facts": stand.facts or {},
                "rows": max(r for _, r, _ in labels), "blocks": len(built.aisles),
                "areas": dataset.areas(self.s, version.id),
                "layout": describe_layout(built, list(built.exits))}

    def tier(self):
        """Các khu của cùng một sân đã có chỗ đặt trong hệ tọa độ chung (facts.place), kèm các lượt kín ghế để chiếu cùng lúc."""
        home, _ = self.product_stand()
        areas = []
        for stand in self.product_stands():
            if stand.venue_id != home.venue_id or not (stand.facts or {}).get("place"):
                continue
            version = self.find(StandVersion, stand.current_id)
            built = stand_of(version.spec)
            areas.append({"id": stand.id, "name": stand.name, "facts": stand.facts,
                          "layout": describe_layout(built, list(built.exits)), "cameras": cameras_of(version.spec),
                          "replay": self.full_house(version.id, len(built.seats))})
        return {"venue": self.find(Venue, home.venue_id).name, "areas": areas}

    def full_house(self, version_id, seats):
        """Kịch bản kín ghế, mở mọi lối, khán giả tự đi. Có nhiều thì lấy lõi hiện tại trước, rồi tới nhiều lượt hơn."""
        found = []
        for option, scenario in self.s.execute(select(Option, Scenario).join(Scenario, Scenario.id == Option.scenario_id).where(
                Option.organization_id == self.org, Scenario.version_id == version_id, Option.people == seats)):
            request = option.request
            if scenario.blocked or scenario.incident or scenario.narrowed or request["mode"] != "nearest" or request.get("priority"):
                continue
            runs = [{"id": r.id, "seed": r.seed, "total_time": r.summary["total_time"], "remaining": r.remaining}
                    for r in option.runs if r.status == "done" and r.summary]
            if runs:
                spots = [r.summary["hotspots"] for r in option.runs if r.status == "done" and r.summary and r.summary.get("hotspots") is not None]
                found.append((not self.old_core(option), len(runs), option.created, {
                    "scenario_id": scenario.id, "name": scenario.name, "people": option.people, "old_core": self.old_core(option), "runs": runs,
                    "hotspots": combine(spots) if spots else None}))
        return max(found, key=lambda f: f[:3])[3] if found else None

    def on_product(self, query):
        stand, _ = self.product_stand()
        return query.where(StandVersion.stand_id == stand.id)

    def create_stand(self, key, name):
        self.find(Venue, key)
        return self.add(Stand, venue_id=key, name=name)

    def stand(self, key):
        stand = self.find(Stand, key)
        versions = self.s.scalars(self.query(StandVersion).where(
            StandVersion.stand_id == key).order_by(StandVersion.created.desc())).all()
        scenarios = self.s.scalars(self.query(Scenario).where(
            Scenario.version_id.in_([v.id for v in versions])).order_by(Scenario.name)).all()
        return {"stand": stand, "versions": versions, "scenarios": scenarios}

    def version(self, key, spec):
        self.find(Stand, key)
        return self.add(StandVersion, stand_id=key, spec=spec.model_dump(), created=time())

    def edit_version(self, key, spec: AnySpec | None):
        version = self.find(StandVersion, key)
        require(self.actor, "engineer")
        values = ({"spec": spec.model_dump()} if spec else
                  {"confirmed_by": self.actor.user_id, "confirmed_at": time()})
        changed = self.s.execute(update(StandVersion).where(
            StandVersion.organization_id == self.org, StandVersion.id == key,
            StandVersion.confirmed_at.is_(None)).values(**values))
        check(changed.rowcount, "Bản đã xác nhận. Hãy tạo phiên bản mới.")
        if not spec:
            self.find(Stand, version.stand_id).current_id = key
            dataset.fill_seats(self.s, version)
            audit(self.s, self.actor, "confirm", key)
        self.s.flush()
        return version

    def current(self, version):
        return self.find(Stand, version.stand_id).current_id == version.id
