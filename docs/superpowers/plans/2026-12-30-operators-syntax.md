# Operators and Output Syntax Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Add `head = T`, `if`, infix arithmetic and comparisons, `==`, `&&`, `||` and `|`, and rewrite the prelude and programs with them.

**Architecture:** All shorthand is rewritten while parsing. `grammar.lark` gains the forms, a new `sugar.py` turns expressions into plain terms and goals, and the engine only learns to hide generated variables. Each task changes one piece of notation and migrates every source that uses it, so the tree is green after each.

**Tech Stack:** Python 3.12+, Lark (LALR, basic lexer), pytest.

**Spec:** [`docs/superpowers/specs/2026-12-30-operators-syntax-design.md`](../specs/2026-12-30-operators-syntax-design.md)

## Global Constraints

- Lark is the only runtime dependency. Python 3.12 or later.
- Never recurse over terms or proofs; use an explicit stack.
- Every prelude clause means what it does today, and each predicate's clauses keep their order; `div`, with its helper `quot`, is the only addition, and `minus` is renamed `sub`.
- No change to any `.test` answer or its order, or to a count in `tests/test_thesis.py`. Only notation changes in expected answers.
- Existing tests change notation only. A test that pins a rule this design replaces is rewritten to pin the new rule, and the commit message names it.
- `ruff check . && ruff format --check . && mypy && python -m pytest` passes before every commit (first run `pip install -e ".[dev]"`).
- Commit messages end with the session's attribution lines. Push to `claude/nifty-dirac-hj0gde`.

## Review Focus

1. A query whose only new variables come from arithmetic answers `yes`, never `_1 = ...` (Task 6).
2. Arithmetic inside `not (...)` computes before the negation, so the query is not stuck (Task 6).
3. A closure `+` or `*` at the end of a line ends the clause; an infix one continues it (Task 6).
4. Subtraction below zero and division by zero answer `no` and terminate (Task 7).
5. Old source pasted in (`:-`, `&`, `name = body`) gets an error that names the new spelling (Tasks 2-5).

---

### Task 1: Pin what the prelude means today

**Files:**
- Create: `tests/test_prelude_meaning.py`, `tests/data/prelude_meaning.txt`
- Modify: the spec (`Status: awaiting approval` becomes `Status: approved`)

**Interfaces:**
- Produces: `canonical(clause) -> str`: `definition` flag, head and body written as fully bracketed applications `(f a)` using term names only (not `printer.show`, which changes in Task 6), variables renamed `V0, V1...` by first appearance, the constant `minus` written as `sub`. Iterative.
  - `by_predicate(clauses) -> list[str]`: the `canonical` lines, stably sorted by predicate name (again with `minus` as `sub`), so regrouping the prelude does not matter but order within a predicate does.

- [ ] **Step 1: Write the test**

```python
def test_every_clause_means_what_it_did():
    clauses = parse_program(PRELUDE.read_text(encoding="utf-8"))
    kept = by_predicate([c for c in clauses if spine(c.head)[0].name not in ("div", "quot")])
    assert kept == SNAPSHOT.read_text(encoding="utf-8").splitlines()
```

- [ ] **Step 2: Run it** — `python -m pytest tests/test_prelude_meaning.py --no-cov`. Expected: FAIL, no snapshot file.
- [ ] **Step 3: Generate the snapshot** from the unchanged prelude, the output of `by_predicate`, one line each.
- [ ] **Step 4: Run it again.** Expected: PASS. This file is never regenerated.
- [ ] **Step 5: Commit** — `Pin the prelude's clauses before changing its syntax`.

### Task 2: `==` defines

**Files:**
- Modify: `src/logic/grammar.lark`, `parser.py`, `layout.py`, `prelude.log`, `programs/*/*.log`
- Test: `tests/test_parser.py`, `tests/test_layout.py`

**Interfaces:**
- Produces: terminal `DEFINE: "=="`; rule `apply "==" term END -> definition` giving `Clause(head, (body,), definition=True)`. `=` is removed from the grammar until Task 5.

- [ ] **Step 1: Failing tests**

```python
def test_double_equals_defines():
    [clause] = parse_program("f == g . h")
    assert clause.definition


def test_a_bare_name_cannot_take_equals():
    with pytest.raises(ParseError, match="=="):
        parse_program("geq = ~leq")
```

Also a layout test: `"f ==\n  g"` and `"f\n  == g"` are one definition.

- [ ] **Step 2: Run them.** Expected: FAIL.
- [ ] **Step 3: Implement.** `DEFINE` joins `CONNECTIVES`; the error for `=` says to write `==`.
- [ ] **Step 4: Migrate** every definition in the prelude, programs and inline test programs to `==`.
- [ ] **Step 5: All checks pass. Commit** — `Define with ==`.

### Task 3: `&&`, `||` and `|`

**Files:** as Task 2.

**Interfaces:**
- Produces: terminals `AND: "&&"` (-> `cap`), `OR: "||"` (-> `cup`), `SIDE: "|"` (-> `par`); precedence loosest first: `||`, `&&`, `.`, `|`. A lone `&` is an error.

- [ ] **Step 1: Failing tests**

```python
@pytest.mark.parametrize(
    "written, meant",
    [
        ("p (R || S).", "p (cup R S)."),
        ("p (R && S).", "p (cap R S)."),
        ("p (R | S).", "p (par R S)."),
        ("p (A | B . C && D || E).", "p (cup (cap (comp C (par A B)) D) E)."),
    ],
)
def test_combinator_symbols(written, meant):
    assert equal(one(written), one(meant))


def test_a_single_ampersand_suggests_two():
    with pytest.raises(ParseError, match="&&"):
        parse_query("p (R & S).")
```

- [ ] **Step 2: Run them.** Expected: FAIL.
- [ ] **Step 3: Implement**, updating `CONNECTIVES` and `ADVICE`.
- [ ] **Step 4: Migrate** sources: old `||` to `|` **first**, then old `|` to `||`, then `&` to `&&`.
- [ ] **Step 5: All checks pass** (the Task 1 snapshot proves the order of migration). **Commit.**

### Task 4: `if`

**Files:** as Task 2, plus `tests/analysis_support.py`, `tests/test_*.py` inline programs.

**Interfaces:**
- Produces: terminal `IF: "if"`; `apply "if" goals END -> rule`. `head if .` is not allowed: a fact is a bare head. `:-` survives only in the query prefix `# :-`.

- [ ] **Step 1: Failing tests**

```python
def test_if_makes_a_rule():
    [clause] = parse_program("q X if p X, p X")
    assert len(clause.body) == 2


@pytest.mark.parametrize("text", ["q X :- p X", "p a :- ."])
def test_the_old_arrow_suggests_if(text):
    with pytest.raises(ParseError, match="'if'"):
        parse_program(text)


def test_names_that_start_with_if_are_names():
    [clause] = parse_program("iffy a")
    assert clause.body == ()
```

Plus layout: a line ending in `if` requires an indented body; `# :- p a` still parses as a query.

- [ ] **Step 2: Run them.** Expected: FAIL.
- [ ] **Step 3: Implement.** The lexer must still recognise `:-` in a program so the error can name `if`.
- [ ] **Step 4: Migrate** every `:-` rule and fact. `head :- .` becomes `head`.
- [ ] **Step 5: All checks pass. Commit.**

### Task 5: `head = T`, equations and comparisons

**Files:**
- Create: `src/logic/sugar.py`, `tests/test_sugar.py`
- Modify: `grammar.lark`, `parser.py`, `layout.py`

**Interfaces:**
- Produces, in `sugar.py`:
  - `is_data(term) -> bool`: a `Var`, a `Const`, or `cons _ _`, `pair _ _`, `s _`.
  - `equation(left, right) -> Term`: `App(left, right)`, or `id left right` when `is_data(left)`.
  - `comparison(left, operator: str, right) -> Term` with `<`, `<=`, `>=`, `>` -> `lt`, `leq`, `geq`, `gt`.
- Grammar: rules `output_fact`, `output_rule`, `equation`, `comparison` and `goals: (goal ("," goal)*)?` as in the spec; terminal `COMPARE: "<=" | ">=" | "<" | ">"`.

- [ ] **Step 1: Failing tests**

```python
@pytest.mark.parametrize(
    "written, meant",
    [
        ("p A = B", "p A B"),
        ("p A = B if q A = C, r C = B", "p A B if q A C, r C B"),
        ("p M N if M < N, M <= N, M >= N, M > N", "p M N if lt M N, leq M N, geq M N, gt M N"),
        ("p R A = B if R A = B", "p R A B if R A B"),
    ],
)
def test_shorthand(written, meant):
    assert dumps(written) == dumps(meant)  # canonical() of each clause


@pytest.mark.parametrize(
    "goal, meant",
    [
        ("X = Y", "id X Y"),
        ("2 = X", "id 2 X"),
        ("[1] = X", "id [1] X"),
        ("(A,B) = X", "id (A,B) X"),
        ("nil = X", "id nil X"),
        ("cons (H,T) = L", "cons (H,T) L"),
        ("num X = Y", "num X Y"),
    ],
)
def test_equations(goal, meant):
    assert equal(one(goal), one(meant))


@pytest.mark.parametrize(
    "text",
    [
        "p if length X < 3",  # an application in a comparison
        "p if not (M < N)",  # a comparison is not a term
        "unit = 1",  # bare name
        "(A,B) = C",  # data as a head
        "X = Y",  # variable as a head
    ],
)
def test_rejected(text):
    with pytest.raises(ParseError):
        parse_program(text)
```

- [ ] **Step 2: Run them.** Expected: FAIL.
- [ ] **Step 3: Implement.** `clause()` in `parser.py` appends the output to the head, and rejects a head that is a bare name with an output, or a number, `s` or `pair` application. `EQUAL` and `COMPARE` join `CONNECTIVES`. Replace the `=`-in-a-query advice (it is now a goal).
- [ ] **Step 4: All checks pass. Commit** — `Write outputs after =, and compare with infix symbols`.

### Task 6: Arithmetic

**Files:**
- Modify: `grammar.lark`, `parser.py`, `layout.py` (delete `check_postfix`), `sugar.py`, `engine.py`, `printer.py`
- Test: `tests/test_sugar.py`, `test_parser.py`, `test_layout.py`, `test_engine.py`

**Interfaces:**
- Produces:
  - Terminals `ADD: "+" | "-"`, `MUL: "*" | "/"`, and `STAR`, `PLUS` with the spec's lookaround patterns at priority 3; rules `sum` and `product` -> `arithmetic`.
  - `sugar.arithmetic(left, operator: str, right) -> Term`: `E+k`/`k+E` for a number `k` gives `s^k E`; otherwise a marker `app(Const("$" + operator), left, right)`. `$` keeps it unwritable (`'+'` is a legal constant).
  - `sugar.flatten(term, goals: list, fresh: Iterator[int]) -> Term`: replaces markers, inner first then left to right, with `Var(f"_{n}")`, appending `add|sub|mul|div (A,B) V` to `goals`. Iterative, post-order.
  - `engine.Search` reports only variables whose name does not start with `_`.
  - `printer.show` writes a partly known number as `X+2`, bracketed when nested.
- Placement, per the spec: head argument goals before the body; head output goals after it; a goal's input goals before it and output goals (right of `=`) after it. An arithmetic left side of `=` becomes the goal itself with the right side as output. A marker left as a whole goal or as a head, or a definition that would need a goal, is a `ParseError`. `fresh` starts at 1 for each clause and query.

- [ ] **Step 1: Failing tests**

```python
@pytest.mark.parametrize(
    "written, meant",
    [
        ("add (M+1,N) = K+1 if M+N = K", "add (s M,N) (s K) if add (M,N) K"),
        ("sub (M,N) = K if N+K = M", "sub (M,N) K if add (N,K) M"),
        ("mul (M+1,N) = N+L if M*N = L", "mul (s M,N) K if mul (M,N) L, add (N,L) K"),
        ("double N = N+N", "double N V if add (N,N) V"),
        ("p (A-B) = C if q C", "p V C if sub (A,B) V, q C"),
        ("p A if q (A*2/3)", "p A if mul (A,2) V, div (V,3) W, q W"),
        ("p A if q A = A+A", "p A if q A V, add (A,A) V"),
    ],
)
def test_arithmetic(written, meant): ...  # compare canonical(), renaming generated variables


def test_arithmetic_binds_tighter_than_application():
    assert equal(one("p X+1"), one("p (X+1)"))
    assert equal(one("p 1+X"), one("p (s X)"))


def test_answers_hide_generated_variables():  # Review Focus 1
    assert answers("id X 1, id Y 2, id 3 = X+Y") == [{"X": "1", "Y": "2"}]


def test_arithmetic_runs_before_not():  # Review Focus 2
    assert answers("id X 1, id Y 1, not (id 3 (X+Y))") != []


def test_a_line_ending_in_a_closure_ends_the_clause():  # Review Focus 3
    assert len(parse_program("p == edge+\nq a")) == 2
    assert len(parse_program("p A if q A = A +\n  A")) == 1
```

Also: `p M+ 1` parses as `p (closure M) 1`; `p M +1` as `p (M+1)`; `'+' a b` stays a plain application; `f == g (M+N)` and a bare goal `M+N` are errors; `show` gives `X+2` and `f (X+2)` and both parse back; a 50,000-operand sum parses without `RecursionError`.

- [ ] **Step 2: Run them.** Expected: FAIL.
- [ ] **Step 3: Implement.** Arithmetic operators join `CONNECTIVES`; postfix `STAR`/`PLUS` do not. Update the layout tests that pinned "no infix arithmetic".
- [ ] **Step 4: Rename `minus` to `sub`** in the prelude, programs, `.test` queries and inline test programs.
- [ ] **Step 5: All checks pass** (strict LALR included). **Commit.**

### Task 7: `div`

**Files:** Modify `src/logic/prelude.log`; test `programs/prelude/prelude.test`.

**Interfaces:** Consumes Task 6. Produces `div (M,N) = Q` and its helper `quot`, placed after the `mul` clauses:

```
div (M,N+1) = Q if quot (M,N,N) = Q
quot (0,K,N) = 0
quot (M+1,0,N) = Q+1 if quot (M,N,N) = Q
quot (M+1,K+1,N) = Q if quot (M,K,N) = Q
```

- [ ] **Step 1: Add queries** to `prelude.test`, each with a comment: `div (7,2) = Q` gives `Q = 3`, `no`; `div (6,3) = Q` gives `Q = 2`, `no`; `div (0,3) = Q` gives `Q = 0`, `no`; `div (1,0) = Q` gives `no`; `X = 2-3` gives `no`; `div (M,2) = 1` gives `M = 2`, `M = 3`, under `fair` and again under `%! --strategy prolog`; `div (1,2) = Q` gives `Q = 0`, `no`; `div (40,40) = Q` gives `Q = 1`, `no` under `%! --limit 200`; `div (7,N) = 3` gives `N = 2`, `no`; `div (17,5) = Q` gives `Q = 3`, `no` under `prolog`; `div (20,3) = Q` gives `Q = 6`, `no` under `prioritised`.
- [ ] **Step 2: Run** `python -m pytest tests/test_programs.py --no-cov`. Expected: the `div` cases FAIL.
- [ ] **Step 3: Add the four clauses.**
- [ ] **Step 4: All checks pass.** If a backward query differs, report it rather than editing the expected answer. **Commit.**

### Task 8: New style everywhere

**Files:** `prelude.log`, `programs/*/*.log` and `*.test`, `README.md`, `CLAUDE.md`, the language section of `docs/superpowers/specs/2026-12-29-compositional-logic-design.md`.

- [ ] **Step 1: Rewrite** the prelude and programs with `=`, `0`, `N+1`, comparisons and symbol heads (`(R . S) A = C if ...`, `R+ == R* . R`). Keep each predicate's clause order, `leq 0 = N` first. Group into the three sections `Arithmetic`, `Lists`, `Combinators` as the spec's table says, predicates in the table's order. Rewrite the header comment's conventions.
- [ ] **Step 2: Update `.test` queries and documents** to match. In the header comment and `CLAUDE.md`, give the `=` / `==` rule and the `M+ 1` pitfall.
- [ ] **Step 3: All checks pass**, the Task 1 snapshot and `tests/test_thesis.py` unchanged. `logic programs/lup/lup.log` answers `lupseq [2,1,3] S`.
- [ ] **Step 4: Commit and push**; update the pull request's title and body to cover the implementation.
