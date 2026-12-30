"""A limit on the work one component's analysis may do.

The caps in the other modules bound each step, not how many steps there are.
Work is counted rather than timed, so a program is analysed the same way on
every machine.
"""


class Exhausted(Exception):
    pass


class Budget:
    def __init__(self, units=None):
        self.units = units  # None: no limit

    def spend(self, units):
        if self.units is not None:
            self.units -= units
            if self.units < 0:
                raise Exhausted

    def mapping(self, size):
        """Spend what closing a mapping of ``size`` nodes costs."""
        self.spend(200 + size**3)
