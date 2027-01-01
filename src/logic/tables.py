"""Tables: the answers of goals that are solved once, and then looked up.

A table belongs to a predicate, which of its arguments are used, and what those
are.  Its other arguments are left open, so one table answers every goal that
differs only in them.
"""

from .terms import App, Const, Var, substitute, unify, variables

_ALL = Const("all")


class Table:
    def __init__(self, key, pattern, known):
        self.key = key
        self.pattern = pattern  # which arguments it is for
        self.known = known  # those arguments, and None for each of the others
        self.answers = []  # each the values of all the arguments, and ground
        self.waiting = []  # searches that have used every answer there is so far
        self.filler = None  # the search that is filling it, once begun
        self.finished = False
        self.stuck = False  # some branch could not go on, so answers may be missing
        self._met = set()

    def add(self, answer, name):
        """Add an answer, unless one of the same ``name`` is there.  Is it new?"""
        if name in self._met:
            return False
        self._met.add(name)
        self.answers.append(answer)
        return True

    def finish(self, stuck):
        self.finished, self.stuck, self.waiting, self.filler = True, stuck, [], None


class Tables:
    """The tables of one search, each there once."""

    def __init__(self, keys):
        self._keys = keys
        self._made = {}

    def __iter__(self):
        """Those begun, whether or not they were finished."""
        return (table for table in self._made.values() if table.finished or table.filler)

    def find(self, key, pattern, args):
        """The table for a goal, made if there is none yet."""
        known = tuple(arg if used else None for arg, used in zip(args, pattern, strict=True))
        name = key, pattern, self._keys.key([arg for arg in known if arg is not None])
        if name not in self._made:
            self._made[name] = Table(key, pattern, known)
        return self._made[name]


def match(terms, wanted):
    """What makes ``terms`` equal to those ``wanted``, which may be None; or None."""
    one = two = _ALL
    for term, want in zip(terms, wanted, strict=True):
        if want is not None:
            one, two = App(one, term), App(two, want)
    return unify(one, two)


def passes_on(head, table, args, pattern):
    """Are the answers of this last goal, as they stand, those of the table's rule?

    That is so if the rule's outputs are still variables: nothing but the last
    goal is left to bind them.  It must also leave open all that it does not
    use.  Nothing then builds up, however long a chain of such goals is.
    """
    outputs = [term for term, known in zip(head, table.known, strict=True) if known is None]
    left = [arg for arg, used in zip(args, pattern, strict=True) if not used]
    return all(isinstance(term, Var) for term in (*outputs, *left))


def start(rule, args, head, number):
    """``head`` and then the rule's goals, once the rule is used for ``args``; or None.

    The rule's variables are renamed, and numbered from ``number`` on.
    """
    names = variables((*rule.head, *rule.body))
    fresh = {var: Var(var.name, number + i) for i, var in enumerate(names)}
    subst = match(tuple(substitute(term, fresh) for term in rule.head), args)
    if subst is None:
        return None
    body = (substitute(goal, fresh) for goal in rule.body)
    return tuple(substitute(term, subst) for term in (*head, *body))
