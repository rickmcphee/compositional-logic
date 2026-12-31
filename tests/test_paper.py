"""Every example with a stated answer in the paper on the language's semantics.

Each is run as written and as its translation (see translation.py), under fair
breadth-first search.
"""

import pytest
from test_programs import PROGRAMS
from translation import TargetSearch, outcome

from logic.engine import Search
from logic.loader import load
from logic.parser import parse_query

# The subtraction and the division have no value.  Written inside `not`, their
# goals go outside it, and fail; inside a predicate of its own, that fails.
NO_VALUE = """
bad if 1 <= 2-3
baddiv if 1 <= 1/0
"""
# A clause that looks at how a relation is written tells equal relations apart.
KIND = """
kind (R . S) = composite
inc == succ . id
"""
YES, NO = [{}], []

EXAMPLES = [
    # cat and bob are both children of ann, and nobody else is
    ("relations", "sibling bob = Y", [{"Y": "cat"}]),
    # the longest subsequences in order have one element, and there are two
    ("lup", "lupseq [2,1] = S", [{"S": "[1]"}, {"S": "[2]"}]),
    (NO_VALUE, "not (leq 1 (2-3))", NO),
    (NO_VALUE, "not bad", YES),
    (NO_VALUE, "not (leq 1 (1/0))", NO),
    (NO_VALUE, "not baddiv", YES),
    # 1+1 has exactly one value, so where its goal goes makes no difference
    (NO_VALUE, "not (leq 3 (1+1))", YES),
    (KIND, "kind (succ . id) = K", [{"K": "composite"}]),
    (KIND, "kind inc = K", NO),
    (KIND, "inc 1 = N", [{"N": "2"}]),
    (KIND, "(succ . id) 1 = N", [{"N": "2"}]),
]


@pytest.mark.parametrize("program, query, expected", EXAMPLES, ids=[e[1] for e in EXAMPLES])
def test_example(program, query, expected, tmp_path):
    if "\n" in program:
        path = tmp_path / "example.clp"
        path.write_text(program, encoding="utf-8")
    else:
        path = PROGRAMS / program / f"{program}.clp"
    database, goals = load([path]), parse_query(query)
    for search in (
        Search(database, goals, "fair", "breadth", limit=1000),
        TargetSearch(database, goals, limit=300_000),
    ):
        answers, end = outcome(search)
        assert (sorted(answers, key=str), end) == (expected, "no")
