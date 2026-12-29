import pytest

from logic.parser import ParseError, parse_program, parse_query
from logic.printer import show
from logic.terms import Const, Var, app, equal


def one(text):
    [goal] = parse_query(text)
    return goal


def test_application_is_curried():
    assert equal(one("f a X."), app(Const("f"), Const("a"), Var("X")))


def test_infix_operator():
    assert equal(one("(R $comp S) A C."), one("comp R S A C."))


def test_cons_binds_tighter_than_application():
    assert equal(one("p A:B:nil."), one("p (cons A (cons B nil))."))


def test_pairs_numbers_strings_chars():
    assert equal(one("p (A,B)."), one("p (pair A B)."))
    assert equal(one("p 2."), one("p (s (s z))."))
    assert equal(one('p "ab".'), one("p ('a':'b':nil)."))


@pytest.mark.parametrize("prompt", ["", "# :- ", "?- "])
def test_query_prefixes(prompt):
    assert len(parse_query(prompt + "f X, g X.")) == 2


def test_clauses():
    fact, rule = parse_program("p a :- . % comment\nq X :- p X, p X.")
    assert fact.body == ()
    assert len(rule.body) == 2


@pytest.mark.parametrize(
    "text, line",
    [("p a :- .\nq (b :- .", 2), ("p a :- .\n\n&", 3), ("p a.", 1), ("X a :- .", 1)],
)
def test_errors_name_the_line(text, line):
    with pytest.raises(ParseError) as error:
        parse_program(text)
    assert error.value.line == line


@pytest.mark.parametrize(
    "text",
    ["1:2:nil", "f (g X) (a:nil)", "(1:nil):(2:nil):nil", "pair (s X) 0"],
)
def test_printing_round_trips(text):
    term = one(f"p ({text}).").arg
    printed = show(term).replace("(1+X)", "(s X)")
    assert equal(one(f"p ({printed}).").arg, term)


def test_printing_style():
    assert show(one("p (1:2:nil).").arg) == "1:2:nil"
    assert show(one("p (s (s X)).").arg) == "(2+X)"


def test_very_long_and_deep_input():
    assert len(show(one("p 100000.").arg)) == 6
    text = "p " + "(f " * 50_000 + "a" + ")" * 50_000 + "."
    assert show(one(text).arg).endswith("a" + ")" * 49_999)


def test_partially_applied_operator():
    assert equal(one("(R $beside) S A B."), one("beside R S A B."))
