# Nicer syntax: design

Status: approved

Its `=`, `&`, `|` and `||` rules are replaced by [the operators design](2026-12-30-operators-syntax-design.md).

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
- Every existing `.clp` and `.test` file still parses, with the same meaning.

## Non-goals

- Operators declared by programs. They can be added later.
- `[H|T]`. `|` is union, and `H:T` already does this.
- Lambda expressions, or infix arithmetic.

## Anti-goals

- A slip in layout or punctuation that quietly gives a different program.
- A rewrite in the new style that changes a program's answers or their order.

## Approaches

| Decision | Chosen | Rejected |
|---|---|---|
| Dropped arguments | **Engine rule**: one definition serves any number of arguments | Parser adds the arguments: it cannot know how many (relations take 2, parsers 3) |
| Symbols | **Fixed set** | Declared operators: a reader needs the declarations to parse a file |
| `.` as composition | **Last on its line ends the clause; otherwise composes** | Prolog's rule (dot then space ends it): rules out `R . S` |
| Direction of `.` | **`S` first**, as in functional programming | `R` first, as `$comp` does |
| Parser | **[Lark](https://github.com/lark-parser/lark)**, with the syntax as a grammar file | Extending the hand-written parser: no dependency, but the syntax is buried in code |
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
- Clause heads and goals are applications, so a bare `parent . parent X Y` is an
  error there. It would otherwise mean `parent . (parent X Y)`. This also catches
  two clauses on one line (`p a. q b.`), which would read as a composition. The
  one case it cannot catch is a definition followed by a fact: `f = g. h a.`
  defines `f` as `g . h a`.
- `$name` keeps exactly its current rules. It already chains to the left when
  its operands are single terms: `P $then Q $using F`.
- `*` and `+` must touch the operand on their left and not one on their right:
  `R* a`, not `R *a`. So a slip such as `N+1` or `R*S` is an error.
- `*` or `+` after a number literal is an error. The printer shows `s (s X)` as
  `(2+X)`, and pasting that back must not be read as a closure.

## Lists

- `[a,b,c]` is `a:b:c:nil` and `[]` is `nil`. Elements are any terms, operators
  included. A trailing comma is an error.
- Answers print complete lists in brackets and `nil` as `[]`. A list with an
  unknown tail still prints as `3:Y`.
- A list of characters prints as a string, and any other character prints in
  quotes. The [text design](2027-01-01-text-design.md) replaces what this said.

## Tuples

- `(a,b)` is `pair a b`, as today. Longer tuples nest to the right: `(a,b,c)` is
  `(a,(b,c))`, that is `pair a (pair b c)`. This matches `||`, so
  `(R || S || T) (a,b,c) (x,y,z)` relates each part in turn.
- `((a,b),c)` is a different term. `rsh` turns `(a,b,c)` into it, and `lsh`
  turns it back.
- Answers print pairs this way too: `B = (1,2)` instead of `B = pair 1 2`, and
  `pair 1 (pair 2 3)` as `(1,2,3)`. A `pair` without exactly two arguments prints
  as an ordinary application.
- There is no one-element or empty tuple: `(a)` is just `a`, and `()` is an error.

## Layout

- A line starting in the first column starts a clause. An indented line
  continues the clause above. Blank and comment lines are ignored.
- A final `.` is optional. A `.` last on its line, ignoring spaces and a
  comment, always ends the clause. To break a chain, start the next line with
  the `.`.
- A fact may be written `head`, `head.` or `head :- .`.
- A line ending in `:-` must be followed by an indented body. Otherwise a body
  that someone forgot to indent would silently become separate facts.
- For the same reason, a line ending in `$name` must be continued, or closed with
  a `.` if it really is a partial application such as `f = g $h.`.
- Outside brackets, a line may only be broken next to a comma, `:-`, `=`, `:`,
  `$name` or an infix symbol. Without this rule, an accidentally indented fact
  would silently become extra arguments of the fact above.
- These are errors that name the line: an indented line with nothing to
  continue, an indented line after a final `.`, and an unclosed bracket when the
  next clause starts.
- Queries ignore layout. At the prompt, one line is one query, as now.

## Grammar

The syntax lives in one file, `src/logic/grammar.lark`, which replaces most of
`parser.py`. It is LALR(1) and says everything about precedence and grouping:

```lark
program: clause*
query:   ("#" ":-" | "?-")? goals _END?

clause: apply _END              -> fact
      | apply ":-" goals _END   -> rule
      | apply "=" term _END     -> definition
goals:  (apply ("," apply)*)?
terms:  term ("," term)*

?term:    meet    | term "|" meet     -> cup
?meet:    chain   | meet "&" chain    -> cap
?chain:   side    | chain "." side    -> after
?side:    apply   | apply "||" side   -> par

?apply:   infix   | infix OP          -> section
                  | applied
?applied: infix cell                  -> app
        | applied cell                -> app
?infix:   cell    | infix OP cell     -> op

?cell:    prefix  | prefix ":" cell   -> cons
?prefix:  postfix | "~" prefix        -> conv
?postfix: closed  | NUMBER            -> number
?closed:  atom    | closed "*"        -> star
                  | closed "+"        -> closure

?atom: VAR -> var | NAME -> name | STRING -> string | CHAR -> char
     | "(" term ")"
     | "(" term ("," term)+ ")"       -> pair
     | "[" terms? "]"                 -> list
```

`OP` is `$name`. Two parts are not context-free and stay in Python:

- **Layout.** A small pass over the tokens applies the rules above and emits
  `_END` where a clause ends, much as Python's own tokenizer handles
  indentation.
- **Heads.** A clause head must start with a predicate name other than `not`.

A transformer with roughly one line per grammar rule builds the terms while
parsing. No intermediate tree is built, so nothing recurses over it.

A throwaway draft of this grammar with Lark 1.3.1 showed:

- no conflicts in Lark's strict LALR mode;
- all 184 existing clauses parse to the same terms as today (with clause ends
  marked by a simple script, not the layout pass);
- brackets, lists and chains nested 50,000 deep parse without
  `RecursionError`, in about a second or less each.

Lark becomes the only runtime dependency. It has none of its own. Syntax errors
are still reported as `ParseError` with the line number.

## Prelude, programs and documents

- Use the new style consistently in the prelude and programs. 55 of the 184
  clauses qualify for `=` as they stand; others, such as `star R = star R . R`,
  qualify once written with the combinators.
- Extra resolutions are no reason to keep the old form unless the cost is
  egregious: a `.test` query that no longer finishes, or a cost that grows
  faster with the size of the input. A constant factor is not egregious. Name
  any clause kept for that reason in a comment.
- Use `.` in place of `$comp` throughout, the Ruby circuits included.
- Write `(A,B)` for `pair A B` throughout.
- Update `.test` files to list brackets and tuples. Only the notation of an expected
  answer may change.
- Update `README.md`, `CLAUDE.md` and the language section of the first design.

## Testing

Test first, for each rule above, plus:

- **Meaning kept:** every `.test` query gives the same answers in the same order.
  Each clause that only drops arguments equals the original once they are
  restored, apart from variable names.
- **Counts reported:** resolutions for every `.test` query, before and after.
  The pinned counts in `tests/test_thesis.py` do not change.
- **Any arity:** `|` on relations and on three-argument parsers.
- **No recursion:** very long lists and tuples, operator chains and nested brackets.

Two existing tests state rules this design replaces and must change:
`p a.` is no longer an error, and `1:2:nil` now prints as `[1,2]`.

## Left to the builder

Internal representation of definitions, the wording of errors, and how the
layout pass plugs into Lark.
