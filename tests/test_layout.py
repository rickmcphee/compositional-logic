import pytest

from logic.parser import ParseError, parse_program, parse_query
from logic.printer import show


def shape(clause):
    """A clause as data that ``==`` can compare."""
    return show(clause.head), [show(goal) for goal in clause.body], clause.definition


def read(text):
    return [shape(clause) for clause in parse_program(text)]


def test_final_dot_is_optional():
    assert read("p a\nq X :- p X\nf = g") == read("p a.\nq X :- p X.\nf = g.")


def test_fact_forms():
    assert read("p a") == read("p a.") == read("p a :- .")


@pytest.mark.parametrize(
    "written, plain",
    [
        ("p X :-\n  q X,\n  r X", "p X :- q X, r X."),
        ("p X :- q X,\n  r X", "p X :- q X, r X."),
        ("p X\n  :- q X\n  , r X", "p X :- q X, r X."),
        ("f =\n  g", "f = g."),
        ("f\n  = g", "f = g."),
        ("p a:\n  nil", "p a:nil."),
        ("f = g $h\n  i", "f = g $h i."),
        ("f = g ||\n  h", "f = g || h."),
        ("f = g\n  . h", "f = g . h."),
        ("f = g\n  | h", "f = g | h."),
        ("f = g &\n  h", "f = g & h."),
        ("p (f\n a\n  , b\n )", "p (f a, b)."),
        ("p [a\n  ,b\n c]", "p [a, b c]."),
        ("% one\np X :- % two\n\n% three\n  q X\n\nr a", "p X :- q X.\nr a."),
        ("p X :-\n\tq X", "p X :- q X."),
        ("p X :-\r\n  q X\r\nr a\r\n", "p X :- q X.\nr a."),
        ("p X :- q X\n  .\nr a", "p X :- q X.\nr a."),
    ],
)
def test_continuations(written, plain):
    assert read(written) == read(plain)


def test_a_dot_closes_a_section():
    assert read("f = g $h.\ni a") == read("f = g $h.\ni a.")


def test_quoted_dot_and_percent():
    clauses = read("p '.'\nq '%'")
    assert clauses == read("p '.'.\nq '%'.")
    assert len(clauses) == 2


@pytest.mark.parametrize(
    "text, line, message",
    [
        ("  p a", 1, "nothing to continue"),
        ("p a.\n  q b", 2, "nothing to continue"),
        ("p a\n  q b", 2, "only be broken"),
        ("f = g .\n  h", 2, "nothing to continue"),
        ("p X :-\nq X", 1, "must be indented"),
        ("p X :-", 1, "must be indented"),
        ("f = g $h\ni a", 1, r"after '\$h'"),
        ("p X :- q $r\ns a", 1, r"after '\$r'"),
        ("f = g $h", 1, r"after '\$h'"),
        ("p (a\nq b", 1, "ends too soon"),
        ("p X :- q X,\nr X", 1, "ends too soon"),
    ],
)
def test_layout_errors(text, line, message):
    with pytest.raises(ParseError, match=message) as error:
        parse_program(text)
    assert error.value.line == line


def test_queries_ignore_layout():
    goals = [show(goal) for goal in parse_query("p X,\nq X")]
    assert goals == ["p X", "q X"]
    assert len(parse_query("  ?- p\nX,\nq X")) == 2
