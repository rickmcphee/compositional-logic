% Paths in a graph with a cycle: where plain resolution runs out.

edge a b
edge b c
edge c a
edge c d

% Right-recursive closure from the prelude.
reaches == edge+

% The same thing written left-recursively.  It finds answers but never
% finishes: this is what tabled resolution (thesis, chapter 4) is for.
% `path` runs first in  edge . path , because `.` runs its right side first,
% so this is left recursion.
path == edge
path == edge . path
