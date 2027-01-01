# A paper on the semantics of the language: design

Status: approved

## Intent

Write a short, rigorous account of the language as it is now, and prove that it
means the same as ordinary logic programs with the well-known semantics of
Prolog-like clauses. The request was for "a denotational syntax or some
other more rigorous way to prove the transformation". The standard names are a
*translation semantics*, with a proof that it is correct, and a *denotational
semantics*, in which programs denote relations. The paper gives both.

It comes before tabling, so that tabling has a semantics to be proved against.

## Goals

- A workshop paper: about 8 pages without references, theorems first.
- Hand proofs complete enough for a referee to check.
- The translation in the paper, run as code by the test suite against the
  programs here, on every query short enough to compare.
- Honest statements: where the engine departs from the ideal, the paper says so.

## Non-goals

- Tabling, a sharper termination analysis, or optimisation. Each needs its own
  design. The paper may name them as future work.
- A mechanised proof (Lean, Rocq).
- A change to the language, the prelude or the engine.
- Choosing a venue. The paper uses plain `article`, to be moved to a venue's
  style later.

## Anti-goals

- A theorem that the engine contradicts.
- A claim of novelty, or about another paper, made without reading that paper.
- A proof that quietly assumes away "stuck" queries or unbound predicates.

## Approaches

| Approach | Trade-off |
|---|---|
| **Translate to clauses over one predicate, `holds` (chosen)** | Curried terms become first-order terms, so classical results apply. A definition becomes a family of clauses, one for each number of extra arguments. |
| A finite translation, with a second predicate that rewrites by definitions | Finitely many clauses. Tried: it loops under `fair`, because it calls `holds` on an unbound term, which the engine would delay. Worth a remark. |
| Denotational semantics only | Elegant, but says nothing about "stuck" or selection order, and holds only for some programs. |
| Compile to variable-free relation algebra | Close to the combinators. Already done for Prolog by Gallego Arias and Lipton, and far from "Prolog-like". |

## The three languages

1. **Surface:** `grammar.lark`, with arithmetic, comparisons, `=` and `==`.
2. **Core:** curried terms `t ::= X | c | t t`; rules `H if G1, ..., Gn`;
   definitions `H == B`; goals `t` and `not t`. Its operational semantics is
   what `engine.py` does: a definition with `k` arguments in its head resolves a
   goal with `k` or more, and a goal with an unbound head, or a negated goal that
   is not ground, waits.
3. **Target:** clauses over the one predicate `holds`, with application as a
   binary function symbol, and ordinary SLD-resolution.

The translation from core to target:

```
H if G1, ..., Gn    becomes    holds(H) :- holds(G1), ..., holds(Gn)
H == B              becomes    holds(H X1 ... Xn) :- holds(B X1 ... Xn),  n = 0, 1, 2, ...
not G  in a body    becomes    not holds(G)
and once, for all programs:    holds(not G) :- not holds(G)
```

The last clause is for a `not` that becomes a goal only when a variable is bound
to it, as in `filter not`. `not` takes exactly one goal; anything else is an
error in both programs, and outside the theorems.

The core semantics is defined on its own, not by the translation. Otherwise the
correctness theorem would say nothing.

## What is proved

**1. Elaboration (surface to core).** An arithmetic expression denotes the
values that its goals can give. Outside `not`, a goal containing expressions
holds exactly when it holds for some choice of those values. So where the
parser puts the new goals affects the search and not the answers.

**2. Correctness (core to target).** Each core resolution step, with a given
selected goal and clause, corresponds to exactly one target step, with the same
unifier up to renaming, and conversely for any goal the core may select. The
one exception is a `not` that arrived through a variable, which takes a second
target step, by the clause for `not`. A goal
with a bound head has a fixed number of arguments, so at most one clause of each
family fits it. From this and classical results, for programs without negation:

- *Soundness:* every answer is a logical consequence of the target program.
- *Completeness:* under a fair rule and breadth-first search, every correct
  answer is an instance of one found, unless a branch gets stuck.
- *Stuck* corresponds to floundering in the target, under the same delay rule.

**3. Negation.** Answers using negation as failure are sound for the completion
of the program, stated for each head symbol and number of arguments, which keeps
each definition finite. For `not` it says that `holds(not G)` is the negation of
`holds(G)`. No completeness is claimed.

**4. Algebra.** In the least model, for programs without negation:

- `R . S`, `~R`, `||`, `&&`, `|`, `R*` and `R+` denote composition, converse,
  union, intersection, product and closures. This needs only the prelude clauses.
- Equal relations can replace each other in any context if every clause head has
  distinct variables where it takes predicates (Wadge's *definitional*
  condition). The paper gives the types needed to say this precisely.
- The condition is needed: `kind (R . S) = composite` accepts `succ . id` but
  not `inc`, where `inc == succ . id`.

## Two points the paper must state

- **Arithmetic inside `not` must have a value, or the whole goal fails.** Its
  goals are placed outside the `not`. So `not (leq 1 (2-3))` answers "no", as
  `2-3` has no value in the natural numbers, while `not bad`, with
  `bad if 1 <= 2-3`, succeeds. The two readings agree when the operation always
  has exactly one value, as `+` and `*` do on known numbers, and can differ for
  `-` and `/`. The author has decided to keep this behaviour.
- **Prioritized resolution** changes which goal is selected, so step 2 covers
  it. Its completeness also needs preferred goals to terminate, which the paper
  takes as an assumption about the analysis, not a theorem.

## Outline

| Section | Pages |
|---|---|
| 1. Introduction, with `sibling` and `lupseq` as running examples | 1 |
| 2. The surface language and its elaboration | 1.5 |
| 3. The core language and how it runs | 1 |
| 4. Translation and correctness | 2 |
| 5. Relations as denotations | 1.5 |
| 6. Checking the translation against the implementation | 0.5 |
| 7. Related work; future work | 0.5 |

Long proofs go in an appendix, outside the 8 pages.

## Related work to read first

In full where the paper relies on it, or else the claim is dropped:

- Chen, Kifer and Warren, HiLog: curried terms with first-order semantics. The
  closest to the translation.
- Wadge; Bezem; Charalambidis, Handjopoulos, Rondogiannis and Wadge: extensional
  semantics, for part 4.
- Gallego Arias, Lipton and others: logic programs as relation algebra.
- Seres, Spivey and Hoare, *Algebra of Logic Programming*.
- Lloyd, *Foundations of Logic Programming*: the classical theorems.
- The thesis, chapters 3 and 5.

What looks new so far: a fair rule with "stuck" as an outcome, and definitions
that take any number of further arguments. The reading decides whether to claim it.

## The translation check

- A translation from core clauses to target clauses, kept with the tests and not
  shipped in `src/`, as nothing at run time uses it.
- Each query in `programs/*/*.test` runs on the program and on its translation,
  under `fair` with breadth-first search. The answers, compared up to renaming
  and with repeats counted, and the outcome ("no" or "stuck") must agree.
- Families are cut off at a fixed number of extra arguments. A query that would
  need more must fail the test, not pass unnoticed.
- Queries over a resolution limit are compared on nothing, and the paper reports
  how many. A scratch version agreed on all 85 queries that finished within 1000
  resolutions; 19 did not finish. These include every query of `graph` and three
  of the four of `lup`, which the paper must say.
- Both programs share the parser and the engine, so the check is evidence for
  part 2 only: not for the elaboration, nor for unification.
- Every example in the paper that states an answer is also a test.
- It should add no more than about 20 seconds to the test run.

## Files

`docs/paper/paper.tex`, `docs/paper/references.bib` and a short `README.md` on
how to build it. The PDF is not committed. CI runs the translation check but
does not build the paper.

## Order of work

1. The translation check, test first, in one pull request.
2. Read the related work, and settle what can be claimed.
3. Definitions and theorem statements, for the author to review before any proofs.
4. Proofs, then the remaining sections, in a second pull request.

## Left to the builder

Notation, LaTeX packages, the arity cut-off and resolution limits, and how
proofs are split between text and appendix.

My calls, to correct if wrong: the author line reads "Richard McPhee", with no
affiliation; and any statement about the use of AI tools follows the venue's rules.
