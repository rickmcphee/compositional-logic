"""The command line: load programs, then answer queries at a `# :-` prompt."""

import argparse
import sys

from .engine import EngineError, LimitExceeded, Search
from .loader import LoadError, load
from .parser import ParseError, parse_query
from .printer import show


def _plural(count, word):
    return f"{count} {word}{'' if count == 1 else 's'}"


def _answer_query(database, goals, options, stdin, out):
    search = Search(database, goals, options.strategy, options.search, options.limit)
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
    arguments.add_argument("--strategy", choices=["fair", "prolog", "prioritised"], default="fair")
    arguments.add_argument("--search", choices=["depth", "breadth"], default="depth")
    arguments.add_argument("--limit", type=int, help="give up after this many resolutions")
    arguments.add_argument(
        "--no-prelude", action="store_true", help="do not load the standard prelude"
    )
    options = arguments.parse_args(argv)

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
    try:
        _answer_query(database, parse_query(line), options, stdin, out)
    except (ParseError, EngineError, LimitExceeded) as error:
        out.write(f"{error}\n")
    except MemoryError:
        out.write("out of memory\n")
