"""Recognising a query that has been met before, whatever its variables are called."""

from .terms import Const, Var

_APPLY = "apply"  # comes before a function and its argument


class Keys:
    """Gives queries keys that can be compared with each other.

    Nothing met is kept whole.  A ground term is numbered by its parts, so equal
    ones share a number, and it is walked once however many queries carry it.
    Any other term is numbered by a path through a tree of the parts met so
    far, so terms that start alike share what they start with.
    """

    def __init__(self):
        self._owner = object()  # marks our numbers; terms that outlive us keep only this
        self._ground = {}  # (function, argument) -> number
        self._paths = {}  # (number of the path so far, next part) -> number

    def key(self, terms):
        """The same for two sequences of terms just when one is a renaming of the other.

        They must have the same number of terms.
        """
        names = {}
        return tuple(self._number(term, names) for term in terms)

    def _number(self, term, names):
        """Where the path of ``term`` ends.

        Its parts come in prefix order: a constant as itself, a variable as a
        negative number, a ground application as its number, and any other as
        ``_APPLY`` followed by its parts.  So no path is the start of another.
        """
        paths = self._paths
        end = 0
        stack = [term]
        while stack:
            term = stack.pop()
            if isinstance(term, Var):
                part = -1 - names.setdefault(term, len(names))
            elif isinstance(term, Const):
                part = term
            elif term.ground:
                part = self._ground_number(term)
            else:
                part = _APPLY
                stack.append(term.arg)
                stack.append(term.fun)
            end = paths.setdefault((end, part), len(paths) + 1)
        return end

    def _ground_number(self, term):
        """The number is noted on the term, and so goes when the term does."""
        stack = [term]
        while stack:
            current = stack[-1]
            if current.number is not None and current.number[0] is self._owner:
                stack.pop()
                continue
            parts = (current.fun, current.arg)
            unknown = [part for part in parts if self._part(part) is None]
            if unknown:
                stack.extend(unknown)
                continue
            pair = (self._part(current.fun), self._part(current.arg))
            current.number = self._owner, self._ground.setdefault(pair, len(self._ground))
            stack.pop()
        return term.number[1]

    def _part(self, term):
        """A constant as itself, an application as its number, or None if not yet known."""
        if isinstance(term, Const):
            return term
        if term.number is not None and term.number[0] is self._owner:
            return term.number[1]
        return None
