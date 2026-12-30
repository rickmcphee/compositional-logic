"""The termination test (thesis, section 5.6.5).

A query is a predicate, which of its arguments are ground, and how their sizes
are related.  Each clause for a query is followed through its body, taking the
leftmost goal known to terminate.  A call of the component being analysed gives
a query-mapping pair: how the sizes of the new call relate to those of the
query.  The test passes if every pair that calls its own query again, directly
or composed with others, has an argument that gets smaller.

At run time more may be ground than the analysis knows, so prioritised
resolution may take an earlier goal of the component first.  Each goal it could
take that way is checked at that point too.
"""

from dataclasses import dataclass, field
from itertools import product

from .budget import Budget
from .mapping import Mapping, Relation

MAX_PAIRS = 2000
MAX_COMPOSITIONS = 5000
MAX_STEPS = 1000  # partly evaluated clauses
MAX_NODES = 32  # arguments in one clause


@dataclass
class Facts:
    clauses: dict  # key -> [(head arguments, body literals)]
    patterns: dict  # key -> success patterns
    constraints: dict  # key -> size constraints
    proven: dict  # key -> patterns known to terminate
    component: frozenset  # the keys being analysed
    budget: Budget = field(default_factory=Budget)


@dataclass(frozen=True, slots=True)
class _Query:
    key: tuple
    pattern: tuple
    relations: frozenset


@dataclass(frozen=True, slots=True)
class _Pair:
    """A summary mapping over the query's arguments, then the new call's."""

    query: _Query
    key: tuple  # of the new call
    pattern: tuple
    relations: frozenset

    @property
    def split(self):
        return len(self.query.pattern)  # counting the parts of tuples

    @property
    def target(self):
        arguments = range(self.split, len(self.pattern))
        inside = frozenset(
            Relation(r.left - self.split, r.right - self.split, r.kind)
            for r in self.relations
            if r.left in arguments and r.right in arguments
        )
        return _Query(self.key, self.pattern[self.split :], inside)


class _Failed(Exception):
    pass


def _summary(mapping, nodes):
    """The colours and relations of ``nodes``; ``>`` only from a ground one."""
    pattern = mapping.pattern(nodes)
    relations = frozenset(r for r in mapping.relations(nodes) if r.kind == "=" or pattern[r.left])
    return pattern, relations


def _compose(first, second):
    """The pair for making ``first``'s call and then ``second``'s, or None."""
    split, middle = first.split, len(first.pattern) - first.split
    size = split + len(second.pattern)
    mapping = Mapping(size)
    for pair, nodes in ((first, range(split + middle)), (second, range(split, size))):
        mapping.blacken(nodes, pair.pattern)
        mapping.relate(nodes, pair.relations)
    if not mapping.propagate():
        return None
    ends = [*range(split), *range(split + middle, size)]
    return _Pair(first.query, second.key, *_summary(mapping, ends))


def _decreases(pair):
    """Has a recursive pair a forward positive cycle?"""
    mapping = Mapping(len(pair.pattern))
    nodes = range(len(pair.pattern))
    mapping.relate(nodes, pair.relations)
    for i in range(pair.split):  # each new argument at least as big as the old
        mapping.relate([pair.split + i, i], [Relation(0, 1, ">=")])
    return not mapping.propagate()


def _covers(general, pattern):
    """Is ``pattern`` ground wherever ``general`` is?"""
    return all(ground or not needed for needed, ground in zip(general, pattern, strict=True))


def _least(known, proven):
    """The least ground of the ``proven`` patterns that extend ``known``."""
    least = []
    for pattern in sorted((p for p in proven if _covers(known, p)), key=lambda p: (sum(p), p)):
        if not any(_covers(smaller, pattern) for smaller in least):
            least.append(pattern)
    return least


def _order(constraint):
    return sorted((r.left, r.right, r.kind) for r in constraint)


class _Test:
    def __init__(self, facts):
        self.facts = facts
        self.pending = []  # (mapping, query, body, goals taken)
        self.queries = set()
        self.pairs = set()
        self.by_query = {}  # query -> pairs that start there
        self.by_target = {}  # query -> pairs that end there
        self.compositions = 0
        self.steps = 0

    def expand(self, query):
        """Start on every clause that might answer ``query``."""
        self.queries.add(query)
        for head, body in self.facts.clauses[query.key]:
            # A variable predicate may be bound by then, and the engine prefer a
            # goal that was never checked.  So its clause cannot be trusted.
            if any(goal.key is None for goal in body):
                raise _Failed
            if len(head) + sum(len(goal.args) for goal in body) > MAX_NODES:
                raise _Failed
            mapping = Mapping.of([head, *(goal.args for goal in body)])
            self.facts.budget.mapping(mapping.size)
            mapping.relate(mapping.nodes(0), query.relations)
            mapping.blacken(mapping.nodes(0), query.pattern)
            if body and mapping.propagate(self.facts.budget):
                self.pending.append((mapping, query, body, frozenset()))

    def select(self, mapping, body, taken):
        """The leftmost goal known to terminate on what is ground, or None."""
        for i, goal in enumerate(body):
            if i in taken or goal.key is None:
                continue
            pattern = mapping.pattern(mapping.nodes(i + 1))
            if goal.negated and not all(pattern):
                continue
            if pattern in self.facts.proven.get(goal.key, ()):
                return i
        return None

    def call(self, mapping, query, goal, nodes):
        """Record the call of ``goal``, a member of the component."""
        ends = [*mapping.nodes(0), *nodes]
        self.add(_Pair(query, goal.key, *_summary(mapping, ends)))

    def called_earlier(self, mapping, query, body, taken, selected):
        """Goals before ``selected`` that may turn out ground enough to go first."""
        for i, goal in enumerate(body[:selected]):
            if i in taken or goal.key not in self.facts.component:
                continue
            nodes = mapping.nodes(i + 1)
            for pattern in _least(mapping.pattern(nodes), self.facts.proven[goal.key]):
                if goal.negated and not all(pattern):
                    continue
                more = mapping.copy()
                more.blacken(nodes, pattern)
                self.facts.budget.mapping(more.size)
                if more.propagate(self.facts.budget):
                    self.call(more, query, goal, nodes)

    def step(self, mapping, query, body, taken):
        i = self.select(mapping, body, taken)
        if i is None:
            raise _Failed  # floundered
        goal, nodes = body[i], mapping.nodes(i + 1)
        self.called_earlier(mapping, query, body, taken, i)
        if goal.key in self.facts.component:
            self.call(mapping, query, goal, nodes)
        taken = taken | {i}
        if len(taken) == len(body):
            return
        if goal.negated:
            self.pending.append((mapping, query, body, taken))
            return
        now = mapping.pattern(nodes)
        succeeding = sorted(p for p in self.facts.patterns[goal.key] if _covers(now, p))
        constraints = sorted(self.facts.constraints[goal.key], key=_order)
        for constraint, pattern in product(constraints, succeeding):
            after = mapping.copy()
            after.relate(nodes, constraint)
            after.blacken(nodes, pattern)
            self.facts.budget.mapping(after.size)
            if after.propagate(self.facts.budget):
                self.pending.append((after, query, body, taken))
                if len(self.pending) + self.steps > MAX_STEPS:
                    raise _Failed

    def add(self, pair):
        """Record ``pair`` and everything it composes into."""
        new = [pair]
        while new:
            pair = new.pop()
            if pair in self.pairs:
                continue
            target = pair.target
            if target == pair.query and not _decreases(pair):
                raise _Failed
            self.pairs.add(pair)
            if len(self.pairs) > MAX_PAIRS:
                raise _Failed
            self.by_query.setdefault(pair.query, []).append(pair)
            self.by_target.setdefault(target, []).append(pair)
            if target not in self.queries:
                self.expand(target)
            joins = [(pair, other) for other in self.by_query.get(target, ())]
            joins += [(other, pair) for other in self.by_target.get(pair.query, ())]
            for first, second in joins:
                self.compositions += 1
                if self.compositions > MAX_COMPOSITIONS:
                    raise _Failed
                self.facts.budget.mapping(len(first.pattern) + len(second.pattern))
                composed = _compose(first, second)
                if composed is not None:
                    new.append(composed)

    def run(self, query):
        self.expand(query)
        while self.pending:
            self.steps += 1
            if self.steps > MAX_STEPS:
                raise _Failed
            self.step(*self.pending.pop())


def terminates(key, pattern, facts):
    """Does every query of ``key`` with these arguments ground terminate?"""
    try:
        _Test(facts).run(_Query(key, pattern, frozenset()))
    except _Failed:
        return False
    return True
