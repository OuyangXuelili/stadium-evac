"""Mặt bằng ca chia nhóm tuổi và ca đóng cánh cửa, dùng để so với thí nghiệm HERMES."""
from collections import Counter

import pytest

from evac.layout.place import check
from scripts.validate_doors import AGES, DOORS, ages, place_of


@pytest.mark.parametrize("case", DOORS)
def test_door_cases_have_300_people_who_can_leave(case):
    place = place_of(case, 1)
    check(place)
    lower, shut, _ = DOORS[case]
    assert len(place.nguoi) == 300 and any(p.khu == "duoi" for p in place.nguoi) == lower
    xs = [x for x, _ in place.dich["1"].vung]
    assert max(xs) - min(xs) == pytest.approx(1.2 if shut else 2.4)


def test_age_groups_of_300_people():
    """Tỷ lệ của Chin và cộng sự, trang 12, quy ra 300 người."""
    stand, people = ages(1)
    assert len(stand.seats) == 300 and Counter(p.group for p in people) == AGES
    assert all(people[p.mate].group == "adult" for p in people if p.group == "child")
