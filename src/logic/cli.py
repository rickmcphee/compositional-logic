"""The command line: load programs, then answer queries at a `# :-` prompt."""

import argparse
import sys

from .analysis.callset import least
from .engine import SPELLINGS, EngineError, LimitExceeded, Search
from .loader import LoadError, load
from .parser import ParseError, parse_query
from .printer import show


def _plural(count, word):
    return f"{count} {word}{'' if count == 1 else 's'}"


_REASONS = {
    "ends": "proved to terminate",
    "table": "from its table",
    "last": "last goal, in the same table",
    "fair": "fair step",
}


def _tracer(out):
    def trace(depth, goals, index, why):
        indent = "  " * (depth + 1)
        out.write(f"{indent}goals: {', '.join(show(goal) for goal in goals)}\n")
        if index is None:
            out.write(f"{indent}stuck: no goal can be run\n")
        else:
            out.write(f"{indent}take: {show(goals[index])}  ({_REASONS[why]})\n")

    return trace


def _known(layout, pattern):
    """The outermost arguments and parts that are ground, named ``1``, ``1.2``."""
    names = []
    work = [(entry, str(i), True) for i, entry in enumerate(layout, 1)][::-1]
    for ground in pattern:  # a pattern lists each argument followed by its parts
        entry, name, wanted = work.pop()
        if ground and wanted:
            names.append(name)
        if entry is not None:
            inside = wanted and not ground
            work.extend((part, f"{name}.{i}", inside) for i, part in ((2, entry[1]), (1, entry[0])))
    return names


def _when_proved(layout, patterns):
    """In words, the least that must be known, from the least ground patterns."""
    if not patterns:
        return "never proved"
    if not any(patterns[0]):
        return "always proved"
    return f"proved when {_are_known(layout, patterns)}"


def _are_known(layout, patterns):
    ways = []
    for pattern in patterns:
        known = _known(layout, pattern)
        if len(known) == 1:
            ways.append((f"argument {known[0]}", "is"))
        else:
            ways.append((f"arguments {', '.join(known[:-1])} and {known[-1]}", "are"))
    (first, verb), rest = ways[0], ways[1:]
    return ", or ".join([f"{first} {verb} known", *(way for way, _ in rest)])


def _predicate(key):
    """``conv leq/2``: a predicate as written, with ``_`` for data inside it."""
    name, count = key[0], key[1]
    written = [name]
    shape = list(key[2]) if len(key) > 2 else []
    while shape and shape[-1] is None:  # the data after the last predicate
        shape.pop()
    work = shape[::-1]
    while work:
        entry = work.pop()
        if entry is None:
            written.append(" _")
        elif isinstance(entry, str):
            written.append(entry)
        else:
            inner, entries = entry
            if entries:
                written.append(f" ({inner}")
                work.append(")")
                work.extend(reversed(entries))
            else:
                written.append(f" {inner}")
    return f"{''.join(written)}/{count}"


def _show_calls(search, out):
    database = search.database
    tabled = {}
    for table in search.tables:
        tabled.setdefault(table.key, set()).add(table.pattern)
    for key, patterns in database.call_set().reached(search.asked).items():
        out.write(f"{_predicate(key)}: {_when_proved(database.layout(key), patterns)}")
        used = least(tabled.get(key, ()))
        if used:
            out.write("; tabled")
            if any(used[0]):
                out.write(f" when {_are_known((None,) * key[1], used)}")
        out.write("\n")


def _answer_query(search, stdin, out):
    solutions = 0
    for answer in search:
        solutions += 1
        if not answer:
            out.write("yes\n")
            break
        out.write("\n".join(f"{name} = {show(term)}" for name, term in answer.items()))
        out.write(" ? ")
        out.flush()
        if stdin.readline().strip() == ".":
            out.write("yes\n")
            break
    else:
        if search.stuck:
            out.write(
                "stuck: a remaining goal is `not` of a non-ground goal, "
                "or has an unbound predicate\n"
            )
        else:
            out.write("no\n")
    out.write(f"[{_plural(search.resolutions, 'resolution')}, {_plural(solutions, 'solution')}]\n")


def main(argv=None, stdin=None, stdout=None):
    stdin = stdin or sys.stdin
    out = stdout or sys.stdout
    arguments = argparse.ArgumentParser(prog="logic", description=__doc__)
    arguments.add_argument("files", nargs="*", help="programs to load")
    arguments.add_argument(
        "--strategy",
        choices=["fair", "prolog", "prioritized"],
        type=lambda name: SPELLINGS.get(name, name),
        default="prioritized",
    )
    arguments.add_argument(
        "--search",
        choices=["depth", "breadth"],
        help="default: breadth with prioritized, depth otherwise",
    )
    arguments.add_argument("--limit", type=int, help="give up after this many resolutions")
    arguments.add_argument(
        "--all-proofs",
        action="store_true",
        help="give an answer once for each proof, and follow cycles for ever",
    )
    arguments.add_argument(
        "--no-prelude", action="store_true", help="do not load the standard prelude"
    )
    arguments.add_argument("--trace", action="store_true", help="print each goal chosen, and why")
    arguments.add_argument(
        "--show-calls",
        action="store_true",
        help="after a query, print what must be known for its predicates to terminate",
    )
    options = arguments.parse_args(argv)
    if (options.trace or options.show_calls) and options.strategy != "prioritized":
        arguments.error("--trace and --show-calls need --strategy prioritized")

    try:
        database = load(options.files, prelude=not options.no_prelude)
    except LoadError as error:
        out.write(f"{error}\n")
        return 1

    while True:
        try:
            out.write("# :- ")
            out.flush()
            line = stdin.readline()
            if not line:
                out.write("\n")
                return 0
            if line.strip():
                _query(database, line, options, stdin, out)
        except KeyboardInterrupt:
            out.write("\ninterrupted\n")


def _query(database, line, options, stdin, out):
    search = None
    try:
        search = Search(
            database,
            parse_query(line),
            options.strategy,
            options.search,
            options.limit,
            _tracer(out) if options.trace else None,
            options.all_proofs,
        )
        _answer_query(search, stdin, out)
    except (ParseError, EngineError, LimitExceeded) as error:
        out.write(f"{error}\n")
    except MemoryError:
        out.write("out of memory\n")
    except KeyboardInterrupt:
        out.write("\ninterrupted\n")
    if options.show_calls and search is not None:
        _show_calls(search, out)
