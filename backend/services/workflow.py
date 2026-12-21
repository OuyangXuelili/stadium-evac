from time import time

from fastapi import HTTPException
from pydantic import BaseModel, ConfigDict, Field
from sqlalchemy import func, select, update

from api.db import Approval, Option, Run, Scenario, Stand, StandVersion, Venue
from .auth import audit, require
from .simulation import AnySpec, OptionRequest, Situation, build_option, view


class Name(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True, extra="forbid")
    name: str = Field(min_length=1, max_length=120)


class ScenarioInput(Name):
    people: int | None = Field(None, ge=1)
    blocked: list[str] = []


class RunInput(BaseModel):
    model_config = ConfigDict(extra="forbid")
    mode: str = Field(pattern="^(nearest|plan|reroute)$")
    plan: dict[str, str] | None = None
    repeats: int = Field(10, ge=1, le=20)


def check(condition, message):
    if not condition:
        raise HTTPException(409, message)


class Workflow:
    def __init__(self, session, actor):
        self.s = session
        self.actor = actor
        self.org = actor.organization_id

    def query(self, model):
        return select(model).where(model.organization_id == self.org)

    def find(self, model, key):
        obj = self.s.scalar(self.query(model).where(model.id == key))
        if not obj:
            raise HTTPException(404, "Không tìm thấy dữ liệu")
        return obj

    def add(self, model, **fields):
        require(self.actor, "engineer")
        obj = model(organization_id=self.org, **fields)
        self.s.add(obj)
        self.s.flush()
        return obj

    def venues(self):
        return self.s.scalars(self.query(Venue).order_by(Venue.name)).all()

    def venue(self, key):
        venue = self.find(Venue, key)
        stands = self.s.scalars(self.query(Stand).where(Stand.venue_id == key).order_by(Stand.name))
        return {"venue": venue, "stands": list(stands)}

    def overview(self):
        """So lieu cho trang dau va cac phuong an gan day."""
        def count(model, *where):
            return self.s.scalar(select(func.count()).select_from(model).where(
                model.organization_id == self.org, *where))
        recent = self.query(Option).where(Option.scenario_id.is_not(None)).order_by(Option.created.desc()).limit(6)
        stands = self.s.execute(
            select(Stand.id, Stand.name, Venue.name.label("venue"), StandVersion.spec)
            .join(Venue, Venue.id == Stand.venue_id)
            .outerjoin(StandVersion, StandVersion.id == Stand.current_id)
            .where(Stand.organization_id == self.org).order_by(Venue.name, Stand.name).limit(12))
        return {
            "venues": count(Venue), "stands": count(Stand), "scenarios": count(Scenario),
            "pending": count(Approval, Approval.status == "pending"),
            "approved": count(Approval, Approval.status == "approved"),
            "stand_list": [dict(row) for row in stands.mappings()],
            "recent": self.describe_many(recent),
        }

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
            audit(self.s, self.actor, "confirm", key)
        self.s.flush()
        return version

    def current(self, version):
        return self.find(Stand, version.stand_id).current_id == version.id

    def create_scenario(self, key, body):
        version = self.find(StandVersion, key)
        require(self.actor, "engineer")
        check(version.confirmed_at and self.current(version), "Hãy dùng bản đang được xác nhận")
        situation = Situation(spec=version.spec, blocked=body.blocked)
        capacity = len(situation.spec.build().seats)
        if body.people and body.people > capacity:
            raise HTTPException(422, f"Khán đài chỉ có {capacity} chỗ")
        return self.add(Scenario, version_id=key, name=body.name,
                        blocked=situation.blocked, people=body.people or capacity)

    def scenario(self, key):
        scenario = self.find(Scenario, key)
        version = self.find(StandVersion, scenario.version_id)
        return {"scenario": scenario, "version": version, "stale": not self.current(version)}

    def run(self, key, body):
        data = self.scenario(key)
        require(self.actor, "engineer")
        scenario, version = data["scenario"], data["version"]
        check(version.confirmed_at and not data["stale"], "Hãy dùng phiên bản mới nhất đã xác nhận")
        request = OptionRequest(spec=version.spec, people=scenario.people,
                                blocked=scenario.blocked, **body.model_dump())
        option = build_option(request, scenario)
        self.s.add(option)
        self.s.flush()
        if body.mode == "plan":
            self.add(Approval, option_id=option.id, author_id=self.actor.user_id,
                     status="draft", changed=time())
        audit(self.s, self.actor, "run", option.id)
        return self.describe(option)

    def approval(self, option):
        return self.s.scalar(self.query(Approval).where(Approval.option_id == option.id))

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
                 .add_columns(Approval, Scenario, Stand.current_id, Stand.name, Venue.name))
        return [self.present(*row) for row in self.s.execute(query)]

    def present(self, option, approval, scenario, current, stand_name, venue_name):
        result = view(option)
        if approval and self.actor.role == "viewer" and approval.status != "approved":
            result["request"] = {**option.request, "plan": None}
            approval = None
        stale = bool(scenario and scenario.version_id != current)
        if scenario:
            result["context"] = f"{venue_name} · {stand_name} · {scenario.name}"
        return dict(result, approval=approval, scenario_id=option.scenario_id, stale=stale)

    def options(self, scenario_id=None, sheets=False):
        query = self.query(Option).order_by(Option.created.desc())
        if sheets:
            query = query.where(Approval.id.is_not(None))
            if self.actor.role == "viewer":
                query = query.where(Approval.status == "approved")
        else:
            if scenario_id:
                self.find(Scenario, scenario_id)
            query = query.where(Option.scenario_id == scenario_id)
        return self.describe_many(query)

    def get_run(self, key):
        run = self.s.scalar(select(Run).join(Option).where(
            Option.organization_id == self.org, Run.id == key))
        if not run:
            raise HTTPException(404, "Không có lượt chạy này")
        return run

    def cancel(self, key):
        option = self.find(Option, key)
        require(self.actor, "engineer")
        approval = self.approval(option)
        check(option.scenario_id and (not approval or approval.status == "draft"),
              "Không thể hủy phương án này")
        changed = self.s.execute(update(Run).where(
            Run.option_id == key, Run.status.in_(["queued", "running"])).values(status="canceled"))
        check(changed.rowcount, "Không còn lượt nào đang chạy")
        audit(self.s, self.actor, "cancel", key)
        self.s.flush()
        return self.describe(option)

    def transition(self, key, action, reason=None):
        option = self.find(Option, key)
        require(self.actor, "engineer" if action == "submit" else "reviewer")
        sheet = self.approval(option)
        check(sheet and sheet.status != "approved", "Phiếu không tồn tại hoặc đã khóa")
        check(not self.scenario(option.scenario_id)["stale"], "Phiếu đã lỗi thời")
        if action == "submit":
            check(sheet.status in ("draft", "returned"), "Phiếu đã gửi duyệt")
            if sheet.author_id != self.actor.user_id:
                raise HTTPException(403, "Chỉ người soạn được gửi phiếu")
            check(len(option.runs) >= 3 and all(
                r.status == "done" and r.remaining == 0 and r.summary and r.summary.get("remaining") == 0
                for r in option.runs), "Cần ít nhất 3 lượt, tất cả đều hoàn tất và không còn người kẹt")
            status, reviewer = "pending", None
        else:
            check(sheet.status == "pending", "Phiếu chưa được gửi duyệt")
            if sheet.author_id == self.actor.user_id:
                raise HTTPException(403, "Người soạn không được tự duyệt")
            if action == "reject" and not (reason or "").strip():
                raise HTTPException(422, "Cần ghi lý do trả lại")
            status = {"approve": "approved", "reject": "returned"}[action]
            reviewer = self.actor.user_id
        changed = self.s.execute(update(Approval).where(
            Approval.organization_id == self.org, Approval.id == sheet.id,
            Approval.status == sheet.status).values(status=status, reviewer_id=reviewer,
                                                    reason=reason, changed=time()))
        check(changed.rowcount, "Trạng thái phiếu đã thay đổi. Hãy tải lại trang.")
        audit(self.s, self.actor, action, key)
        return self.describe(option)
