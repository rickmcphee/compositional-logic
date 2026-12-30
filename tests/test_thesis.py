"""Behaviour described in the thesis."""

import pytest

from logic.engine import Database, LimitExceeded, Search
from logic.loader import PRELUDE, load
from logic.parser import parse_program, parse_query

NAIVE_REVERSE = """
append nil Y Y :- .
append (A:X) Y (A:Z) :- append X Y Z.
reverse nil nil :- .
reverse (A:X) Y :- reverse X Z, append Z (A:nil) Y.
"""


@pytest.mark.parametrize("length, expected", [(5, 126), (10, 1201), (20, 15451)])
def test_fair_reverse_resolutions(length, expected):
    """The quartic growth of figure 6.1."""
    query = "reverse (" + "a:" * length + "nil) Y."
    found = Search(Database(parse_program(NAIVE_REVERSE)), parse_query(query), strategy="fair")
    next(iter(found))
    assert found.resolutions == expected


def test_parser_backwards_loops_under_prolog_selection():
    program = PRELUDE.parent.parent.parent / "programs" / "parser" / "parser.clp"
    query = parse_query('expr X (add (num "2") (num "3")) nil.')
    search = Search(load([program]), query, strategy="prolog", order="breadth", limit=10_000)
    with pytest.raises(LimitExceeded):
        next(iter(search))
