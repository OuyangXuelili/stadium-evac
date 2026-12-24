"""Chạy thử luồng dữ liệu: ghế -> vé -> quét cổng -> CSV -> engine -> mô phỏng.

    python du_lieu/thu_luong.py <thư mục backend có services/headcount.py> [--nho]

Khách là giả lập, khán đài là khán đài mẫu trong code, KHÔNG phải mặt bằng sân Tottenham.
--nho: khán đài nhỏ, chạy thêm một lượt mô phỏng."""
import csv, io, random, sqlite3, sys, tempfile, time
from datetime import datetime
from pathlib import Path

HERE = Path(__file__).parent
sys.path.insert(0, sys.argv[1])
SMALL = "--nho" in sys.argv
from evac.audience import Person, by_share, seat_labels
from evac.simulate import run
from evac.stand import StandSpec, build_stand
from fastapi import HTTPException
from services import headcount

OUT = HERE / "ket-qua"
name = "nho" if SMALL else "day-du"
log = open(OUT / f"log-{name}.txt", "w", encoding="utf-8")
failed = 0


def say(text):
    line = f"{datetime.now():%Y-%m-%d %H:%M:%S}  {text}"
    print(line)
    log.write(line + "\n")
    log.flush()


def check(text, ok):
    global failed
    failed += not ok
    say(f"[{'DAT' if ok else 'KHONG DAT'}] {text}")


spec = StandSpec(rows=8, aisles=3, seats_per_side=5, doors=3) if SMALL else StandSpec(rows=22, aisles=3, seats_per_side=11, doors=3)
stand, rng = build_stand(spec), random.Random(1)
labels, total = seat_labels(stand), len(stand.seats)
say(f"Khan dai mau {total} ghe, khach gia lap, seed 1")

db = sqlite3.connect(":memory:")
db.execute("PRAGMA foreign_keys=ON")
db.executescript((HERE / "bang.sql").read_text(encoding="utf-8"))
db.executemany("INSERT INTO khu VALUES (?,?,?)", [(1, "VIP", "vip"), (2, "Hạng 1", "hang_1"), (3, "Hạng 2", "hang_2")])
db.executemany("INSERT INTO ghe VALUES (?,'hang_1',?,?,?)", [(i, *label) for i, label in enumerate(labels)])
check(f"Buoc 1, nap ghe: {total} ghe", db.execute("SELECT COUNT(*) FROM ghe").fetchone()[0] == total)

kinds = {v: k for k, v in headcount.KINDS.items()}
people = by_share(stand)
code = {p.seat: f"V{p.seat + 1:05}" for p in people}
for p in people:
    age, need = kinds.get(p.group, "nguoi_lon"), "di_kem" if p.group == "assisted" else ""
    if not need and p.mate is None and age in ("nguoi_lon", "nguoi_gia") and rng.random() < 0.004:
        need = "xe_lan"  # tỉ lệ giả định
    db.execute("INSERT INTO khach VALUES (?,?)", (p.seat, need))
    db.execute("INSERT INTO ve VALUES (?,?,?,'hang_1',?,NULL)", (code[p.seat], p.seat, p.seat, age))
for p in people:
    if p.mate is not None:
        db.execute("UPDATE ve SET ma_ve_di_kem=? WHERE ma_ve=?", (code[p.mate], code[p.seat]))
check(f"Buoc 2, ban ve kin ghe: {total} ve", db.execute("SELECT COUNT(*) FROM ve").fetchone()[0] == total)

db.execute("INSERT INTO ghe VALUES (900001,'vip',99,1,1)")
db.execute("INSERT INTO khach VALUES (900001,'')")
for what, row in {
    "trung ma ve": (code[0], 900001, 900001, "vip", "nguoi_lon", None),
    "trung ghe": ("X1", 0, 900001, "hang_1", "nguoi_lon", None),
    "sai hang ve": ("X2", 900001, 900001, "hang_1", "nguoi_lon", None),
    "sai nhom tuoi": ("X3", 900001, 900001, "vip", "em_be", None),
    "mot khach hai ghe": ("X4", 900001, 0, "vip", "nguoi_lon", None),
}.items():
    try:
        db.execute("INSERT INTO ve VALUES (?,?,?,?,?,?)", row)
        check(f"Buoc 2, chan {what}", False)
    except sqlite3.IntegrityError as e:
        check(f"Buoc 2, chan {what}: {e}", True)

for c in code.values():
    m = rng.randint(0, 80)
    db.execute("INSERT INTO su_kien (ma_ve,loai,thoi_gian,diem) VALUES (?,'qua_cong',?,?)",
               (c, f"2026-12-24 {18 + m // 60:02}:{m % 60:02}:00", f"C{rng.randint(1, 4)}"))
check(f"Buoc 3, quet cong: {total} luot", db.execute("SELECT COUNT(DISTINCT ma_ve) FROM su_kien").fetchone()[0] == total)

rows = db.execute("""SELECT g.khoi, COUNT(*), SUM(v.loai_ve='tre_em'), SUM(v.loai_ve='nguoi_tre'), SUM(v.loai_ve='nguoi_lon'),
  SUM(v.loai_ve='nguoi_gia'), SUM(v.hang_ve='vip'), SUM(k.ho_tro<>'')
  FROM ve v JOIN ghe g USING (ghe_id) JOIN khach k USING (khach_id) GROUP BY g.khoi""").fetchall()
for r in rows:
    check(f"Buoc 4, khoi {r[0]}: {r[1]} nguoi = {r[2]} tre em + {r[3]} nguoi tre + {r[4]} nguoi lon + {r[5]} nguoi gia; VIP {r[6]}, can ho tro {r[7]}",
          sum(r[2:6]) == r[1])


def export(file, sql):
    cur, text = db.execute(sql), io.StringIO()
    csv.writer(text, lineterminator="\n").writerows([[c[0] for c in cur.description], *cur])
    (OUT / file).write_text(text.getvalue(), encoding="utf-8", newline="")
    return text.getvalue().encode()


tag = "-nho" if SMALL else ""
tickets = export(f"ve{tag}.csv", """SELECT v.ma_ve, g.khoi, g.hang, g.so_ghe AS ghe, v.loai_ve, k.ho_tro,
  COALESCE(v.ma_ve_di_kem,'') AS ma_ve_di_kem, v.hang_ve FROM ve v JOIN ghe g USING (ghe_id) JOIN khach k USING (khach_id) ORDER BY v.ma_ve""")
gate = export(f"quet-cong{tag}.csv", "SELECT ma_ve, diem AS cong, substr(thoi_gian,12,5) AS gio FROM su_kien ORDER BY ma_ve")
got = headcount.count(stand, tickets, gate, None)
check(f"Buoc 5, engine doc file: nhan {got['scanned']}/{total} ve", got["scanned"] == total)
try:
    headcount.count(stand, tickets.replace(b"V00001,1,", b"V00001,77,", 1), gate, None)
    check("Buoc 5, engine tu choi ghe khong ton tai", False)
except HTTPException as e:
    check(f"Buoc 5, engine tu choi ghe khong ton tai: {e.detail}", True)
walk = headcount.walkers(headcount.settle(stand, got["tickets"], None))
say(f"Dua vao mo phong {len(walk)} nguoi, tach rieng {total - len(walk)} nguoi (xe lan va nguoi di kem)")

if SMALL:
    start = time.monotonic()
    with tempfile.TemporaryDirectory() as tmp:
        r = run(stand, list(stand.exits), Path(tmp) / "run.sqlite", seed=1, audience=[Person(**p) for p in walk])
    check(f"Buoc 6, mo phong 1 luot: {r.evacuated} nguoi ra, con lai {r.remaining}, thoi gian mo phong {r.total_time:.1f} giay, may chay {time.monotonic() - start:.0f} giay",
          r.remaining == 0 and r.evacuated == len(walk))
    say("Luu y: khan dai mau nho, 1 luot. Khong dung thoi gian nay lam ket qua cua san Tottenham.")
say(f"KET LUAN: {'tat ca muc deu dat' if not failed else f'{failed} muc khong dat'}")
sys.exit(bool(failed))
