# Semantics paper Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** A test that every program means the same as its translation to plain clauses, and a workshop paper that proves it.

**Architecture:** The translation lives with the tests, and runs on the existing engine with a search that applies the paper's delay rule. The paper is written in two passes, with the author's review of the theorem statements between them.

**Tech Stack:** Python 3.12+, pytest; LaTeX (`article`, `amsmath`, `amsthm`, BibTeX).

**Spec:** `docs/superpowers/specs/2026-12-31-semantics-paper-design.md`

## Global Constraints

- No change to `src/`, the prelude or any program.
- The core semantics is defined on its own, not by the translation.
- No claim of novelty, or about another paper, without having read that paper.
- The translation check adds no more than about 20 seconds to the test run.
- Every example in the paper that states an answer is also a test.
- About 8 pages without references; long proofs go in an appendix.
- The PDF is not committed, and CI does not build the paper.
- Before each commit: `ruff check . && ruff format --check . && mypy && python -m pytest`.

## Review Focus

- A definition used with more extra arguments than the cut-off: an error, not a silent "no" (Task 1).
- A goal whose predicate is unbound: "stuck" in both programs, not an endless search (Task 1).
- A definition whose body starts with an argument, as in `twice R == R . R` or `apply R == R` (Task 1).
- Repeated answers: the same number in both programs, so sets are not enough (Task 2).
- A `.test` query added later that is over the limit: a failure asking for a decision, not a quiet pass (Task 2).

---

## Part A: the translation check (first pull request)

### Task 1: The translation

**Files:**
- Create: `tests/translation.py`
- Test: `tests/test_translation.py`

**Interfaces:**
- Consumes: `Database`, `Search` from `logic.engine`; `Clause` from `logic.parser`; terms from `logic.terms`.
- Produces, in `tests/translation.py`:
  - `EXTRA = 4`: the largest number of extra arguments given to a definition.
  - `holds(goal: Term) -> Term`: `holds` applied to the goal; `not G` becomes `not` applied to `holds(G)`, however many `not`s there are. Use a loop, not recursion.
  - `translate(database: Database) -> Database`: every clause headed by `holds`, none with `definition=True`. The first is `holds (not G) if not (holds G)`. A definition gives `EXTRA + 1` clauses.
  - `class TooManyArguments(Exception)`.
  - `class TargetSearch(Search)`: `TargetSearch(source: Database, goals, limit=None)`. Takes the *core* database and goals, translates both, and searches with `strategy="fair", order="breadth"`.

- [ ] **Step 1: Write the failing tests**

```python
def answers(program, query, search):  # -> (list of {name: shown term}, "no" or "stuck")

def test_a_rule_becomes_one_clause():
    [clause] = clauses_of(translate(Database(parse_program("p X if q X, not (r X)"))))
    assert show(clause.head) == "holds (p X)"
    assert [show(g) for g in clause.body] == ["holds (q X)", "not (holds (r X))"]

def test_a_definition_becomes_a_clause_for_each_number_of_extra_arguments():
    found = clauses_of(translate(Database(parse_program("f A == g"))))
    assert len(found) == EXTRA + 1
    assert not any(clause.definition for clause in found)

@pytest.mark.parametrize("program, query, expected", [
    ("twice R == R . R", "twice succ 1 = N", ([{"N": "3"}], "no")),
    ("apply R == R", "apply succ 1 = N", ([{"N": "2"}], "no")),
    ("", "R 1 = 2", ([], "stuck")),
    ("", "neg id X Y", ([], "stuck")),
    ("p a\nq X if not (not (p X))", "q a", ([{}], "no")),
])
def test_both_programs_answer_alike(program, query, expected): ...
    # asserts `expected` for Search(fair, breadth) and for TargetSearch

def test_too_many_extra_arguments_is_an_error():
    # f == g, called with EXTRA + 1 arguments
    with pytest.raises(TooManyArguments): ...
```

- [ ] **Step 2: Run them and see them fail**

Run: `python -m pytest --no-cov tests/test_translation.py`
Expected: FAIL, `No module named 'translation'`

- [ ] **Step 3: Implement `tests/translation.py`**

`TargetSearch` overrides `_choose(goals)`: the leftmost goal that may run, where `not G` waits until ground and `holds(t)` waits while the head of `t` is a variable. It raises `TooManyArguments` when the chosen goal has over `EXTRA` arguments more than the shortest definition of its predicate takes. Name the extra variables so that no source can write them (`$0`, `$1`, ...).

- [ ] **Step 4: Run the tests and see them pass**

Run: `python -m pytest --no-cov tests/test_translation.py`
Expected: PASS

- [ ] **Step 5: Commit** as `Translate programs to clauses over one predicate`

### Task 2: Every program agrees with its translation

**Files:**
- Modify: `tests/test_translation.py`

**Interfaces:**
- Consumes: Task 1; `blocks(path)` and `PROGRAMS` from `test_programs`.
- Produces: `OVER_LIMIT: set[tuple[str, str]]`, of (program, query); the counts quoted in section 6 of the paper.

- [ ] **Step 1: Write the test**

One case for each distinct query in each `programs/*/*.test`. Run the program under `Search(..., "fair", "breadth", limit=1000)`.

- If it finishes, run `TargetSearch(..., limit=300_000)` and assert the same `Counter` of answers and the same outcome. Reaching the target's limit is a failure. Answers are compared after renaming variables in order of appearance.
- If it is over the limit, assert that `(program, query)` is in `OVER_LIMIT`; if it finishes, assert that it is not.

Start with `OVER_LIMIT = set()`.

- [ ] **Step 2: Run it and see 19 failures, all over the limit**

Run: `python -m pytest --no-cov tests/test_translation.py -k programs`
Expected: 85 pass; 19 fail: 3 in `prelude`, 4 in `graph`, 1 in `trees`, 3 in `parser`, 2 in `ruby`, 3 in `sorting`, 3 in `lup`. Any failure of another kind is a finding: stop and report it.

- [ ] **Step 3: List those 19 in `OVER_LIMIT`**, with a comment that they are compared on nothing

- [ ] **Step 4: Check that the test can fail**

Drop the last body goal of every translated rule by hand, see failures, and undo it.

- [ ] **Step 5: Run everything**, and record how long `tests/test_translation.py` takes (about 20 seconds at most)

- [ ] **Step 6: Commit** as `Check every program against its translation`

### Task 3: The paper's examples

**Files:**
- Create: `tests/test_paper.py`

**Interfaces:**
- Consumes: Task 1.
- Produces: the only examples with stated answers that the paper may use. A later task that needs another adds it here first.

- [ ] **Step 1: Write the tests**, each run on the program and on its translation

| Program | Query | Answer | Why |
|---|---|---|---|
| `relations.clp` | `sibling bob = Y` | `Y = cat`, then no | both are children of ann |
| `lup.clp` | `lupseq [2,1] = S` | `S = [2]` and `S = [1]`, then no | the longest ordered subsequences have length 1 |
| `bad if 1 <= 2-3` | `not (leq 1 (2-3))` | no | `2-3` has no value, and that goal is outside the `not` |
| same | `not bad` | yes | `bad` fails |
| `baddiv if 1 <= 1/0` | `not (leq 1 (1/0))` | no | as above, for division |
| same | `not baddiv` | yes | |
| none | `not (leq 3 (1+1))` | yes | `1+1` has one value, so the readings agree |
| `kind (R . S) = composite`, `inc == succ . id` | `kind (succ . id) = K` | `K = composite`, then no | the head matches |
| same | `kind inc = K` | no | `inc` is a name, not a composition |
| same | `inc 1 = N`, `(succ . id) 1 = N` | `N = 2`, then no | the two relations are equal |

Compare answers without regard to order. Use a target limit of 300,000.

- [ ] **Step 2: Run them.** The engine already behaves this way, so they should pass at once. Change one expected answer to see it fail, and undo it. If the `lupseq` row is over the limit, tell the author before replacing it.

- [ ] **Step 3: Commit** as `Test the examples the paper uses`; open the pull request for Part A

---

## Part B: the paper (second pull request)

### Task 4: Related work

**Files:**
- Create: `docs/research/2026-12-31-semantics-related-work.md`, `docs/paper/references.bib`

- [ ] **Step 1: Read each source in the spec's list**, in full where the paper relies on it. For each, record: what it proves, how it treats selection order and unbound predicates, and whether its programs allow our definitions. Mark any that could not be obtained.
- [ ] **Step 2: Answer three questions**, with section or theorem numbers:
  1. Does HiLog's encoding already give the correctness theorem, wholly or in part?
  2. Has a fair rule with floundering been treated for higher-order logic programs?
  3. Which published theorem gives part 4's replacement of equals, and are its conditions met by our definitional programs?
- [ ] **Step 3: State the contributions the paper may claim.** Drop any that the reading does not support.
- [ ] **Step 4: Commit** as `Notes on related work for the semantics paper`

### Task 5: Definitions and theorem statements

**Files:**
- Create: `docs/paper/paper.tex`, `docs/paper/README.md` (how to install LaTeX and build)

- [ ] **Step 1: Write sections 2 to 5 with definitions and statements, and no proofs.** They must include:
  - the elaboration of every surface form, including where arithmetic goals go in heads, outputs and `not`;
  - core resolution: definition steps, the delay rule, "stuck", and `not` decided by its own search;
  - the translation, with its clause for a `not` that arrives through a variable, and the step correspondence for any selection rule that obeys the delay rule;
  - soundness; completeness for a fair rule unless a branch gets stuck; soundness of negation for the completion, by head symbol and number of arguments;
  - the combinator equations in the least model, for any program that uses the prelude;
  - the types and the definitional condition, and replacement of equals, citing the theorem found in Task 4.
- [ ] **Step 2: Check each definition against the code**: `sugar.py` (elaboration), `engine.py` (`_select` and the definition case), `builtin.clp` and `prelude.clp` (combinators). Note the matching file in a LaTeX comment.
- [ ] **Step 3: Try to break each statement** with a small program. Each counterexample found changes the statement and is added to `tests/test_paper.py`.
- [ ] **Step 4: Build**

Run: `cd docs/paper && latexmk -pdf paper.tex`
Expected: no errors, no undefined references. Add build products to `.gitignore`.

- [ ] **Step 5: Commit** as `State the theorems of the semantics paper`, and send the author the PDF

**STOP: the author reviews the statements. Do not start Task 6 without approval.**

### Task 6: Proofs

**Files:**
- Modify: `docs/paper/paper.tex`

- [ ] **Step 1: Elaboration**, by induction on expressions.
- [ ] **Step 2: Step correspondence.** The key lemma: a goal with a bound head and `n` arguments fits only the clause with `n - k` extra arguments of a definition taking `k`, and the unifiers agree up to renaming.
- [ ] **Step 3: Soundness and completeness**, from step 2 and the classical theorems, each cited by number. Show why infinitely many clauses do no harm.
- [ ] **Step 4: Negation**, for finite families by head symbol and number of arguments.
- [ ] **Step 5: Algebra.** One line for each combinator; induction on stages for `R*`.
- [ ] **Step 6: Reread each proof as a referee**, listing every fact used and where it is proved or cited. A gap that cannot be closed weakens the theorem, and the author is told.
- [ ] **Step 7: Build and commit** as `Prove the theorems of the semantics paper`

### Task 7: The rest of the paper

**Files:**
- Modify: `docs/paper/paper.tex`, `README.md` (one line linking to the paper)

- [ ] **Step 1: Write sections 1, 6 and 7 and the abstract.** Section 6 gives the counts from Task 2, including the queries over the limit, and says that a test is not a proof. Section 7 claims only what Task 4 allows, and names tabling as future work.
- [ ] **Step 2: Check** that every answer stated is in `tests/test_paper.py`, every citation is in the notes of Task 4, and the body is about 8 pages.
- [ ] **Step 3: Build, run all four checks, and commit** as `Complete the draft of the semantics paper`
- [ ] **Step 4: Send the author the PDF** and open the pull request for Part B
