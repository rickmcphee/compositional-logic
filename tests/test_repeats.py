"""A search explores each query once, up to the names of its variables."""

import random
import tracemalloc

import pytest

from logic import repeats
from logic.engine import Database, LimitExceeded, Search
from logic.parser import parse_program, parse_query
from logic.printer import show
from logic.repeats import Keys
from logic.terms import App, Const, Var, app, equal, substitute

GRAPH = """\
edge a b
edge b c
edge c a
edge c d
path X Y if edge X Y
path X Y if path X Z, edge Z Y
"""


def lst(n, end="nil"):
    return "(" + "a:" * n + end + ")"


def key(keys, text):
    return keys.key(parse_query(text))


@pytest.mark.parametrize(
    "one, other, same",
    [
        ("p X Y", "p A B", True),
        ("p X Y", "p X X", False),
        ("p X Y", "p Y X", True),
        ("p X, q X", "p X, q Y", False),
        ("p [1,2]", "p [1,2]", True),  # parsed twice, so different objects
        ("p [1,2]", "p [1,3]", False),
        ("p (f X) a", "p f (X a)", False),
        ("p X, q a", "q a, p X", False),  # the order of goals counts
    ],
)
def test_keys_are_equal_up_to_renaming(one, other, same):
    keys = Keys()
    assert (key(keys, one) == key(keys, other)) is same


def test_a_key_does_not_grow_with_ground_data():
    keys = Keys()
    short, long = (key(keys, f"p X {lst(n)}") for n in (1, 5000))
    assert len(short) == len(long)


def test_deep_terms_do_not_recurse():
    keys = Keys()
    for end in ("nil", "X"):
        assert key(keys, f"p {lst(50_000, end)}") == key(keys, f"p {lst(50_000, end)}")


def random_term(rng, depth):
    if depth == 0 or rng.random() < 0.3:
        return rng.choice([Const("a"), Const("apply"), Const("0"), Var("X"), Var("Y"), Var("Z")])
    return App(random_term(rng, depth - 1), random_term(rng, depth - 1))


def renamed_alike(one, other):
    """Is one term the other with its variables renamed?  Compared part by part."""
    if isinstance(one, App) and isinstance(other, App):
        pairs = [*renamed_alike(one.fun, other.fun), *renamed_alike(one.arg, other.arg)]
    elif isinstance(one, Var) and isinstance(other, Var):
        pairs = [(one, other)]
    else:
        pairs = [] if one == other else [(None, one), (None, other)]
    return pairs


@pytest.mark.parametrize("limit", [0, 6, 10_000])  # every query named, some, none
def test_keys_match_a_comparison_part_by_part(limit, monkeypatch):
    monkeypatch.setattr(repeats, "WRITTEN_OUT", limit)
    rng, keys, alike = random.Random(1), Keys(), 0
    for _ in range(8000):
        one, other = random_term(rng, 3), random_term(rng, 3)
        if rng.random() < 0.3:  # make a renaming, or nearly, more likely
            names = [Var("X"), Var("Y"), Var("Z")]
            other = substitute_all(one, dict(zip(names, rng.choices(names, k=3), strict=True)))
        pairs = set(renamed_alike(one, other))
        expected = len(pairs) == len({a for a, _ in pairs}) == len({b for _, b in pairs})
        assert (keys.key((one,)) == keys.key((other,))) is expected, (show(one), show(other))
        alike += expected
    assert 500 < alike < 7500


def substitute_all(term, names):
    """Every variable replaced at once, on new objects."""
    if isinstance(term, App):
        return App(substitute_all(term.fun, names), substitute_all(term.arg, names))
    return names.get(term, term)


def doubled(depth, share):
    """``f`` applied to two equal terms, ``depth`` times over, on one object or two."""
    term = App(Const("g"), Var("X"))
    for _ in range(depth):
        term = app(Const("f"), term, term if share else substitute(term, {Var("X"): Var("Y")}))
        if not share:
            term = substitute(term, {Var("Y"): Var("X")})
    return term


def test_equal_terms_have_one_key_however_their_parts_are_shared():
    keys = Keys()
    shared, apart = doubled(6, True), doubled(6, False)
    assert equal(shared, apart)
    assert keys.key((shared,)) == keys.key((apart,))
    one, other = Var("X"), Var("Y")
    twice = app(Const("f"), App(Const("g"), one), App(Const("g"), one))
    differ = app(Const("f"), App(Const("g"), one), App(Const("g"), other))
    assert keys.key((twice,)) != keys.key((differ,))


def test_a_part_used_many_times_is_walked_once():
    # printed out, the term has 2 ** 200 parts
    keys = Keys()
    assert keys.key((doubled(200, True),)) == keys.key((doubled(200, True),))


def test_a_search_with_a_term_that_doubles_ends():
    program = "double z X X\ndouble (s N) X Y if double N (pair X X) Y\np N if double N X Y"
    assert run(program, "p 200") == (["yes"], "no")


def test_the_record_does_not_grow_with_every_list_a_search_builds():
    """Splitting ``n`` elements gives ``n + 1`` answers, of ``n`` elements each in all."""

    def peak(n):
        program = "append nil Y Y\nappend (A:X) Y (A:Z) if append X Y Z"
        search = Search(Database(parse_program(program)), parse_query(f"append X Y {lst(n)}"))
        tracemalloc.start()
        try:
            assert sum(1 for _ in search) == n + 1
            return tracemalloc.get_traced_memory()[1]
        finally:
            tracemalloc.stop()

    # keeping every list would make this 16 times as much
    assert peak(400) < 8 * peak(100)


def run(program, query, limit=2000, **options):
    """``(answers in order, "no", "stuck" or "gave up")``."""
    search = Search(Database(parse_program(program)), parse_query(query), limit=limit, **options)
    answers = []
    try:
        for answer in search:
            answers.append(", ".join(f"{k} = {show(v)}" for k, v in answer.items()) or "yes")
    except LimitExceeded:
        return answers, "gave up"
    return answers, "stuck" if search.stuck else "no"


@pytest.mark.parametrize("order", ["depth", "breadth"])
@pytest.mark.parametrize("strategy", ["fair", "prioritized"])
@pytest.mark.parametrize(
    "query, answers", [("path a Y", ["a", "b", "c", "d"]), ("path d Y", []), ("path d a", [])]
)
def test_a_cycle_ends(query, answers, strategy, order):
    found, end = run(GRAPH, query, strategy=strategy, order=order)
    assert (sorted(found), end) == ([f"Y = {a}" for a in answers], "no")


def test_an_answer_is_given_once():
    program = "p a\np b\np a"
    assert run(program, "p X", order="breadth") == (["X = a", "X = b"], "no")
    every = run(program, "p X", order="breadth", all_proofs=True)
    assert every == (["X = a", "X = b", "X = a"], "no")


@pytest.mark.parametrize("strategy", ["fair", "prioritized", "prolog"])
def test_what_only_a_cycle_supports_is_false(strategy):
    assert run("loop if loop", "not loop", strategy=strategy) == (["yes"], "no")
    every = run("loop if loop", "not loop", strategy=strategy, all_proofs=True)
    assert every == ([], "gave up")


def test_a_not_is_decided_afresh_inside_a_search_that_met_its_goal():
    # `q` is met on the way to `r`, and dropping it there says nothing about `not q`
    assert run("p if q\nq if p\nr if q\nr if not q", "r") == (["yes"], "no")


def test_a_repeated_stuck_query_is_still_stuck():
    clause = "p if q X, not (r X)\n"
    assert run(clause * 2 + "q X\nr a", "p") == ([], "stuck")
    assert run(clause * 2 + "q X\nr a", "not p") == ([], "stuck")


def test_not_through_itself_never_answers():
    assert run("p if not p", "p") == ([], "gave up")


def random_program(rng):
    """Clauses over ``p``, ``q`` and ``r``, as ``[(head, [(goal, is it negated)])]``."""
    clauses = [
        (rng.choice("pqr"), [(rng.choice("pqr"), rng.random() < 0.25) for _ in range(size)])
        for size in rng.choices(range(4), k=rng.randint(2, 8))
    ]
    # a predicate with no clauses cannot be in the text, and simply fails
    return clauses


def source(clauses):
    return "\n".join(
        head
        + (" if " if body else "")
        + ", ".join(f"not {goal}" if negated else goal for goal, negated in body)
        for head, body in clauses
    )


def least_model(clauses, assumed):
    """What follows if ``not G`` holds just when ``G`` is not in ``assumed``."""
    true = set()
    while True:
        more = {
            head
            for head, body in clauses
            if all(goal not in assumed if negated else goal in true for goal, negated in body)
        }
        if more == true:
            return true
        true = more


def well_founded_model(clauses):
    """``(true, false)``, by the alternating fixed point."""
    true = set()
    while True:
        possible = least_model(clauses, true)
        more = least_model(clauses, possible)
        if more == true:
            return true, set("pqr") - possible
        true = more


def test_the_well_founded_model_of_small_programs():
    def model(text):
        found = []
        for line in text.split("; "):
            head, _, body = line.partition(" if ")
            goals = body.split(", ") if body else []
            found.append((head, [(goal[-1], goal.startswith("not ")) for goal in goals]))
        return well_founded_model(found)

    assert model("p if p; q if not p") == ({"q"}, {"p", "r"})
    assert model("p if not p") == (set(), {"q", "r"})
    assert model("p if not q; q if not p; r") == ({"r"}, set())


def test_random_programs_keep_their_answers():
    compared = 0
    for seed in range(300):
        text = source(random_program(random.Random(seed)))
        for query in "pqr":
            for strategy in ("fair", "prioritized"):
                answers, end = run(text, query, 200, strategy=strategy, all_proofs=True)
                if end != "gave up":
                    once = run(text, query, 200, strategy=strategy)
                    assert once == (answers[:1], end), (text, query, strategy)
                    compared += 1
    assert compared >= 500


def test_random_programs_agree_with_the_well_founded_model():
    decided = only_now = 0
    for seed in range(300):
        clauses = random_program(random.Random(seed))
        true, false = well_founded_model(clauses)
        for query in "pqr":
            answers, end = run(source(clauses), query, 200, order="breadth")
            if answers:
                assert query in true, (source(clauses), query)
            elif end == "no":
                assert query in false, (source(clauses), query)
            else:
                continue
            decided += 1
            every, every_end = run(source(clauses), query, 200, order="breadth", all_proofs=True)
            only_now += not every and every_end == "gave up"
    assert decided >= 500
    assert only_now > 0
