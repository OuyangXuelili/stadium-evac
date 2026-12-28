"""Cửa vào chung của các nghiệp vụ. API, hàng đợi và agent chỉ gọi lớp Workflow, còn từng việc nằm ở file riêng:

access.py quyền và tìm dữ liệu, stands.py mặt bằng, crowds.py chốt số người, scenarios.py kịch bản, runs.py chạy mô phỏng,
results.py kết quả, tier.py chạy chung cả tầng, approvals.py duyệt phiếu, live.py camera trực tiếp và đèn chỉ dẫn."""
from .access import Name, check
from .approvals import Approvals
from .live import Live, Reading, Report
from .runs import RunInput, Runs
from .scenarios import ScenarioInput
from .tier import TierInput, Tiers

__all__ = ["Name", "Reading", "Report", "RunInput", "ScenarioInput", "TierInput", "Workflow", "check"]


class Workflow(Runs, Approvals, Live, Tiers):
    """Mọi nghiệp vụ của một người dùng, trong đơn vị và khu khán đài của họ."""
