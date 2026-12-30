"""Nghiệp vụ kết quả: đọc các lượt đã chạy thành thời gian, kết luận, bảng so sánh, phiếu hỗ trợ và bản ghi chuyển động.

Nhận: mã phương án hoặc mã lượt. Trả: số liệu để hiện lên web hoặc xuất CSV. Không chạy mô phỏng."""
from fastapi import HTTPException
from sqlalchemy import select

from db import Approval, DATA, Headcount, Option, Run, Scenario, Stand, StandVersion, Venue
from evac.audience import seat_labels
from evac.layout.wheelchair import filled
from evac.layout.zones import usual_exit, zone_of

from audience import dataset
from accounts.access import check
from .export import runs_csv
from scenarios.service import Scenarios
from runs.request import CORE
from stands.spec import stand_of
from .summary import view


def guessed(head: Headcount) -> bool:
    """Chỗ ngồi và nhóm khán giả là giả định, không phải của người thật: kín ghế, dữ liệu mẫu, đặt tay, hoặc chỉ có camera đếm."""
    return head.source in ("full", "sample", "mix") or head.sold is None


class Results(Scenarios):
    def approval(self, option):
        return self.s.scalar(self.query(Approval).where(Approval.option_id == option.id))

    def stale(self, option):
        """Mặt bằng đã đổi từ lúc tạo phương án."""
        return self.scenario(option.scenario_id)["stale"]

    def describe(self, option):
        return self.describe_many(self.query(Option).where(Option.id == option.id))[0]

    def describe_many(self, query):
        query = (query.outerjoin(Approval, (Approval.option_id == Option.id) &
                                 (Approval.organization_id == self.org))
                 .outerjoin(Scenario, (Scenario.id == Option.scenario_id) &
                            (Scenario.organization_id == self.org))
                 .outerjoin(StandVersion, (StandVersion.id == Scenario.version_id) &
                            (StandVersion.organization_id == self.org))
                 .outerjoin(Stand, (Stand.id == StandVersion.stand_id) &
                            (Stand.organization_id == self.org))
                 .outerjoin(Venue, (Venue.id == Stand.venue_id) &
                            (Venue.organization_id == self.org))
                 .add_columns(Approval, Scenario, Stand.current_id, Stand.facts))
        return [self.present(*row) for row in self.s.execute(query)]

    def present(self, option, approval, scenario, current, facts):
        result = view(option, (facts or {}).get("limit"))
        if approval and self.actor.role == "viewer" and approval.status != "approved":
            result["request"]["plan"] = None
            approval = None
        stale = bool(scenario and scenario.version_id != current)
        if scenario:
            result["context"] = scenario.name
        return dict(result, approval=approval, scenario_id=option.scenario_id, stale=stale, old_core=self.old_core(option))

    def before_fire(self, key):
        """Cùng mặt bằng, cùng khán giả, cùng lối mở nhưng không có sự cố: để so trước và sau. Chưa chạy thì trả None."""
        s = self.find(Scenario, key)
        same = self.s.scalars(self.query(Scenario).where(Scenario.version_id == s.version_id, Scenario.headcount_id == s.headcount_id)).all()
        ids = [o.id for o in same if not o.incident and o.people == s.people and sorted(o.blocked) == sorted(s.blocked) and (o.narrowed or []) == (s.narrowed or [])]
        found = self.describe_many(self.query(Option).where(Option.scenario_id.in_(ids)).order_by(Option.created.desc()))
        return next((o for o in found if o["request"]["mode"] == "nearest" and not o["request"].get("priority") and o["stats"]), None)

    @staticmethod
    def can_sheet(option):
        """Có soạn phiếu cho nhân viên được không. Kịch bản một khu thì phiếu tạo cùng lúc với lượt chạy theo phiếu."""
        return False

    @staticmethod
    def old_core(option):
        """Có lượt chạy bằng lõi khác bản hiện tại: không trộn thêm lượt mới vào, phải chạy lại từ đầu."""
        return any(r.engine_version != CORE for r in option.runs)

    def options(self, scenario_id=None, sheets=False):
        query = self.query(Option).order_by(Option.created.desc())
        if sheets:
            query = query.where(Approval.id.is_not(None))
            key = self.product_key()
            if key:
                query = query.where(Stand.id == key)
            if self.actor.role == "viewer":
                query = query.where(Approval.status == "approved")
        else:
            if scenario_id:
                self.find(Scenario, scenario_id)
            query = query.where(Option.scenario_id == scenario_id)
        return self.describe_many(query)

    def runs_csv(self, key):
        option = self.find(Option, key)
        data = self.scenario(option.scenario_id)
        facts = self.find(Stand, data["version"].stand_id).facts or {}
        return runs_csv(self.describe(option), facts.get("limit"))

    def support(self, key):
        """Phiếu hỗ trợ: ai cần giúp, ngồi đâu, đi lối nào, cần mấy nhân viên."""
        option = self.find(Option, key)
        sheet = self.approval(option)
        if self.actor.role == "viewer" and not (sheet and sheet.status == "approved"):
            raise HTTPException(403, "Phiếu chưa được duyệt")
        data = self.scenario(option.scenario_id)
        scenario = data["scenario"]
        check(scenario.headcount_id, "Kịch bản này không có danh sách khán giả")
        head = self.find(Headcount, scenario.headcount_id)
        people = dataset.people(self.s, head.id)
        built = stand_of(data["version"].spec)
        labels = seat_labels(built)
        opened = [d for d in built.exits if d not in scenario.blocked]
        plan, rows = option.request.get("plan") or {}, []
        chairs = self.chairs(head, people)
        doors = iter(b["door"] for b in filled(built, chairs) for _ in range(b["places"]))
        outside = 0
        for p in people:
            if p["group"] not in ("assisted", "wheelchair"):
                continue
            x, y = built.seats[p["seat"]]
            chair = p["group"] == "wheelchair"
            if chair:
                door = next(doors, None)
                outside += door is None
                if door not in opened:
                    door = None
            else:
                door = plan.get(zone_of(built, x, y)) or usual_exit(built, x, opened)
            rows.append({"seat": labels[p["seat"]], "need": p["group"],
                         "mate": labels[p["mate"]] if p["mate"] is not None else None,
                         "exit": door, "staff": door is None or p["mate"] is None})
        rows.sort(key=lambda r: (r["need"] != "wheelchair", not r["staff"], r["seat"]))
        return {"rows": rows, "staff": sum(r["staff"] for r in rows), "outside": outside, "assumed": guessed(head)}

    def get_run(self, key):
        run = self.s.scalar(select(Run).join(Option).where(
            Option.organization_id == self.org, Run.id == key))
        if not run:
            raise HTTPException(404, "Không có lượt chạy này")
        return run

    def frames(self, key):
        """Bản ghi chuyển động của một lượt, đã nén gzip."""
        run = self.get_run(key)
        check(run.status == "done", "Lượt này chưa chạy xong")
        path = DATA / f"{run.id}.frames.json.gz"
        if not path.is_file():
            raise HTTPException(404, "Không còn bản ghi chuyển động")
        return path.read_bytes()
