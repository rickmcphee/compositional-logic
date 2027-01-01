"""Which goals have finitely many subgoals and finitely many answers.

Such a goal can be tabled: solved once and for all, however its clauses recurse.
The property is LG-termination (Verbaeten, De Schreye and Sagonas), asked here of
one goal at a time, for goals in an order this module chooses and records.

A *state* is a predicate and which of its arguments are ground.  The clauses for
a state are followed through their bodies, which gives a graph of how deep each
argument can be, compared with the one it came from.  The goal is finite if no
cycle in the graph makes an argument deeper: there are only finitely many terms
of a given depth.  Depth is how far arguments are nested, which bounds a term
only if its symbols take a limited number of arguments.  So a term that applies a
variable counts as deeper without limit.

Nothing here looks at the parts of tuples.
"""

from dataclasses import dataclass
from itertools import chain, combinations, islice

from ..terms import Var, spine
from .budget import Exhausted
from .program import MAX_ARITY, TooMany, components, literal, specialised

MAX_STATES = 200  # in one component, for one goal
MAX_ARGUMENTS = 32  # in one clause
MAX_WEAKER = 16  # patterns tried for one goal: all there are for four arguments

_NO_LIMIT = None  # the weight of an edge, or a gain, that nothing bounds


@dataclass(frozen=True, slots=True)
class Step:
    """One goal of a clause, run when its turn comes."""

    goal: int  # its place in the body
    kind: str  # "ends", "table" or "not"
    pattern: tuple  # which of its data arguments are ground by then, and used


@dataclass(frozen=True, slots=True)
class Rule:
    """A clause for a state, with the order to run its goals in."""

    head: tuple  # data arguments, as `specialised` gives them
    body: tuple
    steps: tuple


@dataclass(frozen=True, slots=True)
class _Finite:
    rules: tuple
    gains: dict  # (ground argument, other argument) -> how much deeper it can be


class _Refused(Exception):
    pass


class _Needs(Exception):
    """The answer depends on a state of a lower component, not yet decided."""

    def __init__(self, state):
        self.state = state


class Finiteness:
    def __init__(self, database):
        self.database = database
        self._decided = {}  # state -> _Finite, or None if it was refused
        self._component = {}  # key -> the keys of its component

    def rules(self, key, pattern):
        """The rules to fill a table for this state by, or None if not proved finite.

        There are none, which is not None, if no clause can prove ``key``.

        A goal with arguments, none of them ground, is refused: another goal may
        yet say which of its answers are wanted.
        """
        if key[1] > MAX_ARITY or (pattern and not any(pattern)):
            return None
        found = self._decide((key, pattern))
        return found.rules if found else None

    def usable(self, key, pattern):
        """What to fill a table by, for a goal with these arguments ground.

        ``pattern`` itself if that is proved finite, or else the most ground of
        those that leave some of it aside, or None.  Knowing more changes the
        order of goals, and can spoil a proof: then a table for less is filled,
        and what is known picks from its answers.
        """
        return next((p for p in _weaker(pattern) if self.rules(key, p) is not None), None)

    def _decide(self, root):
        allowance = self.database.call_set().allowance
        work = [root]
        while work:
            state = work[-1]
            if state in self._decided:
                work.pop()
                continue
            try:
                found = _Exploration(self, state).run()
            except _Needs as needed:
                work.append(needed.state)
                continue
            except _Refused:
                if allowance.units <= 0:  # perhaps only because that ran out
                    return None
                found = {state: None}
            except Exhausted:
                return None
            self._decided.update(found)
        return self._decided[root]

    def lower(self, state):
        """What was decided of a state in a lower component."""
        if state not in self._decided:
            raise _Needs(state)
        return self._decided[state]

    def lower_usable(self, key, pattern):
        """Like ``usable``, for a lower component: ``(pattern, what was decided)``."""
        for weaker in _weaker(pattern):
            found = self.lower((key, weaker))
            if found:
                return weaker, found
        return None

    def component(self, key):
        if key not in self._component:
            try:
                for found in components(self.database, key):
                    self._component.update(dict.fromkeys(found, frozenset(found)))
            except TooMany:
                raise _Refused from None
        return self._component.get(key, frozenset([key]))


def _weaker(pattern):
    """``pattern``, then those that leave some of it aside, but not all of it.

    The most ground come first, and of those the ones that keep earlier
    arguments, as the output is last.
    """
    known = [i for i, ground in enumerate(pattern) if ground]
    kept = (
        chosen for count in range(len(known) - 1, 0, -1) for chosen in combinations(known, count)
    )
    others = (tuple(i in chosen for i in range(len(pattern))) for chosen in kept)
    return islice(chain([pattern], others), MAX_WEAKER)


def _depths(term):
    """``(variable, depth, is it applied)`` for each place a variable has in ``term``."""
    found = []
    stack = [(term, 0)]
    while stack:
        term, depth = stack.pop()
        head, args = spine(term)
        if isinstance(head, Var):
            found.append((head, depth, bool(args)))
        stack.extend((arg, depth + 1) for arg in args if not arg.ground)
    return found


class _Exploration:
    """Every state that a state's rules lead to within its component."""

    def __init__(self, finiteness, root):
        self.finiteness = finiteness
        self.calls = finiteness.database.call_set()
        self.positions = finiteness.database.predicate_positions()
        self.root = root
        self.component = finiteness.component(root[0])
        self.rules = {}  # state -> its rules
        self.pending = [root]
        self.seen = {root}
        self.edges = {}  # (node, node) -> the greatest weight, or _NO_LIMIT

    def run(self):
        """What is now known of each state met; raises ``_Refused`` if any fails."""
        while self.pending:
            state = self.pending.pop()
            clauses = specialised(self.finiteness.database, state[0])
            self.rules[state] = tuple(
                _Clause(self, state, number, *clause).rule()
                for number, clause in enumerate(clauses)
            )
        graph = _Graph(self.edges, self.calls.allowance)
        if graph.grows():
            raise _Refused
        return {state: _Finite(rules, graph.gains(state)) for state, rules in self.rules.items()}

    def visit(self, state):
        if state not in self.seen:
            if len(self.seen) >= MAX_STATES:
                raise _Refused
            self.seen.add(state)
            self.pending.append(state)

    def edge(self, start, end, weight):
        old = self.edges.get((start, end), weight)
        unlimited = weight is _NO_LIMIT or old is _NO_LIMIT
        self.edges[start, end] = _NO_LIMIT if unlimited else max(old, weight)


class _Clause:
    """One clause, followed for one state."""

    def __init__(self, exploration, state, number, head, body):
        self.exploration = exploration
        self.calls = exploration.calls
        self.state = state
        self.number = number
        self.head = head
        self.body = body
        self.goals = [literal(goal, exploration.positions) for goal in body]
        if len(head) + sum(len(goal.args) for goal in self.goals) > MAX_ARGUMENTS:
            raise _Refused
        if any(goal.key is None or goal.key[1] > MAX_ARITY for goal in self.goals):
            raise _Refused
        self.sources = {}  # known variable -> (the argument it came from, how deep in it)

    def rule(self):
        for i, (term, ground) in enumerate(zip(self.head, self.state[1], strict=True)):
            if ground:
                self.learn(term, (self.state, i))
        steps = []
        waiting = list(range(len(self.goals)))
        while waiting:
            self.calls.allowance.spend(100 * len(waiting))
            step, gains = self.choose(waiting)
            waiting.remove(step.goal)
            steps.append(step)
            if step.kind != "not":
                self.follow(step, gains)
        for i, (term, ground) in enumerate(zip(self.head, self.state[1], strict=True)):
            if not ground:
                self.pass_on(term, (self.state, i))
        return Rule(self.head, self.body, tuple(steps))

    def known(self, term):
        return term.ground or all(var in self.sources for var, _, _ in _depths(term))

    def learn(self, term, node):
        for var, depth, _ in _depths(term):
            self.sources.setdefault(var, (node, depth))

    def pass_on(self, term, node, gain=0):
        """``term`` makes up the argument ``node``, or is ``gain`` less deep than it."""
        for var, depth, applied in _depths(term):
            if var not in self.sources:
                raise _Refused
            start, inside = self.sources[var]
            unlimited = applied or gain is _NO_LIMIT
            self.exploration.edge(start, node, _NO_LIMIT if unlimited else depth - inside + gain)

    def choose(self, waiting):
        """``(the next step, its gains)``; the gains are None for a state of our own."""
        patterns = {i: tuple(map(self.known, self.goals[i].args)) for i in waiting}
        useful = [i for i in waiting if not patterns[i] or any(patterns[i])]
        for i in useful:
            found = self.ending(i, patterns[i])
            if found:
                return found
        useful = [i for i in useful if not self.goals[i].negated]
        for i in useful:
            if self.goals[i].key in self.exploration.component:
                return Step(i, "table", patterns[i]), None
        for i in useful:
            found = self.exploration.finiteness.lower_usable(self.goals[i].key, patterns[i])
            if found:
                return Step(i, "table", found[0]), found[1].gains
        # Last of all, goals that end though nothing is known of them: once more
        # is known, they may leave more of their own arguments ground.
        for i in waiting:
            found = self.ending(i, patterns[i])
            if found:
                return found
        raise _Refused

    def ending(self, i, pattern):
        """The step for a goal that ends, or is negated and can be decided."""
        goal = self.goals[i]
        ours = goal.key in self.exploration.component
        if goal.negated:
            if ours:
                raise _Refused
            if not all(pattern):
                return None
            if self.calls.terminates(goal.key, pattern):
                return Step(i, "not", pattern), None
            found = self.exploration.finiteness.lower_usable(goal.key, pattern)
            return (Step(i, "not", found[0]), None) if found else None
        if not self.calls.terminates(goal.key, pattern):
            return None
        step = Step(i, "ends", pattern)
        if ours:
            return step, None
        if not any(pattern):
            return step, {}
        found = self.exploration.finiteness.lower((goal.key, pattern))
        if found:
            return step, found.gains
        ins = [n for n, ground in enumerate(pattern) if ground]
        outs = [n for n, ground in enumerate(pattern) if not ground]
        return step, {(a, b): _NO_LIMIT for a in ins for b in outs}

    def follow(self, step, gains):
        """Take the answers of a goal that has been run."""
        goal = self.goals[step.goal]
        if gains is None:
            node = (goal.key, step.pattern)
            self.exploration.visit(node)
            for i, (term, ground) in enumerate(zip(goal.args, step.pattern, strict=True)):
                if ground:
                    self.pass_on(term, (node, i))
        else:
            node = (self.state, self.number, step.goal)  # this goal alone
            for (i, j), gain in gains.items():
                self.pass_on(goal.args[i], (node, j), gain)
        after = self.after(goal.key, step)
        for i, (term, ground) in enumerate(zip(goal.args, step.pattern, strict=True)):
            if after[i] and not ground:
                self.learn(term, (node, i))

    def after(self, key, step):
        """Which arguments are sure to be ground once the goal has succeeded."""
        if step.kind == "table":
            return (True,) * len(step.pattern)
        patterns = self.calls.whole.patterns.get(key)
        if patterns is None:
            return step.pattern
        fitting = [
            p for p in patterns if all(g or not k for k, g in zip(step.pattern, p, strict=True))
        ]
        return tuple(all(p[i] for p in fitting) for i in range(len(step.pattern)))


class _Graph:
    """How deep arguments can be, each compared with those it is made from."""

    def __init__(self, edges, allowance):
        self.allowance = allowance
        self.limit = 2 * sum(abs(weight) for weight in edges.values() if weight is not _NO_LIMIT)
        # An edge without limit weighs more than all the rest can take away, so a
        # cycle or a path with one is heavier than any without.
        self.edges = [
            (start, end, 2 * self.limit + 1 if weight is _NO_LIMIT else weight)
            for (start, end), weight in edges.items()
        ]
        self.nodes = {node for start, end, _ in self.edges for node in (start, end)}

    def heaviest(self, start):
        """The heaviest path to each node from ``start``, a dict of first weights.

        None if some cycle keeps making one heavier.
        """
        best = dict(start)
        for _ in range(len(self.nodes) + 1):
            self.allowance.spend(len(self.edges))
            changed = False
            for a, b, weight in self.edges:
                if a in best and best[a] + weight > best.get(b, best[a] + weight - 1):
                    best[b] = best[a] + weight
                    changed = True
            if not changed:
                return best
        return None

    def grows(self):
        return self.heaviest(dict.fromkeys(self.nodes, 0)) is None

    def gains(self, state):
        found = {}
        pattern = state[1]
        for i, ground in enumerate(pattern):
            if ground:
                best = self.heaviest({(state, i): 0})
                for j, known in enumerate(pattern):
                    if not known and (state, j) in best:
                        gain = best[state, j]
                        found[i, j] = _NO_LIMIT if gain > self.limit else gain
        return found
