%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%
% The standard prelude, second part: every predicate here is a single ==
% definition, made from others.  builtin.clp holds the rest, and the
% conventions both files follow.


%%%% Arithmetic %%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%

lt M == leq (M+1)                               % M < N
geq == ~leq                                     % M >= N
gt == ~lt                                       % M > N


%%%% Lists %%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%

zip == zipWith id                               % list of pairs

concat == foldr append []

shorter == ~length . leq . length
longer == ~shorter


%%%% Combinators %%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%

split R S == R | S . fork                       % same input to both
fst R == R | id                                 % R on the left part
snd R == id | R                                 % R on the right part
curry R A B == R (A,B)
uncurry R (A,B) == R A B
R+ == R* . R                                    % closure R: one or more times

% minimum R S A = B: B is a result of S from A, and R B C holds for every
% result C.  R reads "is at least as good as".  A must be known.
minimum R S == S && neg (beaten R S)
beaten R S == ~(neg R) . S                      % some result C, not R B C
