"""Nghiệp vụ kịch bản: mặt bằng, khán giả, lối bị chặn và sự cố của một tình huống.

Nhận: thông tin người dùng đặt. Trả: kịch bản, danh sách khách kèm lối đề xuất, và gói dữ liệu đưa cho engine (engine_input.py)."""
from fastapi import HTTPException
from pydantic import Field
from sqlalchemy import select

from db import Headcount, Option, Scenario, Stand, StandVersion
from evac.audience import seat_labels
from evac.layout.zones import zone_of

from audience import dataset, headcount as counting
from . import engine_input
from accounts.access import Name, check, readable
from accounts.auth import require
from audience.crowds import Crowds
from results.export import guests_csv
from stands.spec import Situation, stand_of
from stands.layout import cameras_of, describe_layout
from .situation import Hazard, Narrowed, Priority, door_plan, narrow


class ScenarioInput(Name):
    people: int | None = Field(None, ge=1)
    blocked: list[str] = []
    headcount_id: str | None = None
    incident: Hazard | None = None
    narrowed: list[Narrowed] = []


class Scenarios(Crowds):
    def scenarios(self):
        """Mỗi kịch bản kèm kết quả mới nhất của từng phương án."""
        query = self.on_product(self.query(Scenario).join(StandVersion, StandVersion.id == Scenario.version_id))
        stand, _ = self.product_stand()
        items = list(self.s.scalars(query.where(Scenario.headcount_id.is_not(None)).order_by(Scenario.name)))
        latest = {}
        options = self.query(Option).where(Option.scenario_id.in_([i.id for i in items])).order_by(Option.created)
        for option in self.describe_many(options):
            if option["request"].get("priority"):  # xem ở trang so sánh, không lẫn với cách đi thường
                continue
            latest.setdefault(option["scenario_id"], {})[option["request"]["mode"]] = {
                k: option[k] for k in ("id", "stats", "verdict", "approval", "old_core")}
        groups = dict(self.s.execute(select(Headcount.id, Headcount.groups).where(Headcount.id.in_([i.headcount_id for i in items]))).all())
        return [{"id": i.id, "name": i.name, "people": i.people, "groups": groups.get(i.headcount_id), "blocked": i.blocked, "incident": i.incident,
                 "narrowed": i.narrowed or [],
                 "stale": i.version_id != stand.current_id, "results": latest.get(i.id, {})} for i in items]

    def create_scenario(self, key, body):
        version = self.find(StandVersion, key)
        require(self.actor, "engineer")
        check(version.confirmed_at and self.current(version), "Hãy dùng bản đang được xác nhận")
        if body.headcount_id:
            head = self.find(Headcount, body.headcount_id)
            check(head.version_id == key, "Số khán giả này được chốt trên mặt bằng cũ")
            check(head.chosen, "Số khán giả chưa được chốt")
            body = body.model_copy(update={"people": len(counting.walkers(dataset.people(self.s, head.id)))})
        situation = Situation(spec=version.spec, blocked=body.blocked)
        built, narrowed = situation.spec.build(), [n.model_dump() for n in body.narrowed]
        capacity = len(built.seats)
        with readable():
            narrow(version.spec, narrowed)
            if set(situation.blocked) & {n.door for n in body.narrowed}:
                raise ValueError("Một cửa không thể vừa bị chặn vừa mở một phần")
            if body.incident:
                body.incident.area(built)
        if body.people and body.people > capacity:
            raise HTTPException(422, f"Khán đài chỉ có {capacity} chỗ")
        return self.add(Scenario, version_id=key, name=body.name,
                        blocked=situation.blocked, people=capacity if body.people is None else body.people,
                        headcount_id=body.headcount_id, narrowed=narrowed or None,
                        incident=body.incident and body.incident.model_dump())

    def scenario(self, key):
        scenario = self.find(Scenario, key)
        version = self.find(StandVersion, scenario.version_id)
        return {"scenario": scenario, "version": version, "stale": not self.current(version)}

    def scenario_page(self, key):
        data = self.scenario(key)
        scenario, version = data["scenario"], data["version"]
        head = scenario.headcount_id and self.find(Headcount, scenario.headcount_id)
        people = self.audience(scenario)
        spec, opened = self.scene(scenario, version)
        built, seats = stand_of(spec), people and [p["seat"] for p in people]
        layout = describe_layout(built, opened, seats)
        layout["suggested"] = self.suggest(scenario, version, people)
        return {**data, "areas": dataset.areas(self.s, version.id), "version": {"id": version.id, "stand_id": version.stand_id},
                "headcount": self.headcount(head) if head else None,
                "facts": self.find(Stand, version.stand_id).facts or {},
                "cameras": cameras_of(spec),
                "layout": layout}

    @staticmethod
    def scene(scenario, version):
        """Mặt bằng đúng như trong kịch bản (đã đóng bớt cánh cửa) và các cửa còn mở."""
        spec = narrow(version.spec, scenario.narrowed or [])
        return spec, [d for d in stand_of(spec).exits if d not in scenario.blocked]

    def suggest(self, scenario, version, people):
        """Phiếu đề xuất, có xét cửa riêng của từng khu theo loại vé."""
        spec, opened = self.scene(scenario, version)
        built = stand_of(spec)
        return door_plan(built, opened, people and [built.seats[p["seat"]] for p in people], dataset.seats(self.s, version.id))

    def engine_input(self, key, priority=None, *, legacy=False):
        """Gói dữ liệu của một kịch bản, dựng từ các bảng đã chốt."""
        data = self.scenario(key)
        scenario, version = data["scenario"], data["version"]
        head = self.find(Headcount, scenario.headcount_id) if scenario.headcount_id else None
        crowd = head and dataset.people(self.s, head.id)
        with readable():
            return engine_input.build(
                version.spec, scenario.blocked, scenario.people, crowd, crowd and counting.walkers(crowd),
                crowd and dataset.seats(self.s, version.id), dataset.areas(self.s, version.id),
                scenario.narrowed, scenario.incident, Priority(**priority) if priority else None,
                self.chairs(head, crowd) if head and not legacy else None)

    def guests(self, key, priority=None):
        """Từng người trong kịch bản: ghế, nhóm, mức ra và lối đề xuất. Lấy đúng gói dữ liệu engine nhận nên số người luôn khớp."""
        packed, data = self.engine_input(key, priority), self.scenario(key)
        check(packed.audience, "Kịch bản chỉ đặt số người, chưa có danh sách từng ghế. Hãy chọn một lần chốt khán giả")
        scenario, version = data["scenario"], data["version"]
        built, classes = stand_of(packed.spec), {a.name: a.seat_class for a in packed.areas}
        labels, plan = seat_labels(built), self.suggest(scenario, version, self.audience(scenario))
        rows = []
        for wait, group in ((False, packed.audience), (True, packed.waiting)):
            for p in group:
                rows.append({"area": p.area, "seat_class": classes[p.area], "seat": labels[p.seat], "group": p.group,
                             "companion_seat": labels[p.mate] if p.mate is not None else "", "release_order": p.rank + 1,
                             "suggested_exit": "" if wait else plan[zone_of(built, *built.seats[p.seat])], "staff_escort": "yes" if wait else ""})
        return sorted(rows, key=lambda r: (r["release_order"], r["area"], r["seat"]))

    def guests_csv(self, key, priority=None):
        require(self.actor, "engineer")
        return guests_csv(self.guests(key, priority))
