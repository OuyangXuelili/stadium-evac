"""Nghiệp vụ chạy mô phỏng: xếp lượt vào hàng đợi, chạy lại lượt lỗi, chạy thêm cho đủ kết luận, hủy.

Nhận: kịch bản và cách đi. Trả: phương án cùng các lượt đang chờ. Tiến trình chạy thật ở queue.py và jobs.py."""
import uuid
from time import time

from pydantic import BaseModel, ConfigDict, Field
from sqlalchemy import update

from db import Approval, Option, Run

from .acceptance import MAX_RUNS
from .access import check
from .auth import audit, require
from .results import Results
from .simulation import CORE, MIN_RUNS, OptionRequest, build_option
from .situation import Priority


class RunInput(BaseModel):
    model_config = ConfigDict(extra="forbid")
    mode: str = Field(pattern="^(nearest|plan|reroute|led)$")
    plan: dict[str, str] | None = None
    repeats: int = Field(10, ge=1, le=MAX_RUNS)
    priority: Priority | None = None


class Runs(Results):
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

    def job(self, option):
        """Mọi thứ một lượt chạy cần. Mặt bằng và khán giả đã chốt nên không đổi được nữa."""
        packed = self.engine_input(option.scenario_id, option.request.get("priority"))
        check(option.input_hash in (None, packed.fingerprint()), "Dữ liệu đầu vào đã khác lúc tạo phương án, hãy chạy lại kịch bản")
        return {**option.request, **packed.for_engine()}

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
