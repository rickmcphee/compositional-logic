import pytest

from logic.engine import Database, LimitExceeded, Search
from logic.parser import parse_program, parse_query
from logic.printer import show

APPEND = """
append nil Y Y :- .
append (A:X) Y (A:Z) :- append X Y Z.
"""


def search(program, query, **options):
    return Search(Database(parse_program(program)), parse_query(query), **options)


def answers(found):
    return [{name: show(value) for name, value in answer.items()} for answer in found]


@pytest.mark.parametrize("strategy", ["prolog", "fair"])
@pytest.mark.parametrize("order", ["depth", "breadth"])
def test_append_both_ways(strategy, order):
    options = {"strategy": strategy, "order": order}
    assert answers(search(APPEND, "append (1:nil) (2:nil) Z.", **options)) == [{"Z": "1:2:nil"}]
    splits = answers(search(APPEND, "append X Y (1:2:nil).", **options))
    assert {(a["X"], a["Y"]) for a in splits} == {
        ("nil", "1:2:nil"),
        ("1:nil", "2:nil"),
        ("1:2:nil", "nil"),
    }


def test_counts_every_clause_tried():
    found = search(APPEND, "append (1:nil) nil Z.")
    list(found)
    assert found.resolutions == 4


def test_fair_terminates_where_prolog_loops():
    program = "loop X :- loop X.\nfail a :- .\n"
    with pytest.raises(LimitExceeded):
        list(search(program, "loop X, fail b.", strategy="prolog", limit=1000))
    assert list(search(program, "loop X, fail b.", strategy="fair", limit=1000)) == []


def test_breadth_first_finds_what_depth_first_misses():
    program = "n X :- n (s X).\nn z :- ."
    with pytest.raises(LimitExceeded):
        next(iter(search(program, "n z.", order="depth", limit=1000)))
    assert next(iter(search(program, "n z.", order="breadth", limit=1000))) == {}


def test_higher_order_call():
    program = (
        APPEND + "map R nil nil :- .\nmap R (A:X) (B:Y) :- R A B, map R X Y.\nsucc N (s N) :- ."
    )
    assert answers(search(program, "map succ (1:2:nil) Y.")) == [{"Y": "2:3:nil"}]


def test_unbound_predicate_waits_then_is_stuck():
    program = "is p :- .\np a :- ."
    assert answers(search(program, "X a, is X.", strategy="prolog")) == [{"X": "p"}]
    found = search(program, "X a.")
    assert list(found) == [] and found.stuck


def test_undefined_predicate_fails():
    found = search(APPEND, "nothing X.")
    assert list(found) == [] and not found.stuck


def test_long_list_does_not_recurse():
    program = "len nil z :- .\nlen (A:X) (s N) :- len X N."
    query = "len (" + "a:" * 3000 + "nil) N."
    assert answers(search(program, query)) == [{"N": "3000"}]
