from pathlib import Path

import pytest
from lark import Lark

import logic.parser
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


def test_a_fact_needs_no_turnstile():
    [clause] = parse_program("p a.")
    assert equal(clause.head, one("p a."))
    assert clause.body == ()


@pytest.mark.parametrize(
    "text, line",
    [
        ("p a :- .\nq (b :- .", 2),
        ("p a :- .\n\n&", 3),
        ("p a :-", 1),
        ("p a :- .\nq :- p a,.", 2),
        ("X a :- .", 1),
        ("p a :- .\nX a :- q,\n  r.", 2),  # a bad head: the clause's first line
    ],
)
def test_errors_name_the_line(text, line):
    with pytest.raises(ParseError) as error:
        parse_program(text)
    assert error.value.line == line


@pytest.mark.parametrize(
    "text",
    [
        "1:2:nil",
        "f (g X) (a:nil)",
        "(1:nil):(2:nil):nil",
        "pair (s X) 0",
        "[1,[2],(a,b)]",
        "(a,b):X",
    ],
)
def test_printing_round_trips(text):
    term = one(f"p ({text}).").arg
    printed = show(term).replace("(1+X)", "(s X)")
    assert equal(one(f"p ({printed}).").arg, term)


def argument(text):
    return one(f"p ({text}).").arg


@pytest.mark.parametrize(
    "written, printed",
    [
        ("nil", "[]"),
        ("1:2:nil", "[1,2]"),
        ("3:Y", "3:Y"),
        ("1:2:Y", "1:2:Y"),
        ("(f a):nil", "[f a]"),
        ("f (a:X)", "f (a:X)"),
        ("(a:X):Y", "(a:X):Y"),
        ("pair 1 2", "(1,2)"),
        ("pair 1 (pair 2 3)", "(1,2,3)"),
        ("pair (pair 1 2) 3", "((1,2),3)"),
        ("f (pair a b) (c:nil)", "f (a,b) [c]"),
        ("pair a", "pair a"),
        ("cons a", "cons a"),
        ("pair a b c", "pair a b c"),
        ("s (s X)", "(2+X)"),
    ],
)
def test_printing_style(written, printed):
    assert show(argument(written)) == printed


def test_printing_long_and_deep():
    n = 50_000
    a, nil = Const("a"), Const("nil")
    items, nested, tuple_ = nil, nil, a
    for _ in range(n):
        items = app(Const("cons"), a, items)
        nested = app(Const("cons"), nested, nil)
        tuple_ = app(Const("pair"), tuple_, a)
    assert show(items) == "[" + "a," * (n - 1) + "a]"
    assert show(nested) == "[" * (n + 1) + "]" * (n + 1)
    assert show(tuple_) == "(" * n + "a" + ",a)" * n


@pytest.mark.parametrize(
    "written, meaning",
    [
        ("R . S", "comp S R"),
        ("R | S", "cup R S"),
        ("R & S", "cap R S"),
        ("R || S", "par R S"),
        ("~R", "conv R"),
        ("R*", "star R"),
        ("R+", "closure R"),
        ("row ~R", "row (conv R)"),
        ("~R*", "conv (star R)"),
        ("A . B . C", "comp C (comp B A)"),
        ("P | Q | R", "cup (cup P Q) R"),
        ("P || Q || R", "par P (par Q R)"),
        ("snd S . rsh", "comp rsh (snd S)"),
        ("parent . ~parent & d", "cap (comp (conv parent) parent) d"),
        ("f || g . h & i | j", "cup (cap (comp h (par f g)) i) j"),
    ],
)
def test_symbols(written, meaning):
    assert equal(argument(written), argument(meaning))


@pytest.mark.parametrize(
    "written, meaning",
    [
        ("[]", "nil"),
        ("[a,b]", "a:b:nil"),
        ("[f X, R . S]", "(f X):(comp S R):nil"),
        ("[a]:X", "(a:nil):X"),
        ("(a,b,c)", "pair a (pair b c)"),
        ("((a,b),c)", "pair (pair a b) c"),
    ],
)
def test_lists_and_tuples(written, meaning):
    assert equal(argument(written), argument(meaning))


@pytest.mark.parametrize(
    "written, meaning",
    [("P $then Q $using F", "using (then P Q) F"), ("R $f S A", "f R S A")],
)
def test_dollar_rules_are_unchanged(written, meaning):
    assert equal(argument(written), argument(meaning))


def test_definition_clause():
    [clause] = parse_program("f A = g . h.")
    assert clause.definition
    assert equal(clause.head, one("f A."))
    [body] = clause.body
    assert equal(body, one("comp h g."))


@pytest.mark.parametrize(
    "text",
    [
        "f 2+.",
        "f [a,].",
        "f ().",
        "p a. q b.",
        "p X :- q X. r a.",
        "f = g. h = k.",
        "f = a, b.",
        "not a :- b.",
        "X = a.",
    ],
)
def test_bad_syntax(text):
    with pytest.raises(ParseError):
        parse_program(text)


@pytest.mark.parametrize(
    "query, hint",
    [("X = a", "id X Y"), ("parent . parent X Y", "parentheses")],
)
def test_query_hints(query, hint):
    with pytest.raises(ParseError, match=hint):
        parse_query(query)


def test_grammar_has_no_conflicts():
    grammar = Path(logic.parser.__file__).with_name("grammar.lark").read_text(encoding="utf-8")
    Lark(grammar, parser="lalr", strict=True, start=["program", "query"])


def test_very_long_and_deep_input():
    assert len(show(one("p 100000.").arg)) == 6
    text = "p " + "(f " * 50_000 + "a" + ")" * 50_000 + "."
    assert show(one(text).arg).endswith("a" + ")" * 49_999)

    n = 50_000
    a, nil = Const("a"), Const("nil")
    assert argument("(" * n + "a" + ")" * n) == a
    nested, items, tuple_, chain = nil, nil, a, a
    for _ in range(n - 1):
        nested = app(Const("cons"), nested, nil)
        tuple_ = app(Const("pair"), a, tuple_)
        chain = app(Const("comp"), a, chain)
    for _ in range(n):
        items = app(Const("cons"), a, items)
    assert equal(argument("[" * n + "]" * n), nested)
    assert equal(argument("[" + ",".join("a" * n) + "]"), items)
    assert equal(argument("(" + ",".join("a" * n) + ")"), tuple_)
    assert equal(argument(" . ".join("a" * n)), chain)


def test_partially_applied_operator():
    assert equal(one("(R $beside) S A B."), one("beside R S A B."))
