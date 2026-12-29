"""Mark where clauses end, between Lark's lexer and its parser."""

from itertools import chain, pairwise

from lark import Token

# A line may be broken next to one of these, or anywhere inside brackets.
CONNECTIVES = {"COMMA", "IF", "EQUAL", "COLON", "OP", "PARALLEL", "DOT", "AMPERSAND", "VBAR"}
OPENING, CLOSING = ("LPAR", "LSQB"), ("RPAR", "RSQB")


class ParseError(Exception):
    def __init__(self, line, message):
        super().__init__(f"line {line}: {message}")
        self.line = line


def check_place(token, previous, depth):
    """Raise unless ``token`` may follow ``previous``, which is None in a new clause."""
    if previous is None and token.column > 1:
        raise ParseError(token.line, "this line is indented, but there is nothing to continue")
    broken = previous is not None and token.line > previous.line and not depth
    if broken and CONNECTIVES.isdisjoint((previous.type, token.type)):
        raise ParseError(token.line, "a line may only be broken next to a comma or an operator")


class Layout:
    """Adds an ``END`` where each clause ends; its value is the line the clause began on.

    A clause of a program starts in the first column, and indented lines continue
    it.  It ends at a ``.`` that is last on its line, which becomes the ``END``
    (any other ``.`` composes), or else where the next clause starts.  A query is
    one clause however it is laid out, so only a ``.`` at the very end of it counts.
    """

    always_accept = ()

    def __init__(self, query):
        self.query = query

    def process(self, stream):
        start, previous, depth = None, None, 0
        program = not self.query
        for token, following in pairwise(chain(stream, [None])):
            if program:
                check_place(token, previous, depth)
            start = start or token.line
            depth += (token.type in OPENING) - (token.type in CLOSING)
            line_end = following is None or (program and following.line > token.line)
            next_clause = program and (following is None or following.column == 1)
            dot = token.type == "DOT" and line_end
            if not dot:
                yield token
            if dot or next_clause:
                if token.type == "IF":
                    raise ParseError(token.line, "the body after ':-' must be indented")
                if token.type == "OP":
                    advice = f"indent the rest of the clause after '{token.value}'"
                    raise ParseError(token.line, advice + ", or end it with '.'")
                yield Token("END", start, line=token.line)
                start, previous, depth = None, None, 0
            else:
                previous = token
