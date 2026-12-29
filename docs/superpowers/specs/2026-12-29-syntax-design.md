# Nicer syntax: design

Status: awaiting approval

## Intent

Now that the prelude supplies the combinators, let programs read like relational
algebra. Remove arguments that only pass through, give the common combinators
symbols, and cut the parentheses.

```
% now
sibling X Y :- (((conv parent) $comp parent) $cap distinct) X Y.
qsort nil nil :- .

% then
sibling = parent . ~parent & distinct
qsort [] []
```

## Goals

- Point-free definitions that work at any number of arguments.
- A small fixed set of symbols with sensible precedence.
- List brackets, and no compulsory full stops or `:- .`.
- Every existing `.log` and `.test` file still parses, with the same meaning.

## Non-goals

- Operators declared by programs. They can be added later.
- `[H|T]`. `|` is union, and `H:T` already does this.
- Lambda expressions, or infix arithmetic.

## Anti-goals

- A slip in layout or punctuation that quietly gives a different program.
- Sugar that changes answers, their order or resolution counts when a clause is
  rewritten to use it.

## Approaches

| Decision | Chosen | Rejected |
|---|---|---|
| Dropped arguments | **Engine rule**: one definition serves any number of arguments | Parser adds the arguments: it cannot know how many (relations take 2, parsers 3) |
| Symbols | **Fixed set** | Declared operators: a reader needs the declarations to parse a file |
| `.` as composition | **Last on its line ends the clause; otherwise composes** | Prolog's rule (dot then space ends it): rules out `R . S` |
| Direction of `.` | **`S` first**, as in functional programming | `R` first, as `$comp` does |
| Continuing a line | **Indentation** | `\`: a forgotten one can turn a clause head into a fact |

## Definitions: `f A = B`

`f A = B` means that `f A`, applied to any further arguments, is `B` applied to
those same arguments.

- The left side is a predicate with zero or more argument patterns. The right
  side is exactly one term.
- To resolve goal `f a1 .. am` against a definition with `n` patterns: if
  `m < n` it fails. Otherwise unify the first `n` arguments with the patterns
  and replace the goal by `B` applied to the other `m - n`.
- This is one resolution, counted as for any clause.
- Variables only on the right are fresh each time, as in a clause body.
- Several definitions of one predicate are alternatives. `=` and `:-` clauses
  may be mixed, and are tried in the order written.
- `=` in a query is a syntax error that suggests `id X Y`.

`cup` becomes `R $cup S = R` and `R $cup S = S`, so it works at any arity and
the parser program's `$or` is no longer needed. `cap`, `neg` and `comp` use
their arguments more than once or in between, so they stay binary.

## Symbols

Tightest first.

| Syntax | Means | Grouping |
|---|---|---|
| `R*`, `R+` | `star R`, `closure R` | postfix |
| `~R` | `conv R` | prefix |
| `H:T` | list cell | right |
| `f X`, `R $op S` | application, as today | left |
| `R \|\| S` | `par R S` | right |
| `R . S` | `comp S R`: `S` first, then `R` | left |
| `R & S` | `cap R S` | left |
| `R \| S` | `cup R S` | left |

- `row ~R` is `row (conv R)`; `snd S . rsh` is `(snd S) . rsh`.
- Left grouping of `.` puts the relation that runs first outermost, which is
  how the Ruby program nests `$comp` today.
- To apply an operator expression to arguments, use parentheses: `(R . S) X Y`.
- `$name` keeps exactly its current rules. It already chains to the left when
  its operands are single terms: `P $then Q $using F`.
- `*` or `+` after a number literal is an error. The printer shows `s (s X)` as
  `(2+X)`, and pasting that back must not be read as a closure.

## Lists

- `[a,b,c]` is `a:b:c:nil` and `[]` is `nil`. Elements are any terms, operators
  included. A trailing comma is an error.
- Answers print complete lists in brackets and `nil` as `[]`. A list with an
  unknown tail still prints as `3:Y`.

## Layout

- A line starting in the first column starts a clause. An indented line
  continues the clause above. Blank and comment lines are ignored.
- A final `.` is optional. A `.` last on its line, ignoring spaces and a
  comment, always ends the clause. To break a chain, start the next line with
  the `.`.
- A fact may be written `head`, `head.`, `head :-` or `head :- .`.
- Outside brackets, a line may only be broken next to a comma, `:-`, `=`, `:`,
  `$name` or an infix symbol. Without this rule, an accidentally indented fact
  would silently become extra arguments of the fact above.
- These are errors that name the line: an indented line with nothing to
  continue, an indented line after a final `.`, and an unclosed bracket when the
  next clause starts.
- Queries ignore layout. At the prompt, one line is one query, as now.

## Prelude, programs and documents

- Rewrite the prelude and programs in the new style wherever the clause stays
  the same term once arguments are restored. 55 of the 184 clauses qualify for
  `=`; use it where it reads better.
- Leave clauses such as `star` pointwise where a point-free version would add
  resolutions.
- Use `.` in place of `$comp` throughout, the Ruby circuits included.
- Update `.test` files to list brackets. Only the notation of an expected
  answer may change.
- Update `README.md`, `CLAUDE.md` and the language section of the first design.

## Testing

Test first, for each rule above, plus:

- **Meaning kept:** each rewritten clause, with its arguments restored, equals
  the original clause apart from variable names.
- **Counts kept:** every `.test` query takes the same number of resolutions
  before and after. The pinned counts in `tests/test_thesis.py` do not change.
- **Any arity:** `|` on relations and on three-argument parsers.
- **No recursion:** very long lists, operator chains and nested brackets.

Two existing tests state rules this design replaces and must change:
`p a.` is no longer an error, and `1:2:nil` now prints as `[1,2]`.

## Left to the builder

Internal representation of definitions, the wording of errors, and how the
parser handles precedence, provided it uses an explicit stack.
