import time

import pytest
from analysis_support import APPEND, REVERSE, F, T, db

from logic.analysis import CallSet, callset
from logic.parser import parse_query


def test_goals():
    calls = CallSet(db(APPEND))
    append, open_, negated = parse_query("append X Y [1], append X Y Z, not (append X Y [1]).")
    assert calls.is_callable(append)
    assert not calls.is_callable(open_)
    assert not calls.is_callable(negated)


def test_ground_negated_and_variable_headed_goals():
    calls = CallSet(db("p X :- p X\nq a"))
    loops, ends, unknown = parse_query("not (p a), not (q a), R a.")
    assert not calls.is_callable(loops)
    assert calls.is_callable(ends)
    assert not calls.is_callable(unknown)


def test_interrupted_analysis_leaves_nothing_behind(monkeypatch):
    calls = CallSet(db(REVERSE))
    real = callset.terminates

    def interrupt(*args):
        monkeypatch.setattr(callset, "terminates", real)
        raise KeyboardInterrupt

    monkeypatch.setattr(callset, "terminates", interrupt)
    with pytest.raises(KeyboardInterrupt):
        calls.terminates(("reverse", 2), (T, F))
    assert calls.terminates(("reverse", 2), (T, F))
    assert not calls.terminates(("reverse", 2), (F, T))


def test_past_the_caps_is_not_proved():
    args = " ".join("a" for _ in range(9))
    program = f"wide {args}\np X :- wide {args}"
    calls = CallSet(db(program))
    assert not calls.terminates(("wide", 9), (T,) * 9)
    assert not calls.terminates(("p", 1), (T,))


def test_many_branches_give_up():
    body = ", ".join("append A B C" for _ in range(9))
    program = APPEND + f"\nmany (s N) :- {body}, many N"
    CallSet(db(program)).terminates(("many", 1), (T,))  # returns; the caps bound it


def test_databases_do_not_share_results():
    assert CallSet(db("p a")).terminates(("p", 1), (F,))
    assert not CallSet(db("p X :- p X")).terminates(("p", 1), (F,))


def test_long_chain_does_not_recurse():
    program = "\n".join(f"p{i} X :- p{i + 1} X" for i in range(2000)) + "\np2000 a"
    assert CallSet(db(program)).terminates(("p0", 1), (F,))


def test_interrupt_while_storing_results_leaves_nothing_behind():
    class Interrupted(dict):
        armed = True

        def __setitem__(self, key, value):
            if self.armed and self:
                self.armed = False
                raise KeyboardInterrupt
            super().__setitem__(key, value)

        def update(self, other):
            for key, value in other.items():
                self[key] = value

    calls = CallSet(db("even z\neven (s N) :- odd N\nodd (s N) :- even N"))
    calls.whole.constraints = Interrupted()
    with pytest.raises(KeyboardInterrupt):
        calls.terminates(("even", 1), (T,))
    assert calls.terminates(("even", 1), (T,))
    assert calls.terminates(("odd", 1), (T,))


RING = APPEND + "\n".join(
    f"s{i} (A:X) Y Z :- append X Y W, s{(i + 1) % 30} X Y Z" for i in range(30)
)
PERMUTING = "w (s A) B C D E F G H :- w B C D E F G H A, w A C B D E F G H"


@pytest.mark.parametrize("program, key", [(RING, ("s0", 3)), (PERMUTING, ("w", 8))])
def test_a_costly_analysis_gives_up_rather_than_stalls(program, key):
    start = time.monotonic()
    CallSet(db(program)).terminates(key, (T,) * key[1])
    assert time.monotonic() - start < 15


# the prelude's permute, with its pair hidden from the analysis as ``c``
HIDDEN_PAIR = """\
permute nil nil
permute (A:X) Y :- permute X Z, select (c A Y) Z
select (c A (A:X)) X
select (c A (B:X)) (B:Y) :- select (c A X) Y
"""


def test_a_doomed_pattern_does_not_take_a_good_one_with_it():
    calls = CallSet(db(HIDDEN_PAIR))
    assert calls.terminates(("permute", 2), (T, T))
    assert not calls.terminates(("permute", 2), (T, F))


def test_a_small_ring_is_proved_within_the_budget():
    ring = "\n".join(f"s{i} (A:X) Y Z :- append X Y W, s{(i + 1) % 5} X Y Z" for i in range(5))
    assert CallSet(db(APPEND + ring)).terminates(("s0", 3), (T, T, T))
