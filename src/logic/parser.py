"""Parser for `.log` programs and queries.

Follows the original grammar (logpar.mly), with ``(A,B)`` added as a way of
writing ``pair A B``.  Nesting is tracked on an explicit stack.
"""

import re
from dataclasses import dataclass

from .terms import App, Const, Var, app, spine

TOKEN = re.compile(
    r"""(?P<skip>[ \t\r]+|%[^\n]*)
      | (?P<newline>\n)
      | (?P<var>[A-Z][A-Za-z0-9_]*)
      | (?P<name>[a-z][A-Za-z0-9_!]*)
      | (?P<number>[0-9]+)
      | (?P<string>"[^"\n]*")
      | (?P<char>'[^\n]')
      | (?P<punct>:-|\?-|\#|\$|:|\.|,|\(|\))
    """,
    re.VERBOSE,
)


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


def string(text):
    term = Const("nil")
    for char in reversed(text):
        term = cons(Const(char), term)
    return term


class _Tokens:
    def __init__(self, text):
        self.items = []
        line, position = 1, 0
        while position < len(text):
            match = TOKEN.match(text, position)
            if not match:
                raise ParseError(line, f"unexpected {text[position]!r}")
            kind = match.lastgroup
            if kind == "newline":
                line += 1
            elif kind != "skip":
                value = match.group()
                self.items.append((value if kind == "punct" else kind, value, line))
            position = match.end()
        self.items.append(("end", "end of input", line))
        self.index = 0

    @property
    def kind(self):
        return self.items[self.index][0]

    def next(self):
        item = self.items[self.index]
        if item[0] != "end":
            self.index += 1
        return item

    def fail(self, message):
        _, value, line = self.items[self.index]
        raise ParseError(line, f"{message}, found {value!r}")

    def expect(self, kind):
        if self.kind != kind:
            self.fail(f"expected {kind!r}")
        return self.next()


class _Group:
    """The term being built at one level of parentheses."""

    def __init__(self):
        self.operands = []  # head of the application, then its arguments
        self.heads = []  # pending left sides of ':'
        self.operator = None  # pending '$op'
        self.first = None  # first half of '(A,B)'

    def finish(self, tokens):
        if self.operator and not self.heads:
            # "(R $op)" is the partial application "op R".
            self.operands = [App(Const(self.operator), self.operands.pop())]
            self.operator = None
        if not self.operands or self.heads or self.operator:
            tokens.fail("expected a term")
        term = app(*self.operands)
        return term if self.first is None else app(Const("pair"), self.first, term)


def _term(tokens):
    groups = [_Group()]
    while True:
        group = groups[-1]
        kind = tokens.kind
        if kind == "(":
            tokens.next()
            groups.append(_Group())
            continue
        if kind in ("var", "name", "number", "string", "char"):
            value = tokens.next()[1]
            if kind == "var":
                atom = Var(value)
            elif kind == "name":
                atom = Const(value)
            elif kind == "number":
                atom = number(int(value))
            elif kind == "string":
                atom = string(value[1:-1])
            else:
                atom = Const(value[1])
        elif kind == ")" and len(groups) > 1:
            atom = group.finish(tokens)
            tokens.next()
            groups.pop()
            group = groups[-1]
        elif kind == "," and len(groups) > 1 and group.first is None:
            group.first = group.finish(tokens)
            group.operands = []
            tokens.next()
            continue
        elif kind == "$":
            if len(group.operands) != 1 or group.operator or group.heads:
                tokens.fail("'$' must follow the first term of an application")
            tokens.next()
            group.operator = tokens.expect("name")[1]
            continue
        elif len(groups) == 1:
            return group.finish(tokens)
        else:
            tokens.fail("expected ')'")

        if tokens.kind == ":":
            tokens.next()
            group.heads.append(atom)
            continue
        while group.heads:
            atom = cons(group.heads.pop(), atom)
        if group.operator:
            atom = app(Const(group.operator), group.operands.pop(), atom)
            group.operator = None
        group.operands.append(atom)


def _goals(tokens):
    if tokens.kind == ".":
        tokens.next()
        return ()
    goals = [_term(tokens)]
    while tokens.kind == ",":
        tokens.next()
        goals.append(_term(tokens))
    tokens.expect(".")
    return tuple(goals)


def parse_program(text):
    tokens = _Tokens(text)
    clauses = []
    while tokens.kind != "end":
        line = tokens.items[tokens.index][2]
        head = _term(tokens)
        predicate = spine(head)[0]
        if not isinstance(predicate, Const) or predicate.name == "not":
            raise ParseError(line, "a clause head must start with a predicate name")
        tokens.expect(":-")
        clauses.append(Clause(head, _goals(tokens)))
    return clauses


def parse_query(text):
    """Goals of a query; the ``# :-`` or ``?-`` prefix and final '.' are optional."""
    text = text.strip()
    if not text.endswith("."):
        text += " ."
    tokens = _Tokens(text)
    if tokens.kind == "#":
        tokens.next()
        tokens.expect(":-")
    elif tokens.kind == "?-":
        tokens.next()
    goals = _goals(tokens)
    if tokens.kind != "end":
        tokens.fail("unexpected input after the query")
    return list(goals)
