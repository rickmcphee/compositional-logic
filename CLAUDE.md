# compositional-logic

A Python revival of the compositional logic programming language from a DPhil
thesis (Oxford, 2000): curried terms, fair SLD-resolution and negation as
failure. The design is in `docs/superpowers/specs/`.

## Commands

```bash
pip install -e ".[dev]"
ruff check . && ruff format --check . && mypy && python -m pytest
logic programs/lup/lup.clp
```

Run all four checks before saying work is done. CI runs the same ones.

## Layout

- `src/logic/terms.py`: terms, unification, substitution
- `src/logic/grammar.lark`: the syntax
- `src/logic/layout.py`: where clauses end
- `src/logic/parser.py`, `printer.py`: source syntax in and out
- `src/logic/sugar.py`: shorthand into plain terms and goals
- `src/logic/engine.py`: resolution, goal selection, negation
- `src/logic/repeats.py`: recognising a query met before
- `src/logic/tables.py`: the answers of goals solved once
- `src/logic/analysis/`: termination analysis for `--strategy prioritized`, and
  `finiteness.py`, which goals may be tabled
- `src/logic/loader.py`, `builtin.clp`, `prelude.clp`: the standard prelude and
  loading
- `src/logic/cli.py`: the `# :-` prompt
- `programs/<name>/`: `<name>.clp` plus `<name>.test` (`prelude` has only the test)

## Invariants

- Lark is the only runtime dependency allowed. Python 3.12 or later.
- Never recurse over terms or proofs; use an explicit stack. Long lists and deep
  negation must not raise `RecursionError`.
- Unification keeps the occurs check.
- Prioritized resolution prefers a goal only if the analysis proves it
  terminates. When in doubt it does not.
- A negated goal runs only when ground. A query that cannot proceed is "stuck",
  never "no".
- A search drops a query it has already explored, up to renaming. Each `not` has
  its own record. `--all-proofs` turns this and tables off, and pinned counts
  from the thesis use it.
- Only a goal proved to have finitely many subgoals and answers is tabled. When
  in doubt it is not.
- A table is filled by the order the analysis found, in a search of its own,
  which may be left and gone on with. `not G` succeeds only once every table it
  reads is finished.
- Resolutions are counted per clause tried; `tests/test_thesis.py` pins counts.
- When code and thesis disagree, say so; do not silently change what a program
  means.

## The language, briefly

- Inputs first, output last.
- A prelude relation on data has one input and one output, with tuples for
  several of either: `add (M,N) = K`. Higher-order relations take their
  relations and settings first, then input and output: `foldr R C X = Y`.
- `head if goal, goal` is a rule; `if` is reserved. A fact is a bare head.
- `=` means output: `p a = T` is `p a T`, as a head or a goal. `==` defines:
  `f a == B` makes `f a`, applied to any further arguments, `B` applied to them.
- `+ - * /` stand for goals of `add`, `sub`, `mul`, `div`; `E+k`, `k` a
  number, is just the term (`N+1` is `s N`). `< <= >= >` stand for `lt`, `leq`,
  `geq`, `gt`, between single arguments.
- Symbols, tightest first: `R*` `R+` (closure), `~R` (converse), `* /`, `+ -`,
  `H:T`, application and `R $op S` (`op R S`), `|` (side by side), `.`
  (composition), `&&` (both), `||` (union). `|` and `||` differ.
- A `+` or `*` touching its left operand and no operand on its right is a
  closure, so `M+ 1`, or a `+` ending a line inside brackets, is not addition.
- `R . S` runs S first, then R. `R $comp S` is R then S.
- A symbol may head a clause in parentheses: `(R . S) A = C if ...`.
- `[a,b]` is `a:b:nil` and `(a,b,c)` is `pair a (pair b c)`.
- `"ab"` is `['a','b']`. The character `'a'` is a constant of its own, not `a`.
- A clause starts in the first column; indented lines continue it. A final `.`
  is optional. Do not put two clauses on a line: `f == g. h a.` is a composition.
- `prioritized` is the default strategy, and searches breadth first. Check a new prelude predicate under it,
  `fair` and `prolog`, and run it backwards.
- A prelude predicate that is a single `==` definition goes in `prelude.clp`;
  one with a fact, a rule or several clauses goes in `builtin.clp`, which uses
  nothing from `prelude.clp`.
- Programs may not add clauses to a prelude predicate (`sub`, `div` and `quot`
  are among them).

## Writing programs and tests

Every `.test` query has a comment describing it, a `?-` line and `%=` answers in
order (`no` means no more). `%!` sets options. Verify each expected answer by
reasoning about it, not by copying what the engine printed.

Prefer the sugar (`=`, `==`, the symbols) to saving resolutions, unless the cost grows
faster with input size or a query stops finishing. Say why in a comment on any
clause kept in the long form.

## Working agreement

- Test first: show the test failing, then passing.
- Branch from `main`, open a pull request, squash merge. `main` is protected.
- Never weaken a test, the coverage floor or a check to get CI green.
- Pin GitHub Actions to commit SHAs.
- Do not add the thesis PDF, the original source or secrets to the repository.
  It is public.
