"""The call set: which calls are known to terminate (thesis, section 5.5).

It is worked out as it is asked for, one component of the program at a time,
and kept for later questions.
"""

from .budget import Budget, Exhausted
from .constraints import size_constraints
from .instantiation import success_patterns
from .program import MAX_ARITY, TooMany, clauses_for, components, literal
from .termination import Facts, terminates
from .tuples import every_pattern, expand_pattern

BUDGET = 30_000_000  # units of work for one component; a few seconds


class CallSet:
    def __init__(self, database):
        self.database = database
        self.patterns = {}  # key -> success patterns
        self.constraints = {}  # key -> size constraints
        self.proven = {}  # key -> patterns known to terminate
        self.too_many = set()  # roots leading to too many instances to analyse

    def terminates(self, key, pattern):
        """Is every call of ``key`` with these arguments ground known to end?"""
        if key[1] > MAX_ARITY or key in self.too_many:
            return False
        if key not in self.proven:
            try:
                found = components(self.database, key)
            except TooMany:
                self.too_many.add(key)
                return False
            for component in found:
                if component[0] not in self.proven:
                    self._analyse(component)
        return pattern in self.proven[key]

    def reached(self, keys):
        """What has been found out about ``keys`` and all they depend on.

        Gives each predicate the least ground patterns proved for it; a pattern
        more ground than one of those is proved too.  Nothing is analysed here.
        """
        found = set()
        for key in keys:
            if key[1] > MAX_ARITY or key in self.too_many:
                found.add(key)
                continue
            for component in components(self.database, key):
                found.update(other for other in component if other in self.proven)
        # shapes hold None, which does not sort against them
        ordered = sorted(found, key=lambda key: (key[0], key[1], repr(key[2:])))
        return {key: _least(self.proven.get(key, ())) for key in ordered}

    def is_callable(self, goal):
        """May prioritised resolution prefer ``goal``?"""
        found = literal(goal, self.database.predicate_positions())
        if found.key is None or (found.negated and not goal.ground):
            return False
        if found.key[1] > MAX_ARITY:
            return False
        parts = self.database.layout(found.key)
        return self.terminates(found.key, expand_pattern(parts, found.args))

    def _analyse(self, component):
        clauses = {key: clauses_for(self.database, key) for key in component}
        below = {
            goal.key
            for alternatives in clauses.values()
            for _, body in alternatives
            for goal in body
            if goal.key in self.proven
        }
        budget = Budget(BUDGET)
        try:
            patterns = {key: self.patterns[key] for key in below}
            patterns |= success_patterns(clauses, patterns, budget)
            constraints = {key: self.constraints[key] for key in below}
            constraints |= size_constraints(clauses, constraints, budget)
            proven = {key: self.proven[key] for key in below}
            proven |= {key: set(self._every(key)) for key in component}
            facts = Facts(clauses, patterns, constraints, proven, frozenset(component), budget)
            self._prove(component, facts)
        except Exhausted:  # claim nothing, and assume anything of its successes
            patterns = {key: frozenset(self._every(key)) for key in component}
            constraints = {key: frozenset({frozenset()}) for key in component}
            proven = {key: set() for key in component}
        # ``proven`` marks a component as done, so it goes last and in one step:
        # an interrupted analysis then leaves nothing half done.
        self.patterns.update({key: patterns[key] for key in component})
        self.constraints.update({key: constraints[key] for key in component})
        self.proven.update({key: proven[key] for key in component})

    def _every(self, key):
        return every_pattern(self.database.layout(key))

    def _prove(self, component, facts):
        """Start by claiming every pattern, and drop those that fail the test.

        A test relies on the patterns still claimed, so repeat until none drops.
        A pattern that fails takes every less ground one with it. The less ground
        go first: while claimed, they make the test of the others stricter.
        """
        changed = True
        while changed:
            changed = False
            for key in component:
                claimed = facts.proven[key]
                for pattern in sorted(self._every(key), key=sum):  # least ground first
                    if pattern in claimed and not terminates(key, pattern, facts):
                        claimed -= {less for less in claimed if _covers(less, pattern)}
                        changed = True


def _least(patterns):
    least = []
    for pattern in sorted(patterns, key=lambda p: (sum(p), [not ground for ground in p])):
        if not any(_covers(smaller, pattern) for smaller in least):
            least.append(pattern)
    return least


def _covers(general, pattern):
    """Is ``pattern`` ground wherever ``general`` is?"""
    return all(ground or not needed for needed, ground in zip(general, pattern, strict=True))
