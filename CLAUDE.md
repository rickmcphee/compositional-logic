# compositional-logic

A Python revival of the compositional logic programming language from a DPhil
thesis (Oxford, 2000): curried terms, fair SLD-resolution and negation as
failure. The design is in `docs/superpowers/specs/`.

## Commands

```bash
pip install -e ".[dev]"
ruff check . && ruff format --check . && mypy && python -m pytest
logic programs/lup/lup.log
```

Run all four checks before saying work is done. CI runs the same ones.

## Layout

- `src/logic/terms.py`: terms, unification, substitution
- `src/logic/parser.py`, `printer.py`: source syntax in and out
- `src/logic/engine.py`: resolution, goal selection, negation
- `src/logic/loader.py`, `prelude.log`: the standard prelude and loading
- `src/logic/cli.py`: the `# :-` prompt
- `programs/<name>/`: `<name>.log` plus `<name>.test` (`prelude` has only the test)

## Invariants

- Lark is the only runtime dependency allowed. Python 3.12 or later.
- Never recurse over terms or proofs; use an explicit stack. Long lists and deep
  negation must not raise `RecursionError`.
- Unification keeps the occurs check.
- A negated goal runs only when ground. A query that cannot proceed is "stuck",
  never "no".
- Resolutions are counted per clause tried; `tests/test_thesis.py` pins counts.
- When code and thesis disagree, say so; do not silently change what a program
  means.

## The language, briefly

- Inputs first, output last; `R $comp S` is R then S.
- Facts are written `head :- .`
- `fair` is the default strategy. Check a new prelude predicate under both
  `fair` and `prolog`, and run it backwards.
- Programs may not add clauses to a prelude predicate.

## Writing programs and tests

Every `.test` query has a comment describing it, a `?-` line and `%=` answers in
order (`no` means no more). `%!` sets options. Verify each expected answer by
reasoning about it, not by copying what the engine printed.

## Working agreement

- Test first: show the test failing, then passing.
- Branch from `main`, open a pull request, squash merge. `main` is protected.
- Never weaken a test, the coverage floor or a check to get CI green.
- Pin GitHub Actions to commit SHAs.
- Do not add the thesis PDF, the original source or secrets to the repository.
  It is public.
