"""Parser for `.log` programs and queries.

The syntax is ``grammar.lark``; this module builds a term for each of its rules
while Lark parses, so no tree is built and nothing recurses over the input.
"""

from dataclasses import dataclass
from pathlib import Path

from lark import Lark, Transformer, v_args
from lark.exceptions import UnexpectedCharacters, UnexpectedInput

from .layout import Layout
from .terms import App, Const, Var, app, spine

GRAMMAR = Path(__file__).with_name("grammar.lark")


class ParseError(Exception):
    def __init__(self, line, message):
        super().__init__(f"line {line}: {message}")
        self.line = line


@dataclass(frozen=True, slots=True)
class Clause:
    head: object
    body: tuple
    definition: bool = False  # ``head = body``, whose body is the one term


def number(n):
    term = Const("z")
    for _ in range(n):
        term = App(Const("s"), term)
    return term


def cons(head, tail):
    return app(Const("cons"), head, tail)


def linked(items):
    """The list of ``items``, as ``cons`` cells ending in ``nil``."""
    term = Const("nil")
    for item in reversed(items):
        term = cons(item, term)
    return term


def operator(token):
    """The predicate that ``$name`` stands for."""
    return Const(token[1:].strip())


def clause(end, head, body=(), definition=False):
    predicate = spine(head)[0]
    if not isinstance(predicate, Const) or predicate.name == "not":
        raise ParseError(end.value, "a clause head must start with a predicate name")
    return Clause(head, body, definition)


def apply_to_children(name):
    """A rule that means ``name`` applied to its parts."""
    return lambda self, *parts: app(Const(name), *parts)


@v_args(inline=True)
class Builder(Transformer):
    def program(self, *clauses):
        return list(clauses)

    def query(self, *parts):
        return next((list(part) for part in parts if isinstance(part, tuple)), [])

    def fact(self, head, end):
        return clause(end, head)

    def rule(self, head, *rest):
        *goals, end = rest
        return clause(end, head, *goals)

    def definition(self, head, body, end):
        return clause(end, head, (body,), definition=True)

    def goals(self, *goals):
        return goals

    def terms(self, *terms):
        return terms

    cup = apply_to_children("cup")
    cap = apply_to_children("cap")
    par = apply_to_children("par")
    cons = apply_to_children("cons")
    conv = apply_to_children("conv")
    star = apply_to_children("star")
    closure = apply_to_children("closure")

    def after(self, second, first):
        return app(Const("comp"), first, second)

    def app(self, function, argument):
        return App(function, argument)

    def op(self, left, name, right):
        return app(operator(name), left, right)

    def section(self, left, name):
        return App(operator(name), left)

    def var(self, token):
        return Var(str(token))

    def name(self, token):
        return Const(str(token))

    def number(self, token):
        return number(int(token))

    def string(self, token):
        return linked([Const(char) for char in token[1:-1]])

    def char(self, token):
        return Const(token[1])

    def pair(self, *parts):
        *firsts, term = parts
        for first in reversed(firsts):
            term = app(Const("pair"), first, term)
        return term

    def list(self, items=()):
        return linked(items)


def build(start):
    """The parser for ``start``, with its own layout rule."""
    return Lark.open(
        GRAMMAR,
        parser="lalr",
        lexer="basic",
        start=start,
        postlex=Layout(query=start == "query"),
        transformer=Builder(),
    )


PROGRAM, QUERY = build("program"), build("query")


def explain(error, query):
    """What is wrong, in the writer's terms."""
    if isinstance(error, UnexpectedCharacters):
        found = error.char  # includes '=' in a query, whose grammar has no such token
    elif error.token.type == "$END":
        return "unexpected end of input"
    elif error.token.type == "END":
        return "unexpected '.'"
    else:
        found = error.token.value
    message = f"unexpected {found!r}"
    if query and found == "=":
        message += "; a query cannot define, so ask `id X Y`"
    elif found == ".":
        message += "; put an operator expression in parentheses, one clause to a line"
    return message


def parse(parser, text):
    try:
        return parser.parse(text)
    except UnexpectedInput as error:
        raise ParseError(error.line, explain(error, parser is QUERY)) from error


def parse_program(text):
    return parse(PROGRAM, text)


def parse_query(text):
    """Goals of a query; the ``# :-`` or ``?-`` prefix and final '.' are optional."""
    return parse(QUERY, text)
