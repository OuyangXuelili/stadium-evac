"""Nghiệp vụ lúc đang sơ tán: số người camera đếm được ở từng lối, và hướng của đèn chỉ dẫn.

Nhận: số đếm camera, chỗ vật rơi. Trả: số mới nhất, lệnh đèn chờ xác nhận. Đèn chỉ nhận lệnh đã có người xác nhận."""
import gzip
import json
from time import time
from typing import Literal

from fastapi import HTTPException
from pydantic import BaseModel, ConfigDict, Field
from sqlalchemy import func, select

from db import DATA, LiveCount, Option, Run, Scenario
from evac.layout.from_stand import to_place
from evac.incidents.incident import Guide
from evac.incidents.signs import guide_wells, where_people_go

from accounts.access import check, readable
from accounts.auth import audit, require
from .service import Scenarios
from stands.spec import stand_of
from .situation import Incident


class Reading(BaseModel):
    """Số người đã ra ở từng lối, cộng dồn từ lúc báo động."""
    model_config = ConfigDict(extra="forbid")
    at: float = Field(ge=0, le=7200)  # giây kể từ lúc báo động
    out: dict[str, int]


class Report(BaseModel):
    """Có vật rơi: ở đâu, và bản sao số đang ở giây nào của lượt chạy nào."""
    model_config = ConfigDict(extra="forbid")
    run_id: str
    at: float = Field(ge=0, le=7200)
    aisle: int
    row_from: int
    row_to: int
    side: Literal["", "trai", "phai"] = ""


class Live(Scenarios):
    def receive(self, key, body: Reading):
        data = self.scenario(key)
        require(self.actor, "engineer")
        doors = stand_of(data["version"].spec).exits.keys()
        if set(body.out) - doors or any(n < 0 for n in body.out.values()):
            raise HTTPException(422, "Số camera có lối ra không tồn tại hoặc số âm")
        if not body.out:
            raise HTTPException(422, "Chưa có số của lối ra nào")
        received = time()
        self.s.add_all(LiveCount(scenario_id=key, received=received, door=d, at=body.at, count_out=n) for d, n in body.out.items())
        self.s.flush()
        return self.live(key)

    def live(self, key):
        """Số mới nhất và đã cũ bao nhiêu giây; None nếu chưa camera nào gửi."""
        self.find(Scenario, key)
        latest = select(func.max(LiveCount.received)).where(LiveCount.scenario_id == key).scalar_subquery()
        found = self.s.scalars(select(LiveCount).where(LiveCount.scenario_id == key, LiveCount.received == latest)).all()
        return {"at": found[0].at, "out": {r.door: r.count_out for r in found}, "age": time() - found[0].received} if found else None

    def led_propose(self, key, body: Report):
        """Từ chỗ mọi người đang đứng trong bản sao số, tính mỗi đèn chỉ về lối nào. Chưa phát gì cho tới khi có người xác nhận."""
        data = self.scenario(key)
        require(self.actor, "engineer")
        run = self.s.scalar(select(Run).join(Option, Option.id == Run.option_id).where(
            Run.id == body.run_id, Option.scenario_id == key, Option.organization_id == self.org))
        path = DATA / f"{body.run_id}.frames.json.gz"
        check(run and path.exists(), "Lượt chạy này chưa có dữ liệu chiếu lại")
        stand = stand_of(self.scene(data["scenario"], data["version"])[0])
        opened = [d for d in stand.exits if d not in data["scenario"].blocked]
        with readable():
            fallen = Incident(aisle=body.aisle, row_from=body.row_from, row_to=body.row_to, side=body.side, at=max(1, body.at)).for_engine(led=True)
            place = to_place(stand, opened) if stand.wells else None
            guide = guide_wells(stand, fallen, place, None) if place else Guide(stand, fallen, None, opened)
        with gzip.open(path, "rt", encoding="utf-8") as f:
            film = json.load(f)
        frame = film["frames"][min(len(film["frames"]) - 1, int(body.at * film["fps"]))]
        spots = [(x, y) for x, y, *_ in frame]
        guide.signs = guide.choose(where_people_go(stand, place, spots) if place else {i: (p, guide.cell(p[0])[0]) for i, p in enumerate(spots)})
        data["scenario"].led_order = {"status": "proposed", "at": body.at, "people": len(frame), "by": None, **guide.report()}
        return data["scenario"].led_order

    def led_confirm(self, key):
        scenario = self.find(Scenario, key)
        require(self.actor, "engineer")
        check(scenario.led_order, "Chưa có hướng đèn nào để phát")
        scenario.led_order = scenario.led_order | {"status": "confirmed", "by": self.actor.user_id, "sent": time()}
        audit(self.s, self.actor, "led", key)
        return scenario.led_order

    def led_order(self, key):
        """Bộ điều khiển đèn đọc ở đây. Chỉ trả lệnh đã có người xác nhận."""
        order = self.find(Scenario, key).led_order
        return order if order and order["status"] == "confirmed" else None
