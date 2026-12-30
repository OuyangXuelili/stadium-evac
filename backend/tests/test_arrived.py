"""Kỹ sư xem dữ liệu đã tới bằng tài khoản, trước khi chốt số người."""
from .test_api import client, engineer, login  # noqa: F401
from .test_intake import GOOD, match, send, stands, state  # noqa: F401


def test_engineer_sees_what_has_arrived_without_a_key(client, stands, match):  # noqa: F811
    home, path = {"headers": {"x-stand": stands["A"]}}, f"intakes/{match['id']}/arrived"
    empty = client.get(path, **home).json()
    assert empty["tickets"] == empty["events"] == empty["camera"] == 0 and {a["area"] for a in empty["by_area"]} == {"A", "VIP", "B"}
    send(client, match, "tickets", [GOOD])
    send(client, match, "events", [{"ticket_id": "V1", "event_type": "ticket_scan", "occurred_at": "2026-12-24T19:05:30+07:00"}])
    seen = client.get(path, **home).json()
    assert seen == state(client, match) and seen["tickets"] == 1 and next(a for a in seen["by_area"] if a["area"] == "A")["entered"] == 1


def test_others_cannot(client, stands, match):  # noqa: F811
    login(client, "viewer")
    assert client.get(f"intakes/{match['id']}/arrived", headers={"x-stand": stands["A"]}).status_code == 403
