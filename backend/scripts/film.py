"""Quay video từ đúng một lượt đã chạy: lấy khung hình mà web đang chiếu, vẽ mặt bằng nhìn từ trên xuống, xuất mp4.

    uv run python -m scripts.film                              liệt kê các lượt đã xong, kèm mã lượt
    uv run python -m scripts.film <mã lượt>                    quay lượt đó, nhanh 10 lần
    uv run python -m scripts.film <mã lượt> --nhanh 5 --ra kb-02.mp4 --ghi-chu "Khán đài giả định, không phải sân thật"

Trên hình luôn ghi tên kịch bản, cách đi, khán đài, seed, lõi và mã lượt, lấy từ cơ sở dữ liệu chứ không gõ tay.
Cần có ffmpeg trong máy. Lệnh chỉ đọc dữ liệu, không chạy lại mô phỏng và không ghi gì vào cơ sở dữ liệu.
"""
import argparse
import gzip
import json
import shutil
import subprocess
import sys
from pathlib import Path

from matplotlib import get_data_path
from PIL import Image, ImageDraw, ImageFont
from sqlalchemy import select

from db import DATA, Option, Run, Scenario, Stand, StandVersion, Venue, session
from evac.layout.join import Part
from runs.tier import title
from scenarios.situation import each, hazard, narrow
from stands.spec import stand_of

WIDE, TALL, FPS, FINE = 1280, 720, 30, 2  # vẽ to gấp đôi rồi thu lại cho mịn nét
HEAD, FOOT, SIDE = 108, 64, 28  # chỗ cho chữ phía trên, phía dưới và hai bên
MODES = {"nearest": "tự đi lối gần nhất", "plan": "đi theo phiếu phân luồng", "reroute": "tự đổi lối khi đông", "led": "có đèn LED đổi hướng"}
MOVE, WAIT, SIT = "#0b7a55", "#f0681c", "#7c97b5"  # trạng thái 0, 1, 2 trong khung hình, cùng màu với web
INK, SOFT, FLOOR, SEAT, BAD = "#10201a", "#55645d", "#e9eeec", "#c6d2d8", "#c3352b"


def core_of(run: Run) -> str:
    """12 ký tự đầu của mã lõi, đúng cách ghi trong docs/kiem-chung.md."""
    return run.engine_version.split("/")[-1][:12]


def told(s, run: Run) -> dict:
    """Mọi thứ cần để vẽ một lượt: chữ ghi trên hình, và từng khu kèm chỗ đặt, mặt bằng, vùng bị chặn."""
    option = s.get(Option, run.option_id)
    request, areas = option.request, []
    if request.get("tier"):
        name, mode = title(request), MODES["led" if request["led"] else "plan" if request.get("plan") else "nearest"]
        if request.get("first"):
            mode = f"khu {', '.join(request['first'])} ra trước, khu khác chờ {request['head_start']:g} giây"
        spots = [request["where"]] if isinstance(request["where"], str) else request["where"] or []
        struck = list(zip(spots, each(hazard(request["incident"]))))
        for a in request["tier"]["areas"]:
            stand = stand_of(s.get(StandVersion, a["version_id"]).spec)
            areas.append((a["code"], Part(a["code"], None, a["x"], a["y"], a["turn"]), stand, [h for code, h in struck if code == a["code"]]))
        homes = [s.get(Stand, s.get(StandVersion, a["version_id"]).stand_id) for a in request["tier"]["areas"]]
        shut = request["shut"]
    else:
        scenario = s.get(Scenario, option.scenario_id)
        version = s.get(StandVersion, scenario.version_id)
        name, mode, shut = scenario.name, MODES[request["mode"]], scenario.blocked
        stand = stand_of(narrow(version.spec, scenario.narrowed or []))
        areas, homes = [("", Part("", None, 0, 0, 0), stand, each(hazard(scenario.incident)))], [s.get(Stand, version.stand_id)]
    venue = s.get(Venue, homes[0].venue_id)
    where = ", ".join(h.name for h in homes) + (f" ({venue.name})" if venue else "")
    return {"name": name, "mode": mode, "where": where, "shut": shut, "areas": areas, "people": option.people}


def film_of(run: Run) -> tuple[float, dict[str, list]]:
    path = DATA / f"{run.id}.frames.json.gz"
    if run.status != "done" or not path.exists():
        raise SystemExit("Lượt này chưa chạy xong hoặc không còn khung hình")
    with gzip.open(path, "rt", encoding="utf-8") as f:
        film = json.load(f)
    return film["fps"], film.get("areas") or {"": film["frames"]}


class Picture:
    """Nền vẽ một lần, mỗi khung hình chỉ vẽ thêm người và đồng hồ."""

    def __init__(self, run: Run, info: dict, note: str):
        self.info, self.run = info, run
        fonts = Path(get_data_path()) / "fonts/ttf"
        self.font = {k: ImageFont.truetype(fonts / f, size * FINE) for k, (f, size) in
                     {"big": ("DejaVuSans-Bold.ttf", 22), "text": ("DejaVuSans.ttf", 14), "small": ("DejaVuSans-Bold.ttf", 11), "clock": ("DejaVuSans-Bold.ttf", 26)}.items()}
        corners = [part.at(p) for _, part, stand, _ in info["areas"] for x0, y0, x1, y1 in [stand.walkable.bounds] for p in ((x0, y0), (x1, y1))]
        (self.x0, x1), (y0, self.y1) = (min(p[0] for p in corners), max(p[0] for p in corners)), (min(p[1] for p in corners), max(p[1] for p in corners))
        room = WIDE - 2 * SIDE, TALL - HEAD - FOOT
        self.k = FINE * min(room[0] / (x1 - self.x0), room[1] / (self.y1 - y0))
        self.dx = FINE * SIDE + (FINE * room[0] - self.k * (x1 - self.x0)) / 2
        self.dy = FINE * HEAD + (FINE * room[1] - self.k * (self.y1 - y0)) / 2
        self.names: list = []
        self.back = self.ground(note)

    def at(self, part: Part, p) -> tuple[float, float]:
        x, y = part.at(p)
        return self.dx + (x - self.x0) * self.k, self.dy + (self.y1 - y) * self.k

    def ground(self, note: str) -> Image.Image:
        image = Image.new("RGB", (WIDE * FINE, TALL * FINE), "#ffffff")
        d, info = ImageDraw.Draw(image), self.info
        for code, part, stand, _ in info["areas"]:
            d.polygon([self.at(part, p) for p in stand.walkable.exterior.coords], fill=FLOOR)
            for hole in stand.walkable.interiors:
                d.polygon([self.at(part, p) for p in hole.coords], fill="#ffffff")
            r = max(1.5, 0.17 * self.k)
            for seat in stand.seats:
                x, y = self.at(part, seat)
                d.rectangle([x - r, y - r, x + r, y + r], fill=SEAT)
            for door, area in stand.exits.items():
                name = f"{code}-{door}" if code else door
                closed = name in info["shut"]
                d.polygon([self.at(part, p) for p in area.exterior.coords], fill=BAD if closed else MOVE)
                self.names.append((self.at(part, area.centroid.coords[0]), f"Lối {name}" + (" (chặn)" if closed else ""), BAD if closed else INK))
        d.text((SIDE * FINE, 16 * FINE), f"{info['name']}: {info['mode']}", font=self.font["big"], fill=INK)
        d.text((SIDE * FINE, 50 * FINE), f"Khán đài: {info['where']}, {info['people']} người" + (f". {note}" if note else ""), font=self.font["text"], fill=INK)
        d.text((SIDE * FINE, 72 * FINE), f"Seed {self.run.seed}, lõi {core_of(self.run)}, mã lượt {self.run.id}", font=self.font["text"], fill=SOFT)
        x = SIDE * FINE
        for color, word in ((SIT, "Còn ngồi"), (MOVE, "Đang đi"), (WAIT, "Đứng chờ")):
            d.ellipse([x, (TALL - 31) * FINE, x + 11 * FINE, (TALL - 20) * FINE], fill=color)
            d.text((x + 17 * FINE, (TALL - 34) * FINE), word, font=self.font["text"], fill=INK)
            x += 122 * FINE
        return image

    def frame(self, films: dict[str, list], k: int, now: float, speed: float) -> Image.Image:
        image = self.back.copy()
        d, left, r = ImageDraw.Draw(image), 0, max(2.2 * FINE, 0.2 * self.k)
        for code, part, stand, struck in self.info["areas"]:
            for h in struck:
                if now >= h.at:
                    ring = [self.at(part, p) for p in h.area(stand).exterior.coords]
                    d.polygon(ring, fill="#f6d9d5", outline=BAD, width=2 * FINE)
            here = films[code][min(k, len(films[code]) - 1)]
            left += len(here)
            for x, y, state, *_ in here:
                x, y = self.at(part, (x, y))
                d.ellipse([x - r, y - r, x + r, y + r], fill=(MOVE, WAIT, SIT)[state])
        for (x, y), text, color in self.names:  # tên lối nằm trên người, có viền trắng để luôn đọc được
            d.text((x, y + 9 * FINE), text, font=self.font["small"], fill=color, anchor="mt", stroke_width=2 * FINE, stroke_fill="#ffffff")
        right = (WIDE - SIDE) * FINE
        d.text((right, 14 * FINE), f"{int(now // 60)} phút {int(now % 60):02d} giây", font=self.font["clock"], fill=INK, anchor="ra")
        d.text((right, 50 * FINE), f"Còn {left} người chưa ra", font=self.font["text"], fill=INK, anchor="ra")
        d.text((right, 72 * FINE), f"Chiếu nhanh {speed:g} lần", font=self.font["text"], fill=SOFT, anchor="ra")
        return image.resize((WIDE, TALL), Image.Resampling.BOX)


def shoot(run: Run, info: dict, out: Path, speed: float = 10, note: str = "", ffmpeg: str = "ffmpeg") -> float:
    """Ghi file mp4, trả về giây cuối của lượt."""
    fps, films = film_of(run)
    end, picture = run.summary["total_time"], Picture(run, info, note)
    pipe = subprocess.Popen([ffmpeg, "-y", "-loglevel", "error", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{WIDE}x{TALL}", "-r", str(FPS), "-i", "-",
                             "-c:v", "libx264", "-pix_fmt", "yuv420p", "-crf", "20", "-movflags", "+faststart", str(out)], stdin=subprocess.PIPE)
    for i in range(round(end / speed * FPS) + 1 + 2 * FPS):  # đứng lại hai giây ở hình cuối
        now = min(end, i * speed / FPS)
        pipe.stdin.write(picture.frame(films, round(now * fps), now, speed).tobytes())
    pipe.stdin.close()
    if pipe.wait():
        raise SystemExit("ffmpeg không ghi được video")
    return end


def main():
    ask = argparse.ArgumentParser(description="Quay video từ một lượt đã chạy")
    ask.add_argument("luot", nargs="?", help="mã lượt, gõ vài ký tự đầu cũng được")
    ask.add_argument("--nhanh", type=float, default=10, help="chiếu nhanh mấy lần")
    ask.add_argument("--ra", type=Path, help="tên file mp4, bỏ trống thì đặt theo mã lượt")
    ask.add_argument("--ghi-chu", default="", help="câu ghi thêm sau tên khán đài, ví dụ khán đài giả định")
    a = ask.parse_args()
    if not 1 <= a.nhanh <= 60:
        raise SystemExit("--nhanh phải từ 1 đến 60")
    with session() as s:
        if not a.luot:
            for run in s.scalars(select(Run).where(Run.status == "done").order_by(Run.option_id, Run.seed)):
                info = told(s, run)
                print(f"{run.id}  {info['name']}: {info['mode']}, seed {run.seed}, {run.summary['total_time']:.1f} giây, lõi {core_of(run)}")
            return
        found = s.scalars(select(Run).where(Run.id.startswith(a.luot, autoescape=True)).limit(2)).all()
        if len(found) != 1:
            raise SystemExit("Không có lượt nào mang mã này" if not found else "Có nhiều lượt trùng mấy ký tự đầu, hãy gõ thêm")
        if not (tool := shutil.which("ffmpeg")):
            raise SystemExit("Máy chưa có ffmpeg nên chưa ghi được mp4")
        out = a.ra or Path(f"luot-{found[0].id[:8]}.mp4")
        end = shoot(found[0], told(s, found[0]), out, a.nhanh, a.ghi_chu, tool)
        print(f"Đã ghi {out}: lượt dài {end:.1f} giây, còn {found[0].summary['remaining']} người lúc dừng")


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    main()
