# Splitting the prelude into builtin and prelude: design

Status: approved

Builds on the [operators syntax](https://github.com/rickmcphee/compositional-logic/pull/7)
(pull request 7, now merged) and the
[combinator research](../../research/2026-12-30-relational-combinators.md).
Pull request 7 has merged, so work can start.

## Intent

Show which relations need the primitive syntax and which follow from them by
combining. Build as much as is sensible from combinators, so that few
relations use facts, rules, `=` or `,` directly.

## The rule

`prelude.clp` holds only predicates that are **a single `==` definition**.
Anything that needs a fact, `=`, `if` or a second clause is in `builtin.clp`.
A test enforces this.

`builtin.clp` stands alone: it uses no name from `prelude.clp`, and a test
loads it by itself to show so.

A predicate that could be a definition still stays in `builtin.clp` when the
definition loses a direction it runs in, changes the order of its answers, or
costs much more.

## `builtin.clp`

| Group | Predicates |
|---|---|
| Pairs and data | `id` `outl` `outr` `swap` `fork` `lsh` `rsh` `succ` `cons` `wrap` `top` `inl` `inr` |
| Core combinators | `~R` `R . S` `R && S` `R \| S` `R \|\| S` `neg` `test` |
| Arithmetic | `add` `sub` `mul` `div` `quot` `min` `max` `leq` |
| Lists | `length` `append` `reverse` `revonto` `member` `select` `permute` `perm` `subseq` `take` `drop` `map` `zipwith` `filter` `foldr` `foldl` `sorted` |

New here:

```
top A = B                       % relates anything to anything
test P X = X if P X             % the identity, where P holds
inl A = inl A                   % the two injections
inr A = inr A
```

`samelength` is deleted. Its two users guard with `map top` instead:

```
reverse X = Y if map top X = Y, revonto (X,[]) = Y
perm X = Y if map top X = Y, permute X = Y
```

`zipWith` is renamed `zipwith`.

`min` and `max` compare with `N+1 <= M` where they used `N < M`, which is `lt`,
a definition in `prelude.clp`:

```
min (M,N) = N if N+1 <= M
max (M,N) = M if N+1 <= M
```

## `prelude.clp`

```
split R S == R | S . fork
fst R == R | id
snd R == id | R
curry R A B == R (A,B)
uncurry R (A,B) == R A B

R* == id || (R* . R)
R+ == R* . R
dom R == id && (~R . R)
ran R == dom (~R)
either R S == R . ~inl || S . ~inr
under R S == neg (neg S . ~R)
minimum R S == S && neg (beaten R S)
beaten R S == ~(neg R) . S

lt M == leq (M+1)
geq == ~leq
gt == ~lt

zip == zipwith id
concat == foldr append []
prefix == append . ~outl
suffix == append . ~outr
segment == suffix . prefix
ordered == test sorted
```

`under R S` is left division: `A` is related to `B` when every `C` with
`R C A` has `S C B`. It is a filter, so `A` and `B` must be known.

`segment` is new. Under `prolog` it does not finish when the segment is
unknown.

## Moved to a program

`shorter` and `longer` move to `programs/lup/lup.clp`, their only user. The
thesis (section 7.2) defines its ordering on lengths inside that example.

## Loading

- Both files always load together, and `--no-prelude` skips both.
- A program may not add clauses to a predicate of either.
- Newly reserved: `top`, `test`, `inl`, `inr`, `dom`, `ran`, `either`,
  `under`, `segment`, `zipwith`. No program in `programs/` defines any of them.
  `inl` and `inr` as data, as in `cata.clp`, are unaffected.

## Approaches

| Approach | Trade-off |
|---|---|
| Split only: move what is already a definition | No behaviour changes, but `prelude.clp` stays thin |
| **Split, and rewrite where it is safe (chosen)** | More combinators, at a constant extra cost |
| Rewrite as much as possible | `map`, `length` and `reverse` become folds, and lose running backwards |

For the guard that replaces `samelength`, `~length . length` was rejected:
`reverse` run backwards then never finishes under `prolog`.

## What was measured

On 30 December 2026, in resolutions on small inputs, on the branch of pull
request 7.

| Change | Effect |
|---|---|
| `prefix`, `suffix` as definitions | same answers, up to about 2.5 times the cost |
| `member` as a definition | rejected: over ten times the cost under `fair` when filtering with it |
| `ordered`, `R*` as definitions | same answers, up to about twice the cost for `ordered` and 25% more for `R*` |
| `map top` for `samelength` | same answers, up to about 20% more |
| `N+1 <= M` in `min` and `max` | same answers, one resolution fewer on `(3,5)` and `(5,3)` |

A trial of this split passed pull request 7's tests, with every `.test` query
and pinned resolution count unchanged, once the tests that read the prelude
read both files. The exception is `test_prelude_meaning`, which compares the
prelude with a snapshot and has to change. The trial's `lup.clp` carried
`shorter` and `longer`, and its `zipWith` query was renamed.

## Goals

- The two files, and the test that keeps definitions apart from the rest.
- The combinators from the research: `test`, `dom`, `ran`, `under`, `either`.

## Non-goals

- Power transpose or thinning: the language cannot collect answers.
- Changing the engine or the termination analysis.

## Anti-goals

- A query that loses answers, or stops finishing, without this design saying so.

## To change with it

- Tests that read `PRELUDE` alone: `tests/analysis_support.py`,
  `tests/test_engine.py`, `tests/test_prelude_meaning.py`.
- New `.test` queries for `top`, `test`, `dom`, `ran`, `either`, `under` and
  `segment`, forwards and backwards.
- `README.md` and `CLAUDE.md`.

## Not part of this

The first answer of `(ordered . perm) [1,2,3,4,5,6] = Y` takes about
15,000 resolutions under `prioritized` and under 100 under `fair`, both before
and after this split. It deserves its own look.

## Left to the builder

How the loader names the two files, and the wording of comments.
