%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%
% The standard prelude.  Loaded before every program unless --no-prelude.
%
% Conventions
%   * Inputs come first and the output last, though most relations can be
%     run in either direction.
%   * A "relation" R is a predicate used as  R A = B.  Combinators take and
%     build relations.
%   * =  gives an output, in a head or a goal:  p A = B  is  p A B,  and
%     "if" starts the body of a rule.
%   * ==  defines:  f == g  defines f as g, whatever arguments follow.
%   * A relation on data has one input and one output, so several inputs
%     travel as a tuple:  add (M,N) = K.  A higher-order relation takes its
%     relations (and their settings) first, then the input and output:
%     map succ [1] = Y,  foldr add 0 [1,2] = N.
%   * M+N, M-N, M*N and M/N  stand for a goal of add, sub, mul or div; adding
%     a number, as in  N+1,  needs no goal.  < <= >= >  stand for lt, leq, geq
%     and gt.  A  +  or  *  that touches what is on its left, with no operand
%     touching its right, is a closure instead:  so  M+ 1  is not  M+1.
%   * Composition reads backwards, like functions:  R . S  runs S first,
%     then R.


%%%% Arithmetic %%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%
% Natural numbers: 0, 1, 2, ... are  z, s z, s (s z), ...  and  N+1  is  s N.

succ N = N+1

add (0,N) = N                                   % M + N = K
add (M+1,N) = K+1 if M+N = K

sub (M,N) = K if N+K = M                        % M - N = K

mul (0,N) = 0                                   % M * N = K
mul (M+1,N) = N+L if M*N = L

% M / N, rounded down; there is no clause for a divisor of 0.
% quot (M,K,N) divides M by N+1: K is how many of M it takes, after the next
% one, to complete the current group of N+1.  Each step takes one from M, so
% the work grows with M alone.  Testing M < N and recursing on M-N reads
% better, but costs about N^4 resolutions for  div (N,N)  under fair.
div (M,N+1) = Q if quot (M,N,N) = Q
quot (0,K,N) = 0
quot (M+1,0,N) = Q+1 if quot (M,N,N) = Q        % a group is complete
quot (M+1,K+1,N) = Q if quot (M,K,N) = Q

min (M,N) = M if M <= N
min (M,N) = N if N < M
max (M,N) = N if M <= N
max (M,N) = M if N < M

leq 0 = N                                       % M <= N
leq (M+1) = N+1 if leq M = N
lt M == leq (M+1)                               % M < N
geq == ~leq                                     % M >= N
gt == ~lt                                       % M > N


%%%% Lists %%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%

length [] = 0
length (A:X) = N+1 if length X = N

reverse X = Y if samelength X = Y, revonto (X,[]) = Y
revonto ([],Y) = Y                              % reverse X in front of Y
revonto (A:X,Y) == revonto (X,A:Y)

member A (A:X)
member A (B:X) if member A X

select (A,A:X) = X                              % take one A out of a list
select (A,B:X) = B:Y if select (A,X) = Y

permute [] = []
permute (A:X) = Y if permute X = Z, select (A,Y) = Z

subseq [] = []                                  % S keeps some of L, in order
subseq (A:L) = A:S if subseq L = S
subseq (A:L) == subseq L

take (0,X) = []                                 % first N elements
take (N+1,[]) = []
take (N+1,A:X) = A:Y if take (N,X) = Y

drop (0,X) = X                                  % all but the first N
drop (N+1,[]) = []
drop (N+1,A:X) == drop (N,X)

map R [] = []
map R (A:X) = B:Y if R A = B, map R X = Y

zipWith R ([],[]) = []
zipWith R (A:X,B:Y) = C:Z if R (A,B) = C, zipWith R (X,Y) = Z

zip == zipWith id                               % list of pairs

filter P [] = []                                % elements must be known
filter P (A:X) = A:Y if P A, filter P X = Y
filter P (A:X) = Y if not (P A), filter P X = Y

foldr R C [] = C                                % R (element,result) = result
foldr R C (A:X) = D if foldr R C X = B, R (A,B) = D

foldl R C [] = C                                % R (result,element) = result
foldl R C (A:X) = D if R (C,A) = B, foldl R B X = D

concat == foldr append []

cons (H,T) = H:T

wrap A = [A]                                    % one-element list

append ([],Y) = Y
append (A:X,Y) = A:Z if append (X,Y) = Z

samelength [] = []
samelength (A:X) = B:Y if samelength X = Y

% Not  perm == samelength && permute:  under the fair strategy the extra step
% makes the first answer of  (ordered . perm) [1,2,3,4,5,6] = Y  take 5265
% resolutions instead of 97, and the gap grows with the list.
perm X = Y if samelength X = Y, permute X = Y

prefix P = L if append (P,S) = L
suffix S = L if append (P,S) = L                % after some P

sorted []
sorted [A]
sorted (A:B:X) if A <= B, sorted (B:X)

ordered L = L if sorted L                       % identity on sorted lists

shorter == ~length . leq . length
longer == ~shorter


%%%% Combinators %%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%
% R || S  works on any number of arguments.  R && S, ~R, R . S  and  R | S
% relate two.

id X = X                                        % identity (and equality)

outl (A,B) = A                                  % left part
outr (A,B) = B                                  % right part
swap (A,B) = (B,A)
fork A = (A,A)                                  % duplicate
lsh ((A,B),C) = (A,B,C)                         % (A,B,C) is (A,(B,C))
rsh (A,B,C) = ((A,B),C)

(~R) A = B if R B = A                           % conv R: converse
(R . S) A = C if S A = B, R B = C               % comp S R: S, then R
(R || S) == R                                   % cup R S: union
(R || S) == S
(R && S) A = B if R A = B, S A = B              % cap R S: intersection
(R | S) (A,C) = (B,D) if R A = B, S C = D       % par R S: side by side
split R S == R | S . fork                       % same input to both
fst R == R | id                                 % R on the left part
snd R == id | R                                 % R on the right part
curry R A B == R (A,B)
uncurry R (A,B) == R A B
% complement (A, B known); inside "not" a goal is written without =
neg R A = B if not (R A B)

R* == id                                        % star R: any number of times
R* == R* . R
R+ == R* . R                                    % closure R: one or more times

% minimum R S A = B: B is a result of S from A, and R B C holds for every
% result C.  R reads "is at least as good as".  A must be known.
minimum R S == S && neg (beaten R S)
beaten R S == ~(neg R) . S                      % some result C, not R B C
