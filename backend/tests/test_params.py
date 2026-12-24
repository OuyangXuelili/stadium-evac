import copy

import pytest

from evac.params import FOLDER, ParamError, load, parse, raw


@pytest.mark.parametrize("name", [p.stem for p in FOLDER.glob("*.json")])
def test_every_number_has_a_source(name):
    assert load(name)["nhom"]


def test_missing_source_and_wrong_shares_are_refused():
    broken = copy.deepcopy(raw("khan_dai"))
    broken["phan_ung"]["nguon"] = " "
    with pytest.raises(ParamError, match="phan_ung: chưa ghi nguồn"):
        parse(broken, "khan_dai")
    broken = copy.deepcopy(raw("khan_dai"))
    broken["nhom"]["adult"]["ty_le"]["gia_tri"] = 0.6
    with pytest.raises(ParamError, match="107%"):
        parse(broken, "khan_dai")
    broken = copy.deepcopy(raw("khan_dai"))
    broken["moc"] = 480
    with pytest.raises(ParamError, match="moc"):
        parse(broken, "khan_dai")


def test_stand_time_limit_is_480_seconds():
    assert load("khan_dai")["moc"] == 480
