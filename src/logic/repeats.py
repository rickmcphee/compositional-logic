"""Recognising a query that has been met before, whatever its variables are called."""

from .terms import App, Const, Var

_APPLY = "apply"  # comes before a function and its argument

# Parts of a query, ground terms counting as one, up to which it is simply
# written out.  Past that, looking for equal parts is worth twice the time.
WRITTEN_OUT = 10_000


class Keys:
    """Gives queries keys that can be compared with each other.

    A ground term is numbered by its parts, so equal ones share a number, and it
    is walked once however many queries carry it.  The rest of a query is walked
    each time.  The parts of a query make a path through a tree of those met so
    far, so terms that start alike share what they start with.

    Terms note their numbers for one ``Keys`` at a time.  Two searches run in
    turn over the same large terms get right answers, but number them again.
    """

    def __init__(self):
        self._owner = object()  # marks our numbers; terms that outlive us keep only this
        self._ground = {}  # (function, argument) -> number
        self._paths = {}  # (number of the path so far, next part) -> number

    def key(self, terms):
        """The same for two sequences of terms just when one is a renaming of the other.

        They must have the same number of terms.  Terms can share so many parts
        that they could never be written out, so a long query names equal parts
        instead.  Renaming does not change how long a query is, so both of two
        such sequences are treated the same way.
        """
        found = self._parts(terms)
        if found is None:
            return "named", *map(self._path, self._parts(terms, self._same(terms)))
        return tuple(map(self._path, found))

    def _path(self, parts):
        """Where the path of one term ends.  No term's path is the start of another's."""
        paths, end = self._paths, 0
        for part in parts:
            end = paths.setdefault((end, part), len(paths) + 1)
        return end

    def _parts(self, terms, same=None):
        """The parts of each term, or None if there are more than ``WRITTEN_OUT``.

        They come in prefix order: a constant as itself, a variable as a
        negative number, a ground application as its number, and any other as
        ``_APPLY`` followed by its parts.  Given ``same``, there is no limit, and
        an application equal to an earlier one is ``(its place,)`` instead.
        """
        names, places, found, count = {}, {}, [], 0
        for term in terms:
            parts = []
            stack = [term]
            while stack:
                term = stack.pop()
                count += 1
                if same is None and count > WRITTEN_OUT:
                    return None
                if isinstance(term, Var):
                    parts.append(-1 - names.setdefault(term, len(names)))
                elif isinstance(term, Const):
                    parts.append(term)
                elif term.ground:
                    parts.append(self._ground_number(term))
                elif same is not None and same[id(term)] in places:
                    parts.append((places[same[id(term)]],))
                else:
                    if same is not None:
                        places[same[id(term)]] = len(places)
                    parts.append(_APPLY)
                    stack.append(term.arg)
                    stack.append(term.fun)
            found.append(parts)
        return found

    def _same(self, terms):
        """``id`` of each application with variables -> a number, equal for equal terms."""
        same, numbers = {}, {}
        stack = list(terms)
        while stack:
            term = stack[-1]
            if not isinstance(term, App) or term.ground or id(term) in same:
                stack.pop()
                continue
            parts = []
            for part in (term.fun, term.arg):
                if isinstance(part, App):
                    if part.ground:
                        part = self._ground_number(part)
                    elif id(part) in same:
                        part = (same[id(part)],)
                    else:
                        stack.append(part)
                        continue
                parts.append(part)
            if len(parts) == 2:
                same[id(term)] = numbers.setdefault(tuple(parts), len(numbers))
                stack.pop()
        return same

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
