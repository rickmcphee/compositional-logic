"""Programs and helpers shared by the termination analysis tests."""

from itertools import product

from logic.analysis import CallSet
from logic.analysis.program import clauses_for, components
from logic.engine import Database, LimitExceeded, Search
from logic.loader import standard_clauses
from logic.parser import parse_program, parse_query
from logic.printer import show

T, F = True, False

APPEND = """\
append nil Y Y
append (A:X) Y (A:Z) if append X Y Z
"""
REVERSE = (
    APPEND
    + """\
reverse nil nil
reverse (A:X) Y if reverse X Z, append Z (A:nil) Y
"""
)
SUBLIST = (
    APPEND
    + """\
sublist X Y if append U X V, append V W Y
"""
)
PERM = (
    APPEND
    + """\
perm nil nil
perm (A:X) Y if perm X W, append U V W, append U (A:V) Y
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


def load_text(program, prelude):
    """The prelude, when asked, followed by ``program``."""
    clauses = standard_clauses() if prelude else []
    return Database(clauses + parse_program(program))


def callable_(program, goal, prelude=True):
    """May prioritized resolution prefer ``goal``?"""
    database = load_text(program, prelude)
    return database.call_set().is_callable(parse_query(goal)[0])


def run(program, query, limit=2000, prelude=False, **options):
    """``(answers in order, "no", "stuck" or "gave up")``."""
    search = Search(load_text(program, prelude), parse_query(query), limit=limit, **options)
    answers = []
    try:
        for answer in search:
            answers.append(", ".join(f"{k} = {show(v)}" for k, v in answer.items()) or "yes")
    except LimitExceeded:
        return answers, "gave up"
    return answers, "stuck" if search.stuck else "no"
