"""The prelude's clauses, pinned so that a new notation cannot change them.

``tests/data/prelude_meaning.txt`` was written from the prelude before its
syntax changed, and is never regenerated.
"""

from pathlib import Path

from logic.loader import standard_clauses
from logic.parser import parse_program
from logic.terms import App, Var, spine

SNAPSHOT = Path(__file__).parent / "data" / "prelude_meaning.txt"

RENAMED = {"minus": "sub", "zipwith": "zipWith"}  # to the snapshot's names

# Predicates given another meaning, or added, since the snapshot.  The queries
# in programs/prelude/prelude.test cover what they do.  See
# docs/superpowers/specs/2026-12-30-builtin-prelude-split-design.md, and for
# splitby and joinby 2027-01-01-text-design.md.
CHANGED = {"div", "quot", "min", "max", "samelength", "reverse", "perm"}
CHANGED |= {"prefix", "suffix", "ordered", "star"}
# Left the prelude for a program, unchanged, so the snapshot still checks them.
MOVED = {"shorter", "longer"}
LUP = Path(__file__).parents[1] / "programs" / "lup" / "lup.clp"
ADDED = {"top", "test", "inl", "inr", "dom", "ran", "either", "under", "segment"}
ADDED |= {"splitby", "joinby"}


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


def _head(line):
    """The predicate that a snapshot line is a clause of."""
    return line.split(" ", 1)[1].lstrip("(").split(" ", 1)[0].rstrip(")")


def test_every_clause_means_what_it_did():
    kept = [c for c in standard_clauses() if spine(c.head)[0].name not in CHANGED | ADDED]
    program = parse_program(LUP.read_text(encoding="utf-8"))
    kept += [c for c in program if spine(c.head)[0].name in MOVED]
    pinned = SNAPSHOT.read_text(encoding="utf-8").splitlines()
    unchanged = [line for line in pinned if _head(line) not in CHANGED]
    assert by_predicate(kept) == unchanged
