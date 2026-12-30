"""Programs and helpers shared by the termination analysis tests."""

from itertools import product

from logic.analysis import CallSet
from logic.analysis.program import clauses_for, components
from logic.engine import Database
from logic.parser import parse_program

T, F = True, False

APPEND = """\
append nil Y Y
append (A:X) Y (A:Z) :- append X Y Z
"""
REVERSE = (
    APPEND
    + """\
reverse nil nil
reverse (A:X) Y :- reverse X Z, append Z (A:nil) Y
"""
)
SUBLIST = (
    APPEND
    + """\
sublist X Y :- append U X V, append V W Y
"""
)
PERM = (
    APPEND
    + """\
perm nil nil
perm (A:X) Y :- perm X W, append U V W, append U (A:V) Y
"""
)


def db(text):
    return Database(parse_program(text))


def analyse(function, text, key):
    """Run a per-component analysis over everything ``key`` depends on."""
    database, known = db(text), {}
    for component in components(database, key):
        known |= function({k: clauses_for(database, k) for k in component}, known)
    return known[key]


def proven(text, key):
    """The patterns for which ``key`` is in the call set."""
    calls = CallSet(db(text))
    return {p for p in product((T, F), repeat=key[1]) if calls.terminates(key, p)}
