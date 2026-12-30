%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%
% The standard prelude, second part: every predicate here is a single ==
% definition, made from others.  builtin.clp holds the rest, and the
% conventions both files follow.


%%%% Arithmetic %%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%

lt M == leq (M+1)                               % M < N
geq == ~leq                                     % M >= N
gt == ~lt                                       % M > N


%%%% Lists %%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%

zip == zipwith id                               % list of pairs

concat == foldr append []

% A run of neighbouring elements.  Under prolog, asking for every segment of a
% list finds them all and then does not finish.
segment == suffix . prefix
member == suffix . cons . ~outl                 % member A L
prefix == append . ~outl                        % prefix P L: P starts L
suffix == append . ~outr                        % suffix S L: S ends L
ordered == test sorted                          % identity on sorted lists


%%%% Combinators %%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%

split R S == R | S . fork                       % same input to both
fst R == R | id                                 % R on the left part
snd R == id | R                                 % R on the right part
curry R A B == R (A,B)
uncurry R (A,B) == R A B
R* == id || (R* . R)                            % star R: any number of times
R+ == R* . R                                    % closure R: one or more times
dom R == id && (~R . R)                         % identity where R is defined
ran R == dom (~R)                               % identity on what R gives
either R S == R . ~inl || S . ~inr              % R or S, by the tag
% every input C that R relates to A, S relates to B (A, B known)
under R S == neg (neg S . ~R)

% minimum R S A = B: B is a result of S from A, and R B C holds for every
% result C.  R reads "is at least as good as".  A must be known.
minimum R S == S && neg (beaten R S)
beaten R S == ~(neg R) . S                      % some result C, not R B C
