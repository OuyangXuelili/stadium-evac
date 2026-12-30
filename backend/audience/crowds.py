"""Nghiệp vụ chốt số người: tạo lần chốt từ file, từ sự kiện tại một thời điểm, hoặc kín ghế; chọn nguồn khi vé và camera lệch nhau.

Nhận: file vé, quét cổng, camera, sự kiện. Trả: lần chốt và danh sách khán giả đã lưu. Quy tắc đối chiếu ở headcount.py."""
from collections import Counter
from time import time

from fastapi import HTTPException

from db import Headcount, StandVersion
from evac.layout.wheelchair import places

from . import dataset, headcount as counting
from accounts.access import check
from accounts.auth import audit, require
from stands.spec import stand_of
from stands.service import Stands


class Crowds(Stands):
    def headcounts(self):
        query = self.on_product(self.query(Headcount).join(StandVersion, StandVersion.id == Headcount.version_id))
        _, version = self.product_stand()
        return [self.headcount(h, version.id) for h in self.s.scalars(query.order_by(Headcount.created.desc()))]

    def headcount(self, item, current=None):
        result = {c.name: getattr(item, c.name) for c in Headcount.__table__.columns if c.name != "people"}
        groups = item.groups or {}
        ready = item.chosen is not None
        walking = sum(groups.values())
        if groups.get("wheelchair") and ready:
            people = dataset.people(self.s, item.id)
            walking -= len(counting.left_waiting(people, self.chairs(item, people)))
        return result | {"total": sum(groups.values()) if ready else None,
                         "simulated": walking if ready else None,
                         "events": item.source in ("files", "sample", "api") and dataset.event_span(self.s, item.id),
                         "stale": current is not None and item.version_id != current}

    def chairs(self, item, people):
        """Số xe lăn chạy trong khoang theo lần chốt này, None là đầy khoang."""
        return counting.in_bays(stand_of(self.find(StandVersion, item.version_id).spec), item.source, item.groups or {}, people)

    def create_headcount(self, name, source, files=None, counts=None, fill=False):
        require(self.actor, "engineer")
        _, version = self.product_stand()
        built = stand_of(version.spec)
        item = Headcount(organization_id=self.org, version_id=version.id, author_id=self.actor.user_id,
                         name=name, source=source, created=time(), notes=[], chosen=None)
        dataset.fill_seats(self.s, version)
        if source in ("full", "mix"):
            # có khoang thì xe lăn ở trong khoang, không chiếm ghế nào của khán đài
            groups = dict(counts or {})
            bay = groups.pop("wheelchair", None) if source == "mix" and built.bays else None
            if bay is not None and not 0 <= bay <= places(built):
                raise HTTPException(422, f"Khoang xe lăn chỉ có {places(built)} chỗ")
            if bay and not fill:
                # Như mix không có khoang, người đi kèm nằm trong số người lớn đã đặt.
                if groups.get("adult", 0) < bay:
                    raise HTTPException(422, f"Cần ít nhất {bay} người lớn đi cùng xe lăn")
                groups["adult"] -= bay
            if source == "full":
                people = counting.full(built)
            elif bay and not fill and groups == {"adult": 0}:
                people = []
            else:
                people = counting.mix(built, groups, fill, dataset.classes(self.s, version.id))
            item.chosen, item.groups = "full", counting.group_sizes(people)
            if bay is not None:
                item.groups["wheelchair"] = bay
                if bay:
                    item.groups["adult"] = item.groups.get("adult", 0) + bay
            item.notes = ["Số người từng nhóm do người lập kịch bản đặt, không phải khán giả thật"] if source == "mix" else ["Kín ghế, chia nhóm theo tỷ lệ trong nghiên cứu, chưa phải khán giả thật của sân"]
            self.s.add(item)
            self.s.flush()
            if people:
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
        notes = [f"Lúc {counting.clock(at)}: {len(people)} người ở ghế, {away['left_seat']} người đã rời ghế, "
                 f"{away['entered']} người vào sân nhưng chưa ngồi. Chỉ người ở ghế được đưa vào mô phỏng"]
        if alone := sum(p["group"] in ("child", "assisted") and p["mate"] is None for p in people):
            notes.append(f"{alone} trẻ em hoặc người cần đi kèm đang ngồi mà không có người đi cùng ở ghế")
        new = Headcount(organization_id=self.org, version_id=item.version_id, author_id=self.actor.user_id, name=name,
                        source="events", created=time(), sold=item.sold, scanned=item.scanned, chosen="tickets",
                        notes=notes, groups=counting.group_sizes(people), at=at, origin_id=item.id, intake_id=item.intake_id)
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

    def audience(self, scenario):
        if not scenario.headcount_id:
            return None
        return counting.walkers(dataset.people(self.s, self.find(Headcount, scenario.headcount_id).id))
