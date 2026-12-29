from logic.engine import Database, Search
from logic.parser import parse_program, parse_query

PROGRAM = """
p a :- .
q a :- .
q b :- .
even z :- .
even (s N) :- not (even N).
maybe X :- not (q X).
"""


def run(query, **options):
    found = Search(Database(parse_program(PROGRAM)), parse_query(query), **options)
    return list(found), found


def test_success_and_failure():
    assert run("not (p b).")[0] == [{}]
    answers, found = run("not (p a).")
    assert answers == [] and not found.stuck


def test_waits_until_ground():
    answers, _ = run("not (p X), q X.", strategy="prolog")
    assert [str(a["X"].name) for a in answers] == ["b"]


def test_stuck_is_not_no():
    answers, found = run("not (p X).")
    assert answers == [] and found.stuck


def test_stuck_inside_a_negation_is_stuck_outside():
    program = "inner X :- not (p Y).\np a :- ."
    found = Search(Database(parse_program(program)), parse_query("not (inner a)."))
    assert list(found) == [] and found.stuck


def test_deeply_nested_negation():
    assert run("even 2000.")[0] == [{}]
    assert run("even 2001.")[0] == []
