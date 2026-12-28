"""Kịch bản, dữ liệu đưa cho engine, camera trực tiếp và đèn chỉ dẫn. Mỗi hàm chỉ kiểm dữ liệu nhận vào rồi gọi nghiệp vụ."""
from fastapi import APIRouter, Response

from accounts import auth
from api.deps import Service

from .live import Reading, Report
from .service import ScenarioInput

router = APIRouter()


@router.get("/scenarios")
def scenarios(w: Service):
    return w.scenarios()


@router.post("/stand-versions/{key}/scenarios")
def scenario(w: Service, key: str, body: ScenarioInput):
    return w.create_scenario(key, body)


@router.get("/scenarios/{key}")
def get_scenario(w: Service, key: str):
    return w.scenario_page(key)


@router.get("/scenarios/{key}/engine-input")
def engine_input(w: Service, key: str, order: str | None = None, head_start: float | None = None):
    """Đúng gói dữ liệu engine sẽ nhận, để đối chiếu hoặc chạy bằng engine khác. order: thứ tự ưu tiên, dấu / là cùng đợt, dấu phẩy là đợt sau.
    Ví dụ order=nguy_hiem/khuyet_tat,vip&head_start=30"""
    auth.require(w.actor, "engineer")
    packed = w.engine_input(key, levels(order, head_start))
    return packed.model_dump() | {"sha256": packed.fingerprint()}


def levels(order: str | None, head_start: float | None):
    return {"order": [level.split("/") for level in order.split(",")], "head_start": head_start} if order else None


@router.get("/scenarios/{key}/guests.csv")
def guests_csv(w: Service, key: str, order: str | None = None, head_start: float | None = None):
    """Danh sách khách lúc sự cố kèm mức ra và lối đề xuất. order viết như ở engine-input."""
    return Response(w.guests_csv(key, levels(order, head_start)), media_type="text/csv",
                    headers={"Content-Disposition": 'attachment; filename="danh-sach-khach.csv"'})


@router.post("/scenarios/{key}/live")
def receive(w: Service, key: str, body: Reading):
    return w.receive(key, body)


@router.get("/scenarios/{key}/live")
def live(w: Service, key: str):
    return w.live(key)


@router.post("/scenarios/{key}/leds")
def propose_leds(w: Service, key: str, body: Report):
    return w.led_propose(key, body)


@router.post("/scenarios/{key}/leds/confirm")
def confirm_leds(w: Service, key: str):
    return w.led_confirm(key)


@router.get("/scenarios/{key}/leds")
def led_order(w: Service, key: str):
    return w.led_order(key)
