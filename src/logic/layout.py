"""Mark where clauses end, between Lark's lexer and its parser."""

from itertools import chain, pairwise

from lark import Token


class Layout:
    """Turns a ``.`` that is last on its line into ``END``; any other composes.

    A query is one clause however it is laid out, so only a ``.`` at the very
    end of it counts.  The value of ``END`` is the line its clause began on.
    """

    always_accept = ()

    def __init__(self, query):
        self.query = query

    def process(self, stream):
        start = None
        for token, following in pairwise(chain(stream, [None])):
            start = start or token.line
            last = following is None or (not self.query and following.line > token.line)
            if token.type == "DOT" and last:
                yield Token("END", start, line=token.line)
                start = None
            else:
                yield token
