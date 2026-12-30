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

% Merge sort.
msort [] = []
msort [A] = [A]
msort (A:B:X) = Y if
  halve (A:B:X) L R, msort L = SL, msort R = SR, merge SL SR = Y

halve [] [] []
halve (A:X) (A:L) R if halve X R L

merge [] (B:Y) = B:Y
merge X [] = X
merge (A:X) (B:Y) = A:Z if A <= B, merge X (B:Y) = Z
merge (A:X) (B:Y) = B:Z if B < A, merge (A:X) Y = Z
