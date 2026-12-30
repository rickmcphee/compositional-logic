from itertools import product

import pytest
from analysis_support import APPEND, PERM, REVERSE, SUBLIST, F, T, proven

ALL2 = {(a, b) for a in (T, F) for b in (T, F)}


def test_append():
    assert proven(APPEND, ("append", 3)) == {p for p in product((T, F), repeat=3) if p[0] or p[2]}


def test_reverse_is_proved_forwards_only():  # thesis, section 6.1
    assert proven(REVERSE, ("reverse", 2)) == {(T, F), (T, T)}


def test_sublist():  # thesis, section 5.6.6
    assert proven(SUBLIST, ("sublist", 2)) == {(F, T), (T, T)}


def test_perm():  # thesis, section 6.3
    assert proven(PERM, ("perm", 2)) == {(T, F), (T, T)}


def test_mutual_recursion():
    program = "even z\neven (s N) if odd N\nodd (s N) if even N"
    assert proven(program, ("even", 1)) == {(T,)}


@pytest.mark.parametrize(
    "program",
    [
        "p X if p X",
        "p z\np X if p (s X)",
        "p X if q X\nq X if p X",
        "p X if not (p X)",
        "p X if not (e Y)\ne a",
    ],
)
def test_loops_and_floundering_are_not_proved(program):
    assert proven(program, ("p", 1)) == set()


def test_left_recursion_is_not_proved():
    program = "edge a b\npath X Y if path X Z, edge Z Y\npath X Y if edge X Y"
    assert proven(program, ("path", 2)) == set()
    assert proven(program, ("edge", 2)) == ALL2


def test_recursion_through_negation_can_descend():
    assert proven("p z\np (s X) if not (p X)", ("p", 1)) == {(T,)}


def test_an_unbound_predicate_is_not_proved():
    program = "map R nil nil\nmap R (A:X) (B:Y) if R A B, map R X Y"
    assert proven(program, ("map", 3)) == set()


def test_undefined_predicate_terminates():
    assert proven("p X if nothing X", ("p", 1)) == {(T,), (F,)}
