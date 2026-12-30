from analysis_support import REVERSE, db

from logic.analysis.program import MAX_ARITY, Literal, clauses_for, components, literal
from logic.parser import parse_query


def test_dependencies_come_first():
    assert components(db(REVERSE), ("reverse", 2)) == [[("append", 3)], [("reverse", 2)]]


def test_mutual_recursion_is_one_component():
    program = "even z\neven (s N) :- odd N\nodd (s N) :- even N"
    (only,) = components(db(program), ("even", 1))
    assert set(only) == {("even", 1), ("odd", 1)}


def test_negated_goal_is_a_dependency():
    program = "p X :- not (q X)\nq a"
    assert components(db(program), ("p", 1)) == [[("q", 1)], [("p", 1)]]


def test_variable_headed_goal_has_no_key():
    (goal,) = parse_query("R a.")
    assert literal(goal).key is None


def test_definition_is_expanded_per_arity():
    program = db("f = g\ng a b\ng a b c")
    assert components(program, ("f", 2)) == [[("g", 2)], [("f", 2)]]
    assert components(program, ("f", 3)) == [[("g", 3)], [("f", 3)]]
    ((head, (body,)),) = clauses_for(program, ("f", 2))
    assert body == Literal(("g", 2), head, False)


def test_arity_is_capped():
    found = components(db("loop = loop a"), ("loop", 0))
    assert max(arity for part in found for _, arity in part) == MAX_ARITY


def test_long_chain_does_not_recurse():
    program = "\n".join(f"p{i} X :- p{i + 1} X" for i in range(3000)) + "\np3000 a"
    assert len(components(db(program), ("p0", 1))) == 3001
