"""Mở kết nối tới lakehouse. 8181 là danh sách bảng, 8333 là kho file."""
import json
from pathlib import Path
from pyiceberg.catalog import load_catalog


def mo_kho():
    config = json.loads((Path(__file__).parent / "s3config.json").read_text(encoding="utf-8"))
    khoa = config["identities"][0]["credentials"][0]
    ma, mat = khoa["accessKey"], khoa["secretKey"]
    kho = load_catalog("kho", type="rest", uri="http://localhost:8181", warehouse="s3://evac",
        credential=f"{ma}:{mat}",
        **{"s3.endpoint": "http://localhost:8333", "s3.access-key-id": ma,
           "s3.secret-access-key": mat, "s3.region": "us-east-1"})
    kho.create_namespace_if_not_exists("evac")
    return kho