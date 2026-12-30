"""Xếp lượt chạy, chạy lại, chạy thêm, hủy, và chạy chung cả tầng. Mỗi hàm chỉ kiểm dữ liệu nhận vào rồi gọi nghiệp vụ."""
from fastapi import APIRouter

from api.deps import Service
from db import Option

from . import queue
from .service import RunInput
from .tier import TierInput

router = APIRouter()


@router.post("/scenarios/{key}/runs", status_code=202)
def run(w: Service, key: str, body: RunInput):
    return w.run(key, body)


@router.get("/queue")
def queue_state(w: Service):
    return queue.state(w.s, w.org)


@router.post("/options/{key}/retry", status_code=202)
def retry(w: Service, key: str):
    w.retry(key)
    return w.describe(w.find(Option, key))


@router.post("/options/{key}/extend", status_code=202)
def extend(w: Service, key: str):
    w.extend(key)
    return w.describe(w.find(Option, key))


@router.post("/options/{key}/cancel")
def cancel(w: Service, key: str):
    return w.cancel(key)


@router.get("/product/tier/options")
def tier_options(w: Service):
    """Các phương án chạy chung cả tầng."""
    return w.tier_options()


@router.post("/product/tier/options", status_code=202)
def run_tier(w: Service, body: TierInput):
    return w.run_tier(body)


@router.get("/product/tier/options/{key}/sheet")
def tier_sheet(w: Service, key: str):
    """Phiếu phân luồng và phiếu hỗ trợ của cả khán đài."""
    return w.tier_sheet(key)


@router.post("/product/tier/options/{key}/cancel")
def cancel_tier(w: Service, key: str):
    return w.cancel_tier(key)
