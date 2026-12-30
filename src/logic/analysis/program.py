"""The program as the analysis sees it: predicates, and which depend on which.

A predicate is a name and a number of arguments.  The analysis handles one
strongly connected component of the dependency graph at a time.
"""

from dataclasses import dataclass

from ..terms import Const, Var, app, spine

MAX_ARITY = 8  # also stops a definition growing its own arity without end

_NOT = Const("not")


@dataclass(frozen=True, slots=True)
class Literal:
    key: tuple | None  # (name, arity); None when the predicate is a variable
    args: tuple
    negated: bool = False


def literal(goal):
    head, args = spine(goal)
    negated = False
    while head == _NOT and len(args) == 1:
        negated = True
        head, args = spine(args[0])
    key = None if isinstance(head, Var) or head == _NOT else (head.name, len(args))
    return Literal(key, tuple(args), negated)


def clauses_for(database, key):
    """``(head arguments, body literals)`` for each clause that can prove ``key``."""
    name, arity = key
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
        found.append((head, tuple(literal(goal) for goal in body)))
    return found


def _dependencies(database, key):
    return [
        goal.key
        for _, body in clauses_for(database, key)
        for goal in body
        if goal.key is not None and goal.key[1] <= MAX_ARITY
    ]


def components(database, root):
    """The strongly connected components reachable from ``root``, dependencies first.

    Tarjan's algorithm, with the recursion kept on an explicit stack.
    """
    if root[1] > MAX_ARITY:
        return []
    number, low, open_keys, pending, found, work = {}, {}, set(), [], [], []

    def visit(key):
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
