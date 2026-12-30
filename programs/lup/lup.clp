% The longest up sequence of a list (thesis, section 7.2), written as a
% specification rather than an algorithm: among all the subsequences of the
% list that are in order, pick one that is at least as long as every other.
%
% subseq, ordered, minimum and longer all come from the prelude.

lupseq == minimum longer (ordered . subseq)
