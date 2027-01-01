"""Resolution with a choice of computation rule and search order.

Computation rule (which goal next):
  prolog  leftmost goal; a clause body goes in front of the pending goals
  fair    breadth-first: a clause body goes behind the pending goals
          (thesis, Definition 3.4)
  prioritized
          fair, but the leftmost goal proved to terminate goes first, with
          its body in front (thesis, chapter 5)
Search order (which node of the SLD tree next): depth or breadth.  Unless one
is named, prioritized searches breadth first, so that an endless branch cannot
hide the answers on others, and prolog and fair search depth first.

Negation as failure is safe: ``not G`` waits until G is ground, and is then
decided by a complete sub-search.  Sub-searches are frames on an explicit
stack, so nothing here recurses.

A search drops a query it has explored before, up to the names of variables, so
going round a cycle ends.  That loses nothing: the first one finds, or will
find, the same answers, and is stuck if the second would be.  Each answer is
then given once, not once for each proof, and ``not`` succeeds for a goal that
only a cycle supports, as in the well-founded semantics.  This is not in the
thesis; ``all_proofs`` turns it off.
"""

from collections import deque
from dataclasses import dataclass

from .analysis import CallSet, Finiteness
from .analysis.predicates import predicate_positions
from .analysis.program import layout, literal
from .repeats import Keys
from .terms import App, Const, Var, app, spine, substitute, unify, variables

NOT = Const("not")


# Other accepted spellings of a strategy's name.
SPELLINGS = {"prioritised": "prioritized"}


class EngineError(Exception):
    pass


class LimitExceeded(Exception):
    pass


@dataclass(frozen=True, slots=True)
class _Node:
    goals: tuple
    answer: tuple  # current values of the query's variables
    selected: int = 0
    clause: int = 0  # next clause to try against the selected goal
    preferred: bool = False  # selected because it is known to terminate


class _Frame:
    """The search for one query: the outer one, or the inside of a ``not``."""

    def __init__(self, node, continuation=None):
        self.frontier = deque([node])
        self.continuation = continuation  # resumes if this search fails
        self.stuck = False
        self.explored = set()  # keys of the queries met; not shared with any other search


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
        """``trace(depth, goals, index, proved)`` is told of each goal chosen.

        With ``all_proofs`` an answer is given once for each proof, and a query
        met before is explored again.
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

    def _choose(self, goals):
        """``(index of the next goal or None, is it known to terminate)``."""
        if self.strategy == "prioritized":
            calls = self.database.call_set()
            for index, goal in enumerate(goals):
                key = literal(goal, self.database.predicate_positions()).key
                if key is not None:
                    self.asked.add(key)  # first, in case the analysis is interrupted
                if calls.is_callable(goal):
                    return index, True
        return _select(goals), False

    def __iter__(self):
        # The parser makes variables with a `_`, for arithmetic; nobody asked for those.
        query = [v for v in variables(self.goals) if not v.name.startswith("_")]
        breadth = self.order == "breadth"
        frames = [_Frame(_Node(self.goals, tuple(query)))]
        renamings = 0
        keys = Keys()

        while frames:
            frame = frames[-1]
            if not frame.frontier:  # this search is exhausted
                frames.pop()
                if not frames:
                    return
                if frame.stuck:  # so we cannot say the negated goal failed
                    frames[-1].stuck = True
                    self.stuck = self.stuck or len(frames) == 1
                else:
                    frames[-1].frontier.append(frame.continuation)
                continue

            node = frame.frontier.popleft() if breadth else frame.frontier.pop()
            if not (node.clause or self.all_proofs):
                # Every query in a frame has as many answer terms as the others,
                # so equal keys split into goals and answer at the same place.
                key = keys.key((*node.goals, *node.answer))
                if key in frame.explored:
                    continue
                frame.explored.add(key)
            if not node.goals:
                if len(frames) > 1:
                    frames.pop()  # the negated goal has a proof, so `not` fails
                else:
                    yield {v.name: value for v, value in zip(query, node.answer, strict=True)}
                continue

            if node.clause:
                index, preferred = node.selected, node.preferred
            else:
                index, preferred = self._choose(node.goals)
                if self.trace is not None:
                    self.trace(len(frames) - 1, node.goals, index, preferred)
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
                frames.append(_Frame(_Node((args[0],), ()), _Node(rest, node.answer)))
                continue

            clauses = self.database.predicates.get(head.name, ())
            if node.clause >= len(clauses):
                continue
            if self.limit is not None and self.resolutions >= self.limit:
                raise LimitExceeded(f"gave up after {self.limit} resolutions")
            self.resolutions += 1
            if self.strategy == "prioritized" and not preferred:
                self.fair_steps += 1

            if node.clause + 1 < len(clauses):
                later = _Node(node.goals, node.answer, index, node.clause + 1, preferred)
                (frame.frontier.appendleft if breadth else frame.frontier.append)(later)

            renamings += 1
            entry = clauses[node.clause]
            clause_head, body = _rename(entry, renamings)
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
            in_front = self.strategy == "prolog" or preferred
            goals = body + rest if in_front else rest + body
            frame.frontier.append(
                _Node(
                    tuple(substitute(g, subst) for g in goals),
                    tuple(substitute(t, subst) for t in node.answer),
                )
            )
