% Two jugs, of 4 and 3, that can be filled, emptied, and poured into each other.
% `(A,B)` is what they hold.

move (A,B) = (4,B)
move (A,B) = (A,3)
move (A,B) = (0,B)
move (A,B) = (A,0)

% Pour until one jug is empty or the other is full: the total stays the same.
% The limits come before the sums, so that no amount can seem to grow for ever.
% That is what lets the closure below be solved through a table.
move (A,B) = (C,D) if
  C <= 4, D <= 3, settled (C,D), A + B = S, C + D = S

settled (0,D)
settled (C,0)
settled (4,D)
settled (C,3)

reaches == move*
