# Operators and output syntax: design

Status: approved

Replaces parts of the [syntax design](2026-12-29-syntax-design.md): definitions
move to `==`, and the symbols for intersection, union and side by side change.

## Intent

Let clauses read like equations and arithmetic:

```
% now
add (s M,N) (s K) :- add (M,N) K
min (M,N) M :- leq M N

% then
add (M+1,N) = K+1 if M+N = K
min (M,N) = M if M <= N
```

Everything here is shorthand. The parser rewrites it into the same terms and
clauses as today, so the engine and the termination analysis keep their meaning.

## Goals

- `head = T` for relations with an output, `if` for rules.
- Infix `+ - * /` and `< <= >= >`.
- Numbers written as numbers: `0` and `N+1`.
- The whole prelude in the new style, parsed by one context-free grammar.
- Every prelude clause means what it does today. Each predicate's clauses keep
  their order. `minus` is renamed `sub`.

## Non-goals

- Operators declared by programs.
- Negative numbers, unary minus, or arithmetic done outside the logic.
- Making arithmetic run in directions its predicates do not.

## Anti-goals

- Old source that quietly gives a different program.
- A change to any answer, its order, or a pinned resolution count.

## Approaches

| Approach | Trade-off |
|---|---|
| **Rewrite in the parser (chosen)** | Pure shorthand. Goals made from arithmetic have a fixed place in the body. |
| Engine evaluates arithmetic | Could wait for numbers to be known, but changes how programs run. |

| Decision | Chosen | Rejected |
|---|---|---|
| Point-free definitions | **`==`** | Keeping `=`: `R $cup S = R` and `outl (A,B) = A` have the same shape, so no grammar can tell them apart |
| Side by side | **`\|`** | `><`: more distinct from `\|\|`, but `\|` was preferred |
| Old `&` | **Unused** | A second spelling of `&&` |

## Clauses

| Form | Means |
|---|---|
| `p a` | fact |
| `p a = T` | `p a T` |
| `p a if G, H` | rule; `if` replaces `:-` |
| `p a = T if G, H` | rule with head `p a T` |
| `p a == B` | definition: today's `p a = B` |

- `if` is reserved. `:-` in a clause is an error that says to write `if`. The
  query prefixes `?-` and `# :-` are unchanged.
- **A bare name may not take `=`.** `geq = ~leq` is an error that says to write
  `==`, since it is the most likely old definition. Write `origin (0,0)` for a
  fact about a bare name.
- An old definition with arguments, such as `fst R = R || id`, cannot be
  caught: it now reads as an output fact. All files in this repository are
  rewritten.

## Goals

| Form | Means |
|---|---|
| `f a = T` | `f a T` |
| `E = T`, `E` arithmetic that needs a goal | that goal, with `T` as its output |
| `E = T`, `E` anything else | `id E T` |
| `M < N`, `<=`, `>=`, `>` | `lt M N`, `leq M N`, `geq M N`, `gt M N` |

"Anything else" is a variable, number (`N+1` included), list, tuple or bare name. An application
on the left is always a call, so `num X = Y` calls `num`; to unify two
applications write `id A B`.

Both sides of a comparison are single arguments, so `length X < 3` is a syntax
error and not a comparison with the term `length X`. Comparisons and `=` are
goals, not terms: inside `not (...)` write `not (lt M N)`.

## Arithmetic

| Written | Becomes |
|---|---|
| `E+k` or `k+E`, `k` a number | `s` applied `k` times to `E`: a term, no goal |
| `A+B` | a new variable `V`, and the goal `add (A,B) V` |
| `A-B` | `sub (A,B) V` |
| `A*B` | `mul (A,B) V` |
| `A/B` | `div (A,B) V` |

Where a goal goes, inner expressions first and then left to right:

| Where the expression is | Its goal goes |
|---|---|
| in an argument of the head | before the body |
| after `=` in the head | after the body |
| in an argument of a goal, or on the left of `=` or a comparison | just before that goal |
| after `=` in a goal | just after that goal |

So `mul (M+1,N) = N+L if M*N = L` is `mul (s M,N) K :- mul (M,N) L, add (N,L) K`,
and `sub (M,N) = K if N+K = M` is `add (N,K) M` in the body.

- A fact with arithmetic becomes a rule: `double N = N+N` is
  `double N V if add (N,N) V`.
- A definition has no body, so arithmetic that needs a goal is an error on
  either side of `==`.
- A clause head cannot be arithmetic: `M+N = K` does not define `add`.
- Answers report only the variables written in the query.
- `z` and `s` stay ordinary names. `0` and `N+1` are how to write them. Numbers
  that are not fully known print as `X+2`, which reads back as the same term.

`/` needs one new prelude predicate, whole-number division, which fails when the
divisor is 0. Its helper `quot (M,K,N)` divides `M` by `N+1`, where `K` is how
many of `M` it takes, after the next one, to complete the current group. It
recurses on the dividend alone, one goal to a clause. The definition by `M < N`
and `(M-N)/N` costs about `N^4` resolutions under `fair` for `div (N,N)`.

```
div (M,N+1) = Q if quot (M,N,N) = Q
quot (0,K,N) = 0
quot (M+1,0,N) = Q+1 if quot (M,N,N) = Q
quot (M+1,K+1,N) = Q if quot (M,K,N) = Q
```

## Symbols

Tightest first.

| Syntax | Means | Grouping |
|---|---|---|
| `R*`, `R+` | `star R`, `closure R` | postfix |
| `~R` | `conv R` | prefix |
| `M*N`, `M/N` | arithmetic | left |
| `M+N`, `M-N` | arithmetic | left |
| `H:T` | list cell | right |
| `f X`, `R $op S` | application | left |
| `R \| S` | `par R S`: side by side | right |
| `R . S` | `comp S R`: `S` first | left |
| `R && S` | `cap R S`: both | left |
| `R \|\| S` | `cup R S`: either | left |

- Arithmetic binds tighter than application: `f N+1` is `f (N+1)`, and so is
  `f N + 1`. So `length X + 1` is `length (X+1)`.
- `*` and `+` are postfix when they touch what is on their left and no operand
  on their right: `R+ X`. Otherwise they are arithmetic: `M+1`, `M + 1`.
  `M+ 1` therefore applies the closure of `M` to `1`.
- `|` and `||` are both valid, so typing one for the other changes a program's
  meaning without an error. This is accepted.
- A symbol may be defined by writing it, in parentheses, in a head. The prelude
  does so: `(R . S) A = C if S A = B, R B = C`. The names `comp`, `cup`, `cap`,
  `par`, `conv`, `star` and `closure` remain.
- A lone `&` is an error that suggests `&&`.

## Layout

The rules are unchanged, with the new tokens. A line may be broken next to
`if`, `=`, `==`, a comparison, arithmetic `+ - * /`, `&&`, `||` or `|`. A line
ending in `if` must be followed by an indented body.

## Grammar

Only the rules that differ from `grammar.lark` today:

```lark
clause: apply END                        -> fact
      | apply "if" goals END             -> rule
      | apply "=" term END               -> output_fact
      | apply "=" term "if" goals END    -> output_rule
      | apply "==" term END              -> definition
goals:  (goal ("," goal)*)?
?goal:  apply
      | apply "=" term                   -> equation
      | cell COMPARE cell                -> comparison

?term:    meet    | term "||" meet       -> cup
?meet:    chain   | meet "&&" chain      -> cap
?side:    apply   | apply "|" side       -> par

?cell:    sum     | sum ":" cell         -> cons
?sum:     product | sum ADD product      -> arithmetic
?product: prefix  | product MUL prefix   -> arithmetic

STAR: /(?<=[A-Za-z0-9_!)\]*+])\*(?![A-Za-z0-9_(\["'~])/
PLUS: /(?<=[A-Za-z0-9_!)\]*+])\+(?![A-Za-z0-9_(\["'~])/
```

A throwaway draft of the whole grammar with Lark showed no conflicts, and a
draft of the whole prelude in the new style (87 clauses) parsed. Neither the
rewriting nor the draft prelude has been run. The two checks on `*` and `+`
that live in `layout.py` today move into these patterns.

The rewriting stays in the transformer. It must not recurse over terms.

## Prelude, programs, tests and documents

- Rewrite the prelude, every program and the inline programs in the Python
  tests. Keep each predicate's clauses in order; `leq 0 = N` stays
  before `leq (M+1) = N+1`.
- Group the prelude in three sections, listed below.
- Use `0`, `N+1`, `=`, `==` and the symbols wherever they apply.
- Only notation changes in expected answers.
- Update `README.md`, `CLAUDE.md` and the language section of the first design.

| Section | Predicates |
|---|---|
| Arithmetic | `succ`, `add`, `sub`, `mul`, `div`, `quot`, `min`, `max`, `leq`, `lt`, `geq`, `gt` |
| Lists | `length`, `reverse`, `revonto`, `member`, `select`, `permute`, `subseq`, `take`, `drop`, `map`, `zipWith`, `zip`, `filter`, `foldr`, `foldl`, `concat`; and `cons`, `wrap`, `append`, `samelength`, `perm`, `prefix`, `suffix`, `sorted`, `ordered`, `shorter`, `longer` |
| Combinators | everything else: `id`, the pair predicates, the relational combinators, `minimum`, `beaten` |

## Testing

Test first, for each rule above, plus:

- **Prelude meaning kept:** each rewritten clause parses to the same clause as
  today's, apart from variable names. `div`, with its helper `quot`, is the only addition.
- **Meaning kept:** every `.test` query gives the same answers in the same
  order, and the counts in `tests/test_thesis.py` do not change.
- **`div`:** exact, inexact, divisor 0.
- **Errors:** old `=` on a bare name, `:-`, `&`, an application in a comparison.
- **No recursion:** very long arithmetic chains.

## Left to the builder

How new variables are named and hidden from answers, the wording of errors, and
the layout pass's handling of the new tokens.
