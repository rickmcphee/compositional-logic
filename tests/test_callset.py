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
