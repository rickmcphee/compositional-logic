"""Termination of goals that pass predicates, proved through their instances."""

from pathlib import Path

import pytest
from analysis_support import callable_, load_text

from logic.parser import parse_query

PROGRAMS = Path(__file__).parents[1] / "programs"
QSORT = (PROGRAMS / "sorting" / "sorting.clp").read_text(encoding="utf-8")

PROVED = [
    ("", "geq 3 N."),
    ("", "map succ [1,2] Y."),
    ("", "map succ X [1,2]."),
    ("", "foldr add 0 [1,2,3] N."),
    ("", "filter (leq 2) [1,2,3] Y."),
    (QSORT, "qsort [3,1,2] Y."),
]


@pytest.mark.parametrize("program, goal", PROVED)
def test_proved(program, goal):
    assert callable_(program, goal)


@pytest.mark.parametrize(
    "program, goal",
    [
        ("", "map R [1] Y."),
        ("", "map succ X Y."),
        ("kin a b", "star kin a X."),
        ("p R X :- p (R . R) X\np R X :- R X", "p succ a."),
        ("q succ\np X :- q R, R X, nothing Z", "p a."),
        ("p R X :- p (conv R) X\np R X :- p (star R) X\np R X :- R X", "p succ a."),
    ],
)
def test_not_proved(program, goal):
    assert not callable_(program, goal)


def test_too_many_instances_is_remembered():
    database = load_text("p R X :- p (conv R) X\np R X :- p (star R) X\np R X :- R X", prelude=True)
    calls, goal = database.call_set(), parse_query("p succ a.")[0]
    assert not calls.is_callable(goal) and not calls.is_callable(goal)
    assert len(calls.too_many) == 1


def test_each_predicate_argument_is_proved_on_its_own():
    program = "spin A B :- spin A B"
    assert callable_(program, "map succ [1] Y.")
    assert not callable_(program, "map spin [1] Y.")
