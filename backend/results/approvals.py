"""Nghiệp vụ duyệt phiếu phân luồng: người soạn gửi, người khác duyệt hoặc trả lại kèm lý do.

Nhận: mã phương án và thao tác. Trả: phương án với trạng thái phiếu mới."""
from time import time

from fastapi import HTTPException
from sqlalchemy import update

from db import Approval, Option

from accounts.access import check
from accounts.auth import audit, require
from .service import Results
from .acceptance import MIN_RUNS


class Approvals(Results):
    def transition(self, key, action, reason=None):
        option = self.find(Option, key)
        require(self.actor, "engineer" if action == "submit" else "reviewer")
        sheet = self.approval(option)
        if not sheet and action == "submit" and self.can_sheet(option):  # lượt chạy chung tạo trước khi có phiếu cho cả khán đài
            sheet = self.add(Approval, option_id=option.id, author_id=self.actor.user_id, status="draft", changed=time())
        check(sheet and sheet.status != "approved", "Phiếu không tồn tại hoặc đã khóa")
        check(not self.stale(option), "Phiếu đã lỗi thời")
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
