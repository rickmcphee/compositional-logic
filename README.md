# compositional-logic

[![CI](https://github.com/rickmcphee/compositional-logic/actions/workflows/ci.yml/badge.svg)](https://github.com/rickmcphee/compositional-logic/actions/workflows/ci.yml)

A Python revival of the language from Richard McPhee's DPhil thesis,
*Compositional Logic Programming* (Oxford, 2000): logic programming with
curried terms and a fair computation rule, so that relational programs can be
composed without ordering subgoals by hand.

## Try it

Python 3.12 or later. No dependencies.

```bash
pip install -e .
```

```bash
logic programs/lup/lup.log
```

```
# :- lupseq (2:1:3:nil) S.
S = 2:3:nil ?
```

Enter shows the next answer and `.` stops.

| Option | Values |
|---|---|
| `--strategy` | `fair` (default), `prolog` |
| `--search` | `depth` (default), `breadth` |
| `--limit` | stop a query after this many resolutions |
| `--no-prelude` | do not load the standard prelude |

## Language

Clauses are `head :- body.` and facts are `head :- .`. `X $op Y` means
`op X Y`, `(R $op)` means `op R`, `H:T` is a list cell, `(A,B)` is `pair A B`,
numbers are Peano terms, `"abc"` is a list of characters and `%` starts a
comment. `not G` is negation as failure: it waits until `G` has no variables,
and a query that cannot get that far is reported as stuck rather than answered
"no".

## The prelude

[`src/logic/prelude.log`](src/logic/prelude.log) is loaded before every
program. It builds up in order: primitives, pairs, natural numbers, relational
combinators (`conv`, `comp`, `cup`, `cap`, `par`, `closure`, ...), lists,
higher-order list relations (`map`, `filter`, `foldr`, ...) and specification
tools (`sorted`, `minimum`).

A program may not add clauses to a predicate the prelude defines. Choose
another name, or run with `--no-prelude`.

## Programs

Each folder in `programs/` has a `.log` program and a `.test` file of described
queries to try. The test suite checks every answer in the `.test` files.

| Folder | What it shows |
|---|---|
| `prelude` | a tour of the prelude (queries only) |
| `ruby` | circuit descriptions in the Ruby language |
| `lup` | longest up sequence, written as a specification |
| `parser` | combinator parsing, forwards and backwards |
| `sorting` | from a sorting specification to quicksort and merge sort |
| `relations` | composing relations; "for all" through negation |
| `cata` | one fold for every datatype |
| `trees` | tree frontiers, forwards and backwards |
| `graph` | cycles and left recursion, the case for tabling |

## Status

| Stage | |
|---|---|
| Fair and Prolog-style resolution, negation, command line | done |
| Fair tabled resolution (thesis chapter 4) | not started |
| Prioritised fair resolution (chapter 5) | not started |

Fair resolution is complete for more programs than Prolog's rule, but it can be
far more expensive (thesis, chapter 6). Queries in the `.test` files that need
`--strategy prolog` say so.

## Development

```bash
pip install -e ".[dev]"
```

```bash
python3 -m pytest
```

Each run ends with a coverage summary listing the lines and branches the tests
missed. `python3 -m pytest --no-cov` turns it off.

See [CONTRIBUTING.md](CONTRIBUTING.md) for the workflow.

## License

MIT. See [LICENSE](LICENSE).
