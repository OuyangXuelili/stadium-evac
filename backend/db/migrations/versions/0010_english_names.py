"""Tên cột của vé, sự kiện, camera và hạng ghế sang tiếng Anh. Dữ liệu đã nhận được đổi theo, không mất dòng nào."""
import json

import sqlalchemy as sa
from alembic import op

revision = "0010_english_names"
down_revision = "0009_intake"
branch_labels = depends_on = None

EVENTS = {"quet_ve": "ticket_scan", "quet_mat": "face_scan", "vao_ghe": "seat_enter", "roi_ghe": "seat_leave"}
CLASSES = {"thuong": "standard", "xe_lan": "wheelchair"}
AGES = {"nguoi_lon": "adult", "nguoi_tre": "young", "nguoi_gia": "older", "tre_em": "child"}
NEEDS = {"di_kem": "assisted", "xe_lan": "wheelchair"}
TICKET = {"khoi": "block", "hang": "row", "loai_ve": "age_group", "ho_tro": "support"}
COUNT = {"loi_ra": "exit_id", "vao": "count_in", "ra": "count_out"}
KINDS = {"ve": "tickets", "su_kien": "events", "camera": "camera"}

# {loại dòng: (tên cột, {cột: chữ trong cột đó})}, viết theo tên cũ
INTAKE = {
    "ve": (TICKET | {"so_ghe": "seat_number", "di_kem": "companion_ticket_id", "huy": "cancelled"}, {"loai_ve": AGES, "ho_tro": NEEDS}),
    "su_kien": ({"ve": "ticket_id", "loai": "event_type", "thoi_gian": "occurred_at", "diem": "location"}, {"loai": EVENTS}),
    "camera": (COUNT | {"tu": "start_time", "den": "end_time"}, {}),
}
FEED = {
    "tickets": (TICKET | {"ma_ve": "ticket_id", "ghe": "seat_number", "ma_ve_di_kem": "companion_ticket_id", "hang_ve": "seat_class"},
                {"loai_ve": AGES, "ho_tro": NEEDS, "hang_ve": CLASSES}),
    "gate": ({"ma_ve": "ticket_id", "cong": "gate", "gio": "time"}, {}),
    "camera": (COUNT | {"gio": "time"}, {}),
    "events": ({"ma_ve": "ticket_id", "su_kien": "event_type", "gio": "time"}, {"su_kien": EVENTS}),
}


def flip(names: dict) -> dict:
    return {v: k for k, v in names.items()}


def back(tables: dict, kinds: dict) -> dict:
    return {kinds.get(kind, kind): (flip(names), {names[c]: flip(words) for c, words in values.items()}) for kind, (names, values) in tables.items()}


def rows(table: str, owner: str, tables: dict, kinds: dict, events: dict) -> None:
    """Đổi tên trong body và loại dòng. Khóa của sự kiện có chữ loại sự kiện ở giữa nên cũng đổi, để gửi lại không thành dòng mới."""
    t = sa.table(table, sa.column(owner), sa.column("kind"), sa.column("key"), sa.column("body", sa.JSON))
    db = op.get_bind()
    change = sa.update(t).where(t.c[owner] == sa.bindparam("o"), t.c.kind == sa.bindparam("k"), t.c.key == sa.bindparam("was")).values(
        kind=sa.bindparam("new_kind"), key=sa.bindparam("new_key"), body=sa.bindparam("new_body", type_=sa.JSON))
    done = []
    for o, kind, key, body in db.execute(sa.select(t)).all():
        names, values = tables[kind]
        parts = key.split("|")
        if kind in ("su_kien", "events"):
            parts[1] = events[parts[1]]
        done.append({"o": o, "k": kind, "was": key, "new_kind": kinds.get(kind, kind), "new_key": "|".join(parts),
                     "new_body": {names.get(c, c): values.get(c, {}).get(v, v) for c, v in body.items()}})
    if done:
        db.execute(change, done)


def words(table: str, column: str, names: dict) -> None:
    t = sa.table(table, sa.column(column))
    for old, new in names.items():
        op.execute(sa.update(t).where(t.c[column] == old).values({column: new}))


def results(names: dict) -> None:
    """Kết quả từng lượt ghi thời gian theo hạng ghế, tên hạng là khóa của summary["classes"]."""
    t = sa.table("runs", sa.column("id"), sa.column("summary", sa.JSON))
    db = op.get_bind()
    for key in db.scalars(sa.select(t.c.id).where(sa.cast(t.c.summary, sa.Text).like('%"classes"%'))).all():
        found = db.scalar(sa.select(t.c.summary).where(t.c.id == key))
        if found.get("classes") and set(found["classes"]) & names.keys():
            found["classes"] = {names.get(c, c): v for c, v in found["classes"].items()}
            db.execute(sa.update(t).where(t.c.id == key).values(summary=found))


def move(tables_intake: dict, tables_feed: dict, kinds: dict, events: dict, classes: dict, size: tuple[int, int]) -> None:
    allowed = {
        ("intake_row", "ck_intake_kind", "kind"): kinds.values(),
        ("ticket_event", "ck_event_kind", "kind"): events.values(),
        ("area", "ck_area_class", "seat_class"): ["vip", *classes.values()],
    }
    for table, check, _ in allowed:
        with op.batch_alter_table(table) as t:
            t.drop_constraint(check, type_="check")
            if table == "ticket_event" and size[1] > size[0]:
                t.alter_column("kind", existing_type=sa.String(size[0]), type_=sa.String(size[1]), existing_nullable=False)
    rows("intake_row", "intake_id", tables_intake, kinds, events)
    rows("feed_row", "feed_id", tables_feed, {}, events)
    words("ticket_event", "kind", events)
    words("area", "seat_class", classes)
    results(classes)
    for (table, check, column), names in allowed.items():
        with op.batch_alter_table(table) as t:
            if table == "ticket_event" and size[1] < size[0]:
                t.alter_column("kind", existing_type=sa.String(size[0]), type_=sa.String(size[1]), existing_nullable=False)
            t.create_check_constraint(check, f"{column} IN ({', '.join(repr(n) for n in names)})")


def upgrade():
    move(INTAKE, FEED, KINDS, EVENTS, CLASSES, (10, 12))


def downgrade():
    move(back(INTAKE, KINDS), back(FEED, {}), flip(KINDS), flip(EVENTS), flip(CLASSES), (12, 10))
