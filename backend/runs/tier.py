"""Nghiệp vụ chạy chung cả tầng: các khu nằm trên một mặt bằng, người khu này sang được lối ra của khu bên cạnh.

Dùng chung hàng đợi, bảng options và runs với kịch bản từng khu; option của cả tầng không gắn với kịch bản nào và có mục "tier" trong request.

Nhận: khán giả từng khu, lối bị đóng, chỗ cháy hoặc vật rơi. Trả: phương án cùng các lượt, kết quả từng khu, khung hình để chiếu."""
import gzip
import hashlib
import json
import uuid
from dataclasses import replace
from pathlib import Path
from statistics import fmean
from time import time

import numpy as np
from fastapi import HTTPException
from pydantic import BaseModel, ConfigDict, Field, model_validator
from shapely import Polygon
from sqlalchemy import update

from db import Approval, DATA, Headcount, Option, Run, Stand, StandVersion
from evac.audience import Person, by_share
from evac.incidents.crossing import chair_goals
from evac.layout.from_stand import to_place
from evac.analysis.hotspots import combine
from evac.layout.join import Part, join
from evac.layout.place import Place
from evac.tier import Closure, Closures, prepare, run_tier
from evac.analysis.tier_view import analyse_tier
from evac.layout.wheelchair import add_chairs, filled

from audience import dataset, headcount as counting
from accounts.access import check, readable
from accounts.auth import audit, require
from results import tier_sheet
from results.service import Results, guessed
from . import people as crowd
from .request import CORE
from stands.spec import stand_of
from scenarios.situation import NEEDY, Fire, Hazard, Several, accounted, door_plan, each, has_fallen, hazard


SHEETS: dict[str, dict] = {}  # {mã phương án: phiếu đã soạn}, giữ trong bộ nhớ của web


class TierInput(BaseModel):
    """shut: tên lối kèm mã khu, ví dụ "A-3". incident khai theo mặt bằng riêng của khu `where`, giống ở kịch bản một khu.
    Nhiều chỗ cháy, vật rơi thì where là danh sách, mỗi chỗ một mã khu theo đúng thứ tự."""
    model_config = ConfigDict(extra="forbid")
    name: str = Field(min_length=1, max_length=120)
    shut: list[str] = []
    where: str | list[str] | None = None
    incident: Hazard | None = None
    led: bool = False
    plan: bool = False  # đi theo phiếu phân luồng, mỗi khu một phiếu do hệ thống đề xuất
    first: list[str] = []  # khi cháy: mã các khu được báo ra trước, khu còn lại chờ thêm head_start giây
    head_start: float | None = Field(None, gt=0, le=300)
    needy_first: bool = True  # người cần đi kèm và người đi cùng họ ở khu khác cũng ra ngay đợt đầu, nguồn ở scenarios/situation.py
    headcounts: dict[str, str] = {}  # {mã khu: lần chốt số người}; khu không có ở đây thì kín ghế
    share: float = Field(1.0, ge=0.05, le=1)  # lấy bớt khán giả để chạy thử cho nhanh
    repeats: int = Field(1, ge=1, le=20)

    @model_validator(mode="after")
    def whole(self):
        if bool(self.incident) != bool(self.where):
            raise ValueError("Có cháy hoặc vật rơi thì phải ghi ở khu nào")
        many = isinstance(self.incident, Several)
        if many != isinstance(self.where, list) or many and len(self.where) != len(self.incident.items):
            raise ValueError("Mỗi chỗ cháy hoặc vật rơi phải ghi ở khu nào")
        if self.led and not has_fallen(self.incident):
            raise ValueError("LED đổi hướng chỉ chạy khi có vật rơi")
        if self.plan and self.incident:
            raise ValueError("Phiếu phân luồng lập trước nên không dùng khi có cháy hoặc vật rơi")
        if bool(self.first) != bool(self.head_start):
            raise ValueError("Khu ra trước phải đi kèm số giây các khu còn lại chờ thêm")
        if self.first:
            burning = {c for h, c in zip(each(hazard(self.incident and self.incident.model_dump())), codes_of(self.where)) if isinstance(h, Fire)}
            if not burning or burning - set(self.first):
                raise ValueError("Khu ra trước chỉ dùng khi có cháy, và phải gồm khu đang cháy")
        return self


def joined(tier: dict, seed: int = 1) -> tuple[Place, dict]:
    """(mặt bằng đã ghép, {mã khu: Stand}). seed: tốc độ và lúc xuất phát của xe lăn rút theo từng lượt, như kịch bản một khu."""
    parts, stands = [], {}
    has_bays = any(a["spec"].get("bays") for a in tier["areas"])
    for a in tier["areas"]:
        stand = stands[a["code"]] = stand_of(a["spec"])
        people = [Person(**p) for p in a["audience"]] if a["audience"] is not None else by_share(stand)
        if wait := a.get("wait"):  # xe lăn thêm ở dưới nên không phải chờ: người khó đi lại ra từ đợt đầu
            needy = {s for p in people if p.group in NEEDY for s in (p.seat, p.mate)} if a.get("needy_first") else set()
            people = [p if p.seat in needy else replace(p, delay=p.delay + wait) for p in people]
        place = to_place(stand, list(stand.exits), people, plan=a.get("plan"))
        if has_bays:  # join cần cùng bảng thông số nhóm ở cả khu không có khoang
            place = add_chairs(place, stand, seed, count=a.get("chairs"))
        parts.append(Part(a["code"], Place(**vars(place) | {"moc": a["limit"]}), a["x"], a["y"], a["turn"]))
    return join(parts, [tuple(b) for b in tier["links"]]), stands


def codes_of(where: str | list[str] | None) -> list[str]:
    return where if isinstance(where, list) else [where] if where else []


def closure_of(request: dict, stands: dict) -> Closure | Closures | None:
    """Vùng bị chặn đưa từ mặt bằng của một khu sang mặt bằng chung."""
    found = hazard(request.get("incident"))
    parts = [_closure(h, code, request, stands) for h, code in zip(each(found), codes_of(request["where"]))]
    return Closures(parts) if len(parts) > 1 else parts[0] if parts else None


def _closure(found, code: str, request: dict, stands: dict) -> Closure:
    at = next(a for a in request["tier"]["areas"] if a["code"] == code)
    part, ring = Part(at["code"], None, at["x"], at["y"], at["turn"]), found.area(stands[at["code"]]).exterior.coords
    fire = isinstance(found, Fire)
    return Closure(Polygon([part.at(p) for p in ring]), found.at, "fire" if fire else "fallen", request["led"] and not fire,
                   **({"see": found.see, "air": found.air and found.air.for_engine()} if fire else {}), facts={**found.model_dump(), "where": at["code"]})


def execute(request: dict, seed: int, db: Path, film: Path, on_progress) -> dict:
    """Chạy một lượt, ghi file chiếu lại, trả số liệu để lưu vào runs.summary. Gọi từ jobs.py trong tiến trình con."""
    place, stands = joined(request["tier"], seed)
    beyond = {f"{a['code']}-{d}": m for a in request["tier"]["areas"] for d, m in (a.get("beyond") or {}).items()}
    result = run_tier(place, db, seed, request["share"], request["shut"], closure_of(request, stands), on_progress=on_progress, beyond=beyond,
                      choose=request.get("choose", False))
    seen = analyse_tier(place, db, stands)
    frames = {code: each[::2] for code, each in seen["frames"].items()}  # bỏ một nửa số khung như kịch bản một khu
    with gzip.open(film, "wt", encoding="utf-8") as f:
        json.dump({"fps": seen["fps"] / 2, "areas": frames}, f, separators=(",", ":"))
    for a in request["tier"]["areas"]:
        result["chairs_waiting"] += a.get("outside", 0)
        # Khu chỉ có xe chờ nhân viên không có quỹ đạo để tổng hợp.
        result["areas"].setdefault(a["code"], {"people": 0, "remaining": 0, "to_other": 0,
                                              "last_out": 0.0, "limit": a["limit"]})
    _, used = prepare(place, np.random.default_rng(seed), request["share"], request["shut"])  # đúng danh sách người lõi đã nhận
    return {**result, "hotspots": seen["hotspots"], "incident": seen["incident"], **crowd.split(db, used)}


class Tiers(Results):
    def tier_stands(self, version_id=None) -> list[Stand]:
        """Các khu cùng sân đã có chỗ đặt trên mặt bằng chung."""
        if version_id:
            home = self.find(Stand, self.find(StandVersion, version_id).stand_id)
        else:
            home, _ = self.product_stand()
        return [s for s in self.product_stands() if s.venue_id == home.venue_id and (s.facts or {}).get("place")]

    def tier_request(self, body: TierInput, saved_areas=None) -> dict:
        areas, links = [], []
        # Hàng đợi không có x-stand. Lấy sân từ phương án, kể cả khi sân mặc định đã đổi.
        saved = {a["code"]: a for a in saved_areas or []}
        for stand in self.tier_stands(saved_areas[0]["version_id"] if saved_areas else None):
            at, version = stand.facts["place"], self.find(StandVersion, stand.current_id)
            head = body.headcounts.get(at["code"])
            people, extra = None, {}
            if head:
                item = self.find(Headcount, head)
                check(item.version_id == version.id, f"Lần chốt của khu {at['code']} thuộc mặt bằng khác")
                everyone = dataset.people(self.s, item.id)
                people, chairs = counting.walkers(everyone), self.chairs(item, everyone)
                check(item.chosen and (everyone or chairs), f"Lần chốt của khu {at['code']} chưa có danh sách từng ghế")
                if chairs is not None:
                    extra["chairs"] = chairs
                outside = sum(p["group"] == "wheelchair" for p in counting.left_waiting(everyone, chairs))
                if outside:
                    extra["outside"] = outside
                if saved_areas:  # phương án cũ chưa ghi số xe, luôn chạy đầy khoang
                    extra = {k: v for k, v in extra.items() if k in saved.get(at["code"], {})}
            if body.plan and (doors := self.tier_plan(version, at["code"], body.shut, people)):
                extra["plan"] = doors
            if stand.facts.get("beyond"):
                extra["beyond"] = stand.facts["beyond"]["metres"]
            if body.first and at["code"] not in body.first:
                extra["wait"] = body.head_start
                if body.needy_first:
                    extra["needy_first"] = True
            areas.append({"code": at["code"], "x": at["x"], "y": at["y"], "turn": at["turn"], "limit": stand.facts.get("limit"), "version_id": version.id,
                          "spec": version.spec, "audience": people, "headcount_id": head, **extra})
            links += [[k["left"], k["near"], k["right"], k["far"]] for k in stand.facts.get("links") or []]
        check(len(areas) > 1, "Chưa đủ hai khu có vị trí trên mặt bằng chung")
        codes = {a["code"] for a in areas}
        check(not (set(body.headcounts) | set(codes_of(body.where)) | set(body.first)) - codes, "Có mã khu không thuộc tầng này")
        # chỉ ghi khi có dùng, để mã băm của phương án cũ giữ nguyên
        ways = {"plan": True} if body.plan else {"first": sorted(set(body.first)), "head_start": body.head_start} if body.first else {}
        if not body.plan:  # tự đi: mỗi người chọn lối theo chỗ đông, xem evac/movement/choosing.py
            ways["choose"] = True
        return {"mode": "tier", "name": body.name, "shut": sorted(set(body.shut)), "where": body.where, "share": body.share, "led": body.led,
                "incident": body.incident and body.incident.model_dump(), "tier": {"areas": areas, "links": links}, **ways}

    def tier_plan(self, version, code: str, shut: list[str], people: list[dict] | None) -> dict[str, str]:
        """Phiếu của một khu, tính như kịch bản một khu. Mọi lối của khu đều đóng thì không có phiếu, khán giả sang khu bên."""
        stand = stand_of(version.spec)
        opened = [d for d in stand.exits if f"{code}-{d}" not in shut]
        return door_plan(stand, opened, people and [stand.seats[p["seat"]] for p in people], dataset.seats(self.s, version.id)) if opened else {}

    def run_tier(self, body: TierInput):
        require(self.actor, "engineer")
        request = self.tier_request(body)
        with readable():  # dựng thử trước, để khai sai thì báo ngay chứ không đợi tới lượt chạy
            place, stands = joined(request["tier"])
            check(set(place.dich) - chair_goals(place) - set(request["shut"]), "Phải còn ít nhất một lối ra mở")
            _, used = prepare(place, np.random.default_rng(1), body.share, request["shut"])
            if closure := closure_of(request, stands):
                closure.guide(used, np.random.default_rng(1))
        # mặt bằng và khán giả nằm trong bảng của nó, option chỉ giữ mã và mã băm; lúc chạy đọc lại rồi đối chiếu
        option = Option(id=uuid.uuid4().hex, organization_id=self.org, people=len(used.nguoi), input_hash=_hash(request), request=_light(request))
        option.runs = [Run(id=uuid.uuid4().hex, engine_version=CORE, seed=i + 1, remaining=option.people) for i in range(body.repeats)]
        self.s.add(option)
        self.s.flush()
        if self.can_sheet(option):
            self.add(Approval, option_id=option.id, author_id=self.actor.user_id, status="draft", changed=time())
        audit(self.s, self.actor, "run", option.id)
        return self.tier_option(option)

    def can_sheet(self, option):
        """Có cháy, vật rơi thì không soạn phiếu trước, giống kịch bản một khu. Chạy bớt khán giả thì không đủ căn cứ.
        Tự đi thì mỗi người tự chọn lối, không phải điều nhân viên hướng dẫn, nên chỉ lượt đi theo phiếu mới có phiếu."""
        request = option.request
        return bool(request.get("tier")) and not request.get("incident") and request.get("share", 1) == 1 and not request.get("choose")

    def stale(self, option):
        if not option.request.get("tier"):
            return super().stale(option)
        now = {s.current_id for s in self.tier_stands()}
        return any(a["version_id"] not in now for a in option.request["tier"]["areas"])

    def tier_sheet(self, key) -> dict:
        """Phiếu của cả khán đài: chỗ nào đi lối nào như trong mô phỏng, ai cần giúp, cần mấy nhân viên."""
        option = self.tier_find(key)
        check(self.can_sheet(option), "Phương án này không có phiếu cho nhân viên")
        sheet = self.approval(option)
        if self.actor.role == "viewer" and not (sheet and sheet.status == "approved"):
            raise HTTPException(403, "Phiếu chưa được duyệt")
        request = self.tier_job(option)
        # phương án không đổi nên phiếu cũng không đổi; dựng lại mặt bằng chung mất hơn một giây
        if option.id not in SHEETS:
            while len(SHEETS) >= 32:
                SHEETS.pop(next(iter(SHEETS)))
            SHEETS[option.id] = self.make_sheet(request)
        return SHEETS[option.id]

    def make_sheet(self, request: dict) -> dict:
        with readable():
            place, stands = joined(request["tier"])
            _, used = prepare(place, np.random.default_rng(1), 1.0, request["shut"])
        people, doors, outside, assumed = {}, {}, 0, False
        for a in request["tier"]["areas"]:
            head = a["headcount_id"] and dataset.people(self.s, a["headcount_id"])
            assumed |= not head or guessed(self.find(Headcount, a["headcount_id"]))
            people[a["code"]] = head or [vars(p) for p in by_share(stands[a["code"]])]
            doors[a["code"]] = [b["door"] for b in filled(stands[a["code"]], a.get("chairs")) for _ in range(b["places"])]
            outside += a.get("outside", 0)
        rows = tier_sheet.helped(used, request, stands, people, doors)
        return {"lines": tier_sheet.guide(used, request, stands), "rows": rows, "staff": sum(r["staff"] for r in rows), "outside": outside, "assumed": assumed}

    def tier_job(self, option) -> dict:
        saved = option.request
        body = TierInput(**{k: saved[k] for k in ("name", "shut", "where", "incident", "led", "share", "plan", "first", "head_start") if k in saved},
                         needy_first=any(a.get("needy_first") for a in saved["tier"]["areas"]),  # phương án cũ chưa có mục này thì giữ như cũ
                         headcounts={a["code"]: a["headcount_id"] for a in saved["tier"]["areas"] if a["headcount_id"]})
        request = self.tier_request(body, saved["tier"]["areas"])
        check(option.input_hash == _hash(request), "Mặt bằng hoặc khán giả đã khác lúc tạo phương án, hãy tạo lượt mới")
        return request

    def tier_options(self):
        """Các phương án chạy chung của tầng đang xem, mới nhất trước."""
        mine = {s.id for s in self.tier_stands()}
        versions = {v.id: v for v in self.s.scalars(self.query(StandVersion).where(StandVersion.stand_id.in_(mine)))}
        found = self.s.scalars(self.query(Option).where(Option.scenario_id.is_(None)).order_by(Option.created.desc()))
        return [self.tier_option(o) for o in found if o.request.get("tier") and all(a["version_id"] in versions for a in o.request["tier"]["areas"])]

    def tier_find(self, key):
        option = self.find(Option, key)
        check(option.request.get("tier"), "Đây không phải phương án chạy chung cả tầng")
        return option

    def describe(self, option):
        return self.tier_option(option) if option.request.get("tier") else super().describe(option)

    def tier_option(self, option):
        request, done = option.request, [r.summary for r in option.runs if r.status == "done" and r.summary]
        sheet, names = self.approval(option), {s.facts["place"]["code"]: s.facts["place"].get("label") or s.name for s in self.tier_stands()}
        if sheet and self.actor.role == "viewer" and sheet.status != "approved":
            sheet = None
        clear = [d for d in done if d["remaining"] == 0 or d["incident"] and d["remaining"] == accounted(d["incident"])]
        spots = {a["code"]: combine([d["hotspots"][a["code"]] for d in done]) for a in request["tier"]["areas"]} if done else {}
        return {"id": option.id, "created": option.created, "people": option.people, **{k: v for k, v in request.items() if k not in ("tier", "label")}, "name": title(request),
                "areas": {a["code"]: _over([d["areas"][a["code"]] for d in done]) for a in request["tier"]["areas"]} if done else {},
                "exits": {d: fmean(r["exits"][d] for r in done) for d in done[0]["exits"]} if done else {},
                "stuck": len(done) - len(clear), "hotspots": spots,
                "stale": self.stale(option), "old_core": self.old_core(option), "approval": sheet, "can_sheet": self.can_sheet(option),
                "verdict": tier_sheet.judge({a["code"]: names.get(a["code"], a["code"]) for a in request["tier"]["areas"]},
                                            [{"status": r.status, "summary": r.summary} for r in option.runs], spots),
                "runs": [{"id": r.id, "seed": r.seed, "engine_version": r.engine_version, "status": r.status, "error": r.error, "remaining": r.remaining, "sim_time": r.sim_time,
                          "total_time": r.summary and r.summary["total_time"], "incident": r.summary and r.summary["incident"],
                          "chairs_waiting": r.summary and r.summary["chairs_waiting"]} for r in option.runs]}

    def cancel_tier(self, key):
        require(self.actor, "engineer")
        option = self.tier_find(key)
        sheet = self.approval(option)
        check(not sheet or sheet.status in ("draft", "returned"), "Phiếu đã gửi duyệt nên không đổi kết quả được nữa")
        changed = self.s.execute(update(Run).where(Run.option_id == key, Run.status.in_(["queued", "running"])).values(status="canceled"))
        check(changed.rowcount, "Không còn lượt nào đang chạy")
        audit(self.s, self.actor, "cancel", key)
        self.s.flush()
        return self.tier_option(option)


def title(request: dict) -> str:
    """Tên hiện ra. Mã băm đầu vào tính cả name, nên phương án đã chạy được đổi tên bằng label, name giữ nguyên."""
    return request.get("label") or request["name"]


def film_of(run_id: str) -> Path:
    return DATA / f"{run_id}.frames.json.gz"


def _light(request: dict) -> dict:
    areas = [{k: v for k, v in a.items() if k not in ("spec", "audience")} for a in request["tier"]["areas"]]
    return request | {"tier": request["tier"] | {"areas": areas}}


def _hash(request: dict) -> str:
    return hashlib.sha256(json.dumps(request, sort_keys=True, ensure_ascii=False, separators=(",", ":")).encode()).hexdigest()


def _over(each: list[dict]) -> dict:
    """Một khu qua nhiều lượt. Khu có mốc tính tới chỗ xa hơn lối ra thì lấy giờ ước tính tới chỗ đó, door là giờ ra tới lối."""
    last = [e.get("at_limit", e["last_out"]) for e in each]
    door = {"door": fmean(e["last_out"] for e in each)} if any("at_limit" in e for e in each) else {}
    return {"people": each[0]["people"], "limit": each[0]["limit"], "last_out": fmean(last), "last_min": min(last), "last_max": max(last),
            "remaining": fmean(e["remaining"] for e in each), "to_other": fmean(e["to_other"] for e in each), **door}
