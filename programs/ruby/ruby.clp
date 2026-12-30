% Ruby: a relational language for describing circuits (Jones and Sheeran),
% as in section 1.2 of the thesis.  A circuit is a relation from the wires
% on its left and top to the wires on its right and bottom.  Primitive wiring
% (id, fork, swap, lsh, rsh, outl, outr), fst and snd come from the prelude.
% In  R . S  the signal passes through S first, so read chains from the right.


%%%% Wiring %%%%

apl == cons                                     % attach on the left
apr (X,A) == append (X,[A])                     % attach on the right


%%%% Laying circuits out %%%%

% R beside S: two circuits side by side, joined by one horizontal wire.
R $beside S == rsh . snd S . lsh . fst R . rsh

% R below S: the same, stacked vertically.
R $below S == ~(~R $beside ~S)

% A row or column of copies of R, as long as its input.
row R == fst wrap . R . snd ~wrap
row R == fst apl . R $beside (row R) . snd ~apl
col R == ~(row ~R)

% Reductions: a row or column that keeps only the final carry.
rdl R == outr . row (~outr . R)
rdr R == outl . col (~outl . R)


%%%% Circuits %%%%

adder == add                                    % (M,N) -> M + N
total X == rdr adder (X,0)                      % sum of a list

rev X == rdr (apr . swap) (X,[])                % reverse, built from wires

% A two-sorter: (A,B) -> (smaller,larger).
cmp == min | max . fork

% Insertion sort as a circuit: columns of two-sorters.
rubysort == wrap . ~wrap
rubysort == apr . snd ~wrap . ~(rdr ~(col cmp . ~apr))
