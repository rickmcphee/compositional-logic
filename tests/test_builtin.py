"""builtin.clp holds what needs primitive syntax; prelude.clp only definitions."""

import tomllib
from collections import Counter
from pathlib import Path

import pytest

from logic.engine import Database, Search
from logic.loader import BUILTIN, PRELUDE, LoadError, load
from logic.parser import parse_program, parse_query
from logic.printer import show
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


@pytest.mark.parametrize(
    ("query", "count"), [("reverse X = [1,2,3].", 1), ("perm X = [1,2,3].", 6)]
)
def test_still_finishes_backwards_under_prolog(query, count):
    search = Search(load(), parse_query(query), strategy="prolog", limit=10_000)
    assert len(list(search)) == count


def test_samelength_is_gone():
    assert not {"samelength", "zipWith"} & set(load().predicates)


def test_segment_backwards():
    search = Search(load(), parse_query("segment P = [1,2]."), limit=10_000)
    assert {show(answer["P"]) for answer in search} == {"[]", "[1]", "[2]", "[1,2]"}


@pytest.mark.parametrize("name", ["test", "top", "splitby", "joinby"])
def test_new_names_are_reserved(tmp_path, name):
    path = tmp_path / "p.clp"
    path.write_text(f"{name} a b\n", encoding="utf-8")
    with pytest.raises(LoadError, match="already defined"):
        load([path])


def test_rewritten_with_combinators():
    defined = {spine(c.head)[0].name for c in clauses(PRELUDE)}
    assert {"prefix", "suffix", "ordered", "star"} <= defined
    assert not {"shorter", "longer"} & set(load().predicates)


def test_filtering_by_member_stays_cheap():
    # member as a definition takes over ten times as many resolutions here.
    query = parse_query("filter (~member [2,4,6]) [1,2,3,4,5,6,7,8,9,10] = Y.")
    search = Search(load(), query, strategy="fair", limit=3_000)
    assert [show(answer["Y"]) for answer in search] == ["[2,4,6]"]


def test_builtin_runs_by_itself():
    search = Search(Database(clauses(BUILTIN)), parse_query("perm [1,2] = Y."), limit=1_000)
    assert [show(answer["Y"]) for answer in search] == ["[1,2]", "[2,1]"]
