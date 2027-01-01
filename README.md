# compositional-logic

[![CI](https://github.com/rickmcphee/compositional-logic/actions/workflows/ci.yml/badge.svg)](https://github.com/rickmcphee/compositional-logic/actions/workflows/ci.yml)

A Python revival of the language from Richard McPhee's DPhil thesis,
*Compositional Logic Programming* (Oxford, 2000): logic programming with
curried terms and a fair computation rule, so that relational programs can be
composed without ordering subgoals by hand.

## Try it

Python 3.12 or later. The only dependency,
[Lark](https://github.com/lark-parser/lark), is installed with it.

```bash
pip install -e .
```

```bash
logic programs/lup/lup.clp
```

```
# :- lupseq [2,1,3] = S
S = [1,3] ?
```

Enter shows the next answer and `.` stops.

| Option | Values |
|---|---|
| `--strategy` | `prioritized` (default; `prioritised` also works), `fair`, `prolog` |
| `--search` | `breadth` (default with `prioritized`), `depth` (default otherwise) |
| `--limit` | stop a query after this many resolutions |
| `--all-proofs` | give an answer once for each proof, as the thesis does; no tables |
| `--trace` | with `prioritized`, print each goal chosen, and why |
| `--show-calls` | with `prioritized`, print what is proved after each query |
| `--no-prelude` | do not load the standard prelude |

## Language

A program is a list of clauses. A term is a constant (`ann`), a variable
(capitalised, `X`) or an application (`parent ann Y`). `%` starts a comment.
The full grammar is [`src/logic/grammar.lark`](src/logic/grammar.lark).

### Clauses

| Form | Example | Meaning |
|---|---|---|
| fact | `parent ann bob` | true as it stands |
| rule | `missing S if required M, not (passed S M)` | the head holds if every goal does |
| output | `swap (A,B) = (B,A)` | `swap (A,B) (B,A)`: `=` gives the last argument |
| definition | `grandparent == parent . parent` | the left side means the right side |

**`=` means output, `==` defines.**

- `p a = T` is `p a T`, both as a head (`p a = T if G, H`) and as a goal. A
  bare name cannot take `=` in a head: `geq = ~leq` is an error, and `==` is
  meant.
- `f a == B` says that `f a`, applied to any further arguments, is `B` applied
  to those same arguments. So `grandparent ann = Y` becomes
  `(parent . parent) ann Y`.
- `if` starts the body of a rule, and is a reserved word.

A predicate may have several clauses, of either kind. They are alternatives,
tried in the order written.

A rule with several goals, from
[`sorting.clp`](programs/sorting/sorting.clp):

```
qsort [] = []
qsort (A:X) = Y if
  partition A X Small Big, qsort Small = S, qsort Big = B, append (S,A:B) = Y
```

A goal `E = T` whose left side is not a call, such as `X = [1,2]`, unifies the
two sides.

### Arithmetic and comparisons

| Written | Stands for |
|---|---|
| `E+k`, `k+E`, with `k` a number | the term `s` applied `k` times to `E`: no goal |
| `M+N`, `M-N`, `M*N`, `M/N` | a new variable, and the goal `add`, `sub`, `mul` or `div` that gives it |
| `M < N`, `<=`, `>=`, `>` | the goals `lt M N`, `leq M N`, `geq M N`, `gt M N` |

```
add (0,N) = N
add (M+1,N) = K+1 if M+N = K
min (M,N) = M if M <= N
```

- So `N+1` in a head is a pattern, and `M+N = K` is the goal `add (M,N) K`.
  Since `2+3` is just a number, `add (2,3) = N` is the way to ask for an
  addition of two known numbers to be done by `add`.
- A goal made from arithmetic goes just before the goal that uses it, or just
  after it if it is the output; in a head, before or after the body likewise.
- Both sides of a comparison are single arguments: write `length X = N, N < 3`,
  not `length X < 3`. A comparison is a goal, so inside `not (...)` write
  `not (lt M N)`.
- The numbers are natural numbers. `2-3` and division by zero answer "no".
- Arithmetic runs only as far as its predicates do: it is a goal, not a
  calculation on the side.

### Symbols

Tightest first.

| Syntax | Means | Grouping |
|---|---|---|
| `R*`, `R+` | `star R`, `closure R`: any number of times, one or more | postfix |
| `~R` | `conv R`: converse | prefix |
| `M*N`, `M/N` | arithmetic | left |
| `M+N`, `M-N` | arithmetic | left |
| `H:T` | list cell | right |
| `f X`, `R $op S` | application; `R $op S` is `op R S` | left |
| `R \| S` | `par R S`: side by side, on pairs | right |
| `R . S` | `comp S R`: **`S` first**, then `R` | left |
| `R && S` | `cap R S`: both | left |
| `R \|\| S` | `cup R S`: either | left |

- `R . S` reads like function composition: the right side runs first.
- `|` puts two relations side by side; `||` is their union. Both are valid
  anywhere the other is, so a slip changes the meaning without an error.
- `||` works on any number of arguments. `&&`, `~`, `.` and `|` relate two.
- A `+` or `*` that touches what is on its left, with no operand touching its
  right, is a closure: `R* a`, `succ+ 1 3`. Otherwise it is arithmetic: `M+1`,
  `M + 1`. So `M+ 1` applies the closure of `M` to `1`, and so is a `+` that
  touches its left operand and ends a line, even inside brackets.
- Arithmetic binds tighter than application: `f N+1` is `f (N+1)`.
- To apply an operator expression, bracket it: `(succ . succ) 0 = N`.
- A goal is an application, so `parent . parent X Y` is an error there. A
  symbol may head a clause when it is written in parentheses, as in
  `(R . S) A = C if S A = B, R B = C`.
- The operands of `$name` are single terms: write `(leq 1) $cup (leq 2)`.
  Chains group to the left: `P $then Q $using F` is `(P $then Q) $using F`.
  `(R $op)` on its own is `op R`.
- The prelude defines what the symbols stand for. With `--no-prelude` they still
  parse, but nothing defines them.

From [`relations.clp`](programs/relations/relations.clp) and
[`lup.clp`](programs/lup/lup.clp):

```
sibling == parent . ~parent && distinct
lupseq == minimum longer (ordered . subseq)
```

The first reads: a child of my parent, and not me.

### Data

| Syntax | Is |
|---|---|
| `[a,b,c]`, `[]` | `a:b:c:nil`, `nil` |
| `(A,B)` | `pair A B` |
| `(A,B,C)` | `(A,(B,C))`, which is not `((A,B),C)` |
| `3` | `s (s (s z))` |
| `"abc"` | `['a','b','c']` |
| `'a'` | the character `a`, which is not the constant `a` |
| `\n`, `\t`, `\"`, `\'`, `\\` | in a string or a character: a line break, a tab, `"`, `'`, `\` |

Answers are printed with the same brackets. A list of characters prints as a
string, except that `""` prints as `[]`, which is the same term. A list with an
unknown tail prints as `1:2:Y`, and a number with an unknown part as `Y+2`.

### Negation

`not G` is negation as failure. It waits until `G` has no variables. A query
that cannot get that far is reported as stuck rather than answered "no".

### Layout

- A clause starts in the first column. Indented lines continue it.
- A final `.` is optional. A `.` last on its line ends the clause; any other `.`
  composes. To break a chain, start the next line with the `.`.
- Outside brackets, break a line only next to a comma, `if`, `=`, `==`, a
  comparison, `:`, `$name` or an infix symbol. Inside brackets, break anywhere,
  but still indent.
- A line ending in `if` must be followed by an indented body.
- A line ending in `$name` must be continued, or closed with a `.`.
- A query is one line, and `# :-`, `?-` and the final `.` are optional.

From [`parser.clp`](programs/parser/parser.clp), where each indented line
starts with `||`:

```
term == factor $then ((literal '*') $xthen factor) $using tomul
     || factor $then ((literal '/') $xthen factor) $using todiv
     || factor
```

**One trap.** Do not put two clauses on one line. `p a. q b.` is an error, but
a definition followed by a fact is not: `f == g. h a.` defines `f` as `g . h a`.
Without the dots, `p a q b` is one fact, `p` with three arguments.

## The prelude

The prelude is two files, both loaded before every program.
[`builtin.clp`](src/logic/builtin.clp) holds what needs facts, rules or several
clauses, and [`prelude.clp`](src/logic/prelude.clp) holds what is a single `==`
definition made from those. Between them they cover arithmetic (`add`, `mul`,
`leq`, ...), lists (`append`, `map`, `filter`, `foldr`, `member`, ...), text
(`splitby`, `joinby`) and combinators (`id`, pairs, `~`, `.`, `||`, `&&`, `|`,
`*`, `test`, `dom`, `either`, `under`, `minimum`, ...).

A relation on data has one input and one output, so several of either travel as
a tuple. A higher-order relation takes its relations and settings first, then
the input and output. That way `~`, `.`, `&&` and `*` apply without adapters.

```
# :- add (2,3) = N
# :- append (X,Y) = [1,2]
# :- foldr add 0 [1,2,3] = N
# :- 7/2 = Q
```

A program may not add clauses to a predicate the prelude defines, `sub`, `div`
and `quot` among them. Choose another name, or run with `--no-prelude`.

## Programs

Each folder in `programs/` has a `.clp` program and a `.test` file of described
queries to try. The test suite checks every answer in the `.test` files.

| Folder | What it shows |
|---|---|
| `prelude` | a tour of the prelude (queries only) |
| `ruby` | circuit descriptions in the Ruby language |
| `lup` | longest up sequence, written as a specification |
| `paragraph` | breaking words into lines, written as a specification |
| `parser` | combinator parsing, forwards and backwards |
| `sorting` | from a sorting specification to quicksort and merge sort |
| `relations` | composing relations; "for all" through negation |
| `cata` | one fold for every datatype |
| `trees` | tree frontiers, forwards and backwards |
| `graph` | cycles and left recursion |
| `jugs` | a puzzle with water jugs, as a closure |

## Status

| Stage | |
|---|---|
| Fair and Prolog-style resolution, negation, command line | done |
| Dropping repeated queries | done |
| Tables (thesis chapter 4), for goals proved finite, as in this [design](docs/superpowers/specs/2026-12-31-tabling-design.md) | done |
| Prioritized fair resolution (chapter 5) | done |

Fair resolution is complete for more programs than Prolog's rule, but it can be
far more expensive (thesis, chapter 6). Queries in the `.test` files that need
`--strategy prolog` say so. The others are checked under both `prioritized` and
`fair`.

A search drops a query that it has already explored, up to the names of its
variables. So a search that only comes back to the same queries ends, and each
answer is given once. It also
means that `not` succeeds for a goal that only a cycle supports: given just
`loop if loop`, `not loop` is `yes`. This goes beyond the thesis, and
`--all-proofs` turns it off. A search whose queries keep growing is not ended by
this, as with left recursion under `--strategy prolog`.

What programs mean, and why the translation to ordinary clauses is right, is set
out in a draft paper in [`docs/paper`](docs/paper/README.md).

### Prioritized resolution

The default, `--strategy prioritized`, is fair resolution, except that the
leftmost goal proved to terminate, given which of its arguments are ground, goes first. The
proof is the termination analysis of chapter 5, made as goals are met. If there is
none, the leftmost goal that can be [tabled](#tables) goes. Any other goal takes a
fair step, so the answers are the same as under
`fair`, though they may come in another order. Where `fair` is stuck on a
`not`, this may instead find that another goal fails, and answer `no`. The first query that reaches a
predicate may pause while it is analysed. Some queries that never finish
under `fair` then do, such as `qsort X = [1,2,3]`.

To see what the analysis did, run with `--show-calls` and `--trace`:

```
$ logic programs/sorting/sorting.clp --show-calls
# :- qsort X = [1,2]
```

After the answers, each predicate the query reached is listed with the arguments
that must be known (have no variables) for it to be proved, or `never proved`.
`--trace` shows the pending goals at each choice, which one is taken, and
whether it was proved, comes from its table or is a fair step. It can be long: add
`--limit`.

A goal that passes predicates, such as `map succ` or `geq` (which is `~leq`),
is analysed as a first-order *instance* of its own, listed as `map succ` or
`conv leq`, with `_` for data inside it, as in `filter (leq _)`. Where every
clause head has a tuple, the analysis also sees its parts, listed as `argument
1.1`; this goes beyond the thesis.

Prioritized resolution searches breadth first. Depth first, it can follow one
endless branch and show no answers, as for `foldr append [] X [1,2]`, because
the goal it runs early gives the others arguments that never let them end.
Breadth first may keep many more branches in memory; `--search depth` chooses
the other order. Answers can come in a different order under the two.

The analysis is cautious, and these limits show:

- A predicate that is still unknown when the goal is met, as `R` in `map R`, or
  one held inside data, is not proved. Nor is one whose instances keep growing.
- Analysis has a work budget: a few seconds for one group of mutually recursive
  predicates, and not much more for all that one query leads to. A large group
  is left unproved, and parts of tuples are not then looked at.

### Tables

Some goals never end by themselves, but have only finitely many subgoals and
answers. With `path == path . path`, `path a = Y` is one: each call to `path` makes
two more, but there are only so many nodes. Under `prioritized`, such a goal is
solved once, and its answers are kept in a table and used wherever it comes up
again. So both of these finish, from [`graph.clp`](programs/graph/graph.clp):

```
# :- joins a = Y
# :- not (joins d a)
```

This needs a proof, made as goals are met, that no argument can get deeper and
deeper as calls and answers go round. It has limits:

- Some argument must be known: `joins X Y` has no table.
- `succ* 0 = N` has endlessly many answers, so it has no table and never ends.
- Some goals are finite for a reason the proof does not see. In
  `step (M,N+1) = (M+1,N)`, going round `step*` keeps the total the same, but one
  number grows, so it is not tabled. Stating a limit first can help, as in
  [`jugs.clp`](programs/jugs/jugs.clp).
- A predicate that calls its own negation is not tabled.

A table is filled only as far as the query needs, so the first answers, and a `yes`
or a failing `not`, do not wait for all of it. Finding every answer does, and a
finite table may still be large. `--show-calls` lists what was tabled.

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
