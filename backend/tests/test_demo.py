"""Trận giả lập soạn cho buổi demo phải đi qua đúng cổng nhận dữ liệu thật."""
from random import Random

from scripts.demo import code_of, pick, rows

from .test_api import client, engineer  # noqa: F401
from .test_intake import match, send, stands, state  # noqa: F401


def test_demo_match_can_be_settled(client, stands, match):  # noqa: F811
    plan = client.get(f"intakes/{match['id']}/seat-map", headers={"X-API-Key": match["write_key"]}).json()
    area, shut = pick(plan, None, None)
    assert shut in {d["exit_id"] for d in plan["exits"] if d["area"] == area} and {code_of(s, plan) for s in plan["seats"]} == {d["area"] for d in plan["exits"]}
    made = rows(plan, match["match_date"], 0.9, Random(1))
    for path, lines in made.items():
        send(client, match, path, lines)
    got = state(client, match)
    assert not got["must_fix"] and got["tickets"] == len(made["tickets"]) and got["entered_without_ticket"] == 0
    settled = client.post(f"intakes/{match['id']}/headcounts", json={"name": "Trận giả lập"}).json()
    assert not settled["empty_areas"] and all(h["chosen"] == "camera" for h in settled["headcounts"])
