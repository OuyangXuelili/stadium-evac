"""Từ nhiều lượt chạy ra một kết luận nghiệm thu, và cho biết đã chạy đủ lượt chưa.

Cách làm:
1. Mọi lượt phải thoát hết và ra trong mốc thời gian. Một lượt không đạt là phương án không đạt.
2. Các lượt chỉ là một mẫu. Thời gian dùng để nghiệm thu là giới hạn trên của mức mà 95% số lần
   sơ tán (theo mô hình) không vượt.
   - Dưới 65 lượt: trung bình + MARGIN × k × độ lệch chuẩn. k theo số lượt (NIST Engineering
     Statistics Handbook, mục 7.2.6.3).
   - Đủ 65 lượt: lấy lượt lâu nhất, không cần giả định phân bố (1 - 0,95^65 = 96%).
   MARGIN và 65 được chọn để cả quy trình, kể cả khi xét lại sau từng lượt, cho đạt nhầm không quá 5%.
   Bài thử test_whole_procedure_rarely_passes_a_bad_option kiểm tra điều này.
3. Trung bình phải đủ chắc: sai số không quá 5%. Lấy 5% vì hai lần làm thật giống hệt nhau trong
   thí nghiệm HERMES (TU21 và TU25) cũng lệch nhau 5%.

Nhận: kết quả từng lượt, mốc thời gian. Trả: đạt, không đạt hoặc chưa đủ lượt, kèm số lượt cần thêm."""
import math
from functools import lru_cache
from statistics import fmean, stdev

from scipy.stats import nct, norm, t

MIN_RUNS = 10
MAX_RUNS = 65  # tới đây thì luôn kết luận được
PRECISION = 0.05
SHARE = CONFIDENCE = 0.95
MARGIN = 2.4  # bù cho việc thời gian thoát lệch về phía chậm và được xét nhiều lần


@lru_cache
def factor(n: int) -> float:
    """Hệ số k của giới hạn dung sai một phía khi phân bố chuẩn, tính bằng phân bố t không trung tâm."""
    return float(nct.ppf(CONFIDENCE, n - 1, norm.ppf(SHARE) * math.sqrt(n)) / math.sqrt(n))


def error(n: int, spread: float) -> float:
    """Nửa khoảng tin cậy 95% của trung bình."""
    return float(t.ppf(0.975, n - 1)) * spread / math.sqrt(n)


def assess(times: list[float], limit: float | None) -> dict | None:
    """times: thời gian các lượt đã thoát hết."""
    n = len(times)
    if n < 3:
        return None
    mean, spread, longest = fmean(times), stdev(times), max(times)

    def bound(i):
        return longest if i >= MAX_RUNS else max(longest, mean + MARGIN * factor(i) * spread)

    def enough(i):
        return i >= MAX_RUNS or error(i, spread) <= PRECISION * mean

    need = next(i for i in range(MIN_RUNS, MAX_RUNS + 1)
                if i == MAX_RUNS or enough(i) and (not limit or bound(i) <= limit))
    return {"mean": mean, "spread": spread, "error": error(n, spread), "bound": bound(n),
            "factor": None if n >= MAX_RUNS else MARGIN * factor(n), "runs_needed": need, "precise": enough(n)}


def whole(seconds: float) -> int:
    """Làm tròn như web: 478,5 thành 479. round của Python cho 478, cùng một lượt mà hai trang ghi lệch nhau 1 giây."""
    return math.floor(seconds + 0.5)


def conclude(times: list[float], total: int, stuck: int, limit: float | None, active: bool = False,
             hotspots: list[dict] = (), pairs: dict | None = None, chairs: dict | None = None) -> dict:
    """Một kết luận cho mỗi phương án, kèm từng tiêu chí đã xét."""
    fit = assess(times, limit)
    within = sum(x <= limit for x in times) if limit else None
    over = bool(limit) and within < len(times)
    checks = [
        {"name": "Mọi người ra hết", "ok": not stuck if times or stuck else None,
         "found": (f"{stuck} lượt có người không ra được" if stuck else f"{len(times)} trong {total} lượt ra hết")
                  + (", chưa kể xe lăn chờ nhân viên" if chairs and chairs["waiting"] else "")}]
    if limit:
        checks += [
            {"name": f"Mọi lượt trong {limit:g} giây", "ok": not over if times else None,
             "found": f"lâu nhất {whole(max(times))} giây" if times else "chưa có"},
            {"name": f"Thời gian nghiệm thu trong {limit:g} giây", "ok": fit["bound"] <= limit if fit else None,
             "found": f"{whole(fit['bound'])} giây" if fit else "chưa đủ lượt"}]
    checks.append({"name": f"Đủ lượt: ít nhất {MIN_RUNS}, sai số trung bình không quá 5%",
                   "ok": len(times) >= MIN_RUNS and fit["precise"] if fit else None if active else False,
                   "found": f"{len(times)} lượt" + (f", sai số {fit['error'] / fit['mean'] * 100:.1f}%".replace(".", ",") if fit else "")})
    notes = []
    dead = [h for h in hotspots if h["dead"]]
    if dead:
        notes.append(f"Có {len(dead)} chỗ nghẽn lâu: {', '.join(h['label'].lower() for h in dead[:3])}{' và chỗ khác' if len(dead) > 3 else ''}")
    if pairs and pairs["apart"]:
        notes.append(f"Có lượt {pairs['apart']} trong {pairs['count']} cặp người thân bị tách xa quá 5 m")
    if chairs and chairs["waiting"]:
        notes.append(f"{chairs['waiting']} trong {chairs['places']} xe lăn phải chờ nhân viên tại khoang vì lối không bậc bị đóng, chưa tính là đã ra")
    if active:
        state = "running"
    elif stuck:
        state = "stuck"
    elif over:  # một lượt vượt mốc là đủ kết luận, kể cả khi các lượt còn lại đã bị hủy
        state = "over"
    elif not times or len(times) < total:
        state = "failed"
    elif len(times) < MIN_RUNS:
        state = "few"
    elif not limit:
        state = "done"
    elif not fit["precise"] or fit["bound"] > limit:
        state = "unsure"
    else:
        state = "noted" if notes else "ok"
    return {"state": state, "limit": limit, "within": within, "count": len(times), "needed": MIN_RUNS,
            "fit": fit, "checks": checks, "notes": notes}
