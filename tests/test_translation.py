"""Programs mean the same as their translation to clauses over one predicate."""

import pytest
from analysis_support import load_text
from translation import EXTRA, TargetSearch, TooManyArguments, holds, outcome, translate

from logic.engine import Database, Search
from logic.parser import parse_program, parse_query
from logic.printer import show


def translated(program):
    """The clauses of the translation of ``program``."""
    database = translate(Database(parse_program(program)))
    return [clause for entries in database.predicates.values() for clause, _ in entries]


def test_a_rule_becomes_one_clause():
    [clause] = translated("p X if q X, not (r X)")
    assert show(clause.head) == "holds (p X)"
    assert [show(goal) for goal in clause.body] == ["holds (q X)", "not (holds (r X))"]


def test_a_definition_becomes_a_clause_for_each_number_of_extra_arguments():
    found = translated("f A == g")
    assert len(found) == EXTRA + 1
    assert not any(clause.definition for clause in found)


def test_deep_negation_does_not_recurse():
    goal = "not (" * 5000 + "p" + ")" * 5000
    inside = holds(parse_query(goal)[0])
    for _ in range(5000):
        inside = inside.arg
    assert show(inside) == "holds p"


@pytest.mark.parametrize(
    "program, query, expected",
    [
        pytest.param("twice R == R . R", "twice succ 1 = N", ([{"N": "3"}], "no"), id="twice"),
        pytest.param("call R == R", "call succ 1 = N", ([{"N": "2"}], "no"), id="body-is-argument"),
        pytest.param("", "R 1 = 2", ([], "stuck"), id="unbound-predicate"),
        pytest.param("", "neg id X Y", ([], "stuck"), id="unbound-negation"),
        pytest.param("p a\nq X if not (not (p X))", "q a", ([{}], "no"), id="double-negation"),
    ],
)
def test_both_programs_answer_alike(program, query, expected):
    database, goals = load_text(program, prelude=True), parse_query(query)
    assert outcome(Search(database, goals, "fair", "breadth", limit=1000)) == expected
    assert outcome(TargetSearch(database, goals, limit=100_000)) == expected


@pytest.mark.parametrize("extra, fits", [(EXTRA, True), (EXTRA + 1, False)])
def test_more_extra_arguments_than_there_are_clauses_for_is_an_error(extra, fits):
    arguments = " a" * extra
    database = load_text(f"f == g\ng{arguments}", prelude=False)
    search = TargetSearch(database, parse_query(f"f{arguments}"))
    if fits:
        assert outcome(search) == ([{}], "no")
    else:
        with pytest.raises(TooManyArguments):
            outcome(search)
