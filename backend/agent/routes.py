"""Địa chỉ để hỏi đáp bằng lời về khán đài đang xem. Ai đăng nhập được thì hỏi được, và chỉ thấy số liệu đúng quyền của mình.

Nhận: câu hỏi kèm phiên đăng nhập. Trả: câu trả lời có nguồn, hoặc lý do chưa trả lời được."""
from typing import Annotated

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel, Field

from api.deps import Service

from . import language_model, talk

router = APIRouter(prefix="/questions", tags=["Hỏi đáp bằng lời"])

Text = Annotated[str, Field(min_length=1, pattern=r"\S")]


class Said(BaseModel):
    question: Annotated[Text, Field(max_length=500)]
    answer: Annotated[Text, Field(max_length=4000)]


class Question(BaseModel):
    question: Annotated[Text, Field(max_length=500)]
    before: list[Said] = Field(default=[], max_length=6)  # các câu hỏi đáp trước đó, cũ trước mới sau


@router.get("")
def ready(w: Service):
    """Phần hỏi đáp đã bật chưa. Không trả khóa hay địa chỉ."""
    try:
        model = language_model.chosen()
    except language_model.ModelError as e:
        return {"on": False, "why": str(e)}
    return {"on": True, "model": model.name} if model else {"on": False, "why": "Chưa có khóa của mô hình ngôn ngữ"}


@router.post("")
def ask(w: Service, body: Question):
    # mã 409 chứ không phải 502, 503: web coi hai mã đó là máy chủ đã tắt và giấu mất lý do
    try:
        if not (model := language_model.chosen()):
            raise HTTPException(409, "Phần hỏi đáp chưa bật: chưa có khóa của mô hình ngôn ngữ")
        return talk.answer(w, model, body.question.strip(), [(b.question, b.answer) for b in body.before])
    except language_model.ModelError as e:
        raise HTTPException(409, str(e)) from e
