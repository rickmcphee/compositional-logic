"""What a finiteness proof claims, checked by running it.

A simple, slow evaluator that follows the rules a proof gives and shares nothing
with the engine's tables.  Every rule of every table is run again, round after
round, until a round finds nothing new.
"""

from logic.analysis.program import literal
from logic.engine import LimitExceeded, Search
from logic.parser import parse_query
from logic.printer import show
from logic.terms import App, Const, Var, spine, substitute, unify, variables

MAX_ENTRIES = 2000
MAX_RESOLUTIONS = 20_000  # for a goal proved to end


class NotFinite(Exception):
    """A goal was called finite, and is not."""


def _bare(goal):
    """``goal`` without any ``not``, and how many it had."""
    count = 0
    head, args = spine(goal)
    while head == Const("not"):
        goal = args[0]
        head, args = spine(goal)
        count += 1
    return goal, count


class _Evaluator:
    def __init__(self, database, rounds):
        self.database = database
        self.finiteness = database.finiteness()
        self.rounds = rounds
        self.finished = {}  # call -> its answers
        self.searched = {}  # goal that ends, as text -> its answers
        self.renamings = 0

    def call(self, goal, pattern):
        """The table ``goal`` uses: its state, and its ground arguments as text."""
        found = literal(goal, self.database.predicate_positions())
        assert all(arg.ground for arg, known in zip(found.args, pattern, strict=True) if known)
        known = tuple(arg if k else None for arg, k in zip(found.args, pattern, strict=True))
        texts = tuple(None if arg is None else show(arg) for arg in known)
        return ((found.key, pattern), texts), known, found.args

    def evaluate(self, call, known):
        """All the answers of a table, each a tuple of ground arguments."""
        if call in self.finished:
            return self.finished[call]
        component = self.finiteness.component(call[0][0])
        tables = {call: (known, {})}
        for _ in range(self.rounds):
            before = [len(answers) for _, answers in tables.values()]
            for (state, _), (arguments, answers) in list(tables.items()):
                for answer in self.run_rules(state, arguments, tables, component):
                    assert all(term.ground for term in answer), "an answer is not ground"
                    answers[tuple(map(show, answer))] = answer
            after = [len(answers) for _, answers in tables.values()]
            if sum(after) + len(after) > MAX_ENTRIES:
                raise NotFinite(call)
            if before == after:
                self.finished |= {c: list(found.values()) for c, (_, found) in tables.items()}
                return self.finished[call]
        raise NotFinite(call)

    def run_rules(self, state, arguments, tables, component):
        rules = self.finiteness.rules(*state)
        assert rules is not None, "a proof relies on a goal it does not prove"
        found = []
        for rule in rules:
            bindings = match(rule.head, arguments)
            if bindings is None:
                continue
            branches = [bindings]
            for step in rule.steps:
                goal = rule.body[step.goal]
                branches = [
                    after
                    for branch in branches
                    for after in self.run_step(step, goal, branch, tables, component)
                ]
            found += [tuple(substitute(term, branch) for term in rule.head) for branch in branches]
        return found

    def run_step(self, step, goal, branch, tables, component):
        goal = substitute(goal, branch)
        if step.kind == "ends":
            found = [unify(goal, answer) for answer in self.search(goal)]
        elif step.kind == "not":
            assert goal.ground, "a negated goal is not ground"
            goal, count = _bare(goal)
            return [branch] if self.holds(goal, step.pattern) is (count % 2 == 0) else []
        else:
            call, known, args = self.call(goal, step.pattern)
            if call[0][0] in component:
                _, answers = tables.setdefault(call, (known, {}))
                answers = list(answers.values())
            else:
                answers = self.evaluate(call, known)
            found = [match(args, answer) for answer in answers]
        return [
            {**{var: substitute(term, more) for var, term in branch.items()}, **more}
            for more in found
            if more is not None
        ]

    def holds(self, goal, pattern):
        """Does a ground goal hold, run as the proof says it can be?"""
        call, known, args = self.call(goal, pattern)
        if self.finiteness.rules(*call[0]) is not None:
            return any(match(args, answer) is not None for answer in self.evaluate(call, known))
        return bool(self.search(goal))

    def search(self, goal):
        """The instances of a goal that is proved to end."""
        names = {var: Var(f"V{i}") for i, var in enumerate(variables((goal,)))}
        goal = substitute(goal, names)
        text = show(goal)
        if text not in self.searched:
            search = Search(self.database, (goal,), limit=MAX_RESOLUTIONS, all_proofs=True)
            try:
                self.searched[text] = list(search)
            except LimitExceeded:
                raise NotFinite(text) from None
            assert not search.stuck
        back = {name: var for var, name in names.items()}
        found = []
        for answer in self.searched[text]:
            self.renamings += 1
            terms = answer.values()
            fresh = {
                var: Var(f"{var.name}_{var.id}", 10**6 + self.renamings)
                for var in variables(tuple(terms))
            }
            values = {back[Var(name)]: substitute(term, fresh) for name, term in answer.items()}
            found.append(substitute(substitute(goal, back), values))
        return found


def match(terms, wanted):
    """The substitution that makes ``terms`` equal the ``wanted`` ones, or None."""
    one = two = Const("all")
    for term, want in zip(terms, wanted, strict=True):
        if want is not None:
            one, two = App(one, term), App(two, want)
    return unify(one, two)


def answers(database, goal, rounds=60):
    """The instances of ``goal`` that hold, as text.  Raises ``NotFinite``."""
    evaluator = _Evaluator(database, rounds)
    found = literal(goal, database.predicate_positions())
    pattern = database.finiteness().usable(found.key, tuple(arg.ground for arg in found.args))
    call, known, args = evaluator.call(goal, pattern)
    matches = (match(args, answer) for answer in evaluator.evaluate(call, known))
    return {show(substitute(goal, subst)) for subst in matches if subst is not None}


def goal(text):
    [found] = parse_query(text)
    return found


def random_relations(rng):
    """A program of facts ``e`` and clauses ``p``, ``q`` and ``r``, as text.

    Most clauses pass something along from goal to goal, as people's do, so that
    many goals have answers; the rest are any arrangement at all.
    """

    def argument(usual):
        kind = rng.random()
        if kind < 0.72:
            return usual
        if kind < 0.84:
            return rng.choice("XYZ")
        if kind < 0.88:
            return rng.choice("abc")
        if kind < 0.96:
            return f"(f {usual})"
        return f"({usual},{rng.choice('XYZ')})"

    def atom(names, one, other):
        return f"{rng.choice(names)} {argument(one)} {argument(other)}"

    def clause(name):
        path = rng.choice(["XY", "XZY", "XZY", "XZWY"])
        body = [atom("eepqr", one, other) for one, other in zip(path, path[1:], strict=False)]
        if rng.random() < 1 / 4:
            body.append(f"not ({atom('epqr', rng.choice(path), rng.choice(path))})")
        rng.shuffle(body)
        return f"{atom(name, 'X', 'Y')} if {', '.join(body)}"

    clauses = [f"e {rng.choice('abc')} {rng.choice('abc')}" for _ in range(rng.randint(2, 4))]
    for name in "pqr":
        if rng.random() < 0.8:
            clauses.append(f"{name} X Y if e X Y")
        clauses += [clause(name) for _ in range(rng.randint(1, 2))]
    return "\n".join(clauses)
