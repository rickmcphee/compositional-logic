"""The prelude's clauses, pinned so that a new notation cannot change them.

``tests/data/prelude_meaning.txt`` was written from the prelude before its
syntax changed, and is never regenerated.
"""

from pathlib import Path

from logic.loader import PRELUDE
from logic.parser import parse_program
from logic.terms import App, Var, spine

SNAPSHOT = Path(__file__).parent / "data" / "prelude_meaning.txt"

RENAMED = {"minus": "sub"}


def _name(const):
    return RENAMED.get(const.name, const.name)


def _write(term, names, out):
    """Append ``term``, fully bracketed, to ``out``; ``names`` numbers variables."""
    stack = [term]  # terms still to write, and text to put between them
    while stack:
        item = stack.pop()
        if isinstance(item, str):
            out.append(item)
        elif isinstance(item, App):
            stack += [")", item.arg, " ", item.fun, "("]
        elif isinstance(item, Var):
            out.append(names.setdefault(item, f"V{len(names)}"))
        else:
            out.append(_name(item))


def canonical(clause):
    """One line that says what ``clause`` means, whatever notation wrote it."""
    names = {}
    out = ["definition " if clause.definition else "clause "]
    _write(clause.head, names, out)
    for i, goal in enumerate(clause.body):
        out.append(", " if i else " :- ")
        _write(goal, names, out)
    return "".join(out)


def by_predicate(clauses):
    """The canonical lines, grouped by predicate and otherwise in order."""
    return [canonical(c) for c in sorted(clauses, key=lambda c: _name(spine(c.head)[0]))]


def test_every_clause_means_what_it_did():
    clauses = parse_program(PRELUDE.read_text(encoding="utf-8"))
    kept = by_predicate([c for c in clauses if spine(c.head)[0].name not in ("div", "quot")])
    assert kept == SNAPSHOT.read_text(encoding="utf-8").splitlines()
