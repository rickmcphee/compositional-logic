from analysis_support import APPEND, REVERSE, F, T, analyse

from logic.analysis.instantiation import success_patterns


def patterns(text, key):
    return analyse(success_patterns, text, key)


def test_append_success_patterns():  # thesis, section 5.6.2
    assert patterns(APPEND, ("append", 3)) == {(T, T, T), (T, F, F), (F, T, F), (F, F, F)}


def test_reverse_success_patterns():
    assert patterns(REVERSE, ("reverse", 2)) == {(T, T), (F, F)}


def test_variable_headed_goal_allows_anything():
    assert patterns("call R X :- R X", ("call", 2)) == {(T, T), (T, F), (F, T), (F, F)}


def test_undefined_predicate_never_succeeds():
    assert patterns("p X :- nothing X", ("p", 1)) == set()


def test_negated_goal_allows_anything():
    assert patterns("p X :- not (q X)\nq a", ("p", 1)) == {(T,), (F,)}


def test_many_variables_give_every_pattern():
    many = " ".join(f"V{i}" for i in range(17))
    assert patterns(f"wide X :- eq (f {many})\neq A", ("wide", 1)) == {(T,), (F,)}
