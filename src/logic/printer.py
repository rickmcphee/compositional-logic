"""Turn terms back into source syntax."""

from .parser import ESCAPES, is_character
from .terms import App, Const, Var, spine

ZERO, SUCC, NIL, CONS, PAIR = map(Const, ("z", "s", "nil", "cons", "pair"))

ESCAPED = {char: "\\" + escape for escape, char in ESCAPES.items()}


def _quoted(quote, characters):
    """``characters``, constants, between two of ``quote``."""
    chars = [item.name[1:-1] for item in characters]
    other = {'"', "'"} - {quote}  # needs no backslash
    return quote + "".join(c if c in other else ESCAPED.get(c, c) for c in chars) + quote


def _peano(term):
    """``s (s t)`` -> (2, t)."""
    count = 0
    while isinstance(term, App) and term.fun == SUCC:
        count, term = count + 1, term.arg
    return count, term


def _unchain(term, cell):
    """``cell a (cell b t)`` -> ([a, b], t)."""
    items = []
    while isinstance(term, App) and isinstance(term.fun, App) and term.fun.fun == cell:
        items.append(term.fun.arg)
        term = term.arg
    return items, term


def _join(separator, terms, nested):
    """The work items that print ``terms`` with ``separator`` between them."""
    parts = []
    for term in terms:
        parts += [separator, (term, nested)]
    return parts[1:]


def show(term):
    out = []
    # Work items are literal strings or (term, nested) pairs.  A nested
    # application or open list needs parentheses.
    stack = [(term, False)]
    while stack:
        item = stack.pop()
        if isinstance(item, str):
            out.append(item)
            continue
        term, nested = item
        count, base = _peano(term)
        if base == ZERO:
            out.append(str(count))
            continue
        if count:
            parts = [(base, True), f"+{count}"]
            stack.extend(reversed(["(", *parts, ")"] if nested else parts))
            continue
        if term == NIL:
            out.append("[]")
            continue
        if isinstance(term, Var):
            out.append(f"_{term.name}{term.id}" if term.id else term.name)
            continue
        if isinstance(term, Const):
            out.append(_quoted("'", [term]) if is_character(term) else term.name)
            continue
        items, tail = _unchain(term, CONS)
        firsts, last = _unchain(term, PAIR)
        if items and tail == NIL and all(map(is_character, items)):
            parts = [_quoted('"', items)]
        elif items and tail == NIL:
            parts = ["[", *_join(",", items, False), "]"]
        elif firsts:
            parts = ["(", *_join(",", [*firsts, last], False), ")"]
        else:
            if items:
                parts = _join(":", [*items, tail], True)
            else:
                head, args = spine(term)
                parts = _join(" ", [head, *args], True)
            if nested:
                parts = ["(", *parts, ")"]
        stack.extend(reversed(parts))
    return "".join(out)
