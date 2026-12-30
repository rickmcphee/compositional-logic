from analysis_support import APPEND, analyse

from logic.analysis.constraints import MAX_CONSTRAINTS, size_constraints
from logic.analysis.mapping import Relation


def constraints(text, key):
    return analyse(size_constraints, text, key)


def test_append_constraints():  # thesis, section 5.6.4
    assert constraints(APPEND, ("append", 3)) == {
        frozenset({Relation(1, 2, "=")}),
        frozenset({Relation(2, 1, ">")}),
    }


def test_clause_relating_nothing_is_kept():
    program = "q X X\nq X Y if r X Y\nr A B"
    assert constraints(program, ("q", 2)) == {frozenset({Relation(0, 1, "=")}), frozenset()}


def test_too_many_combinations_give_up():
    body = ", ".join("append A B C" for _ in range(7))
    assert MAX_CONSTRAINTS < 2**7
    assert constraints(APPEND + f"many N N if {body}", ("many", 2)) == {frozenset()}


def test_too_many_arguments_in_a_clause_give_up():
    body = ", ".join("e a a a a" for _ in range(9))
    assert constraints(f"wide N N if {body}\ne a a a a", ("wide", 2)) == {frozenset()}
