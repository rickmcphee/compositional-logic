"""Term sizes, kept symbolic (thesis, section 5.2).

The size of a term is the number of applications in it.  A variable stands for
an unknown size, so a norm is a constant plus a multiple of each variable, and
stays exact however the variables are later bound.
"""

from dataclasses import dataclass

from ..terms import Var, spine


@dataclass(frozen=True, slots=True)
class Norm:
    constant: int
    variables: frozenset  # of (Var, coefficient), no coefficient zero

    def __add__(self, other):
        counts = dict(self.variables)
        for var, count in other.variables:
            counts[var] = counts.get(var, 0) + count
        return Norm(
            self.constant + other.constant,
            frozenset((var, count) for var, count in counts.items() if count),
        )

    def __neg__(self):
        return Norm(-self.constant, frozenset((var, -count) for var, count in self.variables))

    def __sub__(self, other):
        return self + -other

    @property
    def is_zero(self):
        return self.constant == 0 and not self.variables

    @property
    def is_natural(self):
        """Never negative."""
        return self.constant >= 0 and all(count > 0 for _, count in self.variables)

    @property
    def is_positive(self):
        """Always greater than zero."""
        return self.constant > 0 and self.is_natural


def term_size(term):
    constant, counts = 0, {}
    stack = [term]
    while stack:
        head, args = spine(stack.pop())
        constant += len(args)
        if isinstance(head, Var):
            counts[head] = counts.get(head, 0) + 1
        stack.extend(args)
    return Norm(constant, frozenset(counts.items()))
