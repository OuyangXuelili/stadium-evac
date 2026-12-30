"""Doi ten truong sang tieng Anh: du lieu nhan bang ten cu van doc duoc, gui lai khong thanh dong moi, ha cap thi ve nguyen nhu cu."""
import json
import os
import sqlite3
import subprocess
import sys
from pathlib import Path

HASH = "a" * 32
OLD = {
    "intake_row": [
        ("ve", HASH, {"khoi": 1, "hang": 2, "so_ghe": 3, "loai_ve": "nguoi_lon", "ho_tro": "di_kem", "di_kem": "b" * 32}),
        ("ve", "c" * 32, {"huy": True}),
        ("su_kien", f"{HASH}|quet_ve|2026-12-24T11:00:00.000000+00:00", {"ve": HASH, "loai": "quet_ve", "diem": "C1", "thoi_gian": "2026-12-24T11:00:00.000000+00:00"}),
        ("camera", "A-1|2026-12-24T11:00:00.000000+00:00", {"loi_ra": "A-1", "vao": 5, "ra": 1, "tu": "2026-12-24T11:00:00.000000+00:00", "den": "2026-12-24T12:00:00.000000+00:00"})],
    "feed_row": [
        ("tickets", HASH, {"ma_ve": HASH, "khoi": "1", "hang": "2", "ghe": "3", "loai_ve": "tre_em", "ho_tro": "xe_lan", "ma_ve_di_kem": "", "hang_ve": "thuong"}),
        ("gate", f"{HASH}|C1|18:00", {"ma_ve": HASH, "cong": "C1", "gio": "18:00"}),
        ("camera", "18:00|1", {"gio": "18:00", "loi_ra": "1", "vao": "5", "ra": "0"}),
        ("events", f"{HASH}|vao_ghe|18:05", {"ma_ve": HASH, "su_kien": "vao_ghe", "gio": "18:05"})]}
NEW = {
    "intake_row": [
        ("tickets", HASH, {"block": 1, "row": 2, "seat_number": 3, "age_group": "adult", "support": "assisted", "companion_ticket_id": "b" * 32}),
        ("tickets", "c" * 32, {"cancelled": True}),
        ("events", f"{HASH}|ticket_scan|2026-12-24T11:00:00.000000+00:00", {"ticket_id": HASH, "event_type": "ticket_scan", "location": "C1", "occurred_at": "2026-12-24T11:00:00.000000+00:00"}),
        ("camera", "A-1|2026-12-24T11:00:00.000000+00:00", {"exit_id": "A-1", "count_in": 5, "count_out": 1, "start_time": "2026-12-24T11:00:00.000000+00:00", "end_time": "2026-12-24T12:00:00.000000+00:00"})],
    "feed_row": [
        ("tickets", HASH, {"ticket_id": HASH, "block": "1", "row": "2", "seat_number": "3", "age_group": "child", "support": "wheelchair", "companion_ticket_id": "", "seat_class": "standard"}),
        ("gate", f"{HASH}|C1|18:00", {"ticket_id": HASH, "gate": "C1", "time": "18:00"}),
        ("camera", "18:00|1", {"time": "18:00", "exit_id": "1", "count_in": "5", "count_out": "0"}),
        ("events", f"{HASH}|seat_enter|18:05", {"ticket_id": HASH, "event_type": "seat_enter", "time": "18:05"})]}
MOVE = """
import sys
from alembic import command
import db
config = db.Config()
config.set_main_option("script_location", str(db.Path(db.__file__).parent / "migrations"))
getattr(command, sys.argv[1])(config, sys.argv[2])
"""


def test_old_rows_are_kept_under_the_new_names(tmp_path):
    env = {k: v for k, v in os.environ.items() if k != "DATABASE_URL"} | {"EVAC_DATA": str(tmp_path)}

    def move(step, to):
        subprocess.run([sys.executable, "-c", MOVE, step, to], env=env, cwd=Path(__file__).parents[1], check=True)

    def ask(query, *values):
        with sqlite3.connect(tmp_path / "evac.db") as c:
            return c.execute(query, values).fetchall()

    def look():
        rows = {t: [(k, key, json.loads(body)) for k, key, body in ask(f"SELECT kind, key, body FROM {t} ORDER BY rowid")] for t in OLD}
        return rows, ask("SELECT kind FROM ticket_event"), ask("SELECT seat_class FROM area ORDER BY name"), [list(json.loads(r)["classes"]) for r, in ask("SELECT summary FROM runs WHERE summary IS NOT NULL")]

    move("upgrade", "0009_intake")
    for kind, key, body in OLD["intake_row"]:
        ask("INSERT INTO intake_row VALUES ('d', ?, ?, ?, 1.0)", kind, key, json.dumps(body))
    for n, (kind, key, body) in enumerate(OLD["feed_row"]):
        ask("INSERT INTO feed_row (feed_id, kind, key, ref, body, received, position) VALUES ('d', ?, ?, 'r', ?, 1.0, ?)", kind, key, json.dumps(body), n)
    ask("INSERT INTO ticket_event VALUES ('h', 0, 1080, 'roi_ghe')")
    for name, kind in (("1", "vip"), ("2", "thuong"), ("3", "xe_lan")):
        ask("INSERT INTO area (version_id, name, seat_class, doors, step_free) VALUES ('v', ?, ?, '[]', 0)", name, kind)
    ask("INSERT INTO runs (id, option_id, seed, status, remaining, sim_time, summary, tries, later) VALUES ('r', 'o', 1, 'done', 0, 1.0, ?, 0, 0)", json.dumps({"classes": {"thuong": {}, "vip": {}}}))
    before = look()
    assert before[0] == OLD
    move("upgrade", "head")
    assert look() == (NEW, [("seat_leave",)], [("vip",), ("standard",), ("wheelchair",)], [["standard", "vip"]])
    for wrong in ("INSERT INTO ticket_event VALUES ('h', 1, 1080, 'roi_ghe')", "INSERT INTO area (version_id, name, seat_class, doors, step_free) VALUES ('v', '4', 'thuong', '[]', 0)",
                  "INSERT INTO area (version_id, name, seat_class, doors, step_free, time_limit) VALUES ('v', '4', 'vip', '[]', 0, -1)", "INSERT INTO ticket_event VALUES ('h', 1, 2880, 'face_scan')"):
        try:
            ask(wrong)
        except sqlite3.IntegrityError:
            continue
        raise AssertionError(wrong)  # rang buoc cu phai con sau khi dung lai bang
    move("downgrade", "0009_intake")
    assert look() == before
