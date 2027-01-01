from pathlib import Path

import pytest
from lark import Lark

import logic.parser
from logic.parser import ParseError, character, linked, parse_program, parse_query
from logic.printer import show
from logic.terms import Const, Var, app, equal, spine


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
    fact, rule = parse_program("p a % comment\nq X if p X, p X.")
    assert fact.body == ()
    assert len(rule.body) == 2


def test_if_makes_a_rule():
    [clause] = parse_program("q X if p X, p X")
    assert len(clause.body) == 2


@pytest.mark.parametrize(
    "text", ["q X :- p X", "p a :- .", "p a :-", "p X\n  :- q X", "p X\n:- q X"]
)
def test_the_old_arrow_suggests_if(text):
    with pytest.raises(ParseError, match="`if`"):
        parse_program(text)


@pytest.mark.parametrize("query", ["p X :- q X", "?- p X :- q X", ":- p X"])
def test_the_arrow_in_a_query_suggests_if(query):
    with pytest.raises(ParseError, match="unexpected ':-'; .*`if`"):
        parse_query(query)


@pytest.mark.parametrize("query", ["succ 1 if X", "X = 1 if Y", "X = 1 if.", "p X if"])
def test_if_is_reserved_in_queries(query):
    with pytest.raises(ParseError, match="unexpected 'if'; `if` belongs in a program's clause"):
        parse_query(query)


def test_a_second_if_in_a_program_is_not_called_a_query():
    with pytest.raises(ParseError, match="unexpected 'if'$"):
        parse_program("p if q if r")


def test_names_that_start_with_if_are_names():
    parse_query("iffy X")
    [clause] = parse_program("iffy a")
    assert clause.body == ()


@pytest.mark.parametrize("text", ["p a if .", "p a if."])
def test_a_rule_needs_a_body(text):
    with pytest.raises(ParseError, match="bare head"):
        parse_program(text)


def test_a_fact_needs_no_turnstile():
    [clause] = parse_program("p a.")
    assert equal(clause.head, one("p a."))
    assert clause.body == ()


@pytest.mark.parametrize(
    "text, line",
    [
        ("p a\nq (b", 2),
        ("p a\n\n&", 3),
        ("p a if", 1),
        ("p a\nq if p a,.", 2),
        ("X a", 1),
        ("p a\nX a if q,\n  r.", 2),  # a bad head: the clause's first line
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
        "s (s X)",
        "f (s (s X))",
        "s (g X)",
        "s (a:X)",
        "(s X):Y",
        "[s X,(s Y,s a)]",
    ],
)
def test_printing_round_trips(text):
    term = one(f"p ({text}).").arg
    assert equal(one(f"p ({show(term)}).").arg, term)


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
        ("s (s X)", "X+2"),
        ("f (s (s X))", "f (X+2)"),
        ("s (g X)", "(g X)+1"),
        ("(s X):Y", "(X+1):Y"),
        ("[s X]", "[X+1]"),
    ],
)
def test_printing_style(written, printed):
    assert show(argument(written)) == printed


@pytest.mark.parametrize(
    "text, printed",
    [
        ("ab", '"ab"'),
        ("A", '"A"'),
        ("7", '"7"'),
        (" ", '" "'),
        ("+", '"+"'),
        ("a,B 7%", '"a,B 7%"'),
        ("'", '"\'"'),
        ("[", '"["'),
        ("_!", '"_!"'),
        ("", "[]"),
    ],
)
def test_characters_print_so_that_they_read_back(text, printed):
    term = argument(f'"{text}"')
    assert show(term) == printed
    assert equal(argument(printed), term)


@pytest.mark.parametrize(
    "left, right, same",
    [
        ("'a'", "a", False),
        ("'z'", "0", False),
        ("'+'", "'-'", False),
        ('"ab"', "['a','b']", True),
        ('"ab"', "[a,b]", False),
        ('""', "[]", True),
    ],
)
def test_a_character_is_only_itself(left, right, same):
    assert equal(argument(left), argument(right)) is same


@pytest.mark.parametrize(
    "text",
    [
        '"jazz"',
        "'a'",
        "['a',X]",
        "['a',a,0]",
        "'a':'b':Y",
        '["to","be"]',
        "('a',\"b\")",
        "f 'a' \"b\"",
    ],
)
def test_text_prints_as_written(text):
    assert show(argument(text)) == text


def test_a_long_string_parses_and_prints():
    text = '"' + "ab" * 25_000 + '"'
    assert show(argument(text)) == text


@pytest.mark.parametrize(
    "written, char", [(r"\n", "\n"), (r"\t", "\t"), (r"\"", '"'), (r"\'", "'"), (r"\\", "\\")]
)
def test_escapes(written, char):
    assert equal(argument(f"'{written}'"), character(char))
    text = linked([character("a"), character(char), character("b")])
    assert equal(argument(f'"a{written}b"'), text)


@pytest.mark.parametrize(
    "text",
    [
        r'"a\nb"',
        r'"a\tb"',
        r'"a\\"',
        r'"\\n"',
        r'"\"q\""',
        '"isn\'t"',
        r"'\''",
        "'\"'",
        r"'\n'",
        r"'\\'",
    ],
)
def test_escapes_print_as_written(text):
    assert show(argument(text)) == text


def test_an_unescaped_quote_character_still_reads():
    assert equal(argument("'''"), character("'"))


@pytest.mark.parametrize("text", [r'p "a\b"', r"p '\q'"])
def test_an_unknown_escape_names_the_ones_there_are(text):
    with pytest.raises(ParseError, match=r"line 2: .*\\n, \\t, \\\", \\' or \\\\"):
        parse_program("q a\n" + text)


@pytest.mark.parametrize("text", [r'p "a\"', r"p '\'"])
def test_a_backslash_before_the_closing_quote(text):
    with pytest.raises(ParseError, match=r"line 2: .*`\\\\` for a backslash"):
        parse_program("q a\n" + text)


def test_a_stray_backslash_is_shown_as_written():
    # The quotes pair up wrongly here, so the lexer stops at the second backslash.
    with pytest.raises(ParseError) as error:
        parse_program(r'p ["\","\"]')
    assert str(error.value) == (
        r"line 1: unexpected '\'; write `\\` for a backslash in a string or a character"
    )


def test_an_escape_hides_no_comment_or_clause_end():
    first, second = parse_program('p "5\\" %."\nq a')
    assert show(first.head) == r'p "5\" %."'
    assert show(second.head) == "q a"


def test_a_quoted_character_can_be_applied():
    assert show(argument("'+' a 'B'")) == "'+' a 'B'"


def test_printing_long_and_deep():
    n = 50_000
    a, nil = Const("a"), Const("nil")
    items, nested, tuple_ = nil, nil, a
    open_, right = Var("X"), a
    for _ in range(n):
        open_ = app(Const("cons"), a, open_)
        right = app(Const("pair"), a, right)
        items = app(Const("cons"), a, items)
        nested = app(Const("cons"), nested, nil)
        tuple_ = app(Const("pair"), tuple_, a)
    assert show(items) == "[" + "a," * (n - 1) + "a]"
    assert show(nested) == "[" * (n + 1) + "]" * (n + 1)
    assert show(tuple_) == "(" * n + "a" + ",a)" * n
    assert show(open_) == "a:" * n + "X"
    assert show(right) == "(" + "a," * n + "a)"


@pytest.mark.parametrize(
    "written, meaning",
    [
        ("R . S", "comp S R"),
        ("R || S", "cup R S"),
        ("R && S", "cap R S"),
        ("R | S", "par R S"),
        ("~R", "conv R"),
        ("R*", "star R"),
        ("R+", "closure R"),
        ("row ~R", "row (conv R)"),
        ("~R*", "conv (star R)"),
        ("A . B . C", "comp C (comp B A)"),
        ("P || Q || R", "cup (cup P Q) R"),
        ("P | Q | R", "par P (par Q R)"),
        ("snd S . rsh", "comp rsh (snd S)"),
        ("parent . ~parent && d", "cap (comp (conv parent) parent) d"),
        ("f | g . h && i || j", "cup (cap (comp h (par f g)) i) j"),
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
    [clause] = parse_program("f A == g . h.")
    assert clause.definition
    assert equal(clause.head, one("f A."))
    [body] = clause.body
    assert equal(body, one("comp h g."))


def test_double_equals_defines():
    [clause] = parse_program("f == g . h")
    assert clause.definition


@pytest.mark.parametrize(
    "written, meant",
    [
        ("p (R || S).", "p (cup R S)."),
        ("p (R && S).", "p (cap R S)."),
        ("p (R | S).", "p (par R S)."),
        ("p (A | B . C && D || E).", "p (cup (cap (comp C (par A B)) D) E)."),
    ],
)
def test_combinator_symbols(written, meant):
    assert equal(one(written), one(meant))


def test_a_single_ampersand_suggests_two():
    with pytest.raises(ParseError, match="&&"):
        parse_query("p (R & S).")


def test_a_bare_name_cannot_take_equals():
    with pytest.raises(ParseError, match="=="):
        parse_program("geq = ~leq")


@pytest.mark.parametrize(
    "text, message",
    [
        ("f 2+.", r"unexpected '\+'; .*space"),
        ("p (2* X).", r"unexpected '\*'; .*space"),
        ("f [a,].", "unexpected ']'"),
        ("f ().", r"unexpected '\)'"),
        ("p a. q b.", "unexpected '.'; .*parentheses.* one clause to a line"),
        ("p X if q X. r a.", "unexpected '.'; .*parentheses"),
        ("f == g. h == k.", "unexpected '=='; .*only a clause"),
        ("p X = a = b.", "unexpected '='; .*not a term"),
        ("p X || q X.", r"unexpected '\|\|'; .*parentheses"),
        ("p X if q X && r X.", "unexpected '&&'; .*parentheses"),
        ("p X if q X | r X.", r"unexpected '\|'; .*parentheses"),
        ("p X if q X & r X.", "unexpected '&'; write `&&`"),
        ("p X if q X $cup r X.", r"unexpected '\$cup'; .*parentheses"),
        ("p (a, b.", "ends too soon; .*close a bracket"),
        ("f == a, b.", "unexpected ','"),
        ("not a if b.", "must start with a predicate name"),
        ("X == a.", "must start with a predicate name"),
    ],
)
def test_bad_syntax(text, message):
    with pytest.raises(ParseError, match=message):
        parse_program(text)


@pytest.mark.parametrize(
    "written, meaning",
    [
        ("succ+ 1 3", "closure succ 1 3"),
        ("R*.S", "comp S (star R)"),
        ("R* . S", "comp S (star R)"),
        ("~g*", "conv (star g)"),
        ("g+* a", "star (closure g) a"),
        ("(R . S)* a", "star (comp S R) a"),
        ("[R*,S+]", "(star R):(closure S):nil"),
        ("R*:X", "(star R):X"),
    ],
)
def test_postfix_symbols_touch_their_operand(written, meaning):
    assert equal(argument(written), argument(meaning))


@pytest.mark.parametrize(
    "term, name",
    [
        ("R*S", "mul"),
        ("R * S", "mul"),
        ("R *S", "mul"),
        ("R*(S)", "mul"),
        ("R*[a]", "mul"),
        ("R*~S", "mul"),
        ("R+S", "add"),
    ],
)
def test_a_symbol_before_an_operand_is_arithmetic(term, name):
    goal, _ = parse_query(f"p ({term})")
    assert spine(goal)[0] == Const(name)


@pytest.mark.parametrize("term", ["R *", "R +"])
def test_arithmetic_needs_two_operands(term):
    with pytest.raises(ParseError, match="ends too soon"):
        parse_program(f"p a\nf == {term}")
    with pytest.raises(ParseError, match=r"unexpected '\)'"):
        parse_query(f"p ({term})")


@pytest.mark.parametrize(
    "query, hint",
    [
        ("X == a", "write `=` for a goal"),
        ("parent . parent X Y", "parentheses"),
        ("p X || q X", "parentheses"),
        ("p X $cup q X", "parentheses"),
        ("p (a", "ends too soon; finish the goal, or close a bracket"),
        ("p (a.", "ends too soon; finish the goal, or close a bracket"),
        ("p X,", "ends too soon; finish the goal, or close a bracket"),
    ],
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


@pytest.mark.parametrize(
    "start, repeated, end, wrap",
    [
        ("a", " || a", "", lambda t: app(Const("cup"), t, Const("a"))),
        ("a", " && a", "", lambda t: app(Const("cap"), t, Const("a"))),
        ("", "a | ", "a", lambda t: app(Const("par"), Const("a"), t)),
        ("", "~", "a", lambda t: app(Const("conv"), t)),
        ("a", "*", "", lambda t: app(Const("star"), t)),
        ("a", "+", "", lambda t: app(Const("closure"), t)),
        ("a", " $f a", "", lambda t: app(Const("f"), t, Const("a"))),
    ],
)
def test_long_operator_chains(start, repeated, end, wrap):
    n = 50_000
    chain = Const("a")
    for _ in range(n):
        chain = wrap(chain)
    assert equal(argument(start + repeated * n + end), chain)


def test_partially_applied_operator():
    assert equal(one("(R $beside) S A B."), one("beside R S A B."))
