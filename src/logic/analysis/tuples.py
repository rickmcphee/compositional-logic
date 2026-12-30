"""The parts of a tuple, which the analysis sees beside the whole.

Where every clause head of a predicate has a tuple, the analysis works with that
argument followed by its two parts.  This goes beyond the thesis.  The whole is
kept, because a caller may pass something that is not a tuple; then a part is
exactly as ground as the whole, and nothing else is assumed about it.

A *layout* is ``None`` for an argument left whole, or the layouts of its parts.
"""

from dataclasses import dataclass, field
from itertools import product

from ..terms import App, Const, Var, substitute, variables

PAIR = Const("pair")


@dataclass(frozen=True, slots=True)
class PartVar(Var):
    """A clause variable, or a part.  It is ground when all of ``of`` is."""

    of: list = field(default_factory=list, compare=False)  # empty: just itself


def pair_parts(term):
    """``(first, second)`` of a tuple, or None."""
    if isinstance(term, App) and isinstance(term.fun, App) and term.fun.fun == PAIR:
        return term.fun.arg, term.arg
    return None


def leaves(term):
    """The variables that must all be ground for ``term`` to be."""
    found = set()
    work = variables([term])
    while work:
        var = work.pop()
        if isinstance(var, PartVar) and var.of:
            work.extend(variables(var.of))
        else:
            found.add(var)
    return found


def layout_of(columns, limit):
    """The layout of each argument, from the terms the clause heads have there.

    No argument is split if that would leave more than ``limit`` parts that are
    not split further.
    """
    count = len(columns)
    top = [None] * count
    work = [(top, i, column) for i, column in enumerate(columns)]
    while work:
        holder, i, column = work.pop()
        split = [pair_parts(term) for term in column]
        if not split or None in split:
            continue
        count += 1  # one leaf becomes two
        if count > limit:
            return (None,) * len(columns)
        holder[i] = [None, None]
        work.extend((holder[i], side, [parts[side] for parts in split]) for side in (0, 1))
    return tuple(_frozen(entry) for entry in top)


def _frozen(entry):
    return None if entry is None else (_frozen(entry[0]), _frozen(entry[1]))  # at most `limit` deep


def expand(layout, args, parts):
    """Each argument followed by its parts, as ``parts(term)`` gives them."""
    found = []
    work = list(zip(layout, args, strict=True))[::-1]
    while work:
        entry, term = work.pop()
        found.append(term)
        if entry is not None:
            work.extend(zip(entry[::-1], parts(term)[::-1], strict=True))
    return tuple(found)


def expand_pattern(layout, args):
    """What is ground of the arguments of a goal about to be run."""
    return tuple(t.ground for t in expand(layout, args, lambda t: pair_parts(t) or (t, t)))


def every_pattern(layout):
    """Every pattern there can be: a whole is ground just when its parts are."""
    return [_fill(layout, grounds) for grounds in product((False, True), repeat=_count(layout))]


def _count(layout):
    """How many parts that are not split further."""
    return sum(1 if entry is None else _count(entry) for entry in layout)


def _fill(layout, grounds):
    remaining = iter(grounds)
    found = []

    def one(entry):
        if entry is None:
            found.append(next(remaining))
            return found[-1]
        place = len(found)
        found.append(False)
        both = [one(side) for side in entry]  # both, even if the first is not ground
        found[place] = all(both)
        return found[place]

    for entry in layout:
        one(entry)
    return tuple(found)


def clause_expander(head, body):
    """A clause ready to be expanded: ``(head, body, parts)``.

    ``head`` and ``body`` are the clause's head arguments and goals with their
    variables made splittable; ``parts(term)`` gives a term's parts, the same
    ones wherever the same variable is split.
    """
    renaming = {v: PartVar(v.name, v.id) for v in variables((*head, *body))}
    head = tuple(substitute(t, renaming) for t in head)
    body = tuple(substitute(t, renaming) for t in body)
    made = 0

    def parts(term):
        nonlocal made
        found = pair_parts(term)
        if found:
            return found
        if isinstance(term, PartVar) and len(term.of) == 2:
            return term.of
        made += 1
        fresh = (PartVar(f".{made}a", -3), PartVar(f".{made}b", -3))
        if isinstance(term, PartVar) and not term.of:
            term.of.extend(fresh)
            return fresh
        for part in fresh:  # as ground as the term, and nothing more
            part.of.append(term)
        return fresh

    return head, body, parts
