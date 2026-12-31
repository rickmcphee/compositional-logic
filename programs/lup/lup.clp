% The longest up sequence of a list (thesis, section 7.2), written as a
% specification rather than an algorithm: among all the subsequences of the
% list that are in order, pick one that is at least as long as every other.
%
% subseq, ordered and minimum come from the prelude.

shorter == ~length . leq . length
longer == ~shorter

lupseq == minimum longer (ordered . subseq)
