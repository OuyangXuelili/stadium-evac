"""Yêu cầu chạy một phương án: kiểm cách đi, phiếu phân luồng, rồi tạo các lượt chờ chạy. CORE là mã của lõi mô phỏng.

Nhận: mặt bằng, lối bị chặn, cách đi, số lượt. Trả: phương án mới kèm các lượt, chưa chạy."""
import hashlib
import uuid
from pathlib import Path
from typing import Literal

from fastapi import HTTPException
from pydantic import Field

from db import Option, Run
from evac.movement.engine import VERSION
from evac.layout.stand import Stand
from evac.layout.zones import crossing, exit_choices, suggest_plan, zone_sizes
from results.acceptance import MAX_RUNS
from scenarios.situation import Hazard, Priority, has_fallen
from stands.spec import Situation

# lõi gồm cả file thông số: đổi một con số cũng là lõi khác
CORE = VERSION + "/" + hashlib.sha256(b"".join(
    p.read_bytes() for p in sorted((Path(__file__).parents[1] / "evac").rglob("*")) if p.suffix in (".py", ".json")
)).hexdigest()


class OptionRequest(Situation):
    people: int | None = Field(None, ge=1)  # bỏ trống = kín ghế
    mode: Literal["nearest", "plan", "reroute", "led"] = "nearest"
    incident: Hazard | None = None  # vùng cháy hoặc vật rơi, lấy từ kịch bản
    plan: dict[str, str] | None = None  # bỏ trống khi mode = plan: dùng đề xuất của hệ thống
    priority: Priority | None = None  # ai được ra trước; bỏ trống = không ưu tiên ai
    # số lượt chạy; mọi phương án đều dùng seed 1..n để so sánh từng cặp
    repeats: int = Field(3, ge=1, le=MAX_RUNS)


def check_plan(stand: Stand, plan: dict[str, str], opened: list[str]) -> None:
    zones = set(zone_sizes(stand))
    if wrong := set(plan) - zones:
        raise HTTPException(422, f"Không có khu {', '.join(sorted(wrong))}")
    if wrong := set(plan.values()) - set(opened):
        raise HTTPException(422, f"Phiếu dùng cửa không mở: {', '.join(sorted(wrong))}")
    if set(plan) != zones:
        raise HTTPException(422, "Cần chọn cửa cho mọi khu")
    allowed = exit_choices(stand, opened)
    if any(plan[z] not in allowed[z] for z in plan):
        raise HTTPException(422, "Phiếu bắt một khu đi vượt qua lối bậc đang mở. Hãy chọn lối gần hơn.")
    if crossing(stand, plan):
        raise HTTPException(422, "Phiếu bắt hai khu đi ngược chiều trong cùng hàng ghế. Hãy chọn lại.")


def build_option(body: OptionRequest, scenario, audience: list[dict] | None = None) -> Option:
    stand, opened = body.spec.build(), body.open_doors()
    seats = len(stand.seats)
    if body.people and body.people > seats:
        raise HTTPException(422, f"Khán đài chỉ có {seats} chỗ")
    if body.mode == "led" and not has_fallen(body.incident):
        raise HTTPException(422, "LED đổi hướng chỉ chạy trong kịch bản có vật rơi")
    if stand.tunnels and body.mode == "reroute":
        raise HTTPException(422, "Khán đài này không đổi lối ra được sau khi đã vào lối bậc")
    request = body.model_dump(exclude={"repeats", "spec"}) | {"plan": None}
    if body.mode == "plan":
        here = audience and [stand.seats[p["seat"]] for p in audience]
        request["plan"] = body.plan or suggest_plan(stand, opened, here)
        check_plan(stand, request["plan"], opened)
    people = body.people or seats
    return Option(organization_id=scenario.organization_id, scenario_id=scenario.id,
                  id=uuid.uuid4().hex, request=request, people=people, runs=[
        Run(engine_version=CORE, id=uuid.uuid4().hex, seed=i + 1, remaining=people) for i in range(body.repeats)])
