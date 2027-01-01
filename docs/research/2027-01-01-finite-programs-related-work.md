# Related work on finite programs

Research notes, 1 January 2027, for the
[tabling design](../superpowers/specs/2026-12-31-tabling-design.md). They settle
what may be claimed about the analysis in `src/logic/analysis/finiteness.py`.

## Summary

- **The growth condition is not new.** "No cycle makes an argument deeper" is,
  in essence, the *argument-restricted* condition of Lierler and Lifschitz
  (2009), applied to the magic-set rewriting of the goal. That pairing is also
  published (Calautti and others, 2014, §6).
- **Using such conditions for tabling was proposed in 2014**, by Riguzzi and
  Swift, §6. Choosing tables automatically was proposed in 2001 by Verbaeten, De
  Schreye and Sagonas. XSB's `auto_table` does it, by other means.
- **What no source read here does** is the combination: choose the order of goals,
  call on a separate termination proof, work on the instances of higher-order
  relations, and decide from that, goal by goal, when to table.
- **Stronger conditions exist.** Some would accept goals ours refuses.

So the paper should present the analysis as a known condition put to a new use,
and cite these sources. It should not call the condition new.

## The condition, side by side

An *argument ranking* gives each argument `p[i]` a number. For each rule, each
variable `X` in argument `p[i]` of the head needs a body atom with `X` in some
argument `q[j]`, such that

    rank(p[i]) - rank(q[j]) >= (depth of X in p[i]) - (depth of X in q[j])

A program is argument-restricted if each variable of a rule occurs in its positive
body, and all its arguments can be ranked. The paper decides this in polynomial
time (§4), and notes that the condition is one of *difference logic*.

Ours draws an edge from `q[j]` to `p[i]` with the right-hand side as its weight,
and refuses a cycle with a positive total. Within one component, if there is no
such cycle, the heaviest path to each argument is a ranking. If there is one,
those edges allow no ranking.

"Body atom" must be read after the magic-set rewriting, which adds a predicate for
the calls of each goal. The order that we record for each clause is what that
literature calls a *sideways information passing strategy*.

### Checked by running both

I built the magic-set program for goals our analysis accepts, following the order
it recorded, and ran the decision method of their §4 on each. My version of it
gives the stated result on their programs (1) to (4) and Example 5.

| Goals | Result |
|---|---|
| 7,813 accepted goals of 2,874 random programs | all argument-restricted |
| 451 more accepted goals | not compared: they rest on our termination proof |

The random programs are those of `tests/plans.py`. The script was a throwaway.

### Where they differ

- **Goals known to end.** We accept a goal that uses `length`, because the
  termination analysis proves that `length` ends. Its magic-set program is not
  argument-restricted. Later classes do cover `length`.
- **Helpers used twice.** We treat each use of a relation from a lower component
  separately. Argument ranking gives it one rank for all its uses. So

      e a (f a)
      e b a
      id X Y if same X Y
      same X X
      p X Y if e X Y
      p X Y if p X Z, id (f Z) (f Y)
      p X Y if p X Z, id Z Y

  is accepted for `p a Y`, and is not argument-restricted. It is once `id` is
  copied for the second use, so this is a matter of precision only.
- **Choice of source.** If a variable occurs in several earlier goals, we follow
  the first. Argument ranking may use any. So for the same order theirs can
  accept more.
- **Unbounded symbols.** Theirs assumes each symbol has a fixed number of
  arguments. Curried terms do not, so we count a term that applies a variable as
  growing without limit.

## What each source gives

| Source | What it gives | Bearing on us |
|---|---|---|
| Lierler and Lifschitz 2009 | Argument-restricted programs: decidable (Thm 1), finitely ground (Thm 2), and including all finite domain and λ-restricted programs (Thms 3, 4). About whole programs, not queries | Our condition |
| Calautti, Greco, Spezzano, Trubitsyna 2014 | Γ-acyclic and safe programs, both larger and decided in polynomial time. §6 applies them to queries with known arguments, by magic sets | Our use of the condition. `length` and `reverse` are safe (Ex. 14, 15) |
| Greco, Molinaro, Trubitsyna 2013 | *Bounded* programs, which strictly include argument-restricted and Γ-acyclic ones (Thm 3). One argument may grow while another shrinks | Covers `append` by magic sets (Ex. 9) |
| Calautti, Greco, Molinaro, Trubitsyna 2016 | *Rule-bounded* and *cycle-bounded* programs: linear constraints on the size of a whole atom. Not comparable with argument restriction (Thms 3, 7) | Accepts moves that keep a total fixed |
| Alviano, Faber, Leone 2010 | The magic-set program of a *finitely recursive* query is finitely ground. Allows stratified negation | The general form of the same idea. Recognising such queries is not addressed by our condition |
| Baselice and Bonatti 2010 | FP2: a decidable class based on term size, with top-down evaluation and loop checks | Sizes, where we use depth |
| Riguzzi and Swift 2014 | Tabling with *subgoal abstraction* ends, and is correct, exactly for the strongly bounded term-size programs, which strictly include the normal finitely ground ones | Says argument restriction and its relatives "can be used for analysis of tabling systems" |
| Verbaeten, De Schreye, Sagonas 2001 | LG-termination. Conditions for tabled programs that are well-moded and simply moded, under left-to-right selection | The property we prove. Names choosing tables automatically as future work |
| Vidal 2007 | Quasi-termination (finitely many calls) from size-change graphs, for any selection rule | Each argument may not grow, as here. Answers are not bounded, and its use is partial evaluation |
| XSB's `auto_table` | Tables enough predicates to break every loop in the call graph. Ends for programs without data structures; no promise otherwise. Not for programs with `call` | The nearest tool. Ours covers data structures and higher-order relations, and tables only what is proved finite |

## What the paper may claim

**Not ours, to be cited:**

- the condition on depth, and that it bounds calls and answers;
- applying it to a goal by following how known arguments pass through a clause;
- leaving known arguments aside to get a goal whose table is finite, which is
  close to subgoal abstraction. There deep subterms are replaced by variables;
  here whole arguments are;
- that tabling under such a condition ends.

**Not found in any source read here**, so it may be claimed in those words:

- a run-time rule that uses the analysis per goal, with a fair step for the rest,
  so that a goal not proved finite is still searched completely;
- choosing the order of goals so that the proof goes through, and filling the table
  in that order;
- mixing it with a separate proof that a goal ends;
- doing this for instances of higher-order relations in a curried language;
- running a last goal inside the table that calls it. This one needs its own
  search first, since tail calls in tabling have a literature not read here.

## Improvements this suggests

1. **Follow the best source, not the first.** A small change that brings us level
   with argument ranking for a given order.
2. **Linear sizes.** `step* (2,3) = P`, which moves units between two numbers, is
   refused though finite. Rule-bounded programs handle a fixed total. Their
   condition compares a call with the one before it, so `step` would first have to
   be unfolded into the closure.
3. **Let one argument's growth be paid for by another's shrinking**, as bounded
   programs do. We get much of this already from the termination proof.

None is needed for correctness. I would wait for a program that needs one.

## Limits of this reading

- Lierler and Lifschitz 2009 was read in full, from a copy the user supplied. It
  states its theorems without proofs.
- **XSB's manual was not read**, as it refused automated access. The entry rests
  on search results that quote it. Check it before citing it.
- The others were read in part: definitions, main theorems and related work.
  Their proofs were not checked.
- Known only through other sources: Calimeri and others 2008 (finitely ground
  programs), Plümer 1990 and Holst 1991 (early conditions for finitely many calls),
  and work on the database *chase*, which uses similar graphs.
- "Not found" means not in these sources or in about a dozen web searches.

## Sources

- Y. Lierler and V. Lifschitz. One More Decidable Class of Finitely Ground
  Programs. ICLP 2009. [doi](https://doi.org/10.1007/978-3-642-02846-5_40)
- M. Calautti, S. Greco, F. Spezzano and I. Trubitsyna. Checking Termination of
  Bottom-Up Evaluation of Logic Programs with Function Symbols. TPLP 15(6), 2015.
  Read as [arXiv:1407.2106](https://arxiv.org/abs/1407.2106), of 2014.
- S. Greco, C. Molinaro and I. Trubitsyna. Bounded Programs: A New Decidable Class
  of Logic Programs with Function Symbols.
  [IJCAI 2013](https://www.ijcai.org/Proceedings/13/Papers/142.pdf)
- M. Calautti, S. Greco, C. Molinaro and I. Trubitsyna. Using Linear Constraints
  for Logic Program Termination Analysis. TPLP 16(3), 2016.
  [arXiv:1512.04097](https://arxiv.org/abs/1512.04097)
- M. Alviano, W. Faber and N. Leone. Disjunctive ASP with Functions: Decidable
  Queries and Effective Computation. TPLP 10(4-6), 2010.
  [arXiv:1007.4028](https://arxiv.org/abs/1007.4028)
- S. Baselice and P. Bonatti. A Decidable Subclass of Finitary Programs. TPLP,
  2010. [arXiv:1007.3663](https://arxiv.org/abs/1007.3663)
- F. Riguzzi and T. Swift. Terminating Evaluation of Logic Programs with Finite
  Three-Valued Models. ACM TOCL, 2014. [doi](https://doi.org/10.1145/2629337)
- S. Verbaeten, D. De Schreye and K. Sagonas. Termination Proofs for Logic Programs
  with Tabling. ACM TOCL, 2001.
  [arXiv:cs/0003045](https://arxiv.org/abs/cs/0003045)
- G. Vidal. Quasi-Terminating Logic Programs for Ensuring the Termination of
  Partial Evaluation. PEPM 2007.
- The XSB manual, on
  [`auto_table`](https://www3.cs.stonybrook.edu/~sbprolog/manual1/node31.html)
