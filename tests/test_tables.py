"""Goals solved once, through a table, however their clauses recurse."""

import random
from collections import Counter

import pytest
from analysis_support import load_text, run
from plans import answers, goal, random_relations
from test_finiteness import DOWN, EDGES, GRAMMAR

from logic.analysis.finiteness import Rule, Step
from logic.engine import LimitExceeded, Search, _Frame
from logic.loader import load
from logic.parser import parse_query
from logic.printer import show
from logic.terms import Var, substitute, variables

DOUBLE = EDGES + "path == edge\npath == path . path\n"


@pytest.fixture(params=["depth", "breadth"])
def order(request):
    return request.param


def ask(program, query, order="breadth", limit=2000, **options):
    """``(the set of answers, how it ended)``, no answer being given twice."""
    found, end = run(program, query, limit, prelude=True, order=order, **options)
    assert len(found) == len(set(found))
    return set(found), end


def test_double_recursion_ends(order):
    assert ask(DOUBLE, "path a Y", order) == ({f"Y = {node}" for node in "abcd"}, "no")
    assert ask(DOUBLE, "path d a", order) == (set(), "no")
    assert ask(DOUBLE, "path a c", order) == ({"yes"}, "no")


def test_a_left_recursive_grammar_ends(order):
    assert ask(GRAMMAR, 'ex "n+n" Y', order) == ({"Y = ['+',n]", "Y = []"}, "no")
    assert ask(GRAMMAR, 'ex "n+n" "n"', order) == (set(), "no")


def test_what_spoils_the_proof_is_left_aside(order):
    assert ask(DOWN, "down 3 5", order) == (set(), "no")
    assert ask(DOWN, "down 3 1", order) == ({"yes"}, "no")


def test_part_of_an_argument_known(order):
    program = DOUBLE + "edge b (f a)\nedge b (f (f c))\n"
    assert ask(program, "path a (f X)", order) == ({"X = a", "X = f c"}, "no")
    assert ask(program, "path a (f (f X))", order) == ({"X = c"}, "no")


def test_an_open_goal_waits_for_what_makes_it_ground(order):
    found = {f"X = a, Y = {node}" for node in "abcd"}
    assert ask(DOUBLE + "start a", "path X Y, start X", order) == (found, "no")


def test_several_goals_share_their_tables(order):
    found = {f"Y = {y}, Z = {z}" for y in "abc" for z in "abcd"}
    assert ask(DOUBLE, "path a Y, path Y Z", order) == (found, "no")


def test_not_over_a_table(order):
    assert ask(DOUBLE, "not (path d a)", order) == ({"yes"}, "no")
    assert ask(DOUBLE, "not (path a d)", order) == (set(), "no")


def test_not_over_a_table_goes_before_an_endless_goal(order):
    assert ask(DOUBLE, "succ* 0 N, not (path a d)", order) == (set(), "no")


def test_not_inside_a_table_sees_a_finished_one(order):
    """``c`` is left out, as it reaches ``a``."""
    far = "path == edge+\nfar X Y if far X Z, edge Z Y, not (path Y X)\nfar X Y if edge X Y"
    assert ask(EDGES + "edge b d\n" + far, "far a Y", order) == ({"Y = b", "Y = d"}, "no")


def test_lupseq_keeps_its_two_answers(order):
    database = load(["programs/lup/lup.clp"])
    search = Search(database, parse_query("lupseq [2,1,3] X"), order=order, limit=20_000)
    assert sorted(show(answer["X"]) for answer in search) == ["[1,3]", "[2,3]"]


def test_a_predicate_without_arguments(order):
    assert ask("loop if loop\nloop if edge a b\nedge a b", "loop", order) == ({"yes"}, "no")


def test_a_limit_while_filling_leaves_nothing_behind():
    database = load_text(DOUBLE, prelude=True)
    for limit in range(40):
        search = Search(database, parse_query("path a Y"), limit=limit)
        with pytest.raises(LimitExceeded):
            list(search)
        assert search.resolutions == limit
    assert len(list(Search(database, parse_query("path a Y")))) == 4


def test_a_caller_may_stop_early():
    database = load_text(DOUBLE, prelude=True)
    assert next(iter(Search(database, parse_query("path a Y"))))
    search = Search(database, parse_query("path a Y"))
    next(iter(search))
    assert len(list(search)) == 4


def test_each_answer_used_is_a_resolution():
    """2 clauses for ``p``, 1 for ``e a Z``, ``p a b`` used inside and by the query."""
    search = Search(
        load_text("p X Y if p X Z, e Z Y\np X Y if e X Y\ne a b", False), (goal("p a Y"),)
    )
    assert len(list(search)) == 1
    assert search.resolutions == 2 + 1 + 1 + 1 + 1  # the last for ``e b Y``, which fails


def test_a_last_goal_needs_no_table_of_its_own():
    """Else every node of a ring would have a table of every node."""

    def ring(size):
        edges = "\n".join(f"edge n{i} n{(i + 1) % size}" for i in range(size))
        search = Search(load_text(edges, prelude=True), parse_query("edge+ n0 Y"))
        assert len(list(search)) == size
        assert len(list(search.tables)) == 2  # for `edge+`, and the `edge*` inside it
        return search.resolutions - size * size  # every edge is tried from every node

    assert ring(40) < 2.1 * ring(20)


@pytest.mark.parametrize(
    "clause, expected",
    [
        ("p X Y Z if p X Z Y", {"Y = b, Z = c", "Y = c, Z = b"}),  # swapped on the way out
        ("p X Y Y if p X Y Z", {"Y = b, Z = c", "Y = b, Z = b"}),
        ("p X Y Z if p X Y W, e W Z", {"Y = b, Z = c", "Y = b, Z = d"}),
        ("p X Y b if p X Y Z", {"Y = b, Z = c", "Y = b, Z = b"}),
        ("p X Y Z if p X Z W, p X W Y", {"Y = b, Z = c"}),
        ("p X Y Z if p X Y b", {"Y = b, Z = c"}),  # Z is left open, so this has no table
    ],
)
def test_a_last_goal_keeps_its_arguments_apart(clause, expected, order):
    program = clause + "\np a b c\ne c d"
    if clause.endswith("p X Y b"):
        assert ask(program, "p a Y Z", order)[0] == expected
    else:
        assert ask(program, "p a Y Z", order) == (expected, "no")


def switches(count):
    """Each switch can be flicked, so there are ``2 ** count`` states."""

    def state(first, at):
        rest = iter(f"S{i}" for i in range(count) if i != at)
        return "(" + ",".join(first if i == at else next(rest) for i in range(count)) + ")"

    program = "\n".join(
        f"flick {state(a, i)} = {state(b, i)}" for i in range(count) for a, b in ("01", "10")
    )
    return load_text(program, prelude=True), "(" + ",".join("0" * count) + ")"


def test_a_table_is_filled_only_as_far_as_it_is_needed(order):
    """One flick away, among 65,536 states."""
    database, off = switches(16)
    near = off.replace("0", "1", 1)
    for query, found in ((f"flick* {off} {near}", 1), (f"not (flick* {off} {near})", 0)):
        search = Search(database, parse_query(query), order=order, limit=1000)
        assert len(list(search)) == found  # and then it ends
    some = iter(Search(database, parse_query(f"flick* {off} Y"), order=order, limit=1000))
    assert len({show(next(some)["Y"]) for _ in range(5)}) == 5


def test_a_table_goes_on_from_where_it_was_left(order):
    found = {f"Y = {node}" for node in "abcd"}
    assert ask(DOUBLE, "path a b, path a Y", order) == (found, "no")
    assert ask(DOUBLE, "path b a, path a Y, not (path d Y)", order) == (found, "no")
    program = DOUBLE + "both X Y if path X Z, path Z X, not (not (path X Y)), path X Y"
    assert ask(program, "both a Y", order) == (found, "no")


def test_tables_left_half_filled_can_need_each_other(order):
    """``hop c`` needs ``hop a``, which was left when it had found ``d``."""
    program = EDGES + "hop X Y if edge X Y\nhop X Y if hop X Z, hop Z W, edge W Y"
    search = Search(load_text(program, prelude=True), parse_query("hop a d, hop c Y"), order=order)
    # an odd number of edges: round the cycle from c to a, b, c, or to d
    assert {show(answer["Y"]) for answer in search} == {"a", "d", "b", "c"}
    assert not search.stuck and all(table.finished for table in search.tables)


def test_all_proofs_uses_no_tables():
    assert ask(DOUBLE, "path d a", all_proofs=True, limit=300)[1] == "gave up"


@pytest.mark.parametrize("strategy", ["fair", "prolog"])
def test_other_strategies_use_no_tables(strategy, order):
    assert ask(DOUBLE, "path d a", order, strategy=strategy, limit=300)[1] == "gave up"


def test_thesis_example_4_4_still_ends(order):
    database = load(["programs/sorting/sorting.clp"])
    search = Search(database, parse_query("qsort [A,2] = 1:Y"), order=order, limit=5000)
    assert [(show(x["A"]), show(x["Y"])) for x in search] == [("1", "[2]")]


def test_goals_that_end_together_still_do(order):
    query = "append (X,[1]) = Y, append (Y,[2]) = [0,1,2]"
    assert ask("", query, order) == ({"X = [0], Y = [0,1]"}, "no")


def test_a_long_chain_of_tables_does_not_recurse(monkeypatch):
    monkeypatch.setattr("logic.analysis.callset.ALLOWANCE", 10**10)
    last = 400
    links = [f"p{i} X Y if p{i} X Z, p{i + 1} Z Y\np{i} X X" for i in range(last)]
    program = "\n".join([*links, f"p{last} a b"])
    assert run(program, "p0 a Y", 100_000) == (["Y = a", "Y = b"], "no")


def test_a_table_is_filled_once():
    database = load_text(DOUBLE, prelude=True)
    search = Search(database, parse_query("path a X, path a Y, path a Z"))
    once = Search(database, parse_query("path a X"))
    assert len(list(search)) == 64 and len(list(once)) == 4
    assert search.resolutions == once.resolutions + 16 + 64


def test_a_table_that_gets_stuck_is_not_a_no(monkeypatch):
    """No proof should allow it, so a wrong one is put in by hand."""
    database = load_text("p X Y if p X Y, not (e Z Y)\ne a b", prelude=False)
    wrong = Rule((goal("X"), goal("Y")), (goal("not (e Z Y)"),), (Step(0, "ends", (False, False)),))
    monkeypatch.setattr(database.finiteness(), "usable", lambda key, pattern: (True, False))
    monkeypatch.setattr(database.finiteness(), "rules", lambda key, pattern: (wrong,))
    for query in ("p a Y", "not (p a b)"):
        search = Search(database, (goal(query),))
        assert list(search) == [] and search.stuck


def test_a_search_that_takes_over_a_stuck_one_is_stuck(monkeypatch, order):
    """Filling ``p b`` takes over the search for ``p a``, which a wrong proof left stuck."""
    program = "e a b\ne b a\ne a d\np X Y if e X Y\np X Y if p X Z, p Z W, p W Y"
    database = load_text(program, prelude=False)
    wrong = Rule((goal("a"), goal("Y")), (goal("not (e Z W)"),), (Step(0, "ends", (False, False)),))
    finiteness = database.finiteness()
    rules = finiteness.rules
    monkeypatch.setattr(
        finiteness,
        "rules",
        lambda key, pattern: (*rules(key, pattern), *([wrong] if key == ("p", 2) else [])),
    )
    taken = []
    absorb = _Frame.absorb
    monkeypatch.setattr(
        _Frame, "absorb", lambda self, other: (taken.append(other.stuck), absorb(self, other))
    )
    search = Search(database, parse_query("p a Y, not (p b c)"), order=order, limit=5000)
    assert list(search) == [] and search.stuck
    assert any(taken)


def test_taking_over_a_search_does_not_copy_its_record():
    """One goal after another may take over all that was explored so far."""
    new, old = _Frame([]), _Frame([])
    new.explored, old.explored = {"n"}, {"a", "b", "c"}
    record = old.explored
    new.absorb(old)
    assert new.explored is record and record == {"a", "b", "c", "n"}


QUERIES = [
    f"{name} {arguments}"
    for name in "pqr"
    for arguments in ("a Y", "(f b) Y", "(a,b) Y", "a b", "X b", "X Y")
]


class Untabled(Search):
    """The same search without tables."""

    def _usable(self, goal):
        return None


def outcome(database, query, limit, search=Search, **options):
    """The instances of a goal that hold, as text, or None if the search gave up."""
    asked = goal(query)
    search = search(database, (asked,), limit=limit, **options)
    try:
        answers = list(search)
    except LimitExceeded:
        return None  # its terms may be too big to print
    found = set()
    for answer in answers:
        values = {goal(name): term for name, term in answer.items()}
        holds = substitute(asked, {var: term for var, term in values.items() if var != term})
        names = {var: Var(f"V{i}") for i, var in enumerate(variables((holds,)))}
        found.add(show(substitute(holds, names)))
    return found, search.stuck


@pytest.mark.parametrize("seed", range(4))
def test_random_programs_match_the_simple_evaluator(seed):
    rng, met = random.Random(100 + seed), Counter()
    for _ in range(60):
        program = random_relations(rng)
        database = load_text(program, prelude=False)
        for query in QUERIES:
            pattern = tuple(arg.ground for arg in (goal(query).fun.arg, goal(query).arg))
            if database.finiteness().usable((query[0], 2), pattern) is None:
                continue
            found = outcome(database, query, 20_000, order=rng.choice(["depth", "breadth"]))
            assert found == (answers(database, goal(query)), False), (program, query)
            met.update(tried=1, answered=bool(found[0]))
    assert met["tried"] > 100 and met["answered"] > 25


@pytest.mark.parametrize("seed", range(4))
def test_random_programs_lose_no_query(seed, order):
    """What ends without tables ends with them, and with the same answers."""
    rng, met = random.Random(200 + seed), Counter()
    for _ in range(25):
        program = random_relations(rng)
        database = load_text(program, prelude=False)
        for query in QUERIES:
            before = outcome(database, query, 200, search=Untabled, order=order)
            if before is not None:
                after = outcome(database, query, 2000, order=order)
                assert after == before, (program, query)
                met.update(ended=1, answered=bool(before[0]))
    assert met["ended"] > 200 and met["answered"] > 50
