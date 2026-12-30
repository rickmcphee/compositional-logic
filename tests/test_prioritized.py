from itertools import product

import pytest
from analysis_support import APPEND, PERM, REVERSE, SUBLIST, db, load_text
from test_higher_order import PROVED
from test_programs import cases
from test_tuples import PROVED as TUPLES

from logic.engine import LimitExceeded, Search
from logic.loader import load
from logic.parser import parse_query
from logic.printer import show
from logic.terms import Const, spine, substitute, variables


def run(program, query, strategy="prioritized", limit=200_000):
    search = Search(db(program), parse_query(query), strategy=strategy, limit=limit)
    return list(search), search


def lst(n):
    return ":".join("abcdefghijklmno"[:n]) + ":nil"


def test_a_search_is_prioritized_unless_told_otherwise():
    search = Search(db(REVERSE), parse_query(f"reverse ({lst(5)}) Y."))
    list(search)
    assert search.resolutions == 42


def test_prioritized_searches_breadth_first_unless_told_otherwise():
    # Depth first, this follows one endless branch: X = [], [], [], ...
    query = parse_query("foldr append [] X [1,2].")
    assert next(iter(Search(load(), query, limit=1000)), None) is not None
    with pytest.raises(LimitExceeded):
        next(iter(Search(load(), query, order="depth", limit=1000)))


@pytest.mark.parametrize("strategy", ["prolog", "fair"])
def test_other_strategies_still_search_depth_first(strategy):
    assert Search(load(), parse_query("id a a."), strategy=strategy).order == "depth"


@pytest.mark.parametrize("strategy", ["prioritized", "prioritised"])
def test_either_spelling_of_the_strategy(strategy):
    assert run(REVERSE, f"reverse ({lst(5)}) Y.", strategy=strategy)[1].resolutions == 42


@pytest.mark.parametrize(
    "program, query, sizes, counts",
    [  # gnuplot/misc.log/*/priority-*.dat
        (REVERSE, "reverse ({}) Y.", (5, 10, 15), (42, 132, 272)),
        (REVERSE, "reverse X ({}).", (5, 10, 15), (54, 154, 304)),
        (PERM, "perm ({}) Y.", (2, 3, 4), (20, 58, 228)),
        (PERM, "perm X ({}).", (2, 3, 4), (38, 136, 576)),
    ],
)
def test_thesis_counts(program, query, sizes, counts):
    assert tuple(run(program, query.format(lst(n)))[1].resolutions for n in sizes) == counts


@pytest.mark.parametrize(
    "program, query",
    [
        (APPEND, "append (1:nil) Y Z."),
        (APPEND, "append X Y [1,2,3]."),
        (REVERSE, "reverse [1,2,3] Y."),
        (SUBLIST, "sublist X [1,2,3]."),
        (PERM, "perm [1,2,3] Y."),
    ],
)
def test_proved_goals_take_no_fair_step(program, query):
    _, search = run(program, query)
    assert search.fair_steps == 0


def test_unproved_goals_take_fair_steps():
    search = Search(db("p a\np X if q X\nq b"), parse_query("p X."), strategy="prioritized")
    assert len(list(search)) == 2 and search.fair_steps == 0
    search = Search(db(APPEND), parse_query("append X Y Z."), strategy="prioritized")
    next(iter(search))
    assert search.fair_steps == 2  # breadth first tries both clauses before answering


@pytest.mark.parametrize("query", ["X a.", "not (p X)."])
def test_stuck_is_not_no(query):
    answers, search = run("p a", query)
    assert answers == [] and search.stuck


def test_loop_beside_a_failure_still_finishes():
    answers, _ = run("loop X if loop X\nfail a", "loop X, fail b.")
    assert answers == []


def _finished(database, query, strategy, limit):
    """Every answer with its variables numbered, sorted; and whether stuck."""
    search = Search(database, parse_query(query), strategy=strategy, limit=limit)
    found = []
    for answer in search:
        names = {var: Const(f"_{i}") for i, var in enumerate(variables(list(answer.values())))}
        found.append(tuple((k, show(substitute(v, names))) for k, v in answer.items()))
    return sorted(found), search.stuck


@pytest.mark.parametrize(
    "path, query",
    [pytest.param(c.values[0], c.values[1], id=c.id) for c in cases() if not c.values[2]],
)
def test_same_answers_as_fair(path, query):
    """Changing the computation rule may change the order of answers, no more."""
    program = path.with_suffix(".clp")
    database = load([program] if program.exists() else [])
    try:
        expected = _finished(database, query, "fair", 20_000)
    except LimitExceeded:
        pytest.skip("fair does not finish")
    assert _finished(database, query, "prioritized", 200_000) == expected


LESS = "less z (s Y)\nless (s X) (s Y) if less X Y\n"

# The analysis followed one order through each body; the engine may use another.
EARLIER_GOAL_MORE_GROUND = (
    LESS
    + """\
pick (s z, W)
p z
p X if pick (Y,Z), p Y, less Y X
r a
"""
)
PROVED_LATER = (
    LESS
    + """\
d (s z)
p X if a X Y, less Y X
a X Y if d Y, p Y
r a
"""
)


@pytest.mark.parametrize("program", [EARLIER_GOAL_MORE_GROUND, PROVED_LATER])
@pytest.mark.parametrize("query", ["p (s (s z)).", "r X, not (p (s (s z)))."])
def test_an_order_the_analysis_did_not_expect_still_finishes(program, query):
    expected, _ = run(program, query, strategy="fair")
    assert run(program, query, limit=5_000)[0] == expected


@pytest.mark.parametrize(
    "program",
    [APPEND, REVERSE, SUBLIST, PERM, EARLIER_GOAL_MORE_GROUND, PROVED_LATER],
)
def test_every_proved_call_finishes(program):
    """Run each proved pattern with sample arguments in its ground places."""
    database = db(program)
    calls = database.call_set()
    for name, clauses in database.predicates.items():
        arity = len(spine(clauses[0][0].head)[1])
        for pattern in product((True, False), repeat=arity):
            if not calls.terminates((name, arity), pattern):
                continue
            for sample in ["z", "(s (s z))", "[a,b,c]", "(a, b)"]:
                args = [sample if ground else f"V{i}" for i, ground in enumerate(pattern)]
                goal = " ".join([name, *args]) + "."
                list(Search(database, parse_query(goal), strategy="prioritized", limit=20_000))


def test_a_predicate_variable_bound_at_run_time_is_not_trusted():
    """``R X`` becomes a call of ``p`` once ``q R`` has run, which loops."""
    program = "q p\np X if q R, R X, nothing Z"
    assert not db(program).call_set().terminates(("p", 1), (True,))
    assert run(program, "p a.", limit=1_000)[0] == []


@pytest.mark.parametrize("program, goal", PROVED + TUPLES)
def test_proved_higher_order_calls_finish(program, goal):
    database = load_text(program, prelude=True)
    search = Search(database, parse_query(goal), strategy="prioritized", limit=20_000)
    list(search)
    assert not search.stuck


@pytest.mark.parametrize("strategy", ["fair", "prioritized"])
def test_an_unbound_predicate_is_stuck(strategy):
    search = Search(load([]), parse_query("map R [1] Y."), strategy=strategy, limit=20_000)
    assert list(search) == [] and search.stuck
