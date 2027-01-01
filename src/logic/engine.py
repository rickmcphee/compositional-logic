"""Resolution with a choice of computation rule and search order.

Computation rule (which goal next):
  prolog  leftmost goal; a clause body goes in front of the pending goals
  fair    breadth-first: a clause body goes behind the pending goals
          (thesis, Definition 3.4)
  prioritized
          fair, but the leftmost goal proved to terminate goes first, with
          its body in front (thesis, chapter 5); failing that, the leftmost
          goal proved to have finitely many answers, through its table
Search order (which node of the SLD tree next): depth or breadth.  Unless one
is named, prioritized searches breadth first, so that an endless branch cannot
hide the answers on others, and prolog and fair search depth first.

Negation as failure is safe: ``not G`` waits until G is ground, and is then
decided by a complete sub-search.  Sub-searches are frames on an explicit
stack, so nothing here recurses.

A table is filled by a search of its own, which follows the rules found by
``analysis.finiteness``.  That search fills every table of the predicates that
call each other, and a goal that needs more answers waits there for them.  It is
left as soon as it has an answer for the goal that wanted it, and goes on from
there if that is not enough; so one answer does not cost all of them.  When
nothing is left to do, all its tables are finished.  The rules let ``not`` ask
only about predicates that do not call back, and ``not G`` succeeds only once the
search for ``G``, and any table it reads, has nothing left to do.

A search drops a query it has explored before, up to the names of variables, so
going round a cycle ends.  That loses nothing: the first one finds, or will
find, the same answers, and is stuck if the second would be.  Each answer is
then given once, not once for each proof, and ``not`` succeeds for a goal that
only a cycle supports, as in the well-founded semantics.  This is not in the
thesis; ``all_proofs`` turns it off, and tables too.
"""

from collections import deque
from dataclasses import dataclass, replace

from .analysis import CallSet, Finiteness
from .analysis.finiteness import Rule
from .analysis.predicates import predicate_positions
from .analysis.program import layout, literal
from .repeats import Keys
from .tables import Table, Tables, match, passes_on, start
from .terms import App, Const, Var, app, spine, substitute, unify, variables

NOT = Const("not")


# Other accepted spellings of a strategy's name.
SPELLINGS = {"prioritised": "prioritized"}


class EngineError(Exception):
    pass


class LimitExceeded(Exception):
    pass


@dataclass(frozen=True, slots=True)
class _Filling:
    """What a node does for a table, when its goals are done."""

    table: Table
    rule: Rule  # one of its own, or of a last goal's that passes its answers on
    step: int = 0  # the next of the rule's steps


@dataclass(frozen=True, slots=True)
class _Node:
    goals: tuple
    answer: tuple  # current values of the query's variables, or a rule's head and body
    selected: int = 0
    clause: int = 0  # next clause, or answer of `table`, to try against the selected goal
    why: str = ""  # the selected goal was: "ends", "table" or "fair"
    table: Table | None = None  # the selected goal is looked up here
    filling: _Filling | None = None


class _Frame:
    """The search for one query: the outer one, the inside of a ``not``, or a table."""

    def __init__(self, nodes, continuation=None, component=frozenset()):
        self.frontier = deque(nodes)
        self.continuation = continuation  # resumes if this search fails
        self.component = component  # the predicates whose tables it fills, if any
        self.tables = []  # those tables
        self.wanted = None  # the one to be left for, when it has another answer
        self.stuck = False
        self.explored = set()  # keys of the queries met; not shared with any other search

    def absorb(self, other):
        """Take over the tables, and the work, of a search that was left."""
        for table in other.tables:
            table.filler = self
        self.tables += other.tables
        self.frontier.extend(other.frontier)
        # Each key belongs to one table, so none clash.  The larger record is kept, not copied.
        small, large = sorted((self.explored, other.explored), key=len)
        large |= small
        self.explored = large
        self.stuck = self.stuck or other.stuck


class Database:
    def __init__(self, clauses=()):
        self.predicates = {}
        for clause in clauses:
            name = spine(clause.head)[0].name
            names = tuple(v.name for v in variables((clause.head, *clause.body)))
            self.predicates.setdefault(name, []).append((clause, names))
        self._call_set = None
        self._finiteness = None
        self._predicate_positions = None
        self._layouts = {}

    def predicate_positions(self):
        """Which arguments are predicates; worked out only when asked."""
        if self._predicate_positions is None:
            self._predicate_positions = predicate_positions(self)
        return self._predicate_positions

    def layout(self, key):
        """Which data arguments of ``key`` the analysis sees the parts of."""
        if key not in self._layouts:
            self._layouts[key] = layout(self, key)
        return self._layouts[key]

    def call_set(self):
        """Which calls are known to terminate; analysed only when asked."""
        if self._call_set is None:
            self._call_set = CallSet(self)
        return self._call_set

    def finiteness(self):
        """Which goals have finitely many subgoals and answers; likewise."""
        if self._finiteness is None:
            self._finiteness = Finiteness(self)
        return self._finiteness


def _rename(entry, number):
    clause, names = entry
    fresh = {Var(name): Var(name, number) for name in names}
    return substitute(clause.head, fresh), tuple(substitute(g, fresh) for g in clause.body)


def _select(goals):
    """Index of the first goal that may be resolved now, or None."""
    for index, goal in enumerate(goals):
        head = goal
        while isinstance(head, App):
            head = head.fun
        if isinstance(head, Var):
            continue
        if head == NOT and not goal.ground:
            continue
        return index
    return None


class Search:
    """Iterate to get answers, each a ``{variable name: term}``."""

    def __init__(
        self,
        database,
        goals,
        strategy="prioritized",
        order=None,
        limit=None,
        trace=None,
        all_proofs=False,
    ):
        """``trace(depth, goals, index, why)`` is told of each goal chosen.

        ``why`` is "ends" or "table" for what was proved of it, or "fair"; or "last"
        for the last goal of a rule, when its answers go to the same table.

        With ``all_proofs`` an answer is given once for each proof, a query met
        before is explored again, and no tables are used.
        """
        strategy = SPELLINGS.get(strategy, strategy)
        order = order or ("breadth" if strategy == "prioritized" else "depth")
        if strategy not in ("prolog", "fair", "prioritized") or order not in ("depth", "breadth"):
            raise ValueError(f"unknown strategy or order: {strategy}, {order}")
        self.database = database
        self.goals = tuple(goals)
        self.strategy = strategy
        self.order = order
        self.limit = limit
        self.trace = trace
        self.all_proofs = all_proofs
        if strategy == "prioritized":
            database.call_set().new_query()
        self.asked = set()  # predicates the call set was asked about
        self.resolutions = 0
        self.fair_steps = 0  # resolutions of goals not known to terminate
        self.stuck = False  # some branch had only goals that could not be run
        self.tables = ()  # those begun so far

    def _choose(self, goals):
        """``(index of the next goal or None, why it was chosen)``."""
        if self.strategy == "prioritized":
            calls = self.database.call_set()
            for index, goal in enumerate(goals):
                key = literal(goal, self.database.predicate_positions()).key
                if key is not None:
                    self.asked.add(key)  # first, in case the analysis is interrupted
                if calls.is_callable(goal):
                    return index, "ends"
            if not self.all_proofs:
                for index, goal in enumerate(goals):
                    if self._usable(goal) is not None:
                        return index, "table"
        return _select(goals), "fair"

    def _usable(self, goal):
        """The pattern of a table that answers ``goal``, or what it negates."""
        found = literal(goal, self.database.predicate_positions())
        if found.key is None or (found.negated and not goal.ground):
            return None
        pattern = tuple(arg.ground for arg in found.args)
        return self.database.finiteness().usable(found.key, pattern)

    def _spend(self, why):
        if self.limit is not None and self.resolutions >= self.limit:
            raise LimitExceeded(f"gave up after {self.limit} resolutions")
        self.resolutions += 1
        if self.strategy == "prioritized" and why == "fair":
            self.fair_steps += 1

    def _open(self, frame, table, keys, number):
        """Start filling a table in ``frame``.  Gives the next unused variable number."""
        table.filler = frame
        frame.tables.append(table)
        args = tuple(
            Var("_", number + i) if known is None else known for i, known in enumerate(table.known)
        )
        call = table.key, table.pattern, args
        return self._run_rules(frame, table, args, call, keys, number + len(args))

    def _run_rules(self, frame, table, head, call, keys, number):
        """Use the rules for ``call`` to find answers ``head`` of a table."""
        key, pattern, args = call
        place = table, key, pattern, keys.key((*head, *args))
        if place in frame.explored:
            return number
        frame.explored.add(place)
        for rule in self.database.finiteness().rules(key, pattern):
            self._spend("table")
            begun = start(rule, args, head, number)
            number += len(variables((*rule.head, *rule.body)))
            if begun is not None:
                frame.frontier.append(_Node((), begun, filling=_Filling(table, rule)))
        return number

    def __iter__(self):
        # The parser makes variables with a `_`, for arithmetic; nobody asked for those.
        query = [v for v in variables(self.goals) if not v.name.startswith("_")]
        frames = [_Frame([_Node(self.goals, tuple(query))])]
        number = 1  # the next to rename a variable with
        keys = Keys()
        self.tables = tables = Tables(keys)
        positions = self.database.predicate_positions

        while frames:
            frame = frames[-1]
            if not frame.frontier:  # this search is exhausted
                frames.pop()
                if not frames:
                    return
                if frame.tables:  # the search that wants them has kept its place
                    for table in frame.tables:
                        table.finish(frame.stuck)
                elif frame.stuck:  # so we cannot say the negated goal failed
                    frames[-1].stuck = True
                    self.stuck = self.stuck or len(frames) == 1
                else:
                    frames[-1].frontier.append(frame.continuation)
                continue

            breadth = self.order == "breadth" or bool(frame.tables)
            put_back = frame.frontier.appendleft if breadth else frame.frontier.append
            node = frame.frontier.popleft() if breadth else frame.frontier.pop()

            if node.table is not None:
                table, filling = node.table, node.filling
                goal = node.goals[node.selected]
                found = literal(goal, positions())
                if node.clause < len(table.answers):
                    self._spend("table")
                    subst = match(found.args, table.answers[node.clause])
                    if subst is not None:
                        rest = node.goals[: node.selected] + node.goals[node.selected + 1 :]
                        frame.frontier.append(
                            _Node(
                                tuple(substitute(g, subst) for g in rest),
                                tuple(substitute(t, subst) for t in node.answer),
                                filling=filling,
                            )
                        )
                    if subst is None or not goal.ground:  # else one answer is enough
                        later = replace(node, clause=node.clause + 1)
                        if breadth and not table.finished:
                            frame.frontier.append(later)  # what it has found goes first
                        elif breadth or subst is None:
                            put_back(later)
                        else:
                            frame.frontier.insert(-1, later)
                elif table.finished:
                    if table.stuck:
                        frame.stuck = True
                        self.stuck = self.stuck or len(frames) == 1
                elif table.filler is frame:
                    table.waiting.append(node)
                else:
                    put_back(node)
                    if table.filler is None:
                        component = self.database.finiteness().component(table.key)
                        filler = _Frame([], component=component)
                        number = self._open(filler, table, keys, number)
                    table.filler.wanted = table
                    frames.append(table.filler)
                continue

            filling = node.filling
            if not (node.clause or self.all_proofs):
                # Every query in a frame has as many answer terms as the others,
                # so equal keys split into goals and answer at the same place.
                # For tables, that is so of each rule.
                place = filling and (filling.table, id(filling.rule), filling.step)
                key = place, keys.key((*node.goals, *node.answer))
                if key in frame.explored:
                    continue
                frame.explored.add(key)
            if not node.goals:
                if filling is not None:
                    table, rule = filling.table, filling.rule
                    size = len(table.known)
                    head = node.answer[:size]
                    if filling.step == len(rule.steps):
                        if table.add(head, keys.key(head)):
                            frame.frontier.extend(table.waiting)
                            table.waiting.clear()
                            if table is frame.wanted:
                                frames.pop()
                        continue
                    step = rule.steps[filling.step]
                    goal = node.answer[size + step.goal]
                    after = replace(filling, step=filling.step + 1)
                    node = _Node((goal,), node.answer, filling=after)
                    if step.kind == "table":
                        found = literal(goal, positions())
                        ours = found.key in frame.component
                        last = ours and after.step == len(rule.steps)
                        last = last and passes_on(head, table, found.args, step.pattern)
                        if self.trace is not None:
                            self.trace(len(frames) - 1, node.goals, 0, "last" if last else "table")
                        if last:
                            call = found.key, step.pattern, found.args
                            number = self._run_rules(frame, table, head, call, keys, number)
                            continue
                        wanted = tables.find(found.key, step.pattern, found.args)
                        if ours and not wanted.finished:
                            if wanted.filler is None:
                                number = self._open(frame, wanted, keys, number)
                            elif wanted.filler is not frame:
                                frame.absorb(wanted.filler)
                        node = replace(node, table=wanted)
                    frame.frontier.append(node)
                elif len(frames) > 1:
                    frames.pop()  # the negated goal has a proof, so `not` fails
                else:
                    yield {v.name: value for v, value in zip(query, node.answer, strict=True)}
                continue

            if node.clause:
                index, why = node.selected, node.why
            else:
                index, why = self._choose(node.goals)
                if self.trace is not None:
                    self.trace(len(frames) - 1, node.goals, index, why)
            if index is None:
                frame.stuck = True
                self.stuck = self.stuck or len(frames) == 1
                continue
            goal = node.goals[index]
            rest = node.goals[:index] + node.goals[index + 1 :]
            head, args = spine(goal)

            if head == NOT:
                if len(args) != 1:
                    raise EngineError("`not` takes exactly one goal")
                resumed = _Node(rest, node.answer, filling=filling)
                frames.append(_Frame([_Node((args[0],), ())], resumed))
                continue

            if why == "table":
                found = literal(goal, positions())
                table = tables.find(found.key, self._usable(goal), found.args)
                put_back(replace(node, selected=index, table=table))
                continue

            clauses = self.database.predicates.get(head.name, ())
            if node.clause >= len(clauses):
                continue
            self._spend(why)

            if node.clause + 1 < len(clauses):
                put_back(replace(node, selected=index, clause=node.clause + 1, why=why))

            entry = clauses[node.clause]
            clause_head, body = _rename(entry, number)
            number += 1
            target = goal
            if entry[0].definition:
                # The head takes its own arguments; the body takes the rest.
                arity = len(spine(clause_head)[1])
                if len(args) < arity:
                    continue
                target = app(head, *args[:arity])
                body = (app(body[0], *args[arity:]),)
            subst = unify(target, clause_head)
            if subst is None:
                continue
            in_front = self.strategy == "prolog" or why == "ends"
            goals = body + rest if in_front else rest + body
            frame.frontier.append(
                _Node(
                    tuple(substitute(g, subst) for g in goals),
                    tuple(substitute(t, subst) for t in node.answer),
                    filling=filling,
                )
            )
