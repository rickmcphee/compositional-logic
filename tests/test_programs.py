"""Every query in programs/*/*.test gives the answers written under it.

In a .test file, "%" lines describe the query that follows, "?-" is the query,
"%=" lines are its answers in order ("no" means there are no more), and a "%!"
line gives command-line options.

A query that names no --strategy must give its answers under the default and
under "fair". Where the order of answers differs, the file gives the query a
second time with "--strategy fair", and that one speaks for "fair".
"""

from pathlib import Path

import pytest

from logic.engine import LimitExceeded, Search
from logic.loader import load
from logic.parser import parse_query
from logic.printer import show

PROGRAMS = Path(__file__).parent.parent / "programs"


def blocks(path):
    """The queries of a .test file: (line, query, options, answers, comments)."""
    description, options, query, expected = [], "", None, []
    for number, line in enumerate(path.read_text().splitlines() + [""], 1):
        if line.startswith("?-"):
            query, where = line, number
        elif line.startswith("%="):
            expected.append(line[2:].strip())
        elif line.startswith("%!"):
            options = line[2:].strip()
        elif line.startswith("%"):
            description.append(line)
        elif not line.strip():
            if query:
                yield where, query, options, expected, description
            description, options, query, expected = [], "", None, []


def cases():
    for path in sorted(PROGRAMS.glob("*/*.test")):
        found = list(blocks(path))
        given_for_fair = {query for _, query, options, *_ in found if "--strategy fair" in options}
        for number, query, options, expected, description in found:
            where = f"{path.stem}:{number}"
            yield pytest.param(path, query, options, expected, description, id=where)
            if "--strategy" not in options and query not in given_for_fair:
                fair = f"{options} --strategy fair".strip()
                yield pytest.param(path, query, fair, expected, description, id=f"{where}-fair")


def run(search, wanted):
    answers = iter(search)
    results = []
    try:
        for _ in wanted:
            answer = next(answers, None)
            if answer is None:
                results.append("stuck" if search.stuck else "no")
                break
            results.append(", ".join(f"{k} = {show(v)}" for k, v in answer.items()) or "yes")
    except LimitExceeded:
        results.append("gave up")
    return results


@pytest.mark.parametrize("path, query, options, expected, description", list(cases()))
def test_query(path, query, options, expected, description):
    assert description and expected, "each query needs a description and answers"
    words = options.split()
    settings = dict(zip((w.lstrip("-") for w in words[::2]), words[1::2], strict=True))
    program = path.with_suffix(".clp")
    assert program.exists() or path.stem == "prelude", f"no program for {path.name}"
    search = Search(
        load([program] if program.exists() else []),
        parse_query(query),
        strategy=settings.get("strategy", "prioritized"),
        order=settings.get("search"),
        limit=int(settings.get("limit", 500_000)),
    )
    assert run(search, expected) == expected
