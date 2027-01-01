# Dropping repeats and tabling: design

Status: built

This is stage 2 of the [core design](2026-12-29-compositional-logic-design.md),
in two parts. It replaces that design's separate `tabled` strategy.

## Intent

Queries over cycles and left recursion should finish. Today `path d a` in
`programs/graph` runs for ever, and so does `not (path d a)`.

## Goals

- **Part 1, dropping repeats.** A search never explores the same query twice.
- **Part 2, tabling.** `prioritized` tables a goal when the analysis proves it
  has finitely many subgoals and answers, and it is not already known to end.
- Every query that finishes today still finishes, with the same set of answers.
- `--all-proofs` turns both off and gives today's behaviour exactly.

## Non-goals

- Tabling to save time. A goal already known to end is not tabled.
- Tabling under `fair` and `prolog`. They drop repeats, and stay otherwise as
  the thesis has them.
- Declarations saying what to table.
- `not` through recursion, as in `win X if move X Y, not (win Y)`. It runs as now.
- Keeping tables from one query to the next.

## Anti-goals

- A false claim that a goal is finite, which would make a query hang.
- `not` reading an unfinished table, which gives wrong answers.

## What changes for someone using it

1. **An answer is printed once**, not once for each proof. `reaches a = Y`
   gives `b`, `c`, `a`, `d` in some order, then `no`.
2. **`not` can succeed where it used to run for ever.** With only the clause
   `loop if loop`, `not loop` now gives "yes". Going round a cycle is not a
   proof, so what only a cycle supports is false. The paper's Theorem 9 is about the
   completion, which leaves `loop` undecided, so it does not justify this answer. The
   meaning that does is the well-founded semantics. Queries that already
   finished should keep their answers, and `p if not p` still never finishes.
3. **The first answer from a table comes after its last.** A table is finished
   before it is used. It can also be finite and still very large.

## Approaches

| Approach | Trade-off |
|---|---|
| **Drop repeated queries (chosen, part 1)** | Small. Cannot help where queries keep growing, as with `path == path . path` |
| Table every goal (close to thesis, chapter 4) | Most reuse. Loses queries that `fair` finishes (thesis, Example 4.4) |
| **Table goals proved finite (chosen, part 2)** | Keeps those queries. Needs a new analysis |
| Let the programmer declare tables | Simple, but goes against not having to think about evaluation order |

## Part 1: dropping repeats

A query is its remaining goals, in order, with the values of the variables
asked about. Before exploring one, look for it among those already met in the
same search, up to renaming of variables. If it is there, drop it. Each `not`
has its own search, and so its own record.

This keeps the set of answers: whatever the dropped query would find, the
first one has found or will find. It also keeps "stuck", for the same reason.

Two requirements on the record:

- It compares whole queries, never only their hashes.
- Its cost must not grow with the size of ground data carried along. Equal
  ground terms share one number, so a long list is read once.

## Part 2: which goals are tabled

The property needed is *LG-termination* (Verbaeten, De Schreye and Sagonas,
[Termination proofs for logic programs with tabling](https://arxiv.org/abs/cs/0003045)):
finitely many calls, each with finitely many answers. Their conditions are for
left-to-right evaluation of moded, first-order programs without negation. They
name choosing tables automatically as future work.

The existing analysis asks that every cycle of calls makes some argument
smaller. The new one asks only that **no cycle makes an argument deeper**. Depth
is how far arguments are nested, so both parts of a pair are equally deep. There
are finitely many terms of a given depth over the symbols of a program and
query, if each symbol takes a limited number of arguments. So this bounds both
calls and answers. Data built by applying a variable, as in `X a`, could take ever
more arguments, and counts as growing without limit.

For a goal and the pattern of which arguments are ground:

- Follow each clause body, taking next a goal known to end or one of these
  goals.
- Record how much deeper a ground argument can be than the one it came from,
  through calls and back through answers.
- Refuse if any cycle has a positive total, if a clause can leave an output
  not ground, or if at some point no goal can go next.
- A goal known to end passes on its own depths. If they are not known, assume
  its outputs can be any amount deeper than its inputs.
- `not G` is allowed if `G` is ground and either known to end or in a lower
  component.
- Knowing more of a goal can spoil its proof, as it changes the order of goals.
  So if `down 3 5` is refused, `down 3 Y` is tried, and 5 picks from its answers.
- The order found for each clause is kept, with which arguments are ground at
  each step. A table is filled in exactly that order, so no other order needs
  checking. This replaces an earlier rule that every order the engine could take
  must pass.

It uses the same instances, components, budget and caps as the
[termination analysis](2026-12-30-prioritized-resolution-design.md). Reaching a
cap means "not proved", and the goal gets fair steps.

What a throwaway prototype decided:

| Goal | Result |
|---|---|
| `path a = Y`, with `path` left-recursive or doubly recursive | table |
| `edge+ a = Y`, `(edge \|\| ~edge)* a = Y`, `(edge . edge)+ a = Y` | table |
| a left-recursive grammar on a known string | table |
| swapping a pair, `swap+ (1,2) = P` | table |
| pouring between two water jugs, if each rule gives the jugs' limits before the sum | table |
| the same with the sum first | refused: a sum can grow |
| `succ* 0 = N`, `(pred \|\| succ)* 0 = N` | refused: an argument can grow |
| `step* (2,3) = P`, moving units between two numbers | refused, though finite: only the total stays fixed |
| `path X = Y` | refused: nothing is ground |

## Part 2: running a tabled goal

The rule for the next goal becomes:

1. the leftmost goal known to end, as now;
2. otherwise the leftmost goal proved finite: use its table;
3. otherwise a fair step, as now.

A table is for one instance, one pattern, and the ground arguments. Any other
argument becomes a fresh variable, and the goal is then unified with each
answer. So `path a (f X)` uses the table for `path a Y`.

- A table is filled in its own search, on the engine's explicit stack.
- One search fills the tables of one component. A goal in a lower component
  gets its own search. This is what lets `not` wait until its table is finished.
- That search is left as soon as it has a new answer for the goal that wanted
  it, and goes on if more are needed. So a proof that is soon found is soon used,
  however large the table would be.
- Inside a search, a goal waiting on a table resumes for each answer the table
  has or later gets. The tables are finished when no work is left.
- A goal inside a table that is known to end runs as it does outside one.
- A last goal whose answers are the calling table's own, as they stand, runs
  inside that table and gets none of its own. Otherwise `edge+ a = Y` would make
  a table of every node for every node.
- Each clause tried and each answer used counts as one resolution, so
  `--limit` still works.

`--trace` marks goals that use a table, and `--show-calls` lists what was
proved finite.

## Claims to prove

These go in the paper, or a second one, once the code settles:

1. Dropping repeats keeps the set of answers and "stuck".
2. A finished table holds exactly the answers of its goal.
3. A goal the analysis accepts has a finite table.
4. Every query that finishes under `fair` finishes under `prioritized` with
   tables. The argument should follow the one for prioritized resolution.
5. `not` is sound for the well-founded semantics.

The paper describes the engine without these features. Until the paper covers
them, it says that its results are for `--all-proofs`.

## Evidence so far

From throwaway versions:

- **Part 1 on the test suite:** 14 tests fail, all of which count proofs or
  resolutions, or expect a query not to finish.
- **Cost of part 1:** the slowest of five small timings, `length` of 2000
  elements, went from 1.3 to 2.0 seconds. The rest barely changed.
- **`not` and tables:** tabling goals that depend on `not` gave six answers to
  `lupseq [2,1,3] = S`. Not tabling them gave the right two.

## Testing

- **Same answers:** for every program query that finishes, and for random
  programs, the set of answers matches `--all-proofs`.
- **Queries that now finish:** those in the table above, `path d a`, and
  `not (path d a)`.
- **Queries that must still finish:** thesis Example 4.4, and `append (X,[1]) = Y,
  append (Y,[2]) = [0,1,2]`.
- **Safety of the analysis:** goals that grow, directly or through another
  relation, are refused. On random programs, each accepted goal finishes.
- **`not`:** `lupseq`, `win`, and a `not` over a table still being filled.
- **Thesis counts** keep their pinned values, run with `--all-proofs`.
- **Depth:** long lists and long chains do not raise `RecursionError`.
- **Time:** `length` of a long list grows no faster than it does now.

Tests that expect repeated answers, or a query to run for ever, change to the
new answers. Each is listed in its pull request with the reason.

## Order of work

1. Part 1, `--all-proofs`, and the paper's note.
2. Part 2: the analysis, then the tables.

Each gets its own implementation plan and pull request.

## Left to the builder

Names, data structures, the order answers come out of a table, and how waiting
goals are stored.

## Related work

The condition on growth is not new: it is close to the *argument-restricted*
programs of answer-set programming, applied to one goal. See the
[research notes](../../research/2027-01-01-finite-programs-related-work.md) for
what may be claimed.
