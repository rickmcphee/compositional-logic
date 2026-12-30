%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%
% The standard prelude.  Loaded before every program unless --no-prelude.
%
% Conventions
%   * Inputs come first and the output last, though most relations can be
%     run in either direction.
%   * A "relation" R is a predicate used as  R A B.  Combinators take and
%     build relations.
%   * A relation on data has one input and one output, so several inputs
%     travel as a tuple:  add (1,2) N.  A higher-order relation takes its
%     relations (and their settings) first, then the input and output:
%     map succ [1] Y,  foldr add 0 [1,2] N.
%   * Composition reads backwards, like functions:  R . S  runs S first,
%     then R.  It is short for  comp S R.
%   * f = g  defines f as g, whatever arguments follow.


%%%% 1. Primitives %%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%

id X X                                          % identity (and equality)


%%%% 2. Pairs %%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%

outl (A,B) A                                    % left part
outr (A,B) B                                    % right part
swap (A,B) (B,A)
fork A (A,A)                                    % duplicate
lsh ((A,B),C) (A,B,C)                           % (A,B,C) is (A,(B,C))
rsh (A,B,C) ((A,B),C)


%%%% 3. Natural numbers (0, 1, 2, ... are s (s ... z)) %%%%%%%%%%%%%%%%%%%%%%

succ N (s N)

leq z N                                         % M <= N
leq (s M) (s N) :- leq M N
lt M = leq (s M)
geq = ~leq
gt = ~lt

add (z,N) N                                     % M + N = K
add (s M,N) (s K) :- add (M,N) K
minus (M,N) K :- add (N,K) M                    % M - N = K

mul (z,N) z                                     % M * N = K
mul (s M,N) K :- mul (M,N) L, add (N,L) K

min (M,N) M :- leq M N
min (M,N) N :- lt N M
max (M,N) N :- leq M N
max (M,N) M :- lt N M


%%%% 4. Relational combinators %%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%
% R | S  works on any number of arguments.  R & S, ~R, R . S  and  R || S
% relate two.

conv R A B :- R B A                             % ~R      converse
comp S R A C :- S A B, R B C                    % R . S   S, then R
R $cup S = R                                    % R | S   union
R $cup S = S
(R $cap S) A B :- R A B, S A B                  % R & S   intersection
(R $par S) (A,C) (B,D) :- R A B, S C D          % R || S  side by side
split R S = R || S . fork                       % same input to both
fst R = R || id                                 % R on the left part
snd R = id || R                                 % R on the right part
curry R A B = R (A,B)
uncurry R (A,B) = R A B
neg R A B :- not (R A B)                        % complement (A, B known)

star R = id                                     % R*      any number of times
star R = star R . R
closure R = star R . R                          % R+      one or more times


%%%% 5. Lists %%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%

cons (H,T) (H:T)
wrap A [A]                                      % one-element list

append ([],Y) Y
append (A:X,Y) (A:Z) :- append (X,Y) Z

length [] z
length (A:X) (s N) :- length X N
samelength [] []
samelength (A:X) (B:Y) :- samelength X Y

reverse X Y :- samelength X Y, revonto (X,[]) Y
revonto ([],Y) Y                                % reverse X in front of Y
revonto (A:X,Y) = revonto (X,A:Y)

member A (A:X)
member A (B:X) :- member A X
select (A,A:X) X                                % take one A out of a list
select (A,B:X) (B:Y) :- select (A,X) Y

% Not  perm = samelength & permute:  under the fair strategy the extra step
% makes the first answer of  (ordered . perm) [1,2,3,4,5,6] Y  take 5265
% resolutions instead of 97, and the gap grows with the list.
perm X Y :- samelength X Y, permute X Y
permute [] []
permute (A:X) Y :- permute X Z, select (A,Y) Z

prefix P L :- append (P,S) L
suffix S L :- append (P,S) L                    % after some P

subseq [] []                                    % S keeps some of L, in order
subseq (A:L) (A:S) :- subseq L S
subseq (A:L) = subseq L

take (z,X) []                                   % first N elements
take (s N,[]) []
take (s N,A:X) (A:Y) :- take (N,X) Y
drop (z,X) X                                    % all but the first N
drop (s N,[]) []
drop (s N,A:X) = drop (N,X)


%%%% 6. Higher-order list relations %%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%

map R [] []
map R (A:X) (B:Y) :- R A B, map R X Y

zipWith R ([],[]) []
zipWith R (A:X,B:Y) (C:Z) :- R (A,B) C, zipWith R (X,Y) Z
zip = zipWith id                                % list of pairs

filter P [] []                                  % elements must be known
filter P (A:X) (A:Y) :- P A, filter P X Y
filter P (A:X) Y :- not (P A), filter P X Y

foldr R C [] C                                  % R (element,result) result
foldr R C (A:X) D :- foldr R C X B, R (A,B) D
foldl R C [] C                                  % R (result,element) result
foldl R C (A:X) D :- R (C,A) B, foldl R B X D

concat = foldr append []


%%%% 7. Specification: order and optimisation %%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%

sorted []
sorted [A]
sorted (A:B:X) :- leq A B, sorted (B:X)
ordered L L :- sorted L                         % identity on sorted lists

% minimum R S A B: B is a result of S from A, and R B C holds for every
% result C.  R reads "is at least as good as".  A must be known.
minimum R S = S & neg (beaten R S)
beaten R S = ~(neg R) . S                       % some result C, not R B C

shorter = ~length . leq . length
longer = ~shorter
