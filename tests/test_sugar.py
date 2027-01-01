"""Shorthand that the parser rewrites into plain terms and goals."""

import pytest
from test_prelude_meaning import canonical

from logic.engine import Search
from logic.loader import load
from logic.parser import ParseError, character, parse_program, parse_query
from logic.printer import show
from logic.terms import Const, Var, app, equal


def dumps(text):
    return [canonical(c) for c in parse_program(text)]


def one(text):
    [goal] = parse_query(text)
    return goal


def answers(query):
    search = Search(load(), parse_query(query))
    found = [{name: show(value) for name, value in answer.items()} for answer in search]
    assert not search.stuck
    return found


@pytest.mark.parametrize(
    "written, meant",
    [
        ("p A = B", "p A B"),
        ("p A = B if q A = C, r C = B", "p A B if q A C, r C B"),
        ("p M N if M < N, M <= N, M >= N, M > N", "p M N if lt M N, leq M N, geq M N, gt M N"),
        ("p R A = B if R A = B", "p R A B if R A B"),
        ("p A = B . C", "p A (B . C)"),
        ("(R . S) A = C if S A = B, R B = C", "comp S R A C if S A B, R B C"),
        ("cons (H,T) = H:T", "cons (H,T) (H:T)"),
    ],
)
def test_shorthand(written, meant):
    assert dumps(written) == dumps(meant)


@pytest.mark.parametrize(
    "goal, meant",
    [
        ("X = Y", "id X Y"),
        ("2 = X", "id 2 X"),
        ("[1] = X", "id [1] X"),
        ("(A,B) = X", "id (A,B) X"),
        ("H:T = X", "id (H:T) X"),
        ("s N = X", "id (s N) X"),
        ("nil = X", "id nil X"),
        ("cons (H,T) = L", "cons (H,T) L"),
        ("num X = Y", "num X Y"),
        ("pair a = X", "pair a X"),
        ("R X = Y", "R X Y"),
        ("X < 3", "lt X 3"),
        ("[X] >= f:T", "geq [X] (f:T)"),
    ],
)
def test_equations_and_comparisons(goal, meant):
    assert equal(one(goal), one(meant))


def test_variables_are_the_ones_written():
    goal = one("X = Y")
    assert equal(goal.arg, Var("Y"))


@pytest.mark.parametrize(
    "text, message",
    [
        ("p if length X < 3", "unexpected '<'; a comparison is a goal"),
        ("p if not (M < N)", "unexpected '<'; .*`lt M N`"),
        ("p if not (M <= N)", "unexpected '<='; .*`leq M N`"),
        ("p if not (M >= N)", "unexpected '>='; .*`geq M N`"),
        ("p if not (M > N)", "unexpected '>'; .*`gt M N`"),
        ("p M < N", "unexpected '<'; a comparison is a goal"),
        ("p if not (X = Y)", "unexpected '='; `=` .*not a term"),
        ("p a = b = c", "unexpected '='; `=` .*not a term"),
        ("f == g = h", "unexpected '='; `=` .*not a term"),
        ("p if X == a", "unexpected '=='; .*write `=` for a goal"),
        ("unit = 1", "bare name.*`==`"),
        ("[] = 1", "cannot head a clause"),
        ("(A,B) = C", "cannot head a clause"),
        ("pair A B", "cannot head a clause"),
        ("s N = N", "cannot head a clause"),
        ("0 = a", "cannot head a clause"),
        ("2 = a", "cannot head a clause"),
        ("0 == a", "cannot head a clause"),
        ("0 a", "cannot head a clause"),
        ("s N == a", "cannot head a clause"),
        ("H:T = X", "cannot head a clause"),
        ("H:T = X if p X", "cannot head a clause"),
        ("H:T == a", "cannot head a clause"),
        ("(H:T) A B", "cannot head a clause"),
        ("H:T", "cannot head a clause"),
        ("[a]", "cannot head a clause"),
        ("[]", "cannot head a clause"),
        ('"ab"', "cannot head a clause"),
        ('""', "cannot head a clause"),
        ("'a' X", "cannot head a clause"),
        ("'+' X Y = Z", "cannot head a clause"),
        ("'a' == b", "cannot head a clause"),
        ("[a] if p", "cannot head a clause"),
        ("H:T if p H", "cannot head a clause"),
        ("p if not (q a) = b", "`not` has no output"),
        ("p if not q = b", "`not` has no output"),
        ("p A = -1", "unexpected '-'; .*no negative numbers"),
        ('"ab" = X', "cannot head a clause"),
        ("[a] = X", "cannot head a clause"),
        ("M+1 = K", "cannot head a clause"),
        ("M+N = K", "arithmetic cannot head a clause"),
        ("M*N", "arithmetic cannot head a clause"),
        ("(M-N) a = K", "arithmetic cannot head a clause"),
        ("f == g (M+N)", "definition .*arithmetic"),
        ("f == M/N", "definition .*arithmetic"),
        ("f (M+N) == g", "definition .*arithmetic"),
        ("p if M+N", "arithmetic is not a goal"),
        ("p if q, not (M+N)", "arithmetic is not a goal"),
        ("p if (M+N) a = K", "arithmetic is not a goal"),
        ("X = Y", "must start with a predicate name"),
        ("not a = b", "must start with a predicate name"),
        ("p a = b if", "must be indented"),
        ("p a = b if .", "bare head"),
    ],
)
def test_rejected(text, message):
    with pytest.raises(ParseError, match=message):
        parse_program(text)


@pytest.mark.parametrize(
    "written, plain",
    [
        ("p A =\n  B", "p A = B"),
        ("p A\n  = B", "p A = B"),
        ("p M if M <\n  3", "p M if M < 3"),
        ("p M if M\n  <= 3", "p M if M <= 3"),
        ("p M if M >=\n  3", "p M if M >= 3"),
        ("p M if M\n  > 3", "p M if M > 3"),
        ("p A = A +\n  A", "p A = A+A"),
        ("p A = A\n  - A", "p A = A-A"),
        ("p A = A *\n  A", "p A = A*A"),
        ("p A = A\n  / A", "p A = A/A"),
    ],
)
def test_lines_break_next_to_the_new_symbols(written, plain):
    assert dumps(written) == dumps(plain)


@pytest.mark.parametrize("text", ["s == closure", "z == a", "z a", "pair == a", "nil == a"])
def test_names_of_data_stay_ordinary_names(text):
    assert len(parse_program(text)) == 1


def test_cons_can_be_a_relation():
    [relation, defined] = parse_program("cons (H,T) = H:T\ncons (H,T) == wrap H")
    assert equal(relation.head, one("cons (H,T) (H:T)"))
    assert defined.definition


@pytest.mark.parametrize(
    "written, meant",
    [
        ("add (M+1,N) = K+1 if M+N = K", "add (s M,N) (s K) if add (M,N) K"),
        ("sub (M,N) = K if N+K = M", "sub (M,N) K if add (N,K) M"),
        ("mul (M+1,N) = N+L if M*N = L", "mul (s M,N) K if mul (M,N) L, add (N,L) K"),
        ("double N = N+N", "double N V if add (N,N) V"),
        ("p (A-B) = C if q C", "p V C if sub (A,B) V, q C"),
        ("p A if q (A*2/3)", "p A if mul (A,2) V, div (V,3) W, q W"),
        ("p A if q A = A+A", "p A if q A V, add (A,A) V"),
        ("p A if A = B-C", "p A if id A V, sub (B,C) V"),
        ("p A if A+B+1 = C", "p A if add (A,B) V, id (s V) C"),
        ("p A if A*B+C = D-E", "p A if mul (A,B) V, add (V,C) D2, sub (D,E) D2"),
        ("p A if A+B < C/D", "p A if add (A,B) V, div (C,D) W, lt V W"),
        ("p A if q ((A+B)*(A-B))", "p A if add (A,B) V, sub (A,B) W, mul (V,W) X, q X"),
        ("p A if q (A-(B-C))", "p A if sub (B,C) V, sub (A,V) W, q W"),
        ("p A if q [A+B,(A,B*A)]", "p A if add (A,B) V, mul (B,A) W, q [V,(A,W)]"),
        ("p A if not (q (A+B))", "p A if add (A,B) V, not (q V)"),
        ("p (N+2) (2+N)", "p (s (s N)) (s (s N))"),
        ("p (N-1)", "p V if sub (N,1) V"),
        ("p A = A+A\nq A = A+A", "p A V if add (A,A) V\nq A V if add (A,A) V"),
    ],
)
def test_arithmetic(written, meant):
    assert dumps(written) == dumps(meant)


@pytest.mark.parametrize(
    "written, meant",
    [
        ("p X+1", "p (s X)"),
        ("p 1+X", "p (s X)"),
        ("p X + 1", "p (s X)"),
        ("p M +1", "p (s M)"),
        ("p M+ 1", "p (closure M) 1"),
        ("p M* 1", "p (star M) 1"),
        ("p (R+ X)", "p (closure R X)"),
        ("p 1+2", "p 3"),
        ("p 0+X", "p X"),
        ("p X+1:T", "p ((s X):T)"),
    ],
)
def test_arithmetic_binds_tighter_than_application(written, meant):
    assert show(one(written)) == show(one(meant))


def test_a_quoted_operator_is_a_character_and_not_arithmetic():
    assert equal(one("'+' a b"), app(character("+"), Const("a"), Const("b")))


def test_generated_variables_start_again_in_each_clause():
    first, second = parse_program("p (A+B)\nq (A+B)")
    assert first.body[0].arg == second.body[0].arg == Var("_1")


def test_answers_hide_generated_variables():
    assert answers("id X 1, id Y 2, id 3 = X+Y") == [{"X": "1", "Y": "2"}]
    assert answers("id 3 = 1+2, id (2*2) 4") == [{}]


def test_arithmetic_runs_before_not():
    assert answers("id X 1, id Y 1, not (id 3 (X+Y))") == [{"X": "1", "Y": "1"}]
    assert answers("id X 1, id Y 2, not (id 3 (X+Y))") == []


def test_a_line_ending_in_a_closure_ends_the_clause():
    assert len(parse_program("p == edge+\nq a")) == 2
    assert len(parse_program("p == edge*\nq a")) == 2
    assert len(parse_program("p A if q A = A +\n  A")) == 1


def test_long_arithmetic():
    n = 50_000
    [clause] = parse_program("p A = " + "+".join("A" * n))
    assert len(clause.body) == n - 1
    [nested] = parse_program("p A = " + "(A-" * n + "A" + ")" * n)
    assert len(nested.body) == n
    assert show(one("p " + "+".join("1" * n))) == f"p {n}"
    assert show(one("p " + "(1+" * n + "X" + ")" * n)) == f"p (X+{n})"


@pytest.mark.parametrize(
    "parse, text",
    [
        (parse_query, "p,\nq,\nM+N"),
        (parse_query, "p,\nq,\nnot (M*N)."),
        (parse_program, "p if\n  q,\n  M-N"),
    ],
)
def test_arithmetic_used_as_a_goal_names_its_line(parse, text):
    with pytest.raises(ParseError, match="arithmetic is not a goal") as error:
        parse(text)
    assert error.value.line == 3


def test_a_query_cannot_give_not_an_output():
    with pytest.raises(ParseError, match="`not` has no output"):
        parse_query("not (add (1,1)) = 3")


def test_cons_written_as_a_name_can_head_a_fact():
    assert len(parse_program("cons a b\ncons L")) == 2
