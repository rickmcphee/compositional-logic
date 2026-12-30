"""Programs and helpers shared by the termination analysis tests."""

from logic.engine import Database
from logic.parser import parse_program

T, F = True, False

APPEND = """\
append nil Y Y
append (A:X) Y (A:Z) :- append X Y Z
"""
REVERSE = (
    APPEND
    + """\
reverse nil nil
reverse (A:X) Y :- reverse X Z, append Z (A:nil) Y
"""
)
SUBLIST = (
    APPEND
    + """\
sublist X Y :- append U X V, append V W Y
"""
)
PERM = (
    APPEND
    + """\
perm nil nil
perm (A:X) Y :- perm X W, append U V W, append U (A:V) Y
"""
)


def db(text):
    return Database(parse_program(text))
