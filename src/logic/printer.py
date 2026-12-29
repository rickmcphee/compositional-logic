"""Turn terms back into source syntax."""

from .terms import App, Const, Var, spine

ZERO, SUCC, CONS = Const("z"), Const("s"), Const("cons")


def _peano(term):
    """``s (s t)`` -> (2, t)."""
    count = 0
    while isinstance(term, App) and term.fun == SUCC:
        count, term = count + 1, term.arg
    return count, term


def show(term):
    out = []
    # Work items are literal strings or (term, position) pairs.
    stack = [(term, "top")]
    while stack:
        item = stack.pop()
        if isinstance(item, str):
            out.append(item)
            continue
        term, position = item
        count, base = _peano(term)
        if base == ZERO:
            out.append(str(count))
            continue
        if count:
            out.append(f"({count}+")
            stack.append(")")
            stack.append((base, "arg"))
            continue
        if isinstance(term, Var):
            out.append(f"_{term.name}{term.id}" if term.id else term.name)
            continue
        if isinstance(term, Const):
            out.append(term.name)
            continue
        head, args = spine(term)
        if head == CONS and len(args) == 2:
            parts = [(args[0], "head"), ":", (args[1], "tail")]
            wrap = position in ("arg", "head")
        else:
            parts = [(head, "arg")]
            for arg in args:
                parts += [" ", (arg, "arg")]
            wrap = position != "top"
        if wrap:
            parts = ["(", *parts, ")"]
        stack.extend(reversed(parts))
    return "".join(out)
