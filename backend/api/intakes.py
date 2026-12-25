"""API đầu vào chuẩn. Kỹ sư mở đợt và chốt số người bằng tài khoản; hệ thống vé, cổng, camera gửi và đọc bằng khóa ở tiêu đề X-API-Key."""
from datetime import date
from typing import Annotated, Any, ClassVar, Literal

from fastapi import APIRouter, Depends, Header, Response
from fastapi.responses import JSONResponse
from pydantic import BaseModel, Field, model_validator

from db import session
from services import intake, intake_results, intake_rows

Line = dict[str, Any]


class Lists(BaseModel):
    """Một hoặc nhiều danh sách dòng. Gửi sai dạng thì báo luôn dạng đúng, vì người gửi là một chương trình khác."""
    most: ClassVar[dict[str, int]]  # tên danh sách: số dòng tối đa

    @model_validator(mode="before")
    @classmethod
    def shape(cls, body):
        form = "Cần gửi dạng {" + ", ".join(f'"{n}": [...]' for n in cls.most) + "}"
        if not isinstance(body, dict):
            raise ValueError(form)
        if not any(body.get(n) for n in cls.most):
            raise ValueError(f"{form}, và phải có ít nhất một dòng")
        for name, most in cls.most.items():
            rows = body.get(name) or []
            if not isinstance(rows, list) or not all(isinstance(r, dict) for r in rows):
                raise ValueError(f"{form}, mỗi dòng là một nhóm tên cột và giá trị")
            if len(rows) > most:
                raise ValueError(f"“{name}” có {len(rows)} dòng, mỗi lần gửi tối đa {most} dòng")
        return body


class Rows(Lists):
    most = {"dong": intake.BATCH}
    dong: list[Line]


class Trial(Lists):
    most = {"ve": intake.BATCH, "su_kien": 10 * intake.BATCH, "camera": intake.BATCH}
    ve: list[Line] | None = None
    su_kien: list[Line] | None = None
    camera: list[Line] | None = None

    @model_validator(mode="before")
    @classmethod
    def known(cls, body):
        if isinstance(body, dict) and (odd := body.keys() - cls.most.keys()):
            raise ValueError(f"Gửi thử không có phần {', '.join(map(str, sorted(odd)))}, chỉ có: {', '.join(cls.most)}")
        return body


class Named(BaseModel):
    ten: Annotated[str, Field(min_length=1, max_length=100, pattern=r"\S")]


class Match(Named):
    ngay: date


def key_of(write: bool):
    def enter(key: str, x_api_key: Annotated[str, Header(max_length=100)] = ""):
        with session() as s:
            item = intake.enter(s, key, x_api_key, write)
            yield s, item, intake_rows.Plan(s, item.areas)
            s.commit()
    return Depends(enter, scope="function")


def answer(found: dict):
    """Gửi cả danh sách mà có dòng sai thì chưa ghi gì, nên trả mã 422 kèm đủ mọi dòng sai."""
    if found["da_ghi"] or not found["loi"]:
        return found
    return JSONResponse({"code": 422, "detail": f"Chưa ghi gì, có {len(found['loi'])} lỗi trong {found['nhan']} dòng", "field": None} | found, 422)


def router(Service) -> APIRouter:
    api = APIRouter(prefix="/dot-nhan", tags=["Đầu vào chuẩn"])

    @api.get("")
    def every(w: Service):
        return intake.intakes(w)

    @api.post("")
    def open_intake(w: Service, body: Match):
        """Mở một đợt nhận cho cả trận. Trả về khóa ghi và khóa đọc, chỉ hiện lần này."""
        return intake.open_intake(w, body.ten.strip(), body.ngay)

    @api.post("/{key}/khoa/{loai}")
    def replace_key(w: Service, key: str, loai: Literal["ghi", "doc"]):
        return intake.replace_key(w, key, loai)

    @api.post("/{key}/chot")
    def settle(w: Service, key: str, body: Named):
        """Chốt số người từng khu từ dữ liệu đã nhận."""
        return intake_results.settle(w, key, body.ten.strip())

    @api.get("/{key}/chot")
    def settled(w: Service, key: str):
        """Các lần chốt của đợt này, cũ trước mới sau, để lập kịch bản."""
        return intake_results.settled(w, key)

    @api.post("/{key}/dong")
    def close(w: Service, key: str):
        return intake.close(w, key)

    @api.get("/{key}/mat-bang")
    def seats(to=key_of(False)):
        """Khu, ghế và lối ra chuẩn, để nạp vào bảng khu và ghe."""
        return to[2].report()

    @api.get("/{key}/tinh-trang")
    def status(to=key_of(False)):
        return intake.status(*to)

    @api.get("/{key}/ket-qua")
    def results(to=key_of(False)):
        return intake_results.results(*to[:2])

    @api.get("/{key}/luot/{run}/chuyen-dong")
    def frames(run: str, to=key_of(False)):
        return Response(intake_results.frames(*to[:2], run), media_type="application/json", headers={"Content-Encoding": "gzip"})

    @api.post("/{key}/kiem-tra")
    def trial(body: Trial, to=key_of(True)):
        """Gửi thử, không ghi gì. ve phải là cả danh sách vé."""
        return intake.trial(*to, body.model_dump())

    @api.put("/{key}/ve")
    def all_tickets(body: Rows, to=key_of(True)):
        """Cả danh sách vé hiện có. Vé không còn trong danh sách coi như đã hủy."""
        return answer(intake.receive(*to, "ve", body.dong, whole_list=True))

    @api.post("/{key}/ve")
    def some_tickets(body: Rows, to=key_of(True)):
        """Vài vé mới bán, đổi ghế hoặc hủy."""
        return answer(intake.receive(*to, "ve", body.dong))

    @api.post("/{key}/su-kien")
    def events(body: Rows, to=key_of(True)):
        return answer(intake.receive(*to, "su_kien", body.dong))

    @api.post("/{key}/camera")
    def camera(body: Rows, to=key_of(True)):
        return answer(intake.receive(*to, "camera", body.dong))

    return api
