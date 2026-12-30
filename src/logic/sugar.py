"""Turn shorthand into plain terms and goals, while the parser builds a clause.

Arithmetic such as ``A+B`` stands for a goal, but where that goal goes depends
on the clause around it.  So ``arithmetic`` leaves a marker, ``$+ A B``, and
``flatten`` replaces the markers once the whole clause has been read.
"""

from dataclasses import dataclass, field
from itertools import count

from .layout import ParseError
from .terms import App, Const, Var, app, spine

ZERO, SUCC, PAIR, NOT = map(Const, ("z", "s", "pair", "not"))
COMPARISONS = {"<": "lt", "<=": "leq", ">=": "geq", ">": "gt"}
DATA = {"cons": 2, "pair": 2, "s": 1}  # constructors, and their arguments
# No source can write a name with a `$`, so a marker is never a user's term.
MARKERS = {"$+": Const("add"), "$-": Const("sub"), "$*": Const("mul"), "$/": Const("div")}


@dataclass(frozen=True, slots=True)
class Marker(Const):
    """The head of a marker, which remembers where its symbol was written."""

    line: int = field(default=0, compare=False)


@dataclass(frozen=True, slots=True)
class Equation:
    """The goal ``call output``, kept apart as their arithmetic goes either side."""

    call: object
    output: object


def is_marker(term):
    return isinstance(term, App) and isinstance(term.fun, App) and isinstance(term.fun.fun, Marker)


def marked_call(marker):
    """``$+ A B`` -> ``add (A,B)``."""
    return App(MARKERS[marker.fun.fun.name], app(PAIR, marker.fun.arg, marker.arg))


def is_data(term):
    """Whether ``term`` is a value, rather than a call."""
    if isinstance(term, (Var, Const)):
        return True
    head, args = spine(term)
    return isinstance(head, Const) and DATA.get(head.name) == len(args)


def equation(left, right):
    """The goal ``left = right``: a call gets ``right`` as its output."""
    if is_marker(left):
        return Equation(marked_call(left), right)
    return Equation(App(Const("id"), left) if is_data(left) else left, right)


def comparison(left, operator, right):
    return app(Const(COMPARISONS[operator]), left, right)


def plus(n, term):
    """``n+term``: ``s`` applied ``n`` times to ``term``."""
    for _ in range(n):
        term = App(SUCC, term)
    return term


def arithmetic(left, operator, right, line):
    """``left operator right``: a term if it adds a number, or else a marker."""
    if operator == "+":
        # Peel both sides together, so that a long sum of numbers takes linear time.
        n, a, b = 0, left, right
        while a != ZERO and b != ZERO:
            a_more = isinstance(a, App) and a.fun == SUCC
            b_more = isinstance(b, App) and b.fun == SUCC
            if not (a_more or b_more):
                return app(Marker("$+", line), left, right)
            n += 1
            a = a.arg if a_more else None  # None: not a number
            b = b.arg if b_more else None
        return plus(n, left if b == ZERO else right)
    return app(Marker("$" + operator, line), left, right)


def flatten(term, goals, fresh):
    """``term`` with a new variable for each marker, whose goal joins ``goals``.

    Inner expressions come first, and then left to right.
    """
    results = []
    stack = [(term, False)]
    while stack:
        term, rebuild = stack.pop()
        if rebuild:
            arg, fun = results.pop(), results.pop()
            if fun is not term.fun or arg is not term.arg:
                term = App(fun, arg)
            if is_marker(term):
                variable = Var(f"_{next(fresh)}")
                goals.append(App(marked_call(term), variable))
                term = variable
            results.append(term)
        elif isinstance(term, App):
            stack += [(term, True), (term.arg, False), (term.fun, False)]
        else:
            results.append(term)
    return results[0]


def needs_goals(term):
    goals = []
    flatten(term, goals, count(1))
    return bool(goals)


def check_goal(goal):
    while isinstance(goal, App) and goal.fun == NOT:
        goal = goal.arg
    head = spine(goal)[0]
    if isinstance(head, Marker):
        raise ParseError(head.line, "arithmetic is not a goal; give its result, as in `M+N = K`")


def expand(goals, line, fresh):
    """``goals`` as plain terms, with the goals that their arithmetic needs."""
    out = []
    for goal in goals:
        if isinstance(goal, Equation):
            check_goal(goal.call)
            if spine(goal.call)[0] == NOT:
                advice = "write it inside, as in `not (p A B)`"
                raise ParseError(line, f"`not` has no output; {advice}")
            call, after = flatten(goal.call, out, fresh), []
            out.append(App(call, flatten(goal.output, after, fresh)))
            out += after
        else:
            check_goal(goal)
            out.append(flatten(goal, out, fresh))
    return out


def expand_clause(head, output, goals, line):
    """The head and body of a clause, given its head's output, or None."""
    fresh = count(1)
    before, after = [], []
    head = flatten(head, before, fresh)
    if output is not None:
        head = App(head, flatten(output, after, fresh))
    return head, (*before, *expand(goals, line, fresh), *after)
