"""The translation of programs to ordinary clauses over one predicate, ``holds``.

A rule ``H if G`` becomes ``holds H if holds G``.  A definition ``H == B`` takes
any number of further arguments, so it stands for a clause
``holds (H X1 ... Xn) if holds (B X1 ... Xn)`` for each n; here n stops at
``EXTRA``, and a search that would need more raises ``TooManyArguments``.

A ``not G`` that is written as a goal becomes ``not (holds G)``.  One more clause,
``holds (not G) if not (holds G)``, is for any other ``not``: one inside another,
or one that becomes a goal when a variable is bound to it, as in ``filter not``.
"""

from logic.engine import NOT, Database, EngineError, Search
from logic.parser import Clause
from logic.printer import show
from logic.terms import App, Const, Var, app, spine, substitute, variables

EXTRA = 4  # the most further arguments a definition is given
HOLDS = Const("holds")


class TooManyArguments(Exception):
    pass


def holds(goal):
    """``holds G`` for the goal G, and ``not (holds G)`` for ``not G``."""
    if isinstance(goal, App) and goal.fun == NOT:
        return App(NOT, App(HOLDS, goal.arg))
    return App(HOLDS, goal)


def translate(database):
    goal = Var("G")
    clauses = [Clause(App(HOLDS, App(NOT, goal)), (holds(App(NOT, goal)),))]
    for entries in database.predicates.values():
        for clause, _ in entries:
            for n in range(EXTRA + 1 if clause.definition else 1):
                extra = [Var(f"${i}") for i in range(n)]  # no source can write a `$` name
                head = App(HOLDS, app(clause.head, *extra))
                body = tuple(holds(app(goal, *extra)) for goal in clause.body)
                clauses.append(Clause(head, body))
    return Database(clauses)


class TargetSearch(Search):
    """Fair, breadth-first search of the translation of ``source`` and ``goals``.

    A goal whose predicate is unbound waits, as it does in the source.  The
    engine cannot see that for itself, as every goal's predicate is ``holds``.
    It finds every proof, so that a test can compare how often answers come.
    """

    def __init__(self, source, goals, limit=None):
        goals = [holds(goal) for goal in goals]
        super().__init__(translate(source), goals, "fair", "breadth", limit, all_proofs=True)
        self.arity = {}  # the fewest arguments a definition of each predicate takes
        for name, entries in source.predicates.items():
            taken = [len(spine(clause.head)[1]) for clause, _ in entries if clause.definition]
            if taken:
                self.arity[name] = min(taken)

    def _choose(self, goals):
        for index, goal in enumerate(goals):
            if goal.fun == NOT:
                if goal.ground:
                    return index, "fair"
                continue
            predicate, args = spine(goal.arg)
            if isinstance(predicate, Var) or (predicate == NOT and not goal.ground):
                continue
            if predicate == NOT and len(args) != 1:
                raise EngineError("`not` takes exactly one goal")
            if len(args) - self.arity.get(predicate.name, len(args)) > EXTRA:
                raise TooManyArguments(show(goal.arg))
            return index, "fair"
        return None, "fair"


def outcome(search):
    """``(answers in order, "no" or "stuck")``, with variables renamed alike."""
    answers = []
    for answer in search:
        names = {v: Var(f"V{i}") for i, v in enumerate(variables(tuple(answer.values())))}
        answers.append({name: show(substitute(value, names)) for name, value in answer.items()})
    return answers, "stuck" if search.stuck else "no"
