"""How argument sizes are related when a predicate succeeds (thesis, 5.6.4).

A constraint is the set of relations one way of succeeding imposes.  A predicate
has a set of them.  The empty constraint says nothing, and is still one of the
ways: dropping it would claim relations that need not hold.
"""

from itertools import product
from math import prod

from .budget import Budget
from .mapping import Mapping

MAX_CONSTRAINTS = 64
MAX_NODES = 32  # arguments in one clause; closing a mapping costs their cube

_UNRELATED: frozenset = frozenset({frozenset()})


def size_constraints(clauses, known, budget=None):
    """Constraints for one component, as a least fixed point."""
    budget = budget or Budget()
    found = {key: frozenset() for key in clauses}
    widened = set()
    changed = True
    while changed:
        changed = False
        for key, alternatives in clauses.items():
            for head, body in alternatives:
                if key in widened:
                    break
                new = _clause_constraints(head, body, known | found, budget)
                if new is None or len(found[key] | new) > MAX_CONSTRAINTS:
                    widened.add(key)
                    found[key] = _UNRELATED
                    changed = True
                elif not new <= found[key]:
                    found[key] |= new
                    changed = True
    return found


def _clause_constraints(head, body, known, budget):
    """The constraints one clause gives, or None if it is too big to work out."""
    goals = [goal for goal in body if not goal.negated and goal.key in known]
    choices = [known[goal.key] for goal in goals]
    if prod(len(choice) for choice in choices) == 0:
        return set()  # some goal has no way to succeed yet
    nodes = len(head) + sum(len(goal.args) for goal in goals)
    if nodes > MAX_NODES or prod(len(choice) for choice in choices) > MAX_CONSTRAINTS:
        return None
    base = Mapping.of([head, *(goal.args for goal in goals)])
    found = set()
    for chosen in product(*choices):
        budget.mapping(nodes)
        mapping = base.copy()
        for i, relations in enumerate(chosen, 1):
            mapping.relate(mapping.nodes(i), relations)
        if mapping.propagate(budget):
            found.add(mapping.relations(mapping.nodes(0)))
    return found
