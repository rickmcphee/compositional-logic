"""The call set: which calls are known to terminate (thesis, section 5.5).

It is worked out as it is asked for, one component of the program at a time,
and kept for later questions.
"""

from itertools import product

from .constraints import size_constraints
from .instantiation import success_patterns
from .program import MAX_ARITY, clauses_for, components, literal
from .termination import Facts, terminates


class CallSet:
    def __init__(self, database):
        self.database = database
        self.patterns = {}  # key -> success patterns
        self.constraints = {}  # key -> size constraints
        self.proven = {}  # key -> patterns known to terminate

    def terminates(self, key, pattern):
        """Is every call of ``key`` with these arguments ground known to end?"""
        if key[1] > MAX_ARITY:
            return False
        if key not in self.proven:
            for component in components(self.database, key):
                if component[0] not in self.proven:
                    self._analyse(component)
        return pattern in self.proven[key]

    def is_callable(self, goal):
        """May prioritised resolution prefer ``goal``?"""
        found = literal(goal)
        if found.key is None or (found.negated and not goal.ground):
            return False
        return self.terminates(found.key, tuple(arg.ground for arg in found.args))

    def _analyse(self, component):
        clauses = {key: clauses_for(self.database, key) for key in component}
        below = {
            goal.key
            for alternatives in clauses.values()
            for _, body in alternatives
            for goal in body
            if goal.key in self.proven
        }
        patterns = {key: self.patterns[key] for key in below}
        patterns |= success_patterns(clauses, patterns)
        constraints = {key: self.constraints[key] for key in below}
        constraints |= size_constraints(clauses, constraints)
        proven = {key: self.proven[key] for key in below} | {key: set() for key in component}
        facts = Facts(clauses, patterns, constraints, proven, frozenset(component))
        self._prove(component, facts)
        # Only now, so an interrupted analysis leaves nothing half done.
        for key in component:
            self.patterns[key] = patterns[key]
            self.constraints[key] = constraints[key]
            self.proven[key] = proven[key]

    def _prove(self, component, facts):
        """Add patterns to the call set until no more can be (figure 5.1)."""
        changed = True
        while changed:
            changed = False
            for key in component:
                known = facts.proven[key]
                every = product((False, True), repeat=key[1])
                for pattern in sorted(every, key=sum):  # least ground first
                    if pattern in known:
                        continue
                    if any(_covers(smaller, pattern) for smaller in known) or terminates(
                        key, pattern, facts
                    ):
                        known.add(pattern)
                        changed = True


def _covers(general, pattern):
    """Is ``pattern`` ground wherever ``general`` is?"""
    return all(ground or not needed for needed, ground in zip(general, pattern, strict=True))
