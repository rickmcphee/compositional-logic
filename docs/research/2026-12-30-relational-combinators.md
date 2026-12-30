# A core set of relational combinators

Research notes, 30 December 2026. This proposes what a core set should hold,
with sources, and compares it with `src/logic/prelude.clp`. It changes no code.

## Summary

- The literature agrees on a small kernel: composition, identity, converse,
  meet, join, products, coproducts, tests, folds and closure. The prelude has
  all of it except coproducts and tests.
- Specification needs two more operators: **division** ("for all") and
  **shrink** ("the best of"). The prelude's `minimum R S` is already shrink.
  Division is missing as a named operator.
- The cheapest useful additions are `test`, `dom`, `ran`, `under` and `either`.
  All ran under all three strategies (see [Probes](#probes)).
- Power transpose (`Λ`), and so thinning, cannot be written in the language:
  it has no way to collect all answers.

## Notation

`a R b` means R relates input `a` to output `b`, written `R A B` here.
The papers mostly write `b R a` and compose right to left. `R . S` in this
language also runs S first, so formulas carry over; only the pointwise argument
order flips. Ruby and the thesis also use `R ; S` or `R $comp S` (R first).

## The core set

"Here" is the prelude's name. A dash means missing.

### Kernel: the calculus of relations

| Combinator | Paper notation | Meaning | Here |
|---|---|---|---|
| identity | `id` | `A R A` | `id` |
| composition | `R · S` | some middle value | `R . S`, `comp` |
| converse | `R°` | pairs swapped | `~R`, `conv` |
| meet | `R ∩ S` | both | `R && S`, `cap` |
| join | `R ∪ S` | either | `R \|\| S`, `cup` |
| closure | `R*`, `R+` | repeated composition | `star`, `closure` |
| complement | `¬R` | not related (both ends known) | `neg` |

Sources: Mu and Bird §2.1; Mu and Oliveira §3; Oliveira ch. 5; thesis §1.2.

### Data: products, coproducts, tests

| Combinator | Paper notation | Meaning | Here |
|---|---|---|---|
| projections | `fst`, `snd` / `π1`, `π2` | parts of a pair | `outl`, `outr` |
| pairing | `⟨R,S⟩` | one input, both results | `split` |
| product | `R × S`, `[R,S]` in Ruby | side by side | `R \| S`, `fst`, `snd` |
| wiring | `swap`, `lsh`, `rsh`, `fork` | rearrange | same names |
| injections | `inl`, `inr` | tag a value | - (data only) |
| case | `[R,S]` | branch on the tag | - (`join` in `cata.clp`) |
| sum | `R + S` | map under the tag | - |
| test (coreflexive) | `p?` | `id` where `p` holds | - |
| domain, range | `dom R = id ∩ R°·R`, `ran R = dom R°` | where R is defined, what it gives | - |
| conditional | `(p → R, S) = R·p? ∪ S·(¬p)?` | if-then-else | - |

Sources: Mu and Oliveira §3; Mu and Bird §2.1; Hutton ch. on Ruby,
definitions 19 to 20. Ruby writes parallel composition `[R,S]`, which is *not*
the case combinator written `[R,S]` by Bird's school.

The thesis (§1.2) notes, after Bird and de Moor, that `id`, `outl` and `outr`
are the only essential wiring once meet is available:
`split R S == (~outl . R) && (~outr . S)`.

### Recursion

| Combinator | Paper notation | Meaning | Here |
|---|---|---|---|
| fold | `⦇R⦈` | replace constructors by R | `foldr`, `foldl`; generic `cata` in `cata.clp` |
| unfold | `⦇R⦈°` | build the structure | `~(foldr R C)` |
| hylomorphism | `⦇R⦈ · ⦇S⦈°` | build, then consume | `foldr R C . ~(foldr S D)` |
| map, filter | `list R`, `list p?` | on each element | `map`, `filter` |
| sublists | `prefix`, `suffix`, `subseq`, segment | folds with a choice | all but segment (`prefix . suffix`) |

Sources: Mu and Bird §2.2; Gibbons, *Calculating Functional Programs* §2;
Hutton, *A tutorial on the universality and expressiveness of fold*.

A relator must preserve identity, composition and inclusion, and so (for these
datatypes) commutes with converse. This is what lets one law serve `map`,
`fst` and the shape functors in `cata.clp`.

### Specification: division and optimisation

| Combinator | Definition | Meaning | Here |
|---|---|---|---|
| left division `R \ S` | `R·X ⊆ S ≡ X ⊆ R \ S` | `b X c` iff every `a R b` has `a S c` | - |
| right division `S / R` | `X·R ⊆ S ≡ X ⊆ S / R` | the mirror image | - |
| shrink `S ↾ R` | `S ∩ R / S°` | the results of S that are best by R | `minimum R S` |
| power transpose `ΛR` | `ΛR a = {b \| a R b}` | all results, as a set | - |
| min | `min R = ∈ ↾ R` | best member of a set | `minimum R ~member`, on lists |
| thin | keep a subset that dominates | pruning for dynamic programming | - |

Sources: Oliveira §5.19 to 5.20; Mu and Oliveira §4; thesis §7.2, which
defines `over` with negation and `min` from it. `thin` and `min` over power
sets are from Bird and de Moor's book, which I did not read; the statement of
`thin` above is from background knowledge.

Shrink is the better primitive to name in laws: it needs no sets (Mu and
Oliveira §4), and `minimum R S` is exactly `S ↾ R`.

### Circuit combinators (Ruby)

`beside`, `below`, `row`, `col`, `rdl`, `rdr`, and the conjugate
`R \ S = S°·R·S` (not division, despite the symbol). `map` and the triangle
`tri` complete the usual set. These are layout combinators rather than core;
`programs/ruby/ruby.clp` already has all but conjugate and triangle. Sources:
thesis §1.2; Hutton, definitions 22 to 35; Jones and Sheeran, *Collecting
Butterflies*.

## Proposed definitions

In the language's syntax, inputs first. These are the forms probed. The
[design for splitting the prelude](../superpowers/specs/2026-12-30-builtin-prelude-split-design.md)
gives shorter ones for some.

```
% tests, domain, range
test P X = X if P X
dom R X = X if R X = Y
ran R == dom (~R)

% coproducts
either R S (inl A) = B if R A = B
either R S (inr A) = B if S A = B

% left division: R C A implies S C B, for every C
under R S A = B if not (counter R S A B)
counter R S A B if R C = A, not (S C B)

% others
power 0 R == id
power (N+1) R == power N R . R
triangle R [] = []
triangle R (A:X) = A:Y if map R X = Z, triangle R Z = Y
conjugate R S == ~S . R . S
segment == prefix . suffix
```

`under member member [1,2] [2,1,3]` is the subset test: `∈ \ ∈` is inclusion,
as in Oliveira §5.20.

## What makes them hard to run

The algebra is symmetric; execution is not.

- **Composition and converse need fair selection.** A left-to-right rule runs
  one side with nothing known (thesis §2; McPhee and de Moor 1996).
- **Complement and division are filters.** They use negation, so their ends
  must be ground. They check candidates and never produce them: write
  `generate && under R S`. `under member member X [1,2]` is stuck, correctly.
- **Meet is generate and test.** `R && S` is only as good as whichever side
  prunes. Likewise `minimum` enumerates every result of S, twice.
- **Fusion and greedy theorems are the way out.** If R is transitive and S is
  monotonic in R's converse, then `⦇S ↾ R⦈ ⊆ ⦇S⦈ ↾ R` (Mu and Oliveira,
  Theorem 1): choose the best at each fold step, not at the end. This may lose
  answers, so it is a change the programmer makes, not one the engine may make.
- **Unfolds need not terminate.** `~(foldr add 0) 3` has infinitely many
  answers because of zeros. Mu and Bird's converse-of-a-function theorem says
  when an inverse can be rewritten as a fold: for lists, if `base` and `step`
  together cover the source and satisfy `f base = []` and
  `f (step a x) = a : f x`, then `~f = foldr step base`.
- **Causality.** Hutton (ch. 4) calls a relation causal when some components
  determine the rest, and shows causal relations are not closed under
  composition. The termination analysis here answers a different question
  (does it stop), not this one (is there a unique output).

## Probes

Run on 30 December 2026 under `prioritized` (the default, searching breadth
first), `fair` and `prolog`, with a time and resolution cap. These were scratch
experiments, not tests in the repository.

| Query | Result |
|---|---|
| `test even X Y`, `dom succ 3 Y`, `ran succ 0 Y` | as expected in all three |
| `either succ id X 3` | both tags, then `no` |
| `under member member [1,2] [2,1,3]`, `[1,4]` | `yes`, `no` |
| `triangle succ [0,0,0] Y`, and backwards | correct; `prolog` backwards does not finish |
| `conjugate double succ 1 Y`, and backwards | correct; `prolog` backwards does not finish |
| `segment X [1,2]` | correct segments, with `[]` repeated |
| `~(foldr append []) [1] X` | infinite, as it should be |
| **`star succ X 2`, `closure succ X 2`** | right answers, then **never `no`**, in all three |

The last row is about the existing prelude. `star R = star R . R` run backwards
from 2 gives 2, 1 and 0, then searches for ever. Cycles and left recursion are
the thesis's case for tabling (`programs/graph`).

## Recommendation

1. Add `test`, `dom`, `ran` and `under` to the prelude. Small, standard, and
   they make specifications read like the papers. `under` brings a helper,
   `counter`, with it.
2. Add `either` with `inl`/`inr`, and move `join` in `cata.clp` onto it. Do not
   call it `join`: that is the lattice join, which is `||`.
3. Leave `power`, `triangle`, `conjugate` and `segment` to programs.
4. Do not attempt `Λ` or `thin` without first deciding whether the language
   should collect answers.

Each prelude addition reserves a name, since programs may not add clauses to
prelude predicates. None of `test`, `dom`, `ran`, `under`, `counter` or `either` is defined in
`programs/` today.

## Sources

Read, in part, for these notes:

- R. McPhee, [Compositional Logic Programming](https://www.cs.ox.ac.uk/research/pdt/ap/papers/mcphee-thesis.pdf), DPhil thesis, Oxford, 2000.
- R. McPhee and O. de Moor, [Compositional Logic Programming](https://www.cs.ox.ac.uk/research/pdt/ap/papers/compositional.ps.gz), workshop paper, 1996.
- G. Hutton, [Between Functions and Relations in Calculating Programs](https://people.cs.nott.ac.uk/pszgmh/thesis.pdf), PhD thesis, Glasgow, 1992.
- G. Hutton, [A tutorial on the universality and expressiveness of fold](https://people.cs.nott.ac.uk/pszgmh/fold.pdf), JFP, 1999.
- G. Jones and M. Sheeran, [Collecting Butterflies](https://www.cs.ox.ac.uk/files/3419/PRG91.pdf), PRG-91, 1991.
- S.-C. Mu and R. Bird, [Inverting Functions as Folds](https://www.cs.ox.ac.uk/people/richard.bird/online/MuBird2002Inverting.pdf), MPC 2002.
- S.-C. Mu and J. N. Oliveira, [Programming from Galois Connections](https://homepage.iis.sinica.edu.tw/file/entry/8058/FULLTEXT/zh/tr10009.pdf), TR-IIS-10-009, 2010.
- J. N. Oliveira, [Program Design by Calculation](http://www.di.uminho.pt/~jno/ps/pdbc.pdf), textbook draft.
- J. Gibbons, [Calculating Functional Programs](https://www.cs.ox.ac.uk/jeremy.gibbons/publications/acmmpc-calcfp.pdf).
- O. de Moor and J. Gibbons, [Pointwise Relational Programming](https://www.cs.ox.ac.uk/jeremy.gibbons/publications/pointwise.ps.gz), AMAST 2000.

Relevant but not obtained:

- R. Bird and O. de Moor, *Algebra of Programming*, Prentice Hall. The primary
  source for much of the above; here it is cited through the papers that
  restate it.
- J. Gibbons, G. Hutton and T. Altenkirch, "When is a function a fold or an
  unfold?"
- S. Seres and S.-C. Mu, "Optimisation problems in logic programming: an
  algebraic approach", LPSE 2000. The thesis (§7.2) reports that it implements
  part of Bird and de Moor's calculus in Prolog, using `call` and `bagof`. It
  is the closest prior work and worth obtaining.
