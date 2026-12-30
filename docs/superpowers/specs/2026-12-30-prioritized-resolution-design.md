# Prioritized fair resolution and termination analysis: design

Status: approved

This is stage 3 of the [core design](2026-12-29-compositional-logic-design.md).
It is built before stage 2 (tabling), which it does not depend on.

## Intent

Add the strategy of thesis chapter 5: run a subgoal that is known to terminate
to completion, and take a fair step only when there is none. Compositional
programs should then run efficiently without the programmer ordering subgoals.

## Goals

- `--strategy prioritized`. It was opt-in when built, and is now the default;
  `prioritised` is accepted as an alias.
- A termination analysis that is safe: a subgoal reported as terminating does.
- First-order programs first, then higher-order ones (thesis, section 5.7).
- The same resolution counts as the thesis where its program is known.

## Non-goals

- Tabling, including tabled prioritized resolution.
- Norms other than term-size. The norm stays a single function so that another
  can be added.
- Constraint analysis by linear inequalities (thesis, section 5.8).
- Proving every terminating predicate. An unproved subgoal gets fair steps.

## Anti-goals

- A false "terminates", which could make a query loop that `fair` finishes.
- A change to the set of answers a program has. Their order may differ.
- A query that waits without end on the analysis.

## Approaches

| Approach | Trade-off |
|---|---|
| First-order only, as in Appendix C | Small. Proves nothing about `.`, `map`, `foldr` or the other combinators, which most programs here use. |
| **First-order instances (chosen)** | Covers the combinator programs. Needs a way to find which arguments are predicates. |
| Analyse everything when a program loads | Simple to reason about. The prelude alone is large, and instances depend on the query. |
| **Analyse on demand (chosen)** | Only what a query reaches. Needs a cache, and analysis can happen mid-search. |

## Sources, in order of authority

1. The definitions of chapter 5 ([LaTeX source](https://github.com/rickmcphee/compositional-logic-programming), `src/chap5.tex`).
2. The algorithms of Appendix C (`src/appC.tex`, `programs/chap5/`).
3. Two partial OCaml rewrites held by the author, as a cross-check only. They
   are not added to this repository.

## The computation rule

In order, for the current goal list:

1. Select the leftmost **callable** subgoal. The clause body goes **in front**
   of the other subgoals.
2. If none is callable, select the leftmost subgoal that can run at all. The
   body goes **behind**, as under `fair`.
3. If nothing can run, the query is stuck.

A subgoal is callable if the pattern of which of its arguments are ground is in
the call set. `not G` is callable only when `G` is ground and callable, and it
can run only when `G` is ground. A goal with an unbound predicate is neither.

## The analysis

Ported from chapter 5: term-size norm, instantiation analysis, constraint
analysis, mappings, query-mapping pairs, composition, and the forward positive
cycle test.

The unit of analysis is one strongly connected component of the dependency
graph, after those it depends on. All patterns of all its members are tried,
repeatedly, until the call set stops growing (figure 5.1). A pattern that
subsumes a member of the call set joins it without a test.

Where the sources disagree:

| Point | Followed | Not followed |
|---|---|---|
| A recursive call while its pattern is under test | Appendix C: it is not taken as terminating, and its query-mapping pairs are checked | Figure 5.1 read literally (`CSet ∪ {A}`): `p X :- p X` would pass |
| A clause that relates no argument sizes | The definition of constraint inference: the empty constraint is a constraint | `constraint_analysis.ml` drops it for rules, which claims a relation that some answers lack |
| Retrying patterns | Figure 5.1: until nothing changes | One partial rewrite: each pattern once |
| Identical query patterns | The text on query patterns: colours and arcs | One partial rewrite: colours only |
| Subtracting symbolic norms | `combine_norms.ml` | The partial rewrites, where `\|X\| - \|A:X\|` comes out positive |
| The order goals are proved in | Every recursive call is checked, including a goal the engine could take earlier than the test did, because more is ground at run time | Figure 5.1 and Appendix C follow one order through each clause, which calls some loops terminating |
| Building the call set | Claim every pattern, then drop those that fail until none does | Figure 5.1 adds patterns one at a time and trusts those already added, which can be circular |
| Total work | A fixed budget for each component; past it, nothing in the component is claimed | No bound: analysis could stall a query for minutes |

## Higher-order predicates

- **Which arguments are predicates** is inferred: an argument is one if a clause
  calls it, or passes it to an argument that is one. Repeat until no change.
- **A first-order instance** is a predicate with its predicate arguments filled
  in: `map succ`, `star parent`. Data inside them, such as `A` in `eq A`,
  becomes extra ordinary arguments of the instance. The number of arguments in
  the goal is part of the instance, since a definition takes any number.
- The same instance met again is the same node, so `star R = star R . R` is a
  cycle, not an endless expansion.
- **Not provable:** an unbound predicate argument, a predicate held inside data,
  or instances that keep growing.

## Tuples

Added for stage 2; the thesis does not do this.

A tuple was one argument, so one with only some parts known counted as unknown,
and a predicate moving items between its parts showed no progress. Where every
clause head has a tuple, the analysis now sees the parts as well as the whole.
The whole is kept, because a caller may pass a variable that turns out not to be
a tuple. Programs and the engine's resolution do not change.

## Limits

The analysis has fixed caps on instances, instance size, arity and
query-mapping pairs. Reaching one means "not proved", so the query falls back to
fair steps. It never raises an error and never counts as a resolution. The
values are the builder's choice, with a comment on each.

## Testing

- **Thesis examples:** `sublist` with its second argument ground is proved
  (section 5.6.6), and `reverse` with only its second argument ground is not
  (section 6.1).
- **Resolution counts**, from the thesis data in `gnuplot/misc.log/`:

  | Query, list length 5, 10, 15 | Prioritized |
  |---|---|
  | `reverse` forwards | 42, 132, 272 |
  | `reverse` backwards | 54, 154, 304 |

  | Query, list length 2, 3, 4 | Prioritized |
  |---|---|
  | `perm` forwards | 20, 58, 228 |
  | `perm` backwards | 38, 136, 576 |

  Fair resolution already matches the thesis on `reverse` and `perm`. A count
  that differs is reported and explained, not edited to match.
- **Safety:** for each proved subgoal in the tests, running it takes no fair
  step and finishes. This includes programs that loop, such as `p X :- p X` and
  left recursion.
- **Agreement:** finite queries in `programs/` give the same set of answers as
  under `fair`.
- Deep terms and long chains of predicates do not raise `RecursionError`.

## Order of work

1. First-order: analysis, the computation rule, the command line, tests. It is
   usable on its own; a goal with a predicate argument is simply not callable.
2. First-order instances, with `.test` queries for combinator programs.

Each gets its own implementation plan and pull request.

## Left to the builder

Module names, data structures, how mappings are stored, and any method of
instantiation analysis that gives the same patterns as section 5.6.2 without
enumerating all `2^n` instances of a clause.
