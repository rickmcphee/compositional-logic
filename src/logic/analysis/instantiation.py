"""Which arguments are ground when a predicate succeeds (thesis, section 5.6.2)."""

from itertools import product

from ..terms import variables

MAX_CLAUSE_VARIABLES = 16


def success_patterns(clauses, known):
    """Success patterns for one component, as a least fixed point.

    ``clauses`` maps each key of the component to its clauses; ``known`` holds
    the patterns of everything it depends on.
    """
    found = {key: set() for key in clauses}
    changed = True
    while changed:
        changed = False
        for key, alternatives in clauses.items():
            for head, body in alternatives:
                new = _clause_patterns(head, body, known | found) - found[key]
                if new:
                    found[key] |= new
                    changed = True
    return {key: frozenset(patterns) for key, patterns in found.items()}


def _clause_patterns(head, body, known):
    """Try every way of making each of the clause's variables ground or not."""
    terms = [*head, *(term for goal in body for term in goal.args)]
    bit = {var: 1 << i for i, var in enumerate(variables(terms))}
    if len(bit) > MAX_CLAUSE_VARIABLES:
        return set(product((True, False), repeat=len(head)))

    def masks(args):
        return [sum(bit[var] for var in variables([term])) for term in args]

    head_masks = masks(head)
    goals = [
        (masks(goal.args), known[goal.key])
        for goal in body
        if not goal.negated and goal.key in known
    ]
    found = set()
    for ground in range(1 << len(bit)):
        if all(tuple(m & ground == m for m in args) in allowed for args, allowed in goals):
            found.add(tuple(m & ground == m for m in head_masks))
    return found
