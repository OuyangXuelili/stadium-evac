import numpy as np

from evac.incidents.rerouting import choose_doors

DOORS = {"1": (0, -5), "2": (10, -5)}


def choose(agents):
    return choose_doors(agents, DOORS, 1.2, 1.2, lambda p: p[1] <= 0, np.random.default_rng(1))


def test_no_queue_means_no_switch():
    assert choose({1: ((2, -2), "1"), 2: ((8, -2), "2")}) == {}


def test_long_queue_is_shared_without_flip_flopping():
    crowd = {i: ((1 + 0.3 * (i % 10), -4 + 0.3 * (i // 10)), "1") for i in range(80)}
    moved = choose(crowd)
    assert set(moved.values()) == {"2"}
    # hang dai nhat phai ngan di it nhat mot phan ba, khong phai ca dam cung doi
    assert max(len(moved), 80 - len(moved)) <= 80 * 2 / 3
    # dung yen tai cho va xet lai vai lan: phai on dinh, hai hang gan bang nhau
    for _ in range(4):
        moved = choose(crowd)
        crowd = {i: (pos, moved.get(i, door)) for i, (pos, door) in crowd.items()}
    assert choose(crowd) == {}
    assert 30 <= sum(door == "1" for _, door in crowd.values()) <= 50


def test_people_still_in_seats_do_not_switch():
    crowd = {i: ((1, 1 + 0.1 * i), "1") for i in range(80)}
    assert choose(crowd) == {}
