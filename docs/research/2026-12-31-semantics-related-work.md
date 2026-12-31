# Related work for the semantics paper

Research notes, 31 December 2026, for the
[paper's design](../superpowers/specs/2026-12-31-semantics-paper-design.md).
They settle what the paper may claim. Keys in brackets are in
[`references.bib`](../paper/references.bib).

## Summary

- **The translation is not new.** It is HiLog's encoding with every application
  taking one argument, and the thesis already matches curried programs step for
  step with Prolog programs that use `call`. The paper must say so.
- **What the reading leaves open** is how programs run: goals that wait, "stuck"
  as an outcome, `==` with any number of further arguments, and `not` reached
  through a variable. No source read here has a theorem about these for
  intensional higher-order programs.
- **Replacing equals by equals is a published theorem** for simply typed,
  definitional, positive programs. The prelude meets its conditions, but only
  after `cons`, `inl` and `inr` are split into a relation and a data constructor.
- **Three gaps** need our own arguments: the target program is infinite, our
  language is untyped, and the classical theorems assume no goal waits.
- **One result to add:** new, unrelated clauses never change an answer. HiLog
  lacks this property, and here it follows from making unbound goals wait.

## What each source gives

"Selection" is the treatment of goal order and of goals with an unbound
predicate. "Definitions" is whether `f a == B`, applied to any number of further
arguments, is allowed.

| Source | Proves | Selection | Definitions |
|---|---|---|---|
| HiLog [chen93] | Encoding into predicate calculus preserves truth (Thm 3.3) and validity (Cor. 3.1); unification (Thm 6.2); resolution sound and complete (Thm 6.3) | None: general resolution, not SLD. `X(a)` ranges over all names | No. Terms have fixed arities, so `t(a,b)` and `t(a)(b)` differ |
| Negation in HiLog [ross94] | Well-founded and stable semantics for HiLog; when they survive adding unrelated rules (Thms 5.3, 5.4) | Declarative. Suggests binding a predicate name before use, "in somewhat similar fashion" to avoiding floundering (Ex. 5.2) | No |
| Thesis [mcphee00] | Curried programs match Prolog with `call`, step for step (Lemma 3.1); if any selection rule gives a finite tree, every fair one does (Lemma 3.3, Cor. 3.1) | Fair rule, positive programs, no waiting. "Floundered" in §3.5.2 means no goal is in the call set | No `==`. Partial application is allowed |
| Bezem [bezem99] | *Good* typed programs are extensional (Thm 6.7) | Leaves out operational soundness and completeness (§3) | Typed, at full arity |
| Two semantics [charalambidis15] | Wadge's and Bezem's semantics agree on ground atoms of definitional programs (Thm 4) | None | Typed, at full arity |
| Extensional HOLP [charalambidis13] | Minimum model (Thm 6.12); SLD sound (Thm 7.26) and complete (Thm 7.38) | Any conjunct may be reduced. An unbound predicate is *enumerated*, by finite relations. No fair rule | Typed, by λ-abstraction |
| Constructive negation [charalambidis14] | Soundness only (Thm 1); completeness left open | Notes that floundering is worse here, as predicates may also be unbound, and avoids it by constructive negation | Typed |
| Negation, extensionally [rondogiannis17; rondogiannis18] | Extensionality holds for all programs in an infinite-valued logic, and for stratified ones in two values; it fails for the well-founded semantics in general | None | Typed |
| Defunctionalisation [pham19] | A typed higher-order Horn problem is solvable exactly when its first-order version is (Thm 2; the converse from Thms 6 and 7) | None | Typed |
| Warren's method [cheng90] | λ-expressions compile correctly to clauses for `apply` | Prolog's order | λ-expressions, not relations |
| Algebra [seres99; seres00jucs; seres01] | Laws of `&` and `\|\|` for depth-first, breadth-first and tree search; fold laws used to derive programs | Mostly search order. [seres00jucs] §5 sketches a fairer `&`, with no theorem | Higher-order parts are Haskell functions, not terms |
| Relational machine [gallego17] | Abstract only: constraint logic programs compile to variable-free relations; sound, and complete for SLD | Not read | Not read |
| Apt [apt90]; Apt and Bol [apt94] | The classical theorems, listed below | Any rule, fair rules, safe rules | First-order, and *finite* programs |

## Three questions

### 1. Does HiLog's encoding already give the correctness theorem?

**For truth, yes. For how programs run, no.**

HiLog encodes `t(t1,...,tn)` as `apply(t,t1,...,tn)`, and an atom `A` as
`call(A)` (§3.3). With one argument to each application that is our `holds` and
binary application. So these are HiLog's, and the paper cites them:

- a rule and its translation are true in corresponding structures (Thm 3.3);
- definite programs have a least model, by the usual fixpoint (§4.1);
- clauses stay clauses, so a Prolog system can run the result (§7).

The thesis adds the match between single steps, for rules (Lemma 3.1).

These are not covered:

- **Definitions.** One `==` becomes infinitely many clauses. HiLog programs are
  finite, and have nothing that applies to any number of further arguments.
- **Waiting and "stuck".** HiLog's completeness is for general resolution.
- **A `not` that arrives through a variable.** HiLog mentions `not` as a symbol
  with a fixed meaning (§2.3). Ross gives `not(X)() :- not X` as an example
  (Ex. 5.3) and a declarative meaning, not a procedure.

### 2. Has a fair rule with floundering been treated for higher-order programs?

**Not in anything read here.** The nearest are:

- the thesis: a fair rule without floundering, and floundering for chosen call
  sets, but no theorem that has both for unbound predicates or negation;
- constructive negation, which states the problem and then avoids it;
- extensional HOLP, which enumerates unbound predicates and so never waits.

This is what we found, not proof that nothing exists. The paper should write "we
know of no", and not "the first".

### 3. Which theorem gives replacement of equals, and do we meet its conditions?

**Theorem 1 of [charalambidis15], due to Wadge, with Definition 13.** Every
definitional program has a minimum model in which the meaning of an application
depends only on the meanings of its parts. So two relations with the same
meaning can replace each other in any typed context. Theorem 4 there says this
model and the least model of the ground clauses hold the same ground atoms.
Theorem 2, from [bezem02], is the same fact stated for terms.

The conditions (their Definition 5, and §2.2) are:

1. every symbol has one simple type over data and truth values;
2. in a clause head, arguments that are relations are distinct variables;
3. a variable found only in the body stands for data;
4. there is no negation.

Bezem's *good* programs are not enough for us: relations passed in a body must
be variables (Def. 6.6), which rules out `ordered == test sorted`.

**Do we meet them?** A type inference, now `tests/definitional.py`, checked conditions 1 to 3 for the
prelude and every program, allowing a relation a different type at each use:

- As written, 28 of the 67 prelude predicates fail condition 1. The cause is
  `cons`, `inl` and `inr`, which are both data constructors and relations, as in
  `cons (H,T) = H:T`.
- With the two uses named apart, all 67 pass, and so does every program except
  `parser`.
- `parser` uses `add X Y` as a tree and `add (M,N)` as a relation. With `add`,
  `sub`, `mul` and `div` split too, it passes.
- The check rejects what it should: `kind (R . S) = composite`, `same R R`, a
  relation variable only in the body, and `F F`.

Condition 4 leaves out `neg`, `filter`, `under`, `minimum` and `beaten`. For
stratified programs an extensional two-valued model exists [rondogiannis17,
Thm 2], but the paper should not claim replacement there.

## Classical theorems to use

Lloyd's book was not available, so the paper should cite these open copies.

| Needed for | Theorem |
|---|---|
| Soundness | Apt, Thm 3.2 |
| Every correct answer is an instance of a computed one | Apt, Thm 3.18 (Clark) |
| Any selection rule finds a refutation | Apt, Thm 3.21 (Hill) |
| Fair rules find every finite failure | Apt, Thms 5.6 and 5.32 (after Lassez and Maher) |
| Soundness of negation as failure for the completion | Apt and Bol, Thm 4.16 |
| Floundering | Apt and Bol, Def. 3.11 |

Our "stuck" is their *blocked* query, one with only non-ground negative goals,
widened to include goals whose predicate is unbound.

## Gaps the proofs must fill

1. **Infinite programs.** Apt, and Apt and Bol, define a program as finite. A
   successful derivation uses finitely many clauses, so soundness and
   completeness carry over. Finite failure needs more: a goal with a bound
   predicate must match finitely many clauses. It does, as its number of
   arguments fixes one clause in each family. A goal that waits matches
   infinitely many, which is another reason to make it wait.
2. **Waiting is not a selection rule.** A selection rule always picks a goal.
   Ours may pick none, so Theorem 3.21 applies only to branches that never get
   stuck. The statement must say what "unless a branch gets stuck" excludes.
3. **Types.** Our least model ranges over all terms, including untyped ones such
   as `top 0 = succ`. Before using the typed theorem we need a lemma: for typed
   programs, typed ground atoms are true in the untyped least model exactly when
   they are true in the typed one. The expected proof replaces each ill-typed
   part of a derivation by one data constant. (Since done: the paper's appendix.)
4. **Overloaded names.** Splitting `cons` into two symbols needs a sentence of
   justification, and the paper must not say that the prelude is typed as written.
   The published types have no polymorphism, so a relation used at two types, as
   `id` is, stands for one copy at each.

## What the paper may claim

Kept:

1. An operational account of a curried relational language with waiting goals and
   "stuck", proved to agree step for step with plain clauses under the same
   delay rule. The encoding is credited to HiLog and the thesis.
2. The treatment of `==` as a family of clauses, one for each number of further
   arguments, and why the finite alternative fails under a fair rule.
3. The treatment of `not` as a value, sound for the completion.
4. The combinators' meanings, and the published replacement theorem applied to
   this prelude, with the split of overloaded names. This is an application, not
   a new theorem.
5. The translation, tested against the implementation.

Proposed addition:

6. **Unrelated clauses change nothing.** Under `fair`, if no symbol of a program
   or query heads any of the added clauses, the answers and the outcome are the
   same. A goal runs only when its predicate is bound, and then to a symbol
   already in the program or query. In HiLog this fails: `p :- X(Y), Y(X)`
   becomes true when `q(r)` and `r(q)` are added [ross94, Ex. 5.1]. Here `p` is
   stuck in both, and so is `tc G X Y` with `G` unbound. A scratch run confirmed
   both examples under all three strategies.

Dropped or reworded:

- "Curried terms become first-order terms" as a contribution: HiLog.
- "A new correctness proof for the translation" without the word operational.
- "First" for anything.
- Replacement of equals for programs with negation.
- The preference of `prioritized` for terminating goals stays an assumption.

## Not obtained

| Source | Status |
|---|---|
| Wadge 1991; Bezem 2001 and 2002 | Not found. Their results are taken from [bezem99] and [charalambidis15], and must be cited that way |
| Gallego Arias, Lipton and Mariño 2017 | Only the abstract; the author's links do not serve the PDF |
| Lloyd 1987 | Not found; replaced by [apt90] and [apt94] |
| Lassez and Maher 1984; Janot 1991 | Not looked for in full; known through Apt and the thesis |
| Seres's thesis, 2001 | Not read. It may go further on higher-order laws than the papers |

HiLog and the *Algebra* paper were read from scans, so check any quotation
against the page. [seres01] is the workshop text of 2001 with the same title as
the LOPSTR 2000 paper [seres00], which was not compared with it.
