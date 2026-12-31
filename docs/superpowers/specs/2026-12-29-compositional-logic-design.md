# Compositional logic in Python: design

Status: approved

## Intent

Revive the compositional logic language from *Compositional Logic Programming* (McPhee, Oxford, 2000) as readable, modern Python. Relational specifications should run as written, without the programmer having to order subgoals to suit the interpreter.

**Assumption:** the goal is a faithful research revival, not a general-purpose language.

## Goals

- Run the thesis examples and the programs in `programs/`.
- Offer four strategies, so they can be compared as in chapter 6: Prolog-style, fair, fair tabled, prioritized fair.
- Support negation as failure from the first stage.
- Count resolutions and answers, as the original interpreters did.
- Keep the code clear enough to read alongside the thesis.

## Non-goals

- Competing with Prolog on speed.
- Higher-order unification, a type system, a web interface.
- Tracing, in the first version.

## Anti-goals

- Silently changing what a program means compared with the thesis.
- Failing because Python's recursion limit was hit.

## Approaches

| Approach | Trade-off |
|---|---|
| **Clean design from the thesis and source (chosen)** | One shared core. Needs care to stay faithful. |
| Line-by-line port | Closer to the original, but carries three separate interpreters and the gaps in the surviving source. |

## Sources, in order of authority

1. The thesis definitions.
2. The surviving source (`logpar.mly`, `loglex.mll`, `loguse.ml`, the tabled and prioritized `interpret.ml`).
3. Appendices A to C, for the missing modules. They contain at least one typo (`goal` for `gs` in Appendix A's `resolve`).

## Language

The [syntax design](2026-12-29-syntax-design.md) and the
[operators design](2026-12-30-operators-syntax-design.md) define the syntax in
full; where they differ, the second holds.

- Curried terms: constant, variable, application.
- Rules `head if body`, facts `head`, definitions `head == term`; `%` comments.
- `head = term` and the goal `p a = T` put the output last: `p a T`.
- Infix `+ - * /` and `< <= >= >` stand for prelude goals.
- `X $op Y` means `op X Y`. `H:T` is a right-associative list cell.
- Numbers are Peano terms, and `N+1` is `s N`. `"abc"` is a list of characters.
  `'a'` is a character.
- Queries may start `# :-` or `?-`.
- `(A,B)` means `pair A B`. This is an addition: some example files use it, the surviving grammar does not.
- `not G` is negation as failure.

## Prelude and programs

A standard prelude (`src/logic/prelude.clp`) is loaded by default and can be
skipped with `--no-prelude`. Programs may not extend a prelude predicate.
A prelude relation on data has one input and one output, with tuples for
several of either (`add (M,N) = K`); higher-order relations take their relations
and settings first, then input and output (`zipWith R (X,Y) = Z`).
Each program in `programs/` comes with a `.test` file whose described queries
and answers the test suite checks.

## Structure

Python 3.12 or later, [Lark](https://github.com/lark-parser/lark) as the only runtime dependency, `pytest` for tests.

| Part | Does |
|---|---|
| `terms` | Terms, substitutions, renaming, unification **with** occurs check |
| `parser` | Lark parser for `grammar.lark`, with `layout` marking where clauses end |
| `database` | Clauses grouped by predicate name |
| `engine` | Resolution using its own stack or queue, never recursion on the proof |
| `select` | Which subgoal next: leftmost, breadth-first fair, prioritized |
| `tabled` | Fair OLDT evaluation. A separate driver, since tabling is more than a selection rule |
| `analysis` | Termination analysis for prioritized resolution |
| `cli` | Load files, prompt for queries, print answers and counts |

**Search order** is separate from subgoal selection. Breadth-first is the default for prioritized resolution and depth-first for the others; either can be chosen.

## Negation

- `not G` is selected only when `G` has no unbound variables. Until then it is postponed, under every strategy.
- It is proved in its own complete sub-search. It succeeds only if that search finishes with no proof.
- If only postponed goals remain, the query reports that it is stuck (floundered). It does not answer "no".
- If the sub-search never ends, neither does the query.
- With tabling, the sub-search finishes its own tables before the outer proof continues.

## Using it

```
logic --strategy fair
# :- append (X,Y) = [1,2]
X = []
Y = [1,2] ?
```

Enter shows the next answer and `.` stops, as in the original.

## Choices made for you

- A goal whose predicate is still an unbound variable is postponed like a negation.
- The original thesis-era programs have been rewritten on top of the prelude.
- The repository holds the code and examples, not the thesis PDF or the old compiled binaries. It is public.

## Testing

- **Stated answers from the thesis:** the calculator parser and pretty-printer (section 1.1), and the longest-up-sequence query, which gives `[2,3,5,6,7]`.
- **Program queries:** every answer in `programs/*/*.test`.
- **Termination:** queries that loop in Prolog mode finish in fair mode.
- **Resolution counts:** compared with the shape of the chapter 6 graphs.
- **Optional experiment:** run the old Caml Light binaries to get exact answers and counts. Nothing depends on it.

## Stages

Each stage gets its own implementation plan and is usable when done.

1. Core: parser, unification, Prolog-style and fair resolution, negation, command line.
2. Fair tabled resolution. A newer [design](2026-12-31-tabling-design.md) replaces
   the `tabled` strategy.
3. Prioritized fair resolution and termination analysis.
