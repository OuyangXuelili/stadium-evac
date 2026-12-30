"""Mở kết nối tới lakehouse và đọc ghi các bảng. 8181 là danh sách bảng, 8333 là kho file.

Tên bảng, cột và kiểu dữ liệu theo mục 7 tài liệu đầu vào của engine, bản 29/12/2026."""
import json
import os
from pathlib import Path

import pyarrow as pa
from pyiceberg.catalog import load_catalog
from pyiceberg.expressions import And, EqualTo, GreaterThanOrEqual, LessThan

MATCHES = {"M01": "2026-12-31"}  # match_id: ngày diễn ra, phải trùng ngày lúc mở đợt nhận bên engine
MATCH_ID = os.environ.get("EVAC_MATCH", "M01")  # trận đang làm
MATCH_DAY = MATCHES[MATCH_ID]
# Bảng customers không có match_id nên mỗi trận dùng một dải mã khách riêng: M01 từ 100001, M02 từ 200001
FIRST_CUSTOMER = (list(MATCHES).index(MATCH_ID) + 1) * 100_000

INT, LONG, TEXT, TIME = pa.int32(), pa.int64(), pa.string(), pa.timestamp("us", tz="UTC")
TABLES = {
    "matches": {"match_id": TEXT, "match_date": pa.date32()},
    "areas": {"area_id": INT, "name": TEXT, "seat_class": TEXT},
    "seats": {"seat_id": INT, "area_id": INT, "seat_class": TEXT, "block": INT, "row": INT, "seat_number": INT},
    "customers": {"customer_id": INT, "support": TEXT},
    "tickets": {"match_id": TEXT, "ticket_id": TEXT, "seat_id": INT, "customer_id": INT, "age_group": TEXT, "seat_class": TEXT,
                "companion_ticket_id": TEXT, "status": TEXT, "updated_at": TIME},
    "events": {"match_id": TEXT, "event_id": LONG, "ticket_id": TEXT, "event_type": TEXT, "occurred_at": TIME, "location": TEXT},
    "camera": {"match_id": TEXT, "exit_id": TEXT, "start_time": TIME, "end_time": TIME, "count_in": INT, "count_out": INT, "updated_at": TIME},
}
SPLIT_BY_MATCH = ("tickets", "events", "camera")  # chia file theo match_id


def open_store():
    config = json.loads((Path(__file__).parent / "s3config.json").read_text(encoding="utf-8"))
    creds = config["identities"][0]["credentials"][0]
    key, secret = creds["accessKey"], creds["secretKey"]
    store = load_catalog("store", type="rest", uri="http://localhost:8181", warehouse="s3://evac",
        credential=f"{key}:{secret}",
        **{"s3.endpoint": "http://localhost:8333", "s3.access-key-id": key,
           "s3.secret-access-key": secret, "s3.region": "us-east-1"})
    store.create_namespace_if_not_exists("evac")
    return store


def this_match(table):
    """Điều kiện chọn các dòng của trận đang làm. Bảng areas và seats dùng chung mọi trận nên không có điều kiện."""
    if "match_id" in TABLES[table]:
        return EqualTo("match_id", MATCH_ID)
    if table == "customers":
        return And(GreaterThanOrEqual("customer_id", FIRST_CUSTOMER), LessThan("customer_id", FIRST_CUSTOMER + 100_000))
    return None


def read(store, table):
    """Đọc các dòng của trận đang làm thành danh sách."""
    chosen = this_match(table)
    found = store.load_table(f"evac.{table}")
    return (found.scan(row_filter=chosen) if chosen else found.scan()).to_arrow().to_pylist()


def write(store, table, rows):
    """Ghi đè phần của trận đang làm, giữ nguyên các trận khác. Trả về số dòng đọc lại được từ kho."""
    data = pa.Table.from_pylist(rows, schema=pa.schema(TABLES[table].items()))
    name = f"evac.{table}"
    if not store.table_exists(name):
        made = store.create_table(name, schema=data.schema)
        if table in SPLIT_BY_MATCH:
            with made.update_spec() as spec:
                spec.add_identity("match_id")
    found, chosen = store.load_table(name), this_match(table)
    found.overwrite(data, overwrite_filter=chosen) if chosen else found.overwrite(data)
    return len(read(store, table))
