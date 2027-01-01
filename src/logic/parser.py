"""Parser for `.clp` programs and queries.

The syntax is ``grammar.lark``; this module builds a term for each of its rules
while Lark parses, so no tree is built and nothing recurses over the input.
"""

from dataclasses import dataclass
from itertools import count
from pathlib import Path

from lark import Lark, Transformer, v_args
from lark.exceptions import UnexpectedCharacters, UnexpectedInput

from .layout import Layout, ParseError
from .sugar import (
    COMPARISONS,
    MARKERS,
    ZERO,
    Marker,
    arithmetic,
    comparison,
    equation,
    expand,
    expand_clause,
    needs_goals,
    plus,
)
from .terms import App, Const, Var, app, spine

GRAMMAR = Path(__file__).with_name("grammar.lark")


@dataclass(frozen=True, slots=True)
class Clause:
    head: object
    body: tuple
    definition: bool = False  # ``head == body``, whose body is the one term


# The heads of lists written with `:`, brackets or a string, as ``ZERO`` is of
# written numbers: equal to the names `cons` and `nil`, but not the same objects.
CONS, NIL = Const("cons"), Const("nil")


def cons(head, tail):
    return app(CONS, head, tail)


def linked(items):
    """The list of ``items``, as ``cons`` cells ending in ``nil``."""
    term = NIL
    for item in reversed(items):
        term = cons(item, term)
    return term


def character(char):
    """The constant for one character.

    Its name includes the quotes, which no name in source can, so ``'a'`` is not
    ``a`` and ``'z'`` is not zero.
    """
    return Const(f"'{char}'")


# What may follow a backslash in a string or a character, and what the two are.
ESCAPES = {"n": "\n", "t": "\t", '"': '"', "'": "'", "\\": "\\"}


def unescape(token):
    """The characters between the quotes of ``token``."""
    chars = iter(token[1:-1])
    found = []
    for char in chars:
        if char == "\\":
            escape = next(chars)  # the lexer pairs every backslash
            if escape not in ESCAPES:
                known = r"""write \n, \t, \", \' or \\"""
                raise ParseError(token.line, f"unknown escape `\\{escape}`; {known}")
            char = ESCAPES[escape]
        found.append(char)
    return found


def is_character(term):
    return isinstance(term, Const) and term.name.startswith("'")


def operator(token):
    """The predicate that ``$name`` stands for."""
    return Const(token[1:].strip())


def is_data_head(head, definition, output):
    """Whether ``head`` is a value, and so cannot name what a clause is about."""
    predicate, args = spine(head)
    # Written as a number or a list, rather than by the name `z`, `cons` or `nil`.
    if predicate is ZERO or predicate is CONS or predicate is NIL:
        return True
    if is_character(predicate):
        return True
    if predicate.name == "cons":
        # ``cons`` is also a prelude relation, so ``cons L M`` may be a fact about it.
        return len(args) + (output is not None or definition) > 2
    return predicate.name in ("s", "pair") and bool(args)


def check_head(line, head, definition, output):
    predicate = spine(head)[0]
    if not isinstance(predicate, Const) or predicate.name == "not":
        raise ParseError(line, "a clause head must start with a predicate name")
    if isinstance(predicate, Marker):
        advice = f"name the predicate, as in `{MARKERS[predicate.name].name} (M,N)`"
        raise ParseError(line, f"arithmetic cannot head a clause; {advice}")
    if is_data_head(head, definition, output):
        raise ParseError(line, "a number, a character, a tuple or a list cannot head a clause")
    if output is not None and isinstance(head, Const):
        advice = "write `==` to define it, or give a fact about it without `=`"
        raise ParseError(line, f"a bare name cannot take `=`; {advice}")


def clause(end, head, goals=(), output=None):
    """A clause whose head is ``head``, applied to ``output`` if it has one."""
    check_head(end.value, head, False, output)
    return Clause(*expand_clause(head, output, goals, end.value))


def definition(end, head, body):
    check_head(end.value, head, True, None)
    if needs_goals(head) or needs_goals(body):
        advice = "write a clause with `=` instead"
        raise ParseError(end.value, f"a definition has no goals to do arithmetic in; {advice}")
    return Clause(head, (body,), definition=True)


def rule_clause(end, head, goals, output=None):
    if not goals:
        raise ParseError(end.value, "`if` needs a body; write a fact as a bare head")
    return clause(end, head, goals, output)


def apply_to_children(name):
    """A rule that means ``name`` applied to its parts."""
    return lambda self, *parts: app(Const(name), *parts)


def postfix(name):
    """A rule that means ``name`` applied to what is before a symbol."""
    return lambda self, relation, symbol: App(Const(name), relation)


@v_args(inline=True)
class Builder(Transformer):
    def program(self, *clauses):
        return list(clauses)

    def query(self, goals, end=None):
        return expand(goals, end.value if end else 1, count(1))

    def fact(self, head, end):
        return clause(end, head)

    def rule(self, head, goals, end):
        return rule_clause(end, head, goals)

    def output_fact(self, head, output, end):
        return clause(end, head, output=output)

    def output_rule(self, head, output, goals, end):
        return rule_clause(end, head, goals, output)

    def definition(self, head, body, end):
        return definition(end, head, body)

    def goals(self, *goals):
        return goals

    def equation(self, left, right):
        return equation(left, right)

    def comparison(self, left, operator, right):
        return comparison(left, str(operator), right)

    def arithmetic(self, left, operator, right):
        return arithmetic(left, str(operator), right, operator.line)

    def terms(self, *terms):
        return terms

    cup = apply_to_children("cup")
    cap = apply_to_children("cap")
    par = apply_to_children("par")
    conv = apply_to_children("conv")
    star = postfix("star")
    closure = postfix("closure")

    def cons(self, head, tail):
        return cons(head, tail)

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
        return plus(int(token), ZERO)

    def string(self, token):
        return linked([character(char) for char in unescape(token)])

    def char(self, token):
        return character(*unescape(token))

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


BRACKET = "put an operator expression in parentheses"
DEFINES = "`==` defines a name, and only a clause can; write `=` for a goal"
EQUALS = "`=` makes a goal, or gives a clause's output; it is not a term"
COMPARES = "a comparison is a goal, not a term, between single arguments; write `{} M N`"
POSTFIX = "for arithmetic, put a space on both sides or on neither"
ADVICE = {
    "DOT": BRACKET + ", and one clause to a line",
    **dict.fromkeys(("AND", "OR", "SIDE", "OP"), BRACKET),
    "&": "write `&&` for both",  # a lone `&` is no token at all
    "DEFINE": DEFINES,
    "EQUAL": EQUALS,
    **dict.fromkeys(("STAR", "PLUS"), POSTFIX),
    "ARROW": "write `if` for a rule, not `:-`",
    '"': r"close the quote on its own line, and write `\\` for a backslash",
    "'": r"put one character between single quotes, and write `\\` for a backslash",
    "\\": r"write `\\` for a backslash in a string or a character",
    "ADD": "`+` and `-` go between two terms, and there are no negative numbers",
}


def explain(error, query):
    """What is wrong, in the writer's terms."""
    if isinstance(error, UnexpectedCharacters):
        kind = found = error.char
    else:
        kind, found = error.token.type, error.token.value
    if kind in ("END", "$END"):
        remedy = "finish the goal" if query else "indent the next line to continue"
        return f"this ends too soon; {remedy}, or close a bracket"
    advice = COMPARES.format(COMPARISONS[found]) if kind == "COMPARE" else ADVICE.get(kind)
    if query and kind == "IF":  # a program's clause may have one, so only a query is told
        advice = "`if` belongs in a program's clause, not a query"
    shown = repr(found).replace("\\\\", "\\")  # a backslash as it was written
    return f"unexpected {shown}" + (f"; {advice}" if advice else "")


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
