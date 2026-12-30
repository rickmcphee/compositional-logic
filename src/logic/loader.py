"""Read programs, with the standard prelude in front of them."""

from pathlib import Path

from .engine import Database
from .parser import ParseError, parse_program
from .terms import spine

BUILTIN = Path(__file__).with_name("builtin.clp")
PRELUDE = Path(__file__).with_name("prelude.clp")


class LoadError(Exception):
    pass


def _clauses(path):
    try:
        return parse_program(Path(path).read_text(encoding="utf-8"))
    except (OSError, UnicodeError, ParseError) as error:
        raise LoadError(f"{path}: {error}") from error


def _names(clauses):
    return {spine(clause.head)[0].name for clause in clauses}


def standard_clauses():
    """The clauses of the standard prelude: both of its files."""
    return _clauses(BUILTIN) + _clauses(PRELUDE)


def load(paths=(), prelude=True):
    """A database of the programs at ``paths``.

    A program may not add clauses to a predicate the prelude defines: that
    would silently change the meaning of both.
    """
    clauses = standard_clauses() if prelude else []
    reserved = _names(clauses)
    for path in paths:
        program = _clauses(path)
        clashes = sorted(_names(program) & reserved)
        if clashes:
            raise LoadError(
                f"{path}: already defined by the prelude: {', '.join(clashes)} "
                "(rename, or use --no-prelude)"
            )
        clauses += program
    return Database(clauses)
