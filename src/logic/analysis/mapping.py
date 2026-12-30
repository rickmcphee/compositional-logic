"""Relations between the sizes of the arguments of some literals (thesis, 5.6.3).

A mapping has one node for each argument.  For an ordered pair of nodes it keeps
a lower bound on ``size(u) - size(v)``; a node is black once its argument is
known to be ground.
"""

from dataclasses import dataclass

from .norm import Norm, term_size
from .tuples import leaves

_ZERO = Norm(0, frozenset())
_ONE = Norm(1, frozenset())


@dataclass(frozen=True, slots=True)
class Relation:
    left: int
    right: int
    kind: str  # "=" (with left < right), ">", or ">=" to add a bound of zero


class Mapping:
    def __init__(self, size):
        self.size = size
        self.bounds = {}  # (u, v) -> a lower bound of size(u) - size(v)
        # of each node's term; a node with no term has an unknown of its own
        self.variables = [frozenset((node,)) for node in range(size)]
        self.black = [False] * size
        # (u, v) -> size(u) - size(v), where the terms alone do not say which is bigger
        self.empty = {}
        self._spans = [range(size)]

    @classmethod
    def of(cls, literals):
        """A mapping over the arguments of ``literals``, in order."""
        terms = [term for literal in literals for term in literal]
        mapping = cls(len(terms))
        mapping._spans, start = [], 0
        for literal in literals:
            mapping._spans.append(range(start, start + len(literal)))
            start += len(literal)
        mapping.variables = [frozenset(leaves(term)) for term in terms]
        sizes = [term_size(term) for term in terms]
        for u in range(len(terms)):
            for v in range(u + 1, len(terms)):
                difference = sizes[u] - sizes[v]
                if difference.is_natural or (-difference).is_natural:
                    mapping.bounds[u, v] = difference
                    mapping.bounds[v, u] = -difference
                else:
                    mapping.empty[u, v] = difference
                    mapping.empty[v, u] = -difference
        return mapping

    def nodes(self, i):
        return self._spans[i]

    def copy(self):
        other = Mapping(self.size)
        other.bounds = dict(self.bounds)
        other.variables = self.variables
        other.empty = self.empty
        other.black = list(self.black)
        other._spans = self._spans
        return other

    def _bound(self, u, v, bound):
        # That a difference is at least itself says nothing, and stored it would
        # keep out a bound that says something.
        if bound == self.empty.get((u, v)):
            return
        old = self.bounds.get((u, v))
        if old is None or (bound - old).is_positive:
            self.bounds[u, v] = bound

    def relate(self, nodes, relations):
        """Add ``relations``, whose positions index into ``nodes``."""
        for relation in relations:
            u, v = nodes[relation.left], nodes[relation.right]
            self._bound(u, v, _ONE if relation.kind == ">" else _ZERO)
            if relation.kind == "=":
                self._bound(v, u, _ZERO)

    def blacken(self, nodes, pattern):
        for node, ground in zip(nodes, pattern, strict=True):
            self.black[node] = self.black[node] or ground

    def propagate(self, budget=None):
        """Close the bounds and the colours; False if the sizes are impossible."""
        bounds, size = self.bounds, self.size
        work = 0  # the arithmetic, far dearer once the sizes have many variables
        for k in range(size):
            for u in range(size):
                first = bounds.get((u, k))
                if first is None:
                    continue
                for v in range(size):
                    second = bounds.get((k, v))
                    if second is not None:
                        work += 1 + max(0, len(first.variables) + len(second.variables) - 4) ** 3
                        self._bound(u, v, first + second)
        if budget is not None:
            budget.spend(work)
        if any(bounds.get((u, u), _ZERO).is_positive for u in range(size)):
            return False
        self._spread_black()
        return True

    def _spread_black(self):
        ground = set()
        changed = True
        while changed:
            changed = False
            for node in range(self.size):
                if self.black[node]:
                    if not self.variables[node] <= ground:
                        ground |= self.variables[node]
                        changed = True
                elif self.variables[node] <= ground or self._bounded(node):
                    self.black[node] = changed = True

    def _bounded(self, node):
        """Is this node no larger than a ground one?"""
        return any(
            self.black[u] and self.bounds.get((u, node), -_ONE).is_natural for u in range(self.size)
        )

    def pattern(self, nodes):
        return tuple(self.black[node] for node in nodes)

    def relations(self, nodes):
        """The relations between ``nodes``, as positions within them."""
        found = set()
        for i, u in enumerate(nodes):
            for j, v in enumerate(nodes):
                if i == j or (bound := self.bounds.get((u, v))) is None:
                    continue
                if bound.is_positive:
                    found.add(Relation(i, j, ">"))
                elif i < j and bound.is_zero and self.bounds.get((v, u), _ONE).is_zero:
                    found.add(Relation(i, j, "="))
        return frozenset(found)
