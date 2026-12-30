"""builtin.clp holds what needs primitive syntax; prelude.clp only definitions."""

import tomllib
from collections import Counter
from pathlib import Path

from logic.loader import BUILTIN, PRELUDE, load
from logic.parser import parse_program
from logic.terms import App, Const, spine

PYPROJECT = Path(__file__).parents[1] / "pyproject.toml"


def clauses(path):
    return parse_program(path.read_text(encoding="utf-8"))


def constants(found):
    """The names of every constant in the heads and bodies of ``found``."""
    stack = [term for clause in found for term in (clause.head, *clause.body)]
    names = set()
    while stack:
        term = stack.pop()
        if isinstance(term, App):
            stack += [term.fun, term.arg]
        elif isinstance(term, Const):
            names.add(term.name)
    return names


def test_the_prelude_is_single_definitions():
    counts = Counter(spine(c.head)[0].name for c in clauses(PRELUDE))
    assert all(c.definition and counts[spine(c.head)[0].name] == 1 for c in clauses(PRELUDE))


def test_builtin_stands_alone():
    prelude = {spine(c.head)[0].name for c in clauses(PRELUDE)}
    assert constants(clauses(BUILTIN)) & prelude == set()


def test_no_prelude_skips_both_files():
    assert load(prelude=False).predicates == {}


def test_both_files_are_packaged():
    data = tomllib.loads(PYPROJECT.read_text(encoding="utf-8"))
    assert {"builtin.clp", "prelude.clp"} <= set(
        data["tool"]["setuptools"]["package-data"]["logic"]
    )
