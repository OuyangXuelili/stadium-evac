"""Kết quả từng phương án, so sánh, xuất CSV và duyệt phiếu phân luồng. Mỗi hàm chỉ kiểm dữ liệu nhận vào rồi gọi nghiệp vụ."""
from fastapi import APIRouter, Response
from pydantic import BaseModel, Field

from api.deps import Service
from db import Option

router = APIRouter()


@router.get("/scenarios/{key}/before-fire")
def before_fire(w: Service, key: str):
    """Phương án khán giả tự đi của đúng tình huống đó nhưng không có cháy. null nếu chưa chạy."""
    return w.before_fire(key)


@router.get("/scenarios/{key}/comparison")
def comparison(w: Service, key: str):
    return w.options(key)


@router.get("/options/{key}/support")
def support(w: Service, key: str):
    return w.support(key)


@router.get("/options/{key}")
def option(w: Service, key: str):
    return w.describe(w.find(Option, key))


@router.get("/options/{key}/runs.csv")
def runs_csv(w: Service, key: str):
    return Response(w.runs_csv(key), media_type="text/csv", headers={"Content-Disposition": 'attachment; filename="ket-qua-tung-luot.csv"'})


@router.get("/runs/{key}")
def get_run(w: Service, key: str):
    return w.get_run(key)


@router.get("/runs/{key}/frames")
def frames(w: Service, key: str):
    return Response(w.frames(key), media_type="application/json", headers={"Content-Encoding": "gzip"})


@router.get("/approvals")
def approvals(w: Service):
    return w.options(sheets=True)


@router.post("/options/{key}/submit")
def send_sheet(w: Service, key: str):
    return w.transition(key, "submit")


@router.post("/options/{key}/approve")
def approve(w: Service, key: str):
    return w.transition(key, "approve")


class Rejection(BaseModel):
    reason: str = Field(max_length=500)


@router.post("/options/{key}/reject")
def reject(w: Service, key: str, body: Rejection):
    return w.transition(key, "reject", body.reason.strip())
