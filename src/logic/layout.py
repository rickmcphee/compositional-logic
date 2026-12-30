"""Mark where clauses end, between Lark's lexer and its parser."""

from itertools import chain, pairwise

from lark import Token

# A line may be broken next to one of these, or anywhere inside brackets.
CONNECTIVES = {
    *("COMMA", "IF", "DEFINE", "EQUAL", "COMPARE"),
    *("COLON", "OP", "DOT", "AND", "OR", "SIDE", "ADD", "MUL"),
}
OPENING, CLOSING = ("LPAR", "LSQB"), ("RPAR", "RSQB")


class ParseError(Exception):
    def __init__(self, line, message):
        super().__init__(f"line {line}: {message}")
        self.line = line


def check_start(token, previous):
    """Raise unless ``token`` may start a clause, ``previous`` being the last of the one above."""
    if token.column > 1:
        message = "this line is indented, but there is nothing to continue"
    elif token.type in CONNECTIVES:
        message = f"unexpected {token.value!r}"
        if not previous:
            message += "; there is no clause above to continue"
        elif previous.type != "DOT":
            message += "; indent this line to continue the clause above"
    else:
        return
    if previous and previous.type == "DOT":
        message += ": the '.' ended the clause above; break a chain before the '.'"
    raise ParseError(token.line, message)


def check_break(token, previous, defining):
    """Raise unless ``token`` may follow ``previous`` in a clause, outside brackets."""
    if token.line > previous.line and CONNECTIVES.isdisjoint((previous.type, token.type)):
        message = "a line may only be broken next to a comma or an operator"
        if previous.type in ("PLUS", "STAR") and not defining:
            message += f"; for arithmetic, put a space before the '{previous.value}'"
        raise ParseError(token.line, message)


class Layout:
    """Adds an ``END`` where each clause ends; its value is the line the clause began on.

    A clause of a program starts in the first column, and indented lines continue
    it.  It ends at a ``.`` that is last on its line, which becomes the ``END``
    (any other ``.`` composes), or else where the next clause starts.  A query is
    one clause however it is laid out, so only a ``.`` at the very end of it counts.
    """

    # Lexed even where no rule takes them, so that the error can name them.
    always_accept = ("ARROW", "DEFINE", "IF")

    def __init__(self, query):
        self.query = query

    def process(self, stream):
        start, previous, depth = None, None, 0
        program = not self.query
        defining = False  # a definition has no goals, so no arithmetic to advise on
        for token, following in pairwise(chain(stream, [None])):
            if program and token.type == "ARROW":
                raise ParseError(token.line, "write `if` for a rule, not `:-`")
            if program and start is None:
                check_start(token, previous)
            elif program and not depth:
                check_break(token, previous, defining)
            start = start or token.line
            defining = defining or token.type == "DEFINE"
            depth += (token.type in OPENING) - (token.type in CLOSING)
            line_end = following is None or (program and following.line > token.line)
            next_clause = program and (following is None or following.column == 1)
            dot = token.type == "DOT" and line_end
            if not dot:
                yield token
            if dot or next_clause:
                if token.type == "IF":
                    raise ParseError(token.line, "the body after 'if' must be indented")
                if token.type == "OP":
                    advice = f"indent the rest of the clause after '{token.value}'"
                    raise ParseError(token.line, advice + ", or end it with '.'")
                yield Token("END", start, line=token.line)
                start, depth, defining = None, 0, False
            previous = token
