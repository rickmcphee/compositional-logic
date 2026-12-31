"""Curried first-order terms, substitution and unification.

A term is a constant, a variable, or the application of one term to another
(thesis, Definition 3.1).  Every function here walks terms with an explicit
stack, so long lists and large numbers cannot exhaust Python's recursion limit.
"""

from dataclasses import dataclass


@dataclass(frozen=True, slots=True)
class Const:
    name: str

    ground = True


@dataclass(frozen=True, slots=True)
class Var:
    name: str
    id: int = 0  # 0 for variables as written; renaming gives fresh ids

    ground = False


class App:
    __slots__ = ("fun", "arg", "ground", "number")

    def __init__(self, fun, arg):
        self.fun = fun
        self.arg = arg
        self.ground = fun.ground and arg.ground
        self.number = None  # for repeats.Keys: (whose number it is, the number)


Term = Const | Var | App


def app(head, *args):
    for arg in args:
        head = App(head, arg)
    return head


def spine(term):
    """Split ``f a b`` into ``(f, [a, b])``."""
    args = []
    while isinstance(term, App):
        args.append(term.arg)
        term = term.fun
    args.reverse()
    return term, args


def equal(a, b):
    stack = [(a, b)]
    while stack:
        a, b = stack.pop()
        if a is b:
            continue
        if isinstance(a, App) and isinstance(b, App):
            stack.append((a.fun, b.fun))
            stack.append((a.arg, b.arg))
        elif isinstance(a, App) or a != b:
            return False
    return True


def variables(terms):
    """The variables of some terms, in order of first appearance."""
    found = {}
    stack = list(reversed(terms))
    while stack:
        term = stack.pop()
        if isinstance(term, Var):
            found[term] = None
        elif isinstance(term, App) and not term.ground:
            stack.append(term.arg)
            stack.append(term.fun)
    return list(found)


def _walk(term, subst):
    while isinstance(term, Var) and term in subst:
        term = subst[term]
    return term


def _occurs(var, term, subst):
    stack, seen = [term], set()
    while stack:
        term = _walk(stack.pop(), subst)
        if term == var:
            return True
        if isinstance(term, App) and not term.ground and id(term) not in seen:
            seen.add(id(term))
            stack.append(term.fun)
            stack.append(term.arg)
    return False


def unify(a, b):
    """A most general unifier of ``a`` and ``b``, or None.

    The result is triangular: bound values may mention other bound variables,
    so apply it with ``substitute``.
    """
    subst = {}
    stack = [(a, b)]
    while stack:
        a, b = stack.pop()
        a, b = _walk(a, subst), _walk(b, subst)
        if a is b:
            continue
        # Bind the newer variable, so answers keep the names the user wrote.
        if isinstance(b, Var) and (not isinstance(a, Var) or b.id > a.id):
            a, b = b, a
        if isinstance(a, Var):
            if a == b:
                continue
            if _occurs(a, b, subst):
                return None
            subst[a] = b
        elif isinstance(a, App) and isinstance(b, App):
            stack.append((a.arg, b.arg))
            stack.append((a.fun, b.fun))
        elif isinstance(a, App) or a != b:
            return None
    return subst


def substitute(term, subst):
    """``term`` with every bound variable replaced, sharing unchanged parts."""
    if term.ground:
        return term
    done = {}  # id of an application -> its result
    results = []
    stack = [(term, False)]
    while stack:
        term, rebuild = stack.pop()
        if rebuild:
            arg, fun = results.pop(), results.pop()
            same = fun is term.fun and arg is term.arg
            done[id(term)] = term if same else App(fun, arg)
            results.append(done[id(term)])
            continue
        term = _walk(term, subst)
        if term.ground or isinstance(term, Var):
            results.append(term)
        elif id(term) in done:
            results.append(done[id(term)])
        else:
            stack.append((term, True))
            stack.append((term.arg, False))
            stack.append((term.fun, False))
    return results[0]
