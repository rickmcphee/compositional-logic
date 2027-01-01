% Sorting, from specification to algorithm.

% The specification: a sorted list is a permutation that is in order.
permsort == ordered . perm

% Insertion sort.
insert (A,[]) = [A]
insert (A,B:X) = A:B:X if A <= B
insert (A,B:X) = B:Y if B < A, insert (A,X) = Y
isort == foldr insert []

% Quicksort.
qsort [] = []
qsort (A:X) = Y if
  partition A X Small Big, qsort Small = S, qsort Big = B, append (S,A:B) = Y

partition P [] [] []
partition P (A:X) (A:S) B if A < P, partition P X S B
partition P (A:X) S (A:B) if A >= P, partition P X S B
