"""The termination test (thesis, section 5.6.5).

A query is a predicate, which of its arguments are ground, and how their sizes
are related.  Each clause for a query is followed through its body, choosing
goals as prioritised resolution would.  A goal not yet known to terminate gives
a query-mapping pair: how the sizes of the new call relate to those of the
query.  The test passes if every pair that calls its own query again, directly
or composed with others, has an argument that gets smaller.
"""

from dataclasses import dataclass
from itertools import product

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
        return self.query.key[1]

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


class _Test:
    def __init__(self, facts):
        self.facts = facts
        self.pending = []  # (mapping, query, body, goals taken)
        self.queries = set()
        self.pairs = {}  # an ordered set
        self.compositions = 0
        self.steps = 0

    def expand(self, query):
        """Start on every clause that might answer ``query``."""
        self.queries.add(query)
        for head, body in self.facts.clauses[query.key]:
            if len(head) + sum(len(goal.args) for goal in body) > MAX_NODES:
                raise _Failed
            mapping = Mapping.of([head, *(goal.args for goal in body)])
            mapping.relate(mapping.nodes(0), query.relations)
            mapping.blacken(mapping.nodes(0), query.pattern)
            if body and mapping.propagate():
                self.pending.append((mapping, query, body, frozenset()))

    def select(self, mapping, body, taken):
        """``(index, known to terminate)`` of the next goal, or None."""
        recursive = None
        for i, goal in enumerate(body):
            if i in taken or goal.key is None:
                continue
            pattern = mapping.pattern(mapping.nodes(i + 1))
            if goal.negated and not all(pattern):
                continue
            if pattern in self.facts.proven.get(goal.key, ()):
                return i, True
            if recursive is None and goal.key in self.facts.component:
                recursive = i, False
        return recursive

    def step(self, mapping, query, body, taken):
        selected = self.select(mapping, body, taken)
        if selected is None:
            raise _Failed  # floundered
        i, proven = selected
        goal, nodes = body[i], mapping.nodes(i + 1)
        if not proven:
            ends = [*mapping.nodes(0), *nodes]
            self.add(_Pair(query, goal.key, *_summary(mapping, ends)))
        taken = taken | {i}
        if len(taken) == len(body):
            return
        if goal.negated:
            self.pending.append((mapping, query, body, taken))
            return
        now = mapping.pattern(nodes)
        succeeding = [
            pattern
            for pattern in self.facts.patterns[goal.key]
            if all(after or not before for before, after in zip(now, pattern, strict=True))
        ]
        for constraint, pattern in product(self.facts.constraints[goal.key], succeeding):
            after = mapping.copy()
            after.relate(nodes, constraint)
            after.blacken(nodes, pattern)
            if after.propagate():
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
            if pair.target == pair.query and not _decreases(pair):
                raise _Failed
            self.pairs[pair] = None
            if len(self.pairs) > MAX_PAIRS:
                raise _Failed
            if pair.target not in self.queries:
                self.expand(pair.target)
            for other in list(self.pairs):
                for first, second in ((pair, other), (other, pair)):
                    if first.target == second.query:
                        self.compositions += 1
                        if self.compositions > MAX_COMPOSITIONS:
                            raise _Failed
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
