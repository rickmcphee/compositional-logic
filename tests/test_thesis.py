"""Behaviour described in the thesis."""

import pytest

from logic.engine import Database, LimitExceeded, Search
from logic.loader import PRELUDE, load
from logic.parser import parse_program, parse_query

NAIVE_REVERSE = """
append nil Y Y
append (A:X) Y (A:Z) if append X Y Z.
reverse nil nil
reverse (A:X) Y if reverse X Z, append Z (A:nil) Y.
"""


@pytest.mark.parametrize("length, expected", [(5, 126), (10, 1201), (20, 15451)])
def test_fair_reverse_resolutions(length, expected):
    """The quartic growth of figure 6.1.  The thesis explores repeated queries again."""
    query = "reverse (" + "a:" * length + "nil) Y."
    database = Database(parse_program(NAIVE_REVERSE))
    found = Search(database, parse_query(query), strategy="fair", all_proofs=True)
    next(iter(found))
    assert found.resolutions == expected


def test_parser_backwards_loops_under_prolog_selection():
    program = PRELUDE.parent.parent.parent / "programs" / "parser" / "parser.clp"
    query = parse_query('expr X (add (num "2") (num "3")) nil.')
    search = Search(load([program]), query, strategy="prolog", order="breadth", limit=10_000)
    with pytest.raises(LimitExceeded):
        next(iter(search))
