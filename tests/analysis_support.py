"""Programs and helpers shared by the termination analysis tests."""

from itertools import product

from logic.analysis.constraints import size_constraints
from logic.analysis.instantiation import success_patterns
from logic.analysis.program import clauses_for, components
from logic.analysis.termination import Facts, terminates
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
    """The patterns for which ``key`` passes the termination test."""
    database = db(text)
    facts = Facts({}, {}, {}, {}, frozenset())
    for component in components(database, key):
        facts.component = frozenset(component)
        for k in component:
            facts.clauses[k] = clauses_for(database, k)
            facts.proven[k] = set()
        own = {k: facts.clauses[k] for k in component}
        facts.patterns |= success_patterns(own, facts.patterns)
        facts.constraints |= size_constraints(own, facts.constraints)
        changed = True
        while changed:
            changed = False
            for k in component:
                for pattern in product((T, F), repeat=k[1]):
                    if pattern not in facts.proven[k] and terminates(k, pattern, facts):
                        facts.proven[k].add(pattern)
                        changed = True
    return facts.proven[key]
