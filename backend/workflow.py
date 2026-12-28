"""Cửa vào chung của các nghiệp vụ. API, hàng đợi và agent chỉ gọi lớp Workflow, còn từng việc nằm trong thư mục của nó:

accounts/ quyền và tài khoản, stands/ mặt bằng, audience/ chốt số người, scenarios/ kịch bản, camera trực tiếp và đèn chỉ dẫn,
runs/ chạy mô phỏng và chạy chung cả tầng, results/ kết quả và duyệt phiếu."""
from accounts.access import Name, check
from results.approvals import Approvals
from scenarios.live import Live, Reading, Report
from runs.service import RunInput, Runs
from scenarios.service import ScenarioInput
from runs.tier import TierInput, Tiers

__all__ = ["Name", "Reading", "Report", "RunInput", "ScenarioInput", "TierInput", "Workflow", "check"]


class Workflow(Runs, Approvals, Live, Tiers):
    """Mọi nghiệp vụ của một người dùng, trong đơn vị và khu khán đài của họ."""
