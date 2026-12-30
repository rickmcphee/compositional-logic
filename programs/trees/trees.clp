% Binary trees with values at the tips.

% The frontier of a tree is its tips from left to right (thesis, chapter 6).
frontier (tip A) = [A]
frontier (bin S T) = Z if
  append (A:X,B:Y) = Z, frontier S = A:X, frontier T = B:Y

mirror (tip A) = tip A
mirror (bin S T) = bin U V if mirror T = U, mirror S = V

height (tip A) = 0
height (bin S T) = N+1 if height S = M, height T = K, max (M,K) = N
