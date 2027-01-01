"""Goals proved to have finitely many subgoals and answers."""

import pytest
from analysis_support import load_text

from logic.analysis import callset
from logic.analysis.finiteness import Step
from logic.analysis.program import literal
from logic.parser import parse_query

EDGES = "edge a b\nedge b c\nedge c a\nedge c d\n"
POUR = """\
jug (A,B) = (4,B)
jug (A,B) = (0,B)
jug (A,B) = (C,D) if leq C 4, leq D 3, full (C,D), add (A,B) = S, add (C,D) = S
full (0,D)
full (C,0)
full (4,D)
full (C,3)
"""
GRAMMAR = "ex X = Y if ex X = Z, Z = '+':W, W = 'n':Y\nex ('n':X) = X"


def ask(database, query):
    [goal] = parse_query(query)
    found = literal(goal, database.predicate_positions())
    if found.key is None:
        return None
    return database.finiteness().rules(found.key, tuple(arg.ground for arg in found.args))


def rules(program, query):
    return ask(load_text(program, prelude=True), query)


def finite(program, query):
    return rules(program, query) is not None


@pytest.mark.parametrize(
    "program, query",
    [
        (EDGES + "path == edge\npath == edge . path", "path a Y"),
        (EDGES + "path == edge\npath == edge . path", "path a b"),
        (EDGES + "path == edge\npath == path . path", "path a Y"),
        (EDGES, "edge+ a Y"),
        (EDGES, "(edge || ~edge)* a Y"),
        (EDGES, "(edge . edge)+ a Y"),
        ("swap (A,B) = (B,A)", "swap+ (1,2) P"),
        (POUR, "jug* (0,0) P"),
        (GRAMMAR, 'ex "n+n" Y'),
        ("same X = Y if same Y = X\nsame a = b", "same a Y"),
        # `not` of a goal that needs a table of its own
        (EDGES + "path == edge+\nback X Y if edge X Y, not (path Y X)", "back a Y"),
    ],
)
def test_finite(program, query):
    assert finite(program, query)


@pytest.mark.parametrize(
    "program, query",
    [
        ("", "succ* 0 N"),
        ("", "(pred || succ)* 0 N"),
        ("grow X = s Y if grow X = Y\ngrow X = X", "grow 0 Y"),
        ("rep X Y if rep X Z, append (Z,[a]) = Y\nrep X X", "rep [a] Y"),
        ("app X Y if app (X a) Y\napp X X", "app f Y"),
        ("open X Y if open X Z\nopen a Y", "open a Y"),  # leaves Y unknown
        (EDGES + "path == edge\npath == edge . path", "path X Y"),  # nothing is ground
        ("move a b\nmove b a\nwin X if move X Y, not (win Y)", "win a"),
        ("call R X Y if R X Y, call R Y X", "call R a Y"),  # an unknown relation
        # finite, but not provable by depth
        ("step (M,s N) = (s M,N)\nstep (s M,N) = (M,s N)", "step* (2,3) P"),
        (
            POUR.replace(
                "leq C 4, leq D 3, full (C,D), add (A,B) = S, add (C,D) = S",
                "add (A,B) = S, sub (S,3) = C, D = 3",
            ),
            "jug* (0,0) P",
        ),
    ],
)
def test_not_proved(program, query):
    assert not finite(program, query)


def test_the_order_is_recorded():
    """`path X Z` binds Z, so it goes before `slow Z Y`, whose table needs it."""
    program = EDGES + "slow == edge+\npath X Y if slow Z Y, path X Z\npath X X"
    first, _ = rules(program, "path a Y")
    assert first.steps == (Step(1, "table", (True, False)), Step(0, "table", (True, False)))


def test_a_long_chain_of_predicates_does_not_recurse(monkeypatch):
    monkeypatch.setattr(callset, "ALLOWANCE", 10**10)
    last = 400  # several calls a link, if it did
    links = [f"p{i} X Y if p{i} X Z, p{i + 1} Z Y\np{i} X X" for i in range(last)]
    assert finite("\n".join([*links, f"p{last} a b"]), "p0 a Y")


def test_running_out_of_budget_proves_nothing(monkeypatch):
    database = load_text(EDGES + "path == edge\npath == edge . path", prelude=True)
    monkeypatch.setattr(callset, "ALLOWANCE", 1000)
    database.call_set().new_query()
    assert ask(database, "path a Y") is None
    monkeypatch.undo()
    database.call_set().new_query()
    assert ask(database, "path a Y") is not None
