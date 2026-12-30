"""Chạy các lượt cả khán đài được giao cho máy này. Bấm đúp CHAY.cmd, không cần chạy file này trực tiếp.

Đi cùng gói do scripts/carry.py tạo. Tắt giữa chừng rồi mở lại thì chạy tiếp: lượt đã xong được giữ, lượt đang dở chạy lại từ đầu.

Có doi-chieu.json thì chạy lại trước một lượt máy chính đã có, rồi ghi hai máy có ra cùng số không.

Nhận: viec/*.json. Trả: ket-qua.zip để nạp về máy chính."""
import ctypes
import json
import msvcrt
import os
import platform
import subprocess
import sys
import tempfile
import time
import zipfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
JOBS, OUT = HERE / "viec", HERE / "ket-qua"
RAM_RUN, RAM_FREE = 1.2, 2.0  # GB: ước tính cho một lượt, và phần luôn chừa trống
MOST = 3  # số lượt cùng lúc nhiều nhất
RAMP = 120  # giây: lượt mới mở chưa chiếm đủ RAM, trong lúc đó vẫn tính là đã chiếm


def free_ram() -> float:
    class Status(ctypes.Structure):
        _fields_ = [("size", ctypes.c_ulong), ("load", ctypes.c_ulong), *((n, ctypes.c_ulonglong) for n in ("total", "free", "a", "b", "c", "d", "e"))]
    s = Status(size=ctypes.sizeof(Status))
    ctypes.windll.kernel32.GlobalMemoryStatusEx(ctypes.byref(s))
    return s.free / 2**30


def one(job_file: str, seed: int) -> None:
    """Một lượt, trong tiến trình riêng. Dùng đúng hàm mà sản phẩm dùng."""
    sys.path.insert(0, str(HERE / "loi"))
    os.environ["EVAC_DATA"] = str(OUT)
    os.environ.pop("DATABASE_URL", None)
    from runs.request import CORE
    from runs.tier import execute
    job = json.loads((JOBS / job_file).read_text(encoding="utf-8"))
    if job["core"] != CORE:
        raise SystemExit("Thư mục loi đã bị sửa. Hãy giải nén lại gói.")
    name, start = f"{Path(job_file).stem}-{seed}", time.time()
    film, last = OUT / f"{name}.frames.json.gz", [0.0]

    def progress(sim_time, remaining):
        if time.time() - last[0] > 30:
            last[0] = time.time()
            print(f"giây {sim_time:.0f}, còn {remaining} người", flush=True)
    with tempfile.TemporaryDirectory(prefix="evac-", ignore_cleanup_errors=True) as tmp:
        summary = execute(job["request"], seed, Path(tmp) / "run.sqlite", film, progress)
    new = OUT / f"{name}.tam"  # ghi xong mới đổi tên, để tắt giữa chừng không để lại file dở
    new.write_text(json.dumps({"option": job["option"], "input_hash": job["input_hash"], "core": CORE, "seed": seed, "summary": summary,
                               "machine": f"{platform.processor()}, {round(time.time() - start)} giây"}, ensure_ascii=False), encoding="utf-8")
    new.replace(OUT / f"{name}.kq.json")


def say(*text) -> None:
    print(time.strftime("%d/%m %H:%M"), *text, flush=True)


def work(todo: list[tuple], total: int) -> list[str]:
    width, live, failed, told = min(MOST, max(1, (os.cpu_count() or 2) // 2)), {}, [], False
    say(f"Cần chạy {total} lượt, đã xong {total - len(todo)}. Tối đa {width} lượt cùng lúc, ít hơn nếu thiếu RAM.")
    done = total - len(todo)
    while todo or live:
        for p, (name, label, start) in list(live.items()):
            if p.poll() is None:
                continue
            del live[p]
            path = OUT / f"{name}.kq.json"
            if path.exists():
                r, done = json.loads(path.read_text(encoding="utf-8"))["summary"], done + 1
                say(f"[{done}/{total}] {label}: {r['total_time']:.1f} giây, còn {r['remaining']} người, máy chạy {(time.time() - start) / 60:.0f} phút")
            else:
                failed.append(name)
                say(f"{label}: LỖI, xem ket-qua\\{name}.log")
        young = sum(time.time() - start < RAMP for *_, start in live.values())
        if todo and len(live) < width and free_ram() - RAM_FREE - young * RAM_RUN >= RAM_RUN:
            file, seed, label = todo.pop(0)
            name = f"{Path(file).stem}-{seed}"
            with open(OUT / f"{name}.log", "w", encoding="utf-8") as log:
                p = subprocess.Popen([sys.executable, "-B", "-X", "utf8", __file__, "mot", file, str(seed)], stdout=log, stderr=log,
                                     creationflags=subprocess.BELOW_NORMAL_PRIORITY_CLASS)
            live[p] = name, label, time.time()
            say(f"Bắt đầu {label}, đang chạy {len(live)} lượt")
        elif todo and not live and not told:
            told = True
            say(f"Chỉ còn {free_ram():.1f} GB RAM trống, cần {RAM_FREE + RAM_RUN:.1f} GB. Hãy đóng bớt chương trình, có đủ RAM thì tự chạy.")
        time.sleep(1)
    return failed


def compare() -> None:
    """Chạy lại một lượt máy chính đã có. Khác số thì vẫn chạy tiếp, nhưng máy chính sẽ không trộn hai nguồn."""
    known, note = HERE / "doi-chieu.json", OUT / "doi-chieu.json"
    if not known.exists() or note.exists():
        return
    want = json.loads(known.read_text(encoding="utf-8"))
    path = OUT / f"{Path(want['file']).stem}-{want['seed']}.kq.json"
    if not path.exists():
        say("Chạy trước một lượt đối chiếu với máy chính.")
        if work([(want["file"], want["seed"], f"Đối chiếu, {want['name']}, seed {want['seed']}")], 1):
            raise SystemExit("Lượt đối chiếu bị lỗi. Bấm CHAY.cmd để thử lại.")
    got = json.loads(path.read_text(encoding="utf-8"))["summary"]
    here = {k: got[k] for k in want["summary"]}
    same = here == want["summary"]
    note.write_text(json.dumps({"same": same, "here": here, "there": want["summary"]}, ensure_ascii=False), encoding="utf-8")
    say("Đối chiếu: trùng số với máy chính." if same else "Đối chiếu: KHÁC số với máy chính. Vẫn chạy tiếp, kết quả của máy này sẽ để riêng.")


def pack() -> Path:
    out = HERE / "ket-qua.zip"
    with zipfile.ZipFile(out.with_suffix(".tam"), "w", zipfile.ZIP_DEFLATED) as z:
        for f in sorted(OUT.glob("*")):
            if f.name.endswith((".kq.json", ".log")) or f.name == "doi-chieu.json" or f.name.endswith(".frames.json.gz") and (OUT / f.name.replace(".frames.json.gz", ".kq.json")).exists():
                z.write(f, f.name)
    out.with_suffix(".tam").replace(out)
    return out


def main() -> None:
    files = sorted(JOBS.glob("*.json"))
    if not files or not (HERE / "loi" / "evac").exists():
        raise SystemExit("Thiếu thư mục viec hoặc loi. Hãy giải nén cả file zip rồi chạy lại.")
    try:
        ctypes.WinDLL("msvcp140.dll")
    except OSError:
        raise SystemExit("Máy thiếu Microsoft Visual C++. Tải và cài từ trang của Microsoft rồi chạy lại:\nhttps://aka.ms/vs/17/release/vc_redist.x64.exe")
    OUT.mkdir(exist_ok=True)
    lock = open(HERE / "dang-chay.khoa", "w")
    try:
        msvcrt.locking(lock.fileno(), msvcrt.LK_NBLCK, 1)
    except OSError:
        raise SystemExit("Đã có một cửa sổ khác đang chạy gói này.")
    ctypes.windll.kernel32.SetThreadExecutionState(0x80000001)  # không cho máy ngủ, tự hết khi đóng cửa sổ
    compare()
    jobs = [(f.name, json.loads(f.read_text(encoding="utf-8"))) for f in files]
    # seed 1 của mọi phương án chạy trước: tắt sớm vẫn có đủ năm kịch bản để xem
    every = sorted(((seed, file, f"{j['name']}, {j['way']}, seed {seed}") for file, j in jobs for seed in j["seeds"]))
    todo = [(file, seed, label) for seed, file, label in every if not (OUT / f"{Path(file).stem}-{seed}.kq.json").exists()]
    failed = work(todo, len(every))
    path = pack()
    if failed:
        say(f"Có {len(failed)} lượt lỗi. Bấm CHAY.cmd để thử lại các lượt này.")
    say(f"{'Đã gom kết quả' if failed else 'XONG HẾT. Gửi lại file này'}: {path}")


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    if sys.argv[1:2] == ["mot"]:
        one(sys.argv[2], int(sys.argv[3]))
    elif sys.argv[1:2] == ["gom"]:
        say(f"Đã gom các lượt xong: {pack()}")
    else:
        try:
            main()
        except KeyboardInterrupt:
            say(f"Đã dừng. Lượt xong đã gom vào {pack()}. Lần sau bấm CHAY.cmd thì chạy tiếp.")
