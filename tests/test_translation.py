"""Programs mean the same as their translation to clauses over one predicate."""

from collections import Counter

import pytest
from analysis_support import load_text
from test_programs import PROGRAMS, blocks
from translation import EXTRA, TargetSearch, TooManyArguments, outcome, translate

from logic.engine import Database, EngineError, LimitExceeded, Search
from logic.loader import load
from logic.parser import parse_program, parse_query
from logic.printer import show

# Queries that do not finish within SOURCE_LIMIT resolutions, when every proof is
# looked for.  Nothing is checked about them here, and the paper says how many.
OVER_LIMIT = {
    ("graph", "joins a = Y"),
    ("graph", "joins d a"),
    ("graph", "not (path d a)"),
    ("graph", "path a = Y"),
    ("graph", "path d a"),
    ("graph", "reaches a = Y"),
    ("graph", "reaches a d"),
    ("jugs", "reaches (0,0) (2,2)"),
    ("jugs", "reaches (0,0) = (2,Y)"),
    ("lup", "lupseq [1,2,3] = S"),
    ("lup", "lupseq [2,1,3] = S"),
    ("lup", "lupseq [4,5,2,3,5,6,2,7] = S"),
    ("paragraph", 'paragraph 6 ["aaa","bb","cc","ddddd"] = P'),
    ("paragraph", 'paragraph 6 ["aaa","bb","cc","ddddd"] = [["aaa","bb"],["cc"],["ddddd"]]'),
    ("paragraph", 'paragraph 6 ["to","be"] = P'),
    (
        "paragraph",
        "splitby ' ' \"the quick brown fox\" = Ws, paragraph 10 Ws = P, "
        "(joinby '\\n' . map (joinby ' ')) P = T",
    ),
    ("parser", 'expr "2+(4-1)*3" V []'),
    ("parser", 'expr "7" V []'),
    ("parser", 'expr X (add (num "2") (num "3")) []'),
    ("prelude", "succ* 0 = N"),
    ("prelude", "succ* X = 2"),
    ("prelude", "succ+ 1 3"),
    ("ruby", "rev [1,2,3] = Y"),
    ("ruby", "rubysort [2,3,1] = B"),
    ("sorting", "msort [4,2,5,1,3] = Y"),
    ("sorting", "qsort X = [1,2,3]"),
    ("sorting", "qsort [4,2,5,1,3] = Y"),
    ("trees", "frontier T = [1,2,3]"),
}
SOURCE_LIMIT = 1000
TARGET_LIMIT = 300_000  # each goal tries every clause, as they share a predicate


def translated(program):
    """The clauses of the translation of ``program``, less the one for ``not``."""
    database = translate(Database(parse_program(program)))
    first, *others = [c for entries in database.predicates.values() for c, _ in entries]
    assert show(first.head) == "holds (not G)"
    assert [show(goal) for goal in first.body] == ["not (holds G)"]
    return others


def test_a_rule_becomes_one_clause():
    [clause] = translated("p X if q X, not (r X)")
    assert show(clause.head) == "holds (p X)"
    assert [show(goal) for goal in clause.body] == ["holds (q X)", "not (holds (r X))"]


def test_a_definition_becomes_a_clause_for_each_number_of_extra_arguments():
    found = translated("f A == g")
    assert len(found) == EXTRA + 1
    assert not any(clause.definition for clause in found)


def test_only_the_outer_not_of_a_goal_is_translated():
    [clause] = translated("p X if not (not (q X))")
    assert [show(goal) for goal in clause.body] == ["not (holds (not (q X)))"]


def test_deep_negation_does_not_recurse():
    goals = parse_query("not (" * 3000 + "p a" + ")" * 3000)
    database = load_text("p a", prelude=False)
    assert outcome(TargetSearch(database, goals)) == ([{}], "no")


@pytest.mark.parametrize(
    "program, query, expected",
    [
        pytest.param("twice R == R . R", "twice succ 1 = N", ([{"N": "3"}], "no"), id="twice"),
        pytest.param("call R == R", "call succ 1 = N", ([{"N": "2"}], "no"), id="body-is-argument"),
        pytest.param("", "R 1 = 2", ([], "stuck"), id="unbound-predicate"),
        pytest.param("", "neg id X Y", ([], "stuck"), id="unbound-negation"),
        pytest.param("p a\nq X if not (not (p X))", "q a", ([{}], "no"), id="double-negation"),
        # `not` that only becomes a goal when a variable is bound to it
        pytest.param(
            "", "filter not [leq 2 1,leq 1 2] = Y", ([{"Y": "[leq 2 1]"}], "no"), id="filter-not"
        ),
        pytest.param("", "test not (leq 2 1) = X", ([{"X": "leq 2 1"}], "no"), id="test-not"),
        pytest.param("call R == R\np a", "call not (p b)", ([{}], "no"), id="call-not"),
        pytest.param("on R X if R X\np a", "not (on not (p b))", ([], "no"), id="not-on-not"),
        pytest.param("call R == R\np a", "call not (p X)", ([], "stuck"), id="call-not-unbound"),
        pytest.param("p a\np a", "p X", ([{"X": "a"}, {"X": "a"}], "no"), id="repeated-answer"),
    ],
)
def test_both_programs_answer_alike(program, query, expected):
    database, goals = load_text(program, prelude=True), parse_query(query)
    assert outcome(Search(database, goals, "fair", "breadth", 1000, all_proofs=True)) == expected
    assert outcome(TargetSearch(database, goals, limit=100_000)) == expected


@pytest.mark.parametrize("query", ["not", "not p a", "neg not (p a) a", "not X, X = p"])
def test_not_takes_one_goal_in_both_programs(query):
    database, goals = load_text("p a", prelude=True), parse_query(query)
    ends = []
    for search in (
        Search(database, goals, "fair", "breadth", 1000, all_proofs=True),
        TargetSearch(database, goals),
    ):
        try:
            ends.append(outcome(search))
        except EngineError as error:
            ends.append(str(error))
    assert ends[0] == ends[1]


def test_the_shortest_definition_sets_how_many_arguments_are_extra():
    database = load_text("f == g\nf A B == h A\ng 1 2 3 4 5", prelude=False)
    with pytest.raises(TooManyArguments):
        outcome(TargetSearch(database, parse_query("f 1 2 3 4 5")))


@pytest.mark.parametrize("extra, fits", [(EXTRA, True), (EXTRA + 1, False)])
def test_more_extra_arguments_than_there_are_clauses_for_is_an_error(extra, fits):
    arguments = " a" * extra
    database = load_text(f"f == g\ng{arguments}", prelude=False)
    search = TargetSearch(database, parse_query(f"f{arguments}"))
    if fits:
        assert outcome(search) == ([{}], "no")
    else:
        with pytest.raises(TooManyArguments):
            outcome(search)


def queries():
    """Each distinct query of each .test file, as (program's name, query)."""
    found = {
        (path.stem, query.removeprefix("?-").strip())
        for path in PROGRAMS.glob("*/*.test")
        for _, query, *_ in blocks(path)
    }
    return sorted(found)


def test_the_queries_listed_as_over_the_limit_exist():
    assert set(queries()) >= OVER_LIMIT


def counted(search):
    """The outcome with answers in any order, but each as often as it is found."""
    answers, end = outcome(search)
    return Counter(tuple(answer.items()) for answer in answers), end


@pytest.mark.parametrize("name, query", queries())
def test_programs_mean_the_same_as_their_translations(name, query):
    path = PROGRAMS / name / f"{name}.clp"
    database, goals = load([path] if path.exists() else []), parse_query(query)
    try:
        expected = counted(
            Search(database, goals, "fair", "breadth", SOURCE_LIMIT, all_proofs=True)
        )
    except LimitExceeded:
        assert (name, query) in OVER_LIMIT, "too long to compare: shorten it, or list it"
        return
    assert (name, query) not in OVER_LIMIT, "this now finishes: take it off the list"
    assert counted(TargetSearch(database, goals, TARGET_LIMIT)) == expected
