import gzip
import json
import uuid
from collections import Counter
from contextlib import contextmanager
from time import time

from fastapi import HTTPException
from pydantic import BaseModel, ConfigDict, Field, ValidationError
from sqlalchemy import func, select, update

from db import DATA, Approval, Headcount, LiveCount, Option, Organization, Run, Scenario, Stand, StandVersion, Venue
from evac.audience import seat_labels
from evac.incident import Guide
from evac.zones import usual_exit, zone_of

from . import dataset, engine_input, headcount as counting
from .acceptance import MAX_RUNS
from .auth import audit, require
from .export import guests_csv, runs_csv
from .situation import Incident, Narrowed, Priority, door_plan, narrow
from .simulation import CORE, MIN_RUNS, AnySpec, OptionRequest, Situation, build_option, cameras_of, describe_layout, stand_of, view


class Name(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True, extra="forbid")
    name: str = Field(min_length=1, max_length=120)


class ScenarioInput(Name):
    people: int | None = Field(None, ge=1)
    blocked: list[str] = []
    headcount_id: str | None = None
    incident: Incident | None = None
    narrowed: list[Narrowed] = []


class RunInput(BaseModel):
    model_config = ConfigDict(extra="forbid")
    mode: str = Field(pattern="^(nearest|plan|reroute|led)$")
    plan: dict[str, str] | None = None
    repeats: int = Field(10, ge=1, le=MAX_RUNS)
    priority: Priority | None = None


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


def check(condition, message):
    if not condition:
        raise HTTPException(409, message)


@contextmanager
def readable():
    """Lỗi dữ liệu của tình huống là câu viết cho người dùng, trả về như lỗi nhập liệu."""
    try:
        yield
    except ValidationError:
        raise
    except ValueError as e:
        raise HTTPException(422, str(e)) from e


class Workflow:
    def __init__(self, session, actor, stand=None):
        self.s = session
        self.actor = actor
        self.org = actor.organization_id
        self.chosen = stand  # khu khán đài người dùng đang xem, bỏ trống thì theo khu mặc định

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
        """Các khu nạp bằng lệnh load_stand: có mặt bằng đang dùng và có thông tin nguồn."""
        return self.s.scalars(self.query(Stand).where(Stand.current_id.is_not(None), Stand.facts.is_not(None)).order_by(Stand.name)).all()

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

    def on_product(self, query):
        stand, _ = self.product_stand()
        return query.where(StandVersion.stand_id == stand.id)

    def headcounts(self):
        query = self.on_product(self.query(Headcount).join(StandVersion, StandVersion.id == Headcount.version_id))
        _, version = self.product_stand()
        return [self.headcount(h, version.id) for h in self.s.scalars(query.order_by(Headcount.created.desc()))]

    def headcount(self, item, current=None):
        result = {c.name: getattr(item, c.name) for c in Headcount.__table__.columns if c.name != "people"}
        groups = item.groups or {}
        ready = item.chosen is not None
        walking = len(counting.walkers(dataset.people(self.s, item.id))) if groups.get("wheelchair") and ready else sum(groups.values())
        return result | {"total": sum(groups.values()) if ready else None,
                         "simulated": walking if ready else None,
                         "events": item.source in ("files", "sample", "api") and dataset.event_span(self.s, item.id),
                         "stale": current is not None and item.version_id != current}

    def create_headcount(self, name, source, files=None, counts=None, fill=False):
        require(self.actor, "engineer")
        _, version = self.product_stand()
        built = stand_of(version.spec)
        item = Headcount(organization_id=self.org, version_id=version.id, author_id=self.actor.user_id,
                         name=name, source=source, created=time(), notes=[], chosen=None)
        dataset.fill_seats(self.s, version)
        if source in ("full", "mix"):
            people = counting.full(built) if source == "full" else counting.mix(
                built, counts, fill, dataset.classes(self.s, version.id))
            item.chosen, item.groups = "full", counting.group_sizes(people)
            item.notes = ["Số người từng nhóm do người lập kịch bản đặt, không phải khán giả thật"] if source == "mix" else ["Kín ghế, chia nhóm theo tỷ lệ trong nghiên cứu, chưa phải khán giả thật của sân"]
            self.s.add(item)
            self.s.flush()
            dataset.save_audience(self.s, item, people, "share")
        else:
            found = counting.count(built, files["tickets"], files.get("gate"), files.get("camera"),
                                   dataset.classes(self.s, version.id), files.get("events"))
            self.save_count(item, found, built)
        self.s.flush()
        audit(self.s, self.actor, "headcount", item.id)
        return self.headcount(item)

    def save_count(self, item, found, built):
        for key in ("sold", "scanned", "camera", "chosen", "notes"):
            setattr(item, key, found[key])
        self.s.add(item)
        self.s.flush()
        dataset.save_import(self.s, item, found)
        if item.chosen:
            self.settle(item, built)

    def settle(self, item, built):
        tickets = dataset.tickets(self.s, item.id)
        people = counting.settle(built, tickets, item.camera if item.chosen == "camera" else None)
        if item.chosen == "camera" and len(people) != item.camera:
            item.notes = [*item.notes, f"Còn {len(people)} người, nhiều hơn camera, vì giữ lại các cặp cần đi cùng nhau"]
        item.groups = counting.group_sizes(people)
        dataset.save_audience(self.s, item, people, "ticket", {t["seat"] for t in tickets})

    def check_files(self, files):
        """Kiểm file mà không lưu gì, trả về mọi dòng sai."""
        require(self.actor, "engineer")
        _, version = self.product_stand()
        try:
            found = counting.count(stand_of(version.spec), files["tickets"], files.get("gate"), files.get("camera"),
                                   dataset.classes(self.s, version.id), files.get("events"))
        except counting.Rejected as e:
            return {"ok": False, "issues": e.issues}
        return {"ok": True, "issues": []} | {k: found[k] for k in ("sold", "scanned", "camera", "gap", "chosen", "notes")}

    def count_at(self, key, at):
        """Ai đang ở đâu tại phút at, theo khu và nhóm tuổi."""
        item = self.find(Headcount, key)
        check(dataset.event_span(self.s, item.id), "Lần chốt này không có file sự kiện")
        return {"at": counting.clock(at), "rows": dataset.count_at(self.s, item.id, at)}

    def snapshot(self, key, at, name):
        """Lần chốt mới chỉ gồm người đang ngồi ở ghế tại phút at. Kịch bản dùng nó như mọi lần chốt khác."""
        require(self.actor, "engineer")
        item, rows = self.find(Headcount, key), self.count_at(key, at)["rows"]
        people, away = dataset.seated(self.s, item.id, at), Counter()
        for r in rows:
            away[r["status"]] += r["people"]
        if not people:
            raise HTTPException(422, f"Lúc {counting.clock(at)} chưa có ai ngồi ở ghế")
        notes = [f"Lúc {counting.clock(at)}: {len(people)} người ở ghế, {away['roi_ghe']} người đã rời ghế, "
                 f"{away['da_vao']} người vào sân nhưng chưa ngồi. Chỉ người ở ghế được đưa vào mô phỏng"]
        if alone := sum(p["group"] in ("child", "assisted") and p["mate"] is None for p in people):
            notes.append(f"{alone} trẻ em hoặc người cần đi kèm đang ngồi mà không có người đi cùng ở ghế")
        new = Headcount(organization_id=self.org, version_id=item.version_id, author_id=self.actor.user_id, name=name,
                        source="events", created=time(), sold=item.sold, scanned=item.scanned, chosen="tickets",
                        notes=notes, groups=counting.group_sizes(people), at=at, origin_id=item.id)
        self.s.add(new)
        self.s.flush()
        dataset.save_audience(self.s, new, people, "ticket")
        self.s.flush()
        audit(self.s, self.actor, "snapshot", new.id)
        return self.headcount(new)

    def choose(self, key, source, reason):
        item = self.find(Headcount, key)
        require(self.actor, "engineer")
        check(item.chosen is None, "Lần chốt này đã có kết quả")
        item.chosen, item.reason = source, reason
        self.settle(item, stand_of(self.find(StandVersion, item.version_id).spec))
        self.s.flush()
        audit(self.s, self.actor, "choose", key)
        return self.headcount(item)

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
                k: option[k] for k in ("id", "stats", "verdict", "approval")}
        return [{"id": i.id, "name": i.name, "people": i.people, "blocked": i.blocked, "incident": i.incident,
                 "narrowed": i.narrowed or [],
                 "stale": i.version_id != stand.current_id, "results": latest.get(i.id, {})} for i in items]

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
                        blocked=situation.blocked, people=body.people or capacity,
                        headcount_id=body.headcount_id, narrowed=narrowed or None,
                        incident=body.incident and body.incident.model_dump())

    def scenario(self, key):
        scenario = self.find(Scenario, key)
        version = self.find(StandVersion, scenario.version_id)
        return {"scenario": scenario, "version": version, "stale": not self.current(version)}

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

    def audience(self, scenario):
        if not scenario.headcount_id:
            return None
        return counting.walkers(dataset.people(self.s, self.find(Headcount, scenario.headcount_id).id))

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

    def led_propose(self, key, body: Report):
        """Từ chỗ mọi người đang đứng trong bản sao số, tính mỗi đèn chỉ về lối nào. Chưa phát gì cho tới khi có người xác nhận."""
        data = self.scenario(key)
        require(self.actor, "engineer")
        run = self.s.scalar(select(Run).join(Option, Option.id == Run.option_id).where(
            Run.id == body.run_id, Option.scenario_id == key, Option.organization_id == self.org))
        path = DATA / f"{body.run_id}.frames.json.gz"
        check(run and path.exists(), "Lượt chạy này chưa có dữ liệu chiếu lại")
        stand = stand_of(self.scene(data["scenario"], data["version"])[0])
        with readable():
            guide = Guide(stand, Incident(aisle=body.aisle, row_from=body.row_from, row_to=body.row_to,
                                          at=max(1, body.at)).for_engine(led=True), None)
        with gzip.open(path, "rt", encoding="utf-8") as f:
            film = json.load(f)
        frame = film["frames"][min(len(film["frames"]) - 1, int(body.at * film["fps"]))]
        guide.signs = guide.choose({i: ((x, y), guide.cell(x)[0]) for i, (x, y, _) in enumerate(frame)})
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

    def job(self, option):
        """Mọi thứ một lượt chạy cần. Mặt bằng và khán giả đã chốt nên không đổi được nữa."""
        packed = self.engine_input(option.scenario_id, option.request.get("priority"))
        check(option.input_hash in (None, packed.fingerprint()), "Dữ liệu đầu vào đã khác lúc tạo phương án, hãy chạy lại kịch bản")
        return {**option.request, **packed.for_engine()}

    def engine_input(self, key, priority=None):
        """Gói dữ liệu của một kịch bản, dựng từ các bảng đã chốt."""
        data = self.scenario(key)
        scenario, version = data["scenario"], data["version"]
        crowd = dataset.people(self.s, self.find(Headcount, scenario.headcount_id).id) if scenario.headcount_id else None
        with readable():
            return engine_input.build(
                version.spec, scenario.blocked, scenario.people, crowd, crowd and counting.walkers(crowd),
                crowd and dataset.seats(self.s, version.id), dataset.areas(self.s, version.id),
                scenario.narrowed, scenario.incident, Priority(**priority) if priority else None)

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
                rows.append({"khu": p.area, "hang_ve": classes[p.area], "ghe": labels[p.seat], "nhom": p.group,
                             "di_cung_ghe": labels[p.mate] if p.mate is not None else "", "muc_ra": p.rank + 1,
                             "loi_de_xuat": "" if wait else plan[zone_of(built, *built.seats[p.seat])], "nhan_vien_dua": "co" if wait else ""})
        return sorted(rows, key=lambda r: (r["muc_ra"], r["khu"], r["ghe"]))

    def guests_csv(self, key, priority=None):
        require(self.actor, "engineer")
        return guests_csv(self.guests(key, priority))

    @staticmethod
    def old_core(option):
        """Có lượt chạy bằng lõi khác bản hiện tại: không trộn thêm lượt mới vào, phải chạy lại từ đầu."""
        return any(r.engine_version != CORE for r in option.runs)

    def retry(self, key):
        """Đưa các lượt lỗi vào hàng đợi lại, giữ nguyên seed."""
        option = self.find(Option, key)
        require(self.actor, "engineer")
        check(option.scenario_id and not self.scenario(option.scenario_id)["stale"], "Kịch bản đã lỗi thời")
        check(not self.old_core(option), "Lõi mô phỏng đã đổi, hãy chạy lại kịch bản")
        again = [r for r in option.runs if r.status == "failed"]
        check(again, "Không có lượt lỗi nào")
        for run in again:
            run.status, run.error, run.remaining, run.sim_time, run.tries = "queued", None, option.people, 0, 0
        audit(self.s, self.actor, "retry", key)
        self.s.flush()
        return again

    def extend(self, key):
        """Chạy thêm đúng số lượt còn thiếu để kết luận, dùng seed kế tiếp."""
        option = self.find(Option, key)
        require(self.actor, "engineer")
        data = self.scenario(option.scenario_id) if option.scenario_id else None
        check(data and not data["stale"], "Kịch bản đã lỗi thời")
        check(not self.old_core(option), "Lõi mô phỏng đã đổi, hãy chạy lại kịch bản")
        sheet = self.approval(option)
        check(not sheet or sheet.status in ("draft", "returned"), "Phiếu đã gửi duyệt nên không đổi kết quả được nữa")
        found = self.describe(option)["verdict"]
        need = (found["fit"] or {}).get("runs_needed") or (MIN_RUNS if found["state"] == "few" else None)
        check(found["state"] in ("few", "unsure") and need and need > len(option.runs),
              "Chạy thêm không làm đổi kết luận của phương án này")
        fresh = [Run(engine_version=CORE, id=uuid.uuid4().hex, seed=i + 1, remaining=option.people)
                 for i in range(len(option.runs), need)]
        option.runs.extend(fresh)
        audit(self.s, self.actor, "extend", key)
        self.s.flush()
        return fresh

    def support(self, key):
        """Phiếu hỗ trợ: ai cần giúp, ngồi đâu, đi lối nào, cần mấy nhân viên."""
        option = self.find(Option, key)
        sheet = self.approval(option)
        if self.actor.role == "viewer" and not (sheet and sheet.status == "approved"):
            raise HTTPException(403, "Phiếu chưa được duyệt")
        data = self.scenario(option.scenario_id)
        scenario = data["scenario"]
        check(scenario.headcount_id, "Kịch bản này không có danh sách khán giả")
        people = dataset.people(self.s, self.find(Headcount, scenario.headcount_id).id)
        built = stand_of(data["version"].spec)
        labels = seat_labels(built)
        opened = [d for d in built.exits if d not in scenario.blocked]
        plan, rows = option.request.get("plan") or {}, []
        for p in people:
            if p["group"] not in ("assisted", "wheelchair"):
                continue
            x, y = built.seats[p["seat"]]
            chair = p["group"] == "wheelchair"
            rows.append({"seat": labels[p["seat"]], "need": p["group"],
                         "mate": labels[p["mate"]] if p["mate"] is not None else None,
                         "exit": None if chair else plan.get(zone_of(built, x, y)) or usual_exit(built, x, opened),
                         "staff": chair or p["mate"] is None})
        rows.sort(key=lambda r: (r["need"] != "wheelchair", not r["staff"], r["seat"]))
        return {"rows": rows, "staff": sum(r["staff"] for r in rows),
                "outside": sum(r["need"] == "wheelchair" for r in rows)}

    def run(self, key, body):
        data = self.scenario(key)
        require(self.actor, "engineer")
        scenario, version = data["scenario"], data["version"]
        check(version.confirmed_at and not data["stale"], "Hãy dùng phiên bản mới nhất đã xác nhận")
        packed = self.engine_input(key, body.priority and body.priority.model_dump())
        audience = self.audience(scenario)
        if body.mode == "plan" and not body.plan:
            body = body.model_copy(update={"plan": self.suggest(scenario, version, audience)})
        request = OptionRequest(spec=packed.spec, people=scenario.people,
                                blocked=scenario.blocked, incident=scenario.incident, **body.model_dump())
        option = build_option(request, scenario, audience)
        option.input_hash = packed.fingerprint()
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

    def runs_csv(self, key):
        option = self.find(Option, key)
        data = self.scenario(option.scenario_id)
        facts = self.find(Stand, data["version"].stand_id).facts or {}
        return runs_csv(self.describe(option), facts.get("limit"))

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
            check(not self.old_core(option), "Lõi mô phỏng đã đổi, hãy chạy lại kịch bản")
            if sheet.author_id != self.actor.user_id:
                raise HTTPException(403, "Chỉ người soạn được gửi phiếu")
            check(len(option.runs) >= MIN_RUNS and all(
                r.status == "done" and r.remaining == 0 and r.summary and r.summary.get("remaining") == 0
                for r in option.runs), f"Cần ít nhất {MIN_RUNS} lượt, tất cả đều hoàn tất và không còn người kẹt")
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
