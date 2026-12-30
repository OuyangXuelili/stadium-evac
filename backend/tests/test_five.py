"""Nam kich ban chon loc: tao du, chay lai khong trung, bien doi chi dung toi kich ban lien quan, doi sai thi bao ly do."""
from contextlib import contextmanager
from types import SimpleNamespace

import pytest
from sqlalchemy import select

from db import User, session
from scripts.five import FIRST, Change, prepare, rows_of
from scripts.library import order
from workflow import Workflow

from .test_api import client  # noqa: F401
from .test_situation import AREAS, add_version
from .test_tunnels import tunnel_spec
from .test_wheelchair import bay_spec


@contextmanager
def desk():
    """Lam trong mot phien roi bo het, de hang doi cua cac bai khac khong chay theo."""
    with session() as s:
        user = s.scalar(select(User).where(User.email == "engineer@example.org"))
        yield Workflow(s, SimpleNamespace(organization_id="initial", user_id=user.id, role="engineer"))
        s.rollback()


@pytest.fixture
def halls(client):  # noqa: F811
    add_version(tunnel_spec(), AREAS)


@pytest.fixture
def bays(client):  # noqa: F811
    add_version(bay_spec())


def table(w, **change):
    return {n: (x, ways, why) for n, _, x, ways, why in prepare(w, Change(**change))}


def test_made_once_and_ordered_once(halls):
    with desk() as w:
        first, again = table(w), table(w)
        assert {n: x and x.id for n, (x, *_) in first.items()} == {n: x and x.id for n, (x, *_) in again.items()}
        assert [n for n, (x, _, why) in first.items() if not x and why] == [3]  # mat bang nay chua co khoang xe lan
        assert first[2][0].blocked and first[4][0].incident["aisle"] == 2 and first[5][0].incident["kind"] == "fire"
        assert len({x.people for x, *_ in first.values() if x}) == 1  # chi khac kich ban 1 mot dieu
        x, ways, _ = first[5]
        assert [o and o["order"] for _, o in ways] == [None, FIRST, [["vip"]]]
        assert [order(w, x, m, 1, o) for _ in range(2) for m, o in ways] == [1, 1, 1, 0, 0, 0]


def test_change_leaves_the_others_alone(halls):
    with desk() as w:
        base = table(w)
        moved = table(w, aisle=3, rows=(1, 2), at=120)
        assert [n for n in base if base[n][0] and moved[n][0].id != base[n][0].id] == [4, 5]
        assert moved[4][0].incident == {"aisle": 3, "row_from": 1, "row_to": 2, "at": 120}
        shut = table(w, blocked=("1", "3"))
        assert shut[2][0].blocked == ["1", "3"] and shut[4][0].id == base[4][0].id
        fewer = table(w, level=50)
        assert all(fewer[n][0].people == base[n][0].people // 2 for n in base if base[n][0])


@pytest.mark.parametrize("change,broken", [
    ({"aisle": 9}, [4, 5]), ({"aisle": 0}, [4, 5]), ({"rows": (3, 99)}, [4, 5]), ({"rows": (3, 1)}, [4, 5]), ({"at": 0}, [4, 5]),
    ({"blocked": ("9",)}, [2]), ({"blocked": ("1", "2", "3")}, [2])])
def test_wrong_change_says_why(halls, change, broken):
    with desk() as w:
        assert [n for n, (x, _, why) in table(w, **change).items() if not x and why and n != 3] == broken


def test_only_the_third_has_wheelchairs(bays):
    with desk() as w:
        found = table(w)
        chairs = {n: w.engine_input(x.id).chairs for n, (x, *_) in found.items() if x}
        assert chairs == {n: 4 * (n == 3) for n in chairs} and 3 in chairs
        seats = {n: len(w.engine_input(x.id).audience) for n, (x, *_) in found.items() if x}
        assert len(set(seats.values())) == 1  # nguoi ngoi tren ghe nhu nhau
        assert table(w, blocked=("1",))[3][0].blocked == ["1"]


def test_rows_as_typed():
    assert rows_of("5-7") == (5, 7) and rows_of("4") == (4, 4)
