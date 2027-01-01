% Catamorphisms: one fold for every datatype, written relationally.
% A value of a datatype is tagged inl (first constructor) or inr (second).

%%%% Coproducts: choose by tag %%%%

join F G (inl U) == F U
join F G (inr V) == G V


%%%% The shape of each datatype: apply R to the recursive positions %%%%

natF R (inl U) = inl U
natF R (inr N) = inr M if R N = M

listF R (inl U) = inl U
listF R (inr (A,X)) = inr (A,Y) if R X = Y

% Binary trees with values at the tips: inl A is a tip, inr (S,T) joins two trees.
treeF R (inl A) = inl A
treeF R (inr (S,T)) = inr (U,V) if R S = U, R T = V


%%%% The fold: replace constructors with the operations in G %%%%

cata G F == G . F (cata G F)


%%%% Some folds %%%%

zeroOf unit = 0
natural == cata (join zeroOf succ) natF                     % read a numeral
double == cata (join zeroOf (succ . succ)) natF
sumlist == cata (join zeroOf add) listF

% The tips of a tree from left to right (thesis, chapter 6).  No tree has an
% empty frontier, and saying so is what lets the search end when run backwards.
frontier == cata (join wrap joined) treeF
joined (A:X,B:Y) == append (A:X,B:Y)
