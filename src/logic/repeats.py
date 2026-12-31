"""Recognising a query that has been met before, whatever its variables are called."""

from .terms import App, Const, Var

_APPLY = "apply"  # comes before a function and its argument


class Keys:
    """Gives queries keys that can be compared with each other.

    Equal ground terms share a number, and each is walked once however many
    queries carry it, so a long list costs nothing after the first time.
    """

    def __init__(self):
        self._of_parts = {}  # (function, argument) -> number
        self._of_object = {}  # id of a ground application -> (number, the application)

    def key(self, terms):
        """The same for two sequences of terms just when one is a renaming of the other.

        They must have the same number of terms.  The parts come in prefix
        order: a constant as itself, a variable as a negative number, a ground
        application as its number, and any other as ``_APPLY`` and its parts.
        """
        key, names = [], {}
        stack = list(reversed(terms))
        while stack:
            term = stack.pop()
            if isinstance(term, Var):
                key.append(-1 - names.setdefault(term, len(names)))
            elif isinstance(term, App) and not term.ground:
                key.append(_APPLY)
                stack.append(term.arg)
                stack.append(term.fun)
            else:
                key.append(self._ground(term))
        return tuple(key)

    def _ground(self, term):
        if isinstance(term, Const):
            return term
        numbers = self._of_object
        stack = [term]
        while stack:
            current = stack[-1]
            if id(current) in numbers:
                stack.pop()
                continue
            parts = (current.fun, current.arg)
            unknown = [p for p in parts if isinstance(p, App) and id(p) not in numbers]
            if unknown:
                stack.extend(unknown)
                continue
            fun, arg = (p if isinstance(p, Const) else numbers[id(p)][0] for p in parts)
            number = self._of_parts.setdefault((fun, arg), len(self._of_parts))
            # Kept with the term: Python may give the id of a freed object to another.
            numbers[id(current)] = number, current
            stack.pop()
        return numbers[id(term)][0]
