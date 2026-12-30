"""Which arguments of which predicates are themselves predicates.

An argument is one if the clauses call it, or pass it where a predicate is
expected.  Predicates and data constructors share names, so only the position
says which a term is.
"""

from ..terms import Const, Var, spine
from .program import MAX_ARITY

_NOT = Const("not")


def predicate_positions(database):
    """``name -> {argument index}``: the least such sets the clauses allow."""
    positions = {}
    changed = True
    while changed:
        changed = False
        for name, entries in database.predicates.items():
            found = positions.get(name, frozenset())
            for clause, _ in entries:
                found |= _of(clause, positions)
            if found != positions.get(name, frozenset()):
                positions[name] = found
                changed = True
    return positions


def _of(clause, positions):
    """The predicate positions of the head that this one clause shows."""
    head = spine(clause.head)[1]
    body = clause.body
    beyond = set()
    if clause.definition:
        # further arguments are handed to the body's head, after its own
        start, given = spine(body[0])
        if isinstance(start, Const):
            beyond = {
                i
                for i in range(len(head), MAX_ARITY)
                if len(given) + i - len(head) in positions.get(start.name, ())
            }
    called = set()
    work = list(body)
    while work:
        term, args = spine(work.pop())
        if isinstance(term, Var):
            called.add(term)
        elif term == _NOT and len(args) == 1:
            work.append(args[0])
        else:
            work.extend(args[i] for i in positions.get(term.name, ()) if i < len(args))
    return beyond | {i for i, arg in enumerate(head) if isinstance(arg, Var) and arg in called}
