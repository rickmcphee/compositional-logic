"""A search explores each query once, up to the names of its variables."""

import pytest

from logic.parser import parse_query
from logic.repeats import Keys


def lst(n, end="nil"):
    return "(" + "a:" * n + end + ")"


def key(keys, text):
    return keys.key(parse_query(text))


@pytest.mark.parametrize(
    "one, other, same",
    [
        ("p X Y", "p A B", True),
        ("p X Y", "p X X", False),
        ("p X Y", "p Y X", True),
        ("p X, q X", "p X, q Y", False),
        ("p [1,2]", "p [1,2]", True),  # parsed twice, so different objects
        ("p [1,2]", "p [1,3]", False),
        ("p (f X) a", "p f (X a)", False),
        ("p X, q a", "q a, p X", False),  # the order of goals counts
    ],
)
def test_keys_are_equal_up_to_renaming(one, other, same):
    keys = Keys()
    assert (key(keys, one) == key(keys, other)) is same


def test_a_key_does_not_grow_with_ground_data():
    keys = Keys()
    short, long = (key(keys, f"p X {lst(n)}") for n in (1, 5000))
    assert len(short) == len(long)


def test_deep_terms_do_not_recurse():
    keys = Keys()
    for end in ("nil", "X"):
        assert key(keys, f"p {lst(50_000, end)}") == key(keys, f"p {lst(50_000, end)}")
