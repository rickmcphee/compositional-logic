"""Whether a program meets the conditions of the paper's replacement theorem.

Every symbol needs a simple type over data and truth values, and the head of a
clause must be a goal, once it has all its arguments.  In a clause's head,
arguments that are relations must be distinct variables.  A variable found only
in a body must be data.

A symbol may have several types, one for each use.  So a predicate's type is
found together with those that it is mutually recursive with, and its type
variables are then new at each use.  Some of them must stand for data, and some
for relations, or the conditions would fail at that use.  ``not`` is given a type here, though the
theorem is only about programs without it.
"""

from itertools import count

from logic.terms import App, Const, Var, app, spine, substitute, unify, variables

DATA, TRUTH, ARROW = Const("data"), Const("truth"), Const("->")
# Predicates whose names are also constructors, with this many arguments.
BOTH = {"cons": 2, "inl": 1, "inr": 1, "add": 2, "sub": 2, "mul": 2, "div": 2}


class NoType(Exception):
    pass


def arrow(argument, result):
    return app(ARROW, argument, result)


def is_relation(kind):
    return kind == TRUTH or isinstance(kind, App)


def symbols(clause):
    found, stack = set(), [clause.head, *clause.body]
    while stack:
        term = stack.pop()
        if isinstance(term, App):
            stack += [term.fun, term.arg]
        elif isinstance(term, Const):
            found.add(term.name)
    return found


def reachable(uses, start):
    found, stack = set(), [start]
    while stack:
        for name in uses[stack.pop()] - found:
            found.add(name)
            stack.append(name)
    return found


class Typing:
    def __init__(self, database):
        self.clauses = {n: [c for c, _ in found] for n, found in database.predicates.items()}
        self.types = {}  # of the predicates done so far; None if there is none
        self.data_only = {}  # which of a type's variables cannot be relations
        self.relation_only = {}  # and which cannot be data
        self.fresh = (Var(f"t{i}") for i in count())
        self.problems = []

    def equate(self, a, b):
        found = unify(substitute(a, self.known), substitute(b, self.known))
        if found is None:
            raise NoType
        self.known = {v: substitute(t, found) for v, t in self.known.items()} | found

    def use(self, name):
        """The type of one use of a symbol, or None for a data constant."""
        if name == "not":
            return arrow(TRUTH, TRUTH)
        if name in self.group:
            return self.group[name]
        if name not in self.clauses:
            return None
        if self.types[name] is None:
            raise NoType
        new = {v: next(self.fresh) for v in variables((self.types[name],))}
        self.uses += [(name, v, new[v]) for v in new]
        return substitute(self.types[name], new)

    def infer(self, term, scope, goal=False):
        if isinstance(term, Var):
            return scope.setdefault(term, next(self.fresh))
        head, args = spine(term)
        constructor = isinstance(head, Const) and not goal and BOTH.get(head.name) == len(args)
        if isinstance(head, Var):
            kind = scope.setdefault(head, next(self.fresh))
        else:
            kind = None if constructor else self.use(head.name)
        for arg in args:
            found = self.infer(arg, scope)
            if kind is None:
                self.equate(found, DATA)
            else:
                result = next(self.fresh)
                self.equate(kind, arrow(found, result))
                kind = result
        return DATA if kind is None else kind

    def check(self, group):
        """Find the types of predicates that are mutually recursive."""
        self.group = {name: next(self.fresh) for name in group}
        self.known, self.uses, scopes = {}, [], []
        try:
            for name in group:
                for clause in self.clauses[name]:
                    scope = {}
                    wanted = self.infer(clause.head, scope, goal=True)
                    if not clause.definition:
                        self.equate(wanted, TRUTH)
                        wanted = TRUTH
                    for goal in clause.body:
                        self.equate(self.infer(goal, scope, goal=True), wanted)
                    scopes.append((name, clause, scope))
        except NoType:
            self.types |= dict.fromkeys(group)
            self.problems += [f"{name}: no type" for name in group]
            return
        data, relations = set(), set()  # type variables that must be one or the other
        for name in group:
            self.types[name] = substitute(self.group[name], self.known)
            self.data_only[name], self.relation_only[name] = data, relations
        for used, variable, new in self.uses:
            if variable in self.data_only[used]:
                self.need_data(new, data, f"{group[0]}: {used} is used at a relation type")
            if variable in self.relation_only[used]:
                self.need_relation(new, relations, f"{group[0]}: {used} is used as data")
        for name, clause, scope in scopes:
            self.check_clause(name, clause, scope, data)
            result = self.types[name]
            for _ in spine(clause.head)[1]:
                result = result.arg
            self.need_relation(result, relations, f"{name}: a definition gives data")
        if data & relations:
            self.problems += [
                f"{name}: a relation is needed where only data may be" for name in group
            ]

    def need_data(self, kind, only, problem):
        kind = substitute(kind, self.known)
        if isinstance(kind, Var):
            only.add(kind)
        elif is_relation(kind):
            self.problems.append(problem)

    def need_relation(self, kind, only, problem):
        kind = substitute(kind, self.known)
        if isinstance(kind, Var):
            only.add(kind)
        elif not is_relation(kind):
            self.problems.append(problem)

    def check_clause(self, name, clause, scope, only):
        args = spine(clause.head)[1]
        in_head = variables((clause.head,))
        for v, kind in scope.items():
            if v not in in_head:
                self.need_data(kind, only, f"{name}: relation {v.name} is only in the body")
            elif args.count(v) != 1:  # twice, or inside a pattern, which is data
                self.need_data(kind, only, f"{name}: relation {v.name} is twice in the head")
        kind = self.types[name]
        for arg in args:
            wanted, kind = kind.fun.arg, kind.arg
            if not isinstance(arg, Var):
                self.need_data(wanted, only, f"{name}: a relation in the head is not a variable")


def problems(database):
    """What is wrong with each predicate, or [] if the program is definitional."""
    typing = Typing(database)
    uses = {
        name: set().union(*map(symbols, clauses)) & typing.clauses.keys()
        for name, clauses in typing.clauses.items()
    }
    reach = {name: reachable(uses, name) for name in uses}
    # A predicate reaches at least what it uses, so this puts those first.
    for name in sorted(uses, key=lambda name: len(reach[name] | {name})):
        if name not in typing.types:
            typing.check([name, *(n for n in reach[name] if n != name and name in reach[n])])
    return typing.problems
