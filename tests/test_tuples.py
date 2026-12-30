"""The analysis sees the parts of a tuple as well as the whole."""

import pytest
from analysis_support import callable_, load_text

PROVED = [
    ("", "add (2,N) K."),
    ("", "append ([1],Y) Z."),
    ("", "reverse [1,2,3] Y."),
    # select gets A and Z, so it can be seen that it gives back Y
    ("", "permute [1,2,3] Y."),
]


@pytest.mark.parametrize("program, goal", PROVED)
def test_proved_from_part_of_a_tuple(program, goal):
    assert callable_(program, goal)


@pytest.mark.parametrize(
    "goal", ["add (M,N) K.", "add (M,2) K.", "add P K.", "reverse X Y.", "permute X [1,2]."]
)
def test_still_not_proved(goal):
    assert not callable_("", goal)


def test_a_variable_is_not_assumed_to_be_a_tuple():
    # p (s (s z)) calls itself: W is s z, and q W fails only afterwards.
    program = "q (A,B)\np (s W) :- p (s (s z)), q W"
    assert not callable_(program, "p (s z).", prelude=False)


def test_parts_survive_being_passed_through_a_variable():
    program = "dup N (N,N)\nfirst (z,B)\nfirst (s A,B) :- first (A,B)\nrun N :- dup N P, first P"
    assert callable_(program, "run 3.", prelude=False)


@pytest.mark.parametrize("pairs", [6, 3000])
def test_a_tuple_with_too_many_parts_is_left_whole(pairs):
    nested = "(" + ",".join("a" * (pairs + 3)) + ")"
    program = f"p {nested} b"
    database = load_text(program, prelude=False)
    assert callable_(program, "p X b.", prelude=False)
    assert database.layout(("p", 2)) == (None, None)
