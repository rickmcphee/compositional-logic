"""The call set: which calls are known to terminate (thesis, section 5.5).

It is worked out as it is asked for, one component of the program at a time,
and kept for later questions.
"""

from .budget import Budget, Exhausted
from .constraints import size_constraints
from .instantiation import success_patterns
from .program import (
    MAX_ARITY,
    MAX_INSTANCES,
    TooMany,
    clauses_for,
    components,
    literal,
)
from .termination import Facts, terminates
from .tuples import every_pattern, expand, expand_pattern

BUDGET = 30_000_000  # units of work for one component; a few seconds
ALLOWANCE = 45_000_000  # units for all that one query asks about
_VISIT = 10_000  # units to find the components of one predicate


class _Analysis:
    """The call set worked out with one view of the arguments."""

    def __init__(self, layout):
        self.layout = layout  # key -> which arguments the parts are seen of
        self.patterns = {}  # key -> success patterns
        self.constraints = {}  # key -> size constraints
        self.proven = {}  # key -> patterns known to terminate
        self.given_up = set()  # predicates not to be tried again
        self.too_dear = set()  # written off: analysing them ran out of budget

    def analyse(self, database, component, allowance):
        """Add ``component`` to what is known.

        False, with nothing recorded, if the query's ``allowance`` ran out.
        """
        clauses = {key: clauses_for(database, key, self.layout) for key in component}
        below = {
            goal.key
            for alternatives in clauses.values()
            for _, body in alternatives
            for goal in body
            if goal.key in self.proven
        }
        budget = Budget(BUDGET, within=allowance)
        try:
            patterns = {key: self.patterns[key] for key in below}
            patterns |= success_patterns(clauses, patterns, budget)
            constraints = {key: self.constraints[key] for key in below}
            constraints |= size_constraints(clauses, constraints, budget)
            proven = {key: self.proven[key] for key in below}
            proven |= {key: set(self._every(key)) for key in component}
            facts = Facts(clauses, patterns, constraints, proven, frozenset(component), budget)
            self._prove(component, facts)
        except Exhausted:
            if allowance.units < 0:
                return False
            self.too_dear.update(component)
            # claim nothing, and assume anything of its successes
            patterns = {key: frozenset(self._every(key)) for key in component}
            constraints = {key: frozenset({frozenset()}) for key in component}
            proven = {key: set() for key in component}
        # ``proven`` marks a component as done, so it goes last and in one step:
        # an interrupted analysis then leaves nothing half done.
        self.patterns.update({key: patterns[key] for key in component})
        self.constraints.update({key: constraints[key] for key in component})
        self.proven.update({key: proven[key] for key in component})
        return True

    def _every(self, key):
        return every_pattern(self.layout(key))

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


class CallSet:
    """Two analyses: arguments whole, and with the parts of tuples seen.

    Each is sound by itself, so what either proves is proved.  Seeing parts
    proves what whole arguments cannot, but costs more and can lose a proof, so
    it is tried second.
    """

    def __init__(self, database):
        self.database = database
        self.whole = _Analysis(lambda key: (None,) * key[1])
        self.parts = _Analysis(database.layout)
        self.too_many = set()  # roots leading to too many instances to analyse
        self._components = {}  # root -> its components
        self.new_query()

    def new_query(self):
        """Give the query about to run its share of analysis."""
        self.allowance = Budget(ALLOWANCE)

    def terminates(self, key, pattern):
        """Is every call of ``key`` with these arguments ground known to end?"""
        if key[1] > MAX_ARITY:
            return False
        if self._ask(self.whole, key, pattern):
            return True
        lifted = expand(self.database.layout(key), pattern, lambda ground: (ground, ground))
        return self._ask(self.parts, key, lifted)

    def is_callable(self, goal):
        """May prioritized resolution prefer ``goal``?"""
        found = literal(goal, self.database.predicate_positions())
        if found.key is None or (found.negated and not goal.ground):
            return False
        if found.key[1] > MAX_ARITY:
            return False
        if self._ask(self.whole, found.key, tuple(arg.ground for arg in found.args)):
            return True
        layout = self.database.layout(found.key)
        return self._ask(self.parts, found.key, expand_pattern(layout, found.args))

    def _ask(self, analysis, key, pattern):
        if key in self.too_many or key in analysis.given_up:
            return False
        if key not in analysis.proven and not self._analyse(analysis, key):
            return False
        return pattern in analysis.proven[key]

    def _analyse(self, analysis, key):
        """Analyse all that ``key`` depends on.  False if that was given up."""
        if self.allowance.units <= 0:
            return False
        try:
            found = self._found(key)
            if analysis is self.parts and not self._worth_seeing(found):
                analysis.given_up.add(key)
                return False
            for component in found:
                if component[0] not in analysis.proven and not analysis.analyse(
                    self.database, component, self.allowance
                ):
                    return False
        except Exhausted:  # the allowance ran out between components
            return False
        return True

    def _worth_seeing(self, found):
        """Can the parts of tuples add anything, at a price worth paying?"""
        members = [key for component in found for key in component]
        if any(key in self.whole.too_dear for key in members):
            return False  # seeing parts only costs more
        return any(any(self.database.layout(key)) for key in members)

    def _found(self, root):
        if root not in self._components:
            try:
                found = components(self.database, root)
            except TooMany:
                self.too_many.add(root)
                self.allowance.spend(MAX_INSTANCES * _VISIT)
                raise Exhausted from None
            self.allowance.spend(_VISIT * sum(len(component) for component in found))
            self._components[root] = found
        return self._components[root]

    def reached(self, keys):
        """What has been found out about ``keys`` and all they depend on.

        Gives each predicate the least ground patterns proved for it; a pattern
        more ground than one of those is proved too.  Nothing is analysed here.
        """
        found = {}
        for key in keys:
            if key[1] <= MAX_ARITY and key not in self.too_many:
                try:
                    for component in self._components.get(key) or components(self.database, key):
                        for other in component:
                            if other in self.whole.proven or other in self.parts.proven:
                                found[other] = self._proved(other)
                    continue
                except TooMany:
                    pass
            found[key] = []
        # shapes hold None, which does not sort against them
        ordered = sorted(found, key=lambda key: (key[0], key[1], repr(key[2:])))
        return {key: least(found[key]) for key in ordered}

    def _proved(self, key):
        """What either analysis proves, over the arguments and their parts."""
        layout = self.database.layout(key)
        lifted = (
            expand(layout, pattern, lambda ground: (ground, ground))
            for pattern in self.whole.proven.get(key, ())
        )
        return {*self.parts.proven.get(key, ()), *lifted}


def least(patterns):
    """Those of the patterns that ask for no more than another does."""
    kept = []
    for pattern in sorted(patterns, key=lambda p: (sum(p), [not ground for ground in p])):
        if not any(_covers(smaller, pattern) for smaller in kept):
            kept.append(pattern)
    return kept


def _covers(general, pattern):
    """Is ``pattern`` ground wherever ``general`` is?"""
    return all(ground or not needed for needed, ground in zip(general, pattern, strict=True))
