"""The analysis ends promptly, and its limits lose no more than they must."""

import io
import time

import pytest
from analysis_support import load_text

from logic import cli
from logic.analysis import callset
from logic.parser import parse_query

# splitting tuples makes each step of this far dearer
HEAVY_TUPLES = """\
g (z,A,B) A
g (s N,A,B) C if add (A,B) D, add (D,A) E, min (D,E) F, max (F,B) G, g (N,F,G) C
"""
# one goal leads to about a hundred instances, each analysed on its own
MANY_INSTANCES = """\
h R (A,B,C,D,E,F) if g R (B,C,D,E,F,A), h R (F,E,D,C,B,A)
h R (A,B,C,D,E,F) if R A B
g R X if h (conv R) X
"""
# the number of instances grows without end
GROWING = """\
p R X if p (conv R) X
p R X if p (star R) X
p R X if R X
"""


@pytest.mark.parametrize(
    "program, goal",
    [(HEAVY_TUPLES, "g (2,1,1) C."), (MANY_INSTANCES, "h succ (a,b,c,d,e,f).")],
)
def test_a_costly_query_is_given_up_soon(program, goal):
    calls = load_text(program, prelude=True).call_set()
    start = time.monotonic()
    for _ in range(3):  # asking again costs next to nothing
        calls.is_callable(parse_query(goal)[0])
    # seconds here; these once took minutes, and coverage tracing slows them
    assert time.monotonic() - start < 60


def test_one_query_has_one_allowance_for_all_it_leads_to(monkeypatch):
    database = load_text("", prelude=True)
    calls = database.call_set()
    monkeypatch.setattr(calls.allowance, "units", 0)
    assert not calls.is_callable(parse_query("add (1,2) N.")[0])
    assert calls.parts.proven == calls.whole.proven == {}  # nothing is recorded
    calls.new_query()
    assert calls.is_callable(parse_query("add (1,2) N.")[0])


def test_show_calls_after_too_many_instances(tmp_path):
    path = tmp_path / "grow.clp"
    path.write_text(GROWING)
    out = io.StringIO()
    options = ["--strategy", "prioritized", "--show-calls", "--limit", "50"]
    assert cli.main([str(path), *options], io.StringIO("not (p succ X).\n"), out) == 0
    assert "p succ/1: never proved" in out.getvalue()


# the tuple is rotated, so only the whole argument can be seen to get smaller
ROTATING = """\
t (z,A,B,C,D) z
t (s M,A,B,C,D) K if t (M,B,C,D,A) K
"""
ROTATING_WIDE = """\
t (z,A,B,C,D,E,F) z
t (s M,A,B,C,D,E,F) K if t (M,B,C,D,E,F,A) L, id L K
"""


@pytest.mark.parametrize(
    "program, goal",
    [(ROTATING, "t (3,a,b,c,d) K."), (ROTATING_WIDE, "t (3,a,b,c,d,e,f) K.")],
)
def test_seeing_parts_loses_no_proof(program, goal):
    database = load_text(program, prelude=True)
    start = time.monotonic()
    assert database.call_set().is_callable(parse_query(goal)[0])
    assert time.monotonic() - start < 5


def test_a_group_too_costly_to_analyse_is_tried_only_once(monkeypatch):
    """Else every goal that leads to it pays for it again."""
    monkeypatch.setattr(callset, "BUDGET", 1)
    calls = load_text("q X if add (X,X) Y", prelude=True).call_set()
    assert not calls.terminates(("add", 2), (True, True))
    spent = calls.allowance.units
    assert not calls.terminates(("add", 2), (True, True))
    assert calls.allowance.units == spent and calls.parts.proven == {}
