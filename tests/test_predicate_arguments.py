from analysis_support import load_text

from logic.loader import load


def test_prelude():
    positions = load([]).predicate_positions()
    assert positions["map"] == {0}
    assert positions["comp"] == {0, 1}
    assert positions["foldr"] == {0}
    assert positions["par"] == {0, 1}
    assert positions.get("append", frozenset()) == frozenset()


def test_passed_on_and_through_a_definition():
    program = "call R X if map R X Y\nother == call\nwrapped R if call (neg R) a"
    positions = load_text(program, prelude=True).predicate_positions()
    assert positions["call"] == positions["other"] == positions["wrapped"] == {0}
