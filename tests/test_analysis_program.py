import pytest
from analysis_support import REVERSE, db, load_text

from logic.analysis.program import MAX_ARITY, Literal, TooMany, clauses_for, components, literal
from logic.loader import load
from logic.parser import parse_query


def test_dependencies_come_first():
    assert components(db(REVERSE), ("reverse", 2)) == [[("append", 3)], [("reverse", 2)]]


def test_mutual_recursion_is_one_component():
    program = "even z\neven (s N) if odd N\nodd (s N) if even N"
    (only,) = components(db(program), ("even", 1))
    assert set(only) == {("even", 1), ("odd", 1)}


def test_negated_goal_is_a_dependency():
    program = "p X if not (q X)\nq a"
    assert components(db(program), ("p", 1)) == [[("q", 1)], [("p", 1)]]


def test_variable_headed_goal_has_no_key():
    (goal,) = parse_query("R a.")
    assert literal(goal, {}).key is None


def test_definition_is_expanded_per_arity():
    program = db("f == g\ng a b\ng a b c")
    assert components(program, ("f", 2)) == [[("g", 2)], [("f", 2)]]
    assert components(program, ("f", 3)) == [[("g", 3)], [("f", 3)]]
    ((head, (body,)),) = clauses_for(program, ("f", 2))
    assert body == Literal(("g", 2), head, False)


def test_arity_is_capped():
    found = components(db("loop == loop a"), ("loop", 0))
    assert max(arity for part in found for _, arity in part) == MAX_ARITY


def test_long_chain_does_not_recurse():
    program = "\n".join(f"p{i} X if p{i + 1} X" for i in range(3000)) + "\np3000 a"
    assert len(components(db(program), ("p0", 1))) == 3001


def key_of(database, goal):
    return literal(parse_query(goal)[0], database.predicate_positions()).key


def test_instance_clauses_are_first_order():
    database = load([])
    key = key_of(database, "geq A B.")
    assert components(database, key)[-1] == [key]
    ((head, (body,)),) = clauses_for(database, key_of(database, "conv leq A B."))
    assert body.key == ("leq", 2) and body.args == (head[1], head[0])


def test_data_inside_a_predicate_argument():
    database = load([])
    found = literal(parse_query("filter (leq 5) X Y.")[0], database.predicate_positions())
    assert found.key[1] == 3 and len(found.args) == 3


def test_the_same_instance_is_one_node():
    database = load([])
    key = key_of(database, "star succ A B.")
    assert any(key in part for part in components(database, key))


@pytest.mark.parametrize("goal", ["R a.", "map R X Y.", "map (R . succ) X Y."])
def test_an_unknown_predicate_has_no_name(goal):
    assert key_of(load([]), goal) is None


def test_a_deep_predicate_value_has_no_name():
    assert key_of(load([]), f"map ({'~' * 3000}succ) X Y.") is None


def test_growing_instances_are_cut_off():
    # R must be called somewhere, or it is only data
    database = load_text("p R X if p (R . R) X\np R X if R X", prelude=True)
    components(database, key_of(database, "p succ a."))  # returns


def test_too_many_instances():
    # every step offers two new shapes, so the number of shapes grows as 2**depth
    program = "p R X if p (conv R) X\np R X if p (star R) X\np R X if R X"
    database = load_text(program, prelude=True)
    with pytest.raises(TooMany):
        components(database, key_of(database, "p succ a."))
