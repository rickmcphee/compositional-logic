% Paths in a graph with a cycle.  A search drops a query it has met before, so
% going round the cycle ends.

edge a b
edge b c
edge c a
edge c d

% Right-recursive closure from the prelude.
reaches == edge+

% The same thing written left-recursively: `path` runs first in  edge . path ,
% because `.` runs its right side first.  With --strategy prolog it finds the
% answers but never finishes, as each call to `path` leaves one more `edge` to do.
path == edge
path == edge . path
