"""The program as the analysis sees it: predicates, and which depend on which.

A predicate is a name and a number of arguments.  A goal given predicates as
arguments, such as ``map succ X Y``, is an *instance* of a first-order
predicate: its key is ``(name, data arguments, shape)``, where the shape says
which predicate stands where, and its arguments are the data left over,
including the data inside those predicates.  The analysis handles one strongly
connected component of the dependency graph at a time.
"""

from dataclasses import dataclass

from ..terms import Const, Var, app, spine, substitute, unify
from .tuples import clause_expander, expand, layout_of

MAX_ARITY = 8  # also stops a definition growing its own arity without end
MAX_SHAPE = 32  # predicates inside the arguments of one goal
MAX_INSTANCES = 200  # instances met while finding the components of one root

_NOT = Const("not")


class TooMany(Exception):
    """A root predicate leads to more instances than the analysis will take on."""


@dataclass(frozen=True, slots=True)
class Literal:
    key: tuple | None  # (name, data count) or with a shape; None when unknown
    args: tuple  # the data arguments
    negated: bool = False


def literal(goal, positions):
    """``goal`` as the analysis sees it, given which arguments are predicates."""
    head, args = spine(goal)
    negated = False
    while head == _NOT and len(args) == 1:
        negated = True
        head, args = spine(args[0])
    named = None if isinstance(head, Var) or head == _NOT else _shape(head.name, args, positions)
    if named is None:
        return Literal(None, tuple(args), negated)
    shape, data = named
    if shape is None:
        return Literal((head.name, len(args)), tuple(args), negated)
    return Literal((head.name, len(data), shape), data, negated)


def _shape(name, args, positions):
    """``(shape, data arguments)``, the shape being None with no predicates.

    None altogether if a predicate is not known, or there are too many.
    """
    data = []
    predicates = 0
    stack = [(name, iter(enumerate(args)), [])]
    while True:
        name, remaining, entries = stack[-1]
        for i, arg in remaining:
            if i not in positions.get(name, ()):
                entries.append(None)
                data.append(arg)
                continue
            head, inner = spine(arg)
            predicates += 1
            if isinstance(head, Var) or head == _NOT or predicates > MAX_SHAPE:
                return None
            stack.append((head.name, iter(enumerate(inner)), []))
            break
        else:
            stack.pop()
            if not stack:
                return (tuple(entries) if predicates else None), tuple(data)
            stack[-1][2].append((name, tuple(entries)))


def _rebuild(shape):
    """A goal's arguments for ``shape``, with variables for its data.

    Returns ``[(argument, its data variables)]``.
    """
    made = []
    number = 0
    for entry in shape:
        holes, results = [], []
        stack = [(entry, False)]  # shapes are at most MAX_SHAPE deep
        while stack:
            entry, built = stack.pop()
            if built:
                name, inner = entry
                first = len(results) - len(inner)
                results[first:] = [app(Const(name), *results[first:])]
            elif entry is None:
                holes.append(Var(f"_h{number}", -2))  # no other variable has id -2
                results.append(holes[-1])
                number += 1
            else:
                stack.append((entry, True))
                stack.extend((each, False) for each in reversed(entry[1]))
        made.append((results[0], holes))
    return made


def clauses_for(database, key, layout=None):
    """``(head arguments, body literals)`` for each clause that can prove ``key``.

    Arguments that are tuples everywhere have their parts after them, or as
    ``layout(key)`` says.
    """
    layout = layout or database.layout
    found = []
    for head, body in specialised(database, key):
        head, body, parts = clause_expander(head, body)
        goals = [literal(goal, database.predicate_positions()) for goal in body]
        for i, goal in enumerate(goals):
            if goal.key is not None and goal.key[1] <= MAX_ARITY:
                args = expand(layout(goal.key), goal.args, parts)
                goals[i] = Literal(goal.key, args, goal.negated)
        found.append((expand(layout(key), head, parts), tuple(goals)))
    return found


def layout(database, key):
    """Which data arguments of ``key`` have parts: those every head splits."""
    heads = [head for head, _ in specialised(database, key)]
    if not heads or key[1] > MAX_ARITY:
        return (None,) * key[1]
    return layout_of(list(zip(*heads, strict=True)), MAX_ARITY)


def specialised(database, key):
    """``(head data arguments, body goals)`` for each clause that can prove ``key``.

    As the clauses are written, but with the predicates of ``key`` put in.
    """
    name, shape = key[0], key[2] if len(key) > 2 else None
    arity = key[1] if shape is None else len(shape)
    given = None if shape is None else _rebuild(shape)
    found = []
    for clause, _ in database.predicates.get(name, ()):
        head = tuple(spine(clause.head)[1])
        body = clause.body
        if clause.definition:
            if arity < len(head):
                continue
            # id -1 is used by no written or renamed variable
            extra = tuple(Var(f"_{i}", -1) for i in range(len(head), arity))
            head, body = head + extra, (app(body[0], *extra),)
        elif arity != len(head):
            continue
        if given is not None:
            head, body = _specialise(head, body, shape, given)
            if head is None:
                continue
        found.append((head, body))
    return found


def _specialise(head, body, shape, given):
    """The clause used with the predicates of ``shape``; (None, None) if it can't be."""
    wanted = [i for i, entry in enumerate(shape) if entry is not None]
    pattern = app(_NOT, *(head[i] for i in wanted))
    subst = unify(pattern, app(_NOT, *(given[i][0] for i in wanted)))
    if subst is None:
        return None, None
    data = []
    for i, entry in enumerate(shape):
        data.extend((head[i],) if entry is None else given[i][1])
    return (
        tuple(substitute(term, subst) for term in data),
        tuple(substitute(goal, subst) for goal in body),
    )


def _dependencies(database, key):
    positions = database.predicate_positions()
    keys = (literal(goal, positions).key for _, body in specialised(database, key) for goal in body)
    return [key for key in keys if key is not None and key[1] <= MAX_ARITY]


def components(database, root):
    """The strongly connected components reachable from ``root``, dependencies first.

    Tarjan's algorithm, with the recursion kept on an explicit stack.
    Raises ``TooMany`` past ``MAX_INSTANCES`` instances.
    """
    if root[1] > MAX_ARITY:
        return []
    number, low, open_keys, pending, found, work = {}, {}, set(), [], [], []
    instances = 0

    def visit(key):
        nonlocal instances
        instances += len(key) > 2
        if instances > MAX_INSTANCES:
            raise TooMany(root)
        number[key] = low[key] = len(number)
        pending.append(key)
        open_keys.add(key)
        work.append((key, iter(_dependencies(database, key))))

    visit(root)
    while work:
        key, remaining = work[-1]
        for other in remaining:
            if other not in number:
                visit(other)
                break
            if other in open_keys:
                low[key] = min(low[key], number[other])
        else:
            work.pop()
            if work:
                parent = work[-1][0]
                low[parent] = min(low[parent], low[key])
            if low[key] == number[key]:
                component = []
                while not component or component[-1] != key:
                    component.append(pending.pop())
                    open_keys.remove(component[-1])
                found.append(component)
    return found
