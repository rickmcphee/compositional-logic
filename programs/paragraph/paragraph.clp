% Paragraph formatting (de Moor and Gibbons, "Bridging the algorithm gap",
% 1999), as a specification: of all the ways to break the words into lines
% that fit, pick one that wastes the least space.

sum == foldr add 0

% The words of a line and one space between each two.
width L = N if map length L = Ks, sum Ks = S, length L = C+1, S+C = N

fits W L if width L = N, N <= W
fitting W []
fitting W (L:Ls) if fits W L, fitting W Ls

% Every way to cut a list into lines, none of them empty.
linesof [] = []
linesof (A:X) = (A:L):Ls if append (L,R) = X, linesof R = Ls

% The space left at the end of each line, squared.  The last line is free.
cost W [] = 0
cost W [L] = 0
cost W (L:M:Ls) = C if
  width L = N, sub (W,N) = G, mul (G,G) = Q, cost W (M:Ls) = R, add (Q,R) = C

better W A B if cost W A = M, cost W B = N, M <= N

paragraph W == minimum (better W) (test (fitting W) . linesof)
