"""Gộp các lượt của một phương án thành số liệu và một kết luận.

Nhận: phương án kèm các lượt đã chạy. Trả: trung bình, nhanh nhất, chậm nhất, chỗ ùn, từng nhóm người, và kết luận."""
from datetime import UTC
from statistics import fmean

from db import Option, Run
from evac.analysis.hotspots import combine

from .acceptance import conclude


def view(option: Option, limit: float | None = None) -> dict:
    created = option.created
    if created.tzinfo is None:  # SQLite không giữ múi giờ
        created = created.replace(tzinfo=UTC)
    created = created.astimezone(UTC)  # PostgreSQL trả giờ theo múi giờ của máy
    runs = [{c.name: getattr(r, c.name) for c in Run.__table__.columns if c.name not in ("option_id", "owner", "beat", "later")}
            for r in option.runs]
    request = {k: v for k, v in option.request.items() if k != "spec"}
    result = stats(runs)
    return {"id": option.id, "created": created, "request": request, "people": option.people, "input_hash": option.input_hash,
            "runs": runs, "stats": result, "verdict": verdict(runs, result, limit)}


def stats(runs: list[dict]) -> dict | None:
    """Gộp các lượt đã thoát hết. Lượt còn người kẹt được đếm riêng, không tính vào trung bình."""
    done = [dict(r["summary"], remaining=r["summary"].get("remaining", r.get("remaining", 0)))
            for r in runs if r["status"] == "done" and r["summary"] and "total_time" in r["summary"]]
    good = [d for d in done if not d["remaining"]]
    if not done:
        return None

    fallen = [d["incident"] for d in done if d.get("incident")]

    def spread(times):
        return {"mean": fmean(times), "min": min(times), "max": max(times)}

    def split(kind):
        """Kết quả tách theo groups (nhóm người), areas (khu), classes (hạng vé), ranks (mức ưu tiên)."""
        # có vật rơi thì lượt nào cũng có thể còn người bị trúng hoặc cô lập: vẫn tính người ra được, ghi rõ còn bao nhiêu
        pool = done if fallen else good
        if not pool or not all(d.get(kind) for d in pool):
            return {}
        result = {}
        for name, first in pool[0][kind].items():
            each = [d[kind][name] for d in pool]
            if any(e["total_time"] is None for e in each):
                continue
            result[name] = {"people": first["people"], "total_time": spread([e["total_time"] for e in each]),
                            "t95": fmean(e["t95"] for e in each), "remaining": fmean(e["remaining"] for e in each),
                            **{k: fmean(e[k] for e in each) for k in ("speed", "start", "switched", "paired", "apart") if all(k in e for e in each)}}
            if first.get("limit"):  # khu có thời hạn riêng: đạt khi ai cũng ra và lượt chậm nhất vẫn trong thời hạn
                result[name] |= {"limit": first["limit"], "within": all(
                    not e["remaining"] and e["total_time"] <= first["limit"] for e in each)}
        return result
    pairs = [d["pairs"] for d in good if d.get("pairs")]
    spots = [d["hotspots"] for d in done if d.get("hotspots") is not None]
    return {
        "hotspots": combine(spots) if spots else None,
        "incident": {"runs": len(fallen), **{k: fmean(f[k] for f in fallen) for k in ("hit", "cut_off", "rerouted", "last_out")},
                     "last_max": max(f["last_out"] for f in fallen),
                     "exposure": {k: fmean(f["exposure"][k] for f in fallen) for k in fallen[0]["exposure"]} if all(f.get("exposure") for f in fallen) else None,
                     } if fallen else None,
        "chairs": next((d["chairs"] for d in done if d.get("chairs")), None),  # chỗ xe lăn, và bao nhiêu xe phải chờ nhân viên
        "count": len(good),
        "stuck": len(done) - len(good),
        "total_time": spread([d["total_time"] for d in good]) if good else None,
        **{kind: split(kind) for kind in ("groups", "areas", "classes", "ranks")},
        "pairs": {"count": pairs[0]["count"], "max_gap": max(p["max_gap"] for p in pairs),
                  "apart": max(p["apart"] for p in pairs)} if pairs else None,
        **{k: fmean(d[k] for d in good) if good and all(d.get(k) is not None for d in good) else None
           for k in ("half_time", "t95", "mean_wait", "peak_density")},
    }


def verdict(runs: list[dict], result: dict | None, limit: float | None) -> dict:
    """Một kết luận cho mỗi phương án. Cách tính nằm trong acceptance.py."""
    times = [r["summary"]["total_time"] for r in runs
             if r["status"] == "done" and r["summary"] and not r["summary"].get("remaining")]
    return conclude(times, len(runs), result["stuck"] if result else 0, limit,
                    active=any(r["status"] in ("queued", "running") for r in runs),
                    hotspots=(result or {}).get("hotspots") or [], pairs=(result or {}).get("pairs"), chairs=(result or {}).get("chairs"))
