"""A limit on the work the analysis may do.

The caps in the other modules bound each step, not how many steps there are.
Work is counted rather than timed, so a program is analysed the same way on
every machine.
"""


class Exhausted(Exception):
    pass


class Budget:
    def __init__(self, units=None, within=None):
        self.units = units  # None: no limit
        self.within = within  # a budget this one is also a share of

    def spend(self, units):
        if self.within is not None:
            self.within.spend(units)
        if self.units is not None:
            self.units -= units
            if self.units < 0:
                raise Exhausted

    def mapping(self, size):
        """Spend what a mapping of ``size`` nodes costs, before its arithmetic."""
        self.spend(200 + size**3)
