"""The conditions under which the paper lets equal relations replace each other."""

import pytest
from definitional import problems
from test_programs import PROGRAMS

from logic.engine import Database
from logic.loader import load, standard_clauses
from logic.parser import parse_program


def test_the_prelude_is_definitional():
    assert problems(load()) == []


@pytest.mark.parametrize("path", sorted(PROGRAMS.glob("*/*.clp")), ids=lambda path: path.stem)
def test_the_programs_are_definitional(path):
    assert problems(load([path])) == []


@pytest.mark.parametrize(
    "clause, expected",
    [
        ("kind (R . S) = composite", "kind: a relation in the head is not a variable"),
        ("some A if Q A", "some: relation Q is only in the body"),
        ("both R R if R 1", "both: relation R is twice in the head"),
        ("look F if F F", "look: no type"),
        ("odd 1\nodd 1 2", "odd: no type"),
        # `same` compares its arguments, so they may not be relations
        ("same X X\nuse == same succ succ", "use: same is used at a relation type"),
        (
            "same X X\nvia X Y == same X Y\nuse == via succ succ",
            "use: via is used at a relation type",
        ),
        ("twice X X == X", "twice: a relation is needed where only data may be"),
        # both sides of a definition must become goals
        ("f == 1", "f: a definition gives data"),
        ("f == g\ng == (1,2)", "f: a definition gives data"),
        ("first A B == A\nuse 1 if leq (first 1 2) 1", "use: first is used as data"),
        ("first A B == A\nvia A == first A 1\nuse == via 1", "use: via is used as data"),
    ],
)
def test_other_clauses_are_not(clause, expected):
    database = Database(standard_clauses() + parse_program(clause))
    assert expected in problems(database)


def test_a_relation_that_is_only_passed_on_may_have_any_type():
    # so (R || S) may join two relations, or two that take a relation
    program = "first A B == A\nuse == first succ succ\nother == first map map"
    assert problems(Database(standard_clauses() + parse_program(program))) == []
