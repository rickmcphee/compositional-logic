# Prioritized Resolution (First-Order) Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** `--strategy prioritized` for first-order programs, backed by the thesis chapter 5 termination analysis.

**Architecture:** A new package `logic.analysis` answers one question, "does predicate `(name, arity)` terminate for this pattern of ground arguments?", analysing one strongly connected component at a time and caching the result. The engine selects the leftmost goal that does, and otherwise takes a fair step.

**Tech Stack:** Python 3.12+, pytest. No new dependencies.

**Spec:** ../specs/2026-12-30-prioritized-resolution-design.md. The thesis sources it names are in the public repository `rickmcphee/compositional-logic-programming` (`src/chap5.tex`, `src/appC.tex`, `programs/chap5/*.ml`); clone it read-only.

## Global Constraints

- Lark is the only runtime dependency. Python 3.12 or later.
- Never recurse over terms, proofs or the predicate graph; use an explicit stack.
- `fair` stays the default strategy.
- A false "terminates" is the worst failure. When in doubt, answer "not proved".
- Analysis never raises for a size cap and never counts as a resolution.
- Unification keeps the occurs check. A negated goal runs only when ground.
- Coverage floor stays at 95%. Before each commit: `ruff check . && ruff format --check . && mypy && python -m pytest`.
- Commit messages end with the attribution lines the session gives.

## Review Focus

- Ctrl-C during an analysis: the next query must give the same results as in a fresh session (Task 5).
- A predicate past a size cap (many arguments, variables or branches): the query is still answered, promptly (Tasks 3 and 5).
- A chain of thousands of predicates: no `RecursionError` (Task 2).
- A query that can only proceed through an unbound predicate or a non-ground `not`: "stuck", never "no" (Task 6).
- One name used at several arities, including a definition: each analysed on its own (Task 2).

## Shared vocabulary

```python
Key = tuple[str, int]  # predicate name and number of arguments
Pattern = tuple[bool, ...]  # True = that argument is ground
```

In tests, `T, F = True, False`, and `db(text) = Database(parse_program(text))`. Put both in `tests/analysis_support.py`, with these programs:

```
APPEND:   append nil Y Y
          append (A:X) Y (A:Z) :- append X Y Z
REVERSE:  APPEND +  reverse nil nil
                    reverse (A:X) Y :- reverse X Z, append Z (A:nil) Y
SUBLIST:  APPEND +  sublist X Y :- append U X V, append V W Y
PERM:     APPEND +  perm nil nil
                    perm (A:X) Y :- perm X W, append U V W, append U (A:V) Y
```

---

### Task 1: Norms and mappings

**Files:**
- Create: `src/logic/analysis/__init__.py`, `src/logic/analysis/norm.py`, `src/logic/analysis/mapping.py`
- Test: `tests/test_mapping.py`, `tests/analysis_support.py`

**Interfaces:**
- Produces, in `norm.py`: frozen dataclass `Norm(constant: int, variables: frozenset[tuple[Var, int]])` with `+`, unary `-`, binary `-`, properties `is_zero`, `is_positive` (constant > 0, no negative coefficient), `is_natural` (constant >= 0, no negative coefficient); `term_size(term) -> Norm`.
- Produces, in `mapping.py`:
  - frozen dataclass `Relation(left: int, right: int, kind: str)`, `kind` `"="` (stored with `left < right`) or `">"`
  - `Mapping(size: int)`, and `Mapping.of(literals: Sequence[Sequence[Term]]) -> Mapping`, one node per argument, numbered in order
  - `.nodes(i) -> range` (the nodes of literal `i`)
  - `.relate(nodes: Sequence[int], relations: Iterable[Relation])`, positions in `relations` indexing into `nodes`
  - `.blacken(nodes, pattern: Pattern)`
  - `.propagate() -> bool` (False: inconsistent)
  - `.pattern(nodes) -> Pattern`, `.relations(nodes) -> frozenset[Relation]` (positions within `nodes`)
  - `.copy() -> Mapping`

**Decisions:**
- Term size: a constant head adds its number of arguments; a variable head adds that variable and its number of arguments; arguments add their own size. This is exact when the variable is later bound.
- The mapping holds, per ordered pair of nodes, one lower bound on `size(u) - size(v)`. `Mapping.of` adds, for every pair whose size difference is zero, positive or negative (constant and coefficients of one sign), the exact difference in both directions. `"="` adds 0 both ways; `">"` adds 1 one way.
- Closure is one Floyd-Warshall pass. A composed bound replaces a stored one only if `new - old` is positive. A positive bound from a node to itself means inconsistent.
- Relations read from closed bounds: `">"` if `size(u) - size(v)` is bounded by a positive norm; `"="` if both directions are bounded by zero.
- A variable is ground if it occurs in a black node. A node is black if all its variables are, or if a black node bounds it by a natural difference. Repeat until nothing changes.

- [ ] **Step 1: Write the failing tests**

```python
def terms(query):  # the arguments of each goal
    return [spine(goal)[1] for goal in parse_query(query)]


def test_term_size():
    ((s, nil, cell),) = terms("p 2 nil (A:X).")
    assert term_size(s) == Norm(2, frozenset())
    assert term_size(nil) == Norm(0, frozenset())
    assert term_size(cell).constant == 2


def test_difference_has_one_direction():
    ((cell, tail),) = terms("p (A:X) X.")
    assert (term_size(cell) - term_size(tail)).is_positive
    assert not (term_size(tail) - term_size(cell)).is_natural


def test_tail_is_smaller_and_becomes_ground():
    m = Mapping.of(terms("p (A:X), q X."))
    m.blacken(m.nodes(0), (T,))
    assert m.propagate()
    assert m.pattern(m.nodes(1)) == (T,)
    assert Relation(0, 1, ">") in m.relations([0, 1])


def test_contradiction_is_inconsistent():
    m = Mapping.of(terms("p (s X), q X."))
    m.relate([1, 0], [Relation(0, 1, ">")])
    assert not m.propagate()


def test_equalities_chain():
    m = Mapping.of(terms("p X Z, q X Z."))
    m.relate(m.nodes(1), [Relation(0, 1, "=")])
    assert m.propagate()
    assert m.relations(m.nodes(0)) == {Relation(0, 1, "=")}


def test_exact_and_relational_bounds_add():
    m = Mapping.of(terms("p (s (s X)) (s Y), q X Y."))
    m.relate(m.nodes(1), [Relation(0, 1, "=")])
    assert m.propagate()
    assert Relation(0, 1, ">") in m.relations(m.nodes(0))
```

- [ ] **Step 2:** `python -m pytest tests/test_mapping.py --no-cov` fails with `ModuleNotFoundError: logic.analysis`.
- [ ] **Step 3:** Implement the interfaces above. `term_size` walks with a stack.
- [ ] **Step 4:** The same command passes.
- [ ] **Step 5:** Commit: `Add term-size norms and size mappings`.

---

### Task 2: Predicates and their components

**Files:**
- Create: `src/logic/analysis/program.py`
- Test: `tests/test_analysis_program.py`

**Interfaces:**
- Consumes: `Database.predicates[name] -> [(Clause, names)]`, `Clause.definition`.
- Produces:
  - frozen dataclass `Literal(key: Key | None, args: tuple, negated: bool)` and `literal(goal) -> Literal`. `key` is None for a variable head. For `not G`, the key and args are those of `G`, with `negated=True`.
  - `clauses_for(database, key) -> list[tuple[tuple, tuple[Literal, ...]]]`: (head arguments, body)
  - `components(database, root: Key) -> list[list[Key]]`: strongly connected components reachable from `root`, dependencies first
  - `MAX_ARITY = 8`

**Decisions:**
- A rule belongs to `(name, k)` if its head has `k` arguments. A definition `f p1..pn = B` belongs to every `k >= n`: its head is `p1..pn, X_{n+1}..X_k` and its body the one literal `B X_{n+1}..X_k`, with variables that cannot clash with the clause's.
- A key with arity above `MAX_ARITY` is not expanded and appears in no component. This bounds definitions that grow their own arity.

- [ ] **Step 1: Write the failing tests**

```python
def test_dependencies_come_first():
    assert components(db(REVERSE), ("reverse", 2)) == [[("append", 3)], [("reverse", 2)]]


def test_mutual_recursion_is_one_component():
    program = "even z\neven (s N) :- odd N\nodd (s N) :- even N"
    (only,) = components(db(program), ("even", 1))
    assert set(only) == {("even", 1), ("odd", 1)}


def test_negated_goal_is_a_dependency():
    program = "p X :- not (q X)\nq a"
    assert components(db(program), ("p", 1)) == [[("q", 1)], [("p", 1)]]


def test_definition_is_expanded_per_arity():
    program = db("f = g\ng a b\ng a b c")
    assert components(program, ("f", 2)) == [[("g", 2)], [("f", 2)]]
    assert components(program, ("f", 3)) == [[("g", 3)], [("f", 3)]]


def test_arity_is_capped():
    found = components(db("loop = loop a"), ("loop", 0))
    assert max(arity for part in found for _, arity in part) == MAX_ARITY


def test_long_chain_does_not_recurse():
    program = "\n".join(f"p{i} X :- p{i + 1} X" for i in range(3000)) + "\np3000 a"
    assert len(components(db(program), ("p0", 1))) == 3001
```

- [ ] **Step 2:** `python -m pytest tests/test_analysis_program.py --no-cov` fails on import.
- [ ] **Step 3:** Implement; Tarjan's algorithm with an explicit stack.
- [ ] **Step 4:** The command passes.
- [ ] **Step 5:** Commit: `Add predicate keys and components for analysis`.

---

### Task 3: Instantiation and constraint analysis

**Files:**
- Create: `src/logic/analysis/instantiation.py`, `src/logic/analysis/constraints.py`
- Test: `tests/test_instantiation.py`, `tests/test_constraints.py`

**Interfaces:**
- Consumes: `clauses_for`, `Mapping`, `Relation`.
- Produces:
  - `success_patterns(clauses: dict[Key, list], known: dict[Key, frozenset[Pattern]]) -> dict[Key, frozenset[Pattern]]` for the keys of `clauses` (one component)
  - `size_constraints(clauses, known: dict[Key, frozenset[frozenset[Relation]]]) -> dict[Key, frozenset[frozenset[Relation]]]`
  - `MAX_CLAUSE_VARIABLES = 16`, `MAX_CONSTRAINTS = 64`

**Decisions:**
- Both are least fixed points over the component (thesis 5.6.2 and 5.6.4).
- A negated literal or a variable-headed literal places no restriction on either. Nor does a literal whose key is missing from `known` and from `clauses` (past the arity cap). A key that is present with an empty set never succeeds.
- A clause with more than `MAX_CLAUSE_VARIABLES` variables gives every pattern of its head.
- A constraint is the set of relations among the head's nodes in a consistent mapping of one clause, with one constraint chosen per body literal. **The empty set is a constraint and is kept** (the thesis definition; `constraint_analysis.ml` wrongly drops it). A predicate with more than `MAX_CONSTRAINTS`, or a clause with more than that many combinations, gets exactly `{frozenset()}`.

- [ ] **Step 1: Write the failing tests** (a helper runs the functions over `components` in order)

```python
def test_append_success_patterns():  # thesis, section 5.6.2
    assert patterns(APPEND, ("append", 3)) == {(T, T, T), (T, F, F), (F, T, F), (F, F, F)}


def test_reverse_success_patterns():
    assert patterns(REVERSE, ("reverse", 2)) == {(T, T), (F, F)}


def test_variable_headed_goal_allows_anything():
    assert patterns("call R X :- R X", ("call", 2)) == {(T, T), (T, F), (F, T), (F, F)}


def test_many_variables_give_every_pattern():
    many = " ".join(f"V{i}" for i in range(17))
    assert patterns(f"wide X :- eq (f {many})\neq A", ("wide", 1)) == {(T,), (F,)}


def test_append_constraints():  # thesis, section 5.6.4
    assert constraints(APPEND, ("append", 3)) == {
        frozenset({Relation(1, 2, "=")}),
        frozenset({Relation(2, 1, ">")}),
    }


def test_clause_relating_nothing_is_kept():
    program = "q X X\nq X Y :- r X Y\nr A B"
    assert constraints(program, ("q", 2)) == {frozenset({Relation(0, 1, "=")}), frozenset()}
```

- [ ] **Step 2:** `python -m pytest tests/test_instantiation.py tests/test_constraints.py --no-cov` fails on import.
- [ ] **Step 3:** Implement both as iterate-until-unchanged loops.
- [ ] **Step 4:** The command passes.
- [ ] **Step 5:** Commit: `Add instantiation and constraint analysis`.

---

### Task 4: The termination test

**Files:**
- Create: `src/logic/analysis/termination.py`
- Test: `tests/test_termination.py`

**Interfaces:**
- Consumes: everything above.
- Produces:
  - dataclass `Facts(clauses: dict[Key, list], patterns: dict, constraints: dict, proven: dict[Key, set[Pattern]], component: frozenset[Key])`, the first three covering the component and all it depends on
  - `terminates(key: Key, pattern: Pattern, facts: Facts) -> bool`
  - `MAX_PAIRS = 2000`, `MAX_STEPS = 1000`, `MAX_NODES = 32`

**Decisions** (thesis 5.6.5; `termination_test.ml`, `select_subgoal.ml`, `compose_all_qms.ml`):
- Selecting a body literal, among those not yet taken: the leftmost whose `(key, pattern)` is in `proven`; otherwise the leftmost whose key is in `component`; otherwise the clause is floundered and the test fails. A negated literal is selectable only if all its arguments are black, and a variable-headed one never.
- The key under test is **not** added to `proven` (figure 5.1 read literally would accept `p X :- p X`).
- After a selected literal, branch over every constraint of its key and every success pattern at least as ground as it is now; drop inconsistent mappings. A negated literal adds neither, and has one branch.
- A literal selected only because it is in `component` yields a query-mapping pair, made before its own constraint is added. A new range query is expanded with the clauses of its predicate.
- A query is (key, pattern, relations). A pair is a query plus a summary: the range key, and the pattern and relations over domain and range together. A `">"` whose larger node is white is dropped. **Pairs are equal only if all of this is equal**, including relations between domain and range.
- Close the set of pairs under composition (range query of one equals query of the other).
- **Every** pair whose range query equals its own query, generated or composed, must have a forward positive cycle: adding `size(range_i) >= size(domain_i)` for every `i` makes the mapping inconsistent. Otherwise the test fails. (`check_variant.ml` checks only composed pairs.)
- Passing `MAX_PAIRS` pairs or `MAX_STEPS` mappings, or meeting a clause with more than `MAX_NODES` argument nodes, fails the test. The last two bound the cost of closure, which grows with the cube of the nodes.

- [ ] **Step 1: Write the failing tests** (`proven(text, key)` returns the set of patterns that terminate, through a helper that analyses components in order and repeats within a component until nothing is added)

```python
ALL2 = {(a, b) for a in (T, F) for b in (T, F)}


def test_append():
    assert proven(APPEND, ("append", 3)) == {p for p in product((T, F), repeat=3) if p[0] or p[2]}


def test_reverse_is_proved_forwards_only():  # thesis, section 6.1
    assert proven(REVERSE, ("reverse", 2)) == {(T, F), (T, T)}


def test_sublist():  # thesis, section 5.6.6
    assert proven(SUBLIST, ("sublist", 2)) == {(F, T), (T, T)}


def test_perm():  # thesis, section 6.3
    assert proven(PERM, ("perm", 2)) == {(T, F), (T, T)}


def test_mutual_recursion():
    program = "even z\neven (s N) :- odd N\nodd (s N) :- even N"
    assert proven(program, ("even", 1)) == {(T,)}


@pytest.mark.parametrize(
    "program",
    [
        "p X :- p X",
        "p z\np X :- p (s X)",
        "p X :- q X\nq X :- p X",
        "p X :- not (p X)",
        "p X :- not (e Y)\ne a",
    ],
)
def test_loops_and_floundering_are_not_proved(program):
    assert proven(program, ("p", 1)) == set()


def test_left_recursion_is_not_proved():
    program = "edge a b\npath X Y :- path X Z, edge Z Y\npath X Y :- edge X Y"
    assert proven(program, ("path", 2)) == set()
    assert proven(program, ("edge", 2)) == ALL2


def test_recursion_through_negation_can_descend():
    assert proven("p z\np (s X) :- not (p X)", ("p", 1)) == {(T,)}


def test_higher_order_is_not_proved_yet():
    program = "map R nil nil\nmap R (A:X) (B:Y) :- R A B, map R X Y"
    assert proven(program, ("map", 3)) == set()


def test_undefined_predicate_terminates():
    assert proven("p X :- nothing X", ("p", 1)) == {(T,), (F,)}
```

- [ ] **Step 2:** `python -m pytest tests/test_termination.py --no-cov` fails on import.
- [ ] **Step 3:** Implement with a pending stack of (mapping, query, taken literals), as `termination_test.ml` does.
- [ ] **Step 4:** The command passes. If an expected set differs, work the case by hand before changing either side.
- [ ] **Step 5:** Commit: `Add the termination test`.

---

### Task 5: The call set

**Files:**
- Create: `src/logic/analysis/callset.py`; export `CallSet` from `__init__.py`
- Test: `tests/test_callset.py`

**Interfaces:**
- Produces: `CallSet(database)` with `terminates(key: Key, pattern: Pattern) -> bool` and `is_callable(goal) -> bool`; `MAX_PATTERN_ARITY = MAX_ARITY`.

**Decisions:**
- Components are analysed dependencies first, each once. Within one, try every pattern of every key, fewest ground arguments first; a pattern at least as ground as a proven one is added without a test; repeat until a pass adds nothing.
- A component's results are stored only once it is complete, so an interrupted analysis leaves no partial entry.
- `is_callable`: false for a variable head; for `not G`, `G` is ground and callable; otherwise `terminates(key, tuple(a.ground for a in args))`. Arity above `MAX_ARITY` is false.

- [ ] **Step 1: Write the failing tests**

```python
def test_goals():
    calls = CallSet(db(APPEND))
    append, open_, negated = parse_query("append X Y [1], append X Y Z, not (append X Y [1]).")
    assert calls.is_callable(append)
    assert not calls.is_callable(open_)
    assert not calls.is_callable(negated)


def test_interrupted_analysis_leaves_nothing_behind(monkeypatch):
    calls = CallSet(db(REVERSE))
    real = callset.terminates

    def interrupt(*args):
        monkeypatch.setattr(callset, "terminates", real)
        raise KeyboardInterrupt

    monkeypatch.setattr(callset, "terminates", interrupt)
    with pytest.raises(KeyboardInterrupt):
        calls.terminates(("reverse", 2), (T, F))
    assert calls.terminates(("reverse", 2), (T, F))
    assert not calls.terminates(("reverse", 2), (F, T))


def test_past_the_caps_is_not_proved():
    args = " ".join("a" for _ in range(9))
    assert not CallSet(db(f"wide {args}")).terminates(("wide", 9), (T,) * 9)


def test_many_branches_give_up():
    body = ", ".join("append A B C" for _ in range(9))
    program = APPEND + f"\nmany (s N) :- {body}, many N"
    CallSet(db(program)).terminates(("many", 1), (T,))  # returns; the caps bound it
```

- [ ] **Step 2:** `python -m pytest tests/test_callset.py --no-cov` fails on import.
- [ ] **Step 3:** Implement. A component that depends on a key past the cap treats that literal as never selectable and as allowing any pattern.
- [ ] **Step 4:** The command passes, each test in under a few seconds.
- [ ] **Step 5:** Commit: `Build the call set on demand`.

---

### Task 6: Prioritized resolution

**Files:**
- Modify: `src/logic/engine.py`, `src/logic/cli.py` (the `--strategy` choices)
- Test: `tests/test_prioritized.py`, `tests/test_cli.py`

**Interfaces:**
- Consumes: `CallSet`.
- Produces: `Search(..., strategy="prioritized")`; `Search.fair_steps: int`, the resolutions made under rule 2; `Database.call_set() -> CallSet`, created once per database.

**Decisions:**
- Rule 1: the leftmost goal with `is_callable`; its body goes in front. Rule 2: the existing `_select`; the body goes behind, and each resolution adds to `fair_steps`. A node remembers which rule chose its goal, so later clauses follow the same one.
- A callable `not` is selected like any goal and proved by the existing sub-search.

- [ ] **Step 1: Write the failing tests**

```python
def run(program, query, strategy="prioritized", limit=200_000):
    search = Search(db(program), parse_query(query), strategy=strategy, limit=limit)
    return list(search), search


def lst(n):
    return ":".join("abcdefghijklmno"[:n]) + ":nil"


@pytest.mark.parametrize(
    "program, query, sizes, counts",
    [  # gnuplot/misc.log/*/priority-*.dat
        (REVERSE, "reverse ({}) Y.", (5, 10, 15), (42, 132, 272)),
        (REVERSE, "reverse X ({}).", (5, 10, 15), (54, 154, 304)),
        (PERM, "perm ({}) Y.", (2, 3, 4), (20, 58, 228)),
        (PERM, "perm X ({}).", (2, 3, 4), (38, 136, 576)),
    ],
)
def test_thesis_counts(program, query, sizes, counts):
    assert tuple(run(program, query.format(lst(n)))[1].resolutions for n in sizes) == counts


@pytest.mark.parametrize(
    "program, query",
    [
        (APPEND, "append (1:nil) Y Z."),
        (APPEND, "append X Y [1,2,3]."),
        (REVERSE, "reverse [1,2,3] Y."),
        (SUBLIST, "sublist X [1,2,3]."),
        (PERM, "perm [1,2,3] Y."),
    ],
)
def test_proved_goals_take_no_fair_step(program, query):
    _, search = run(program, query)
    assert search.fair_steps == 0


@pytest.mark.parametrize("query", ["X a.", "not (p X)."])
def test_stuck_is_not_no(query):
    answers, search = run("p a", query)
    assert answers == [] and search.stuck


def test_loop_beside_a_failure_still_finishes():
    answers, _ = run("loop X :- loop X\nfail a", "loop X, fail b.")
    assert answers == []
```

In `tests/test_cli.py`, following its existing pattern: `--strategy prioritized` with an `append` program and query prints the first answer.

Also in `tests/test_prioritized.py`, agreement with `fair`: for every query of every `programs/*/*.test` without a `%!` line (reuse `test_programs.cases`), collect all answers under `fair` with `limit=20_000`; skip if it gives up; then `prioritized` with `limit=200_000` must finish with the same sorted answers (variables renamed in order of appearance) and the same `stuck`.

- [ ] **Step 2:** `python -m pytest tests/test_prioritized.py tests/test_cli.py --no-cov` fails with `unknown strategy or order: prioritized`.
- [ ] **Step 3:** Implement the changes. Also run `python -m pytest` so `tests/test_thesis.py` shows the other strategies unchanged.
- [ ] **Step 4:** The command passes. **If a thesis count differs, stop and report both numbers and the reason; do not edit the expected value.** A disagreement in the agreement test is a safety bug: fix the analysis.
- [ ] **Step 5:** Commit: `Add prioritized fair resolution`.

---

### Task 7: Documentation

**Files:**
- Modify: `README.md`, `CLAUDE.md`, one `programs/*/*.test`

- [ ] **Step 1:** Add to `programs/sorting/sorting.test` (or the program where it fits) one described query run with `%! --strategy prioritized` that `fair` cannot finish within its limit. Verify the expected answers by hand.
- [ ] **Step 2:** README: add `prioritized` to the `--strategy` row, a short paragraph on what it does and that it proves only first-order predicates so far, and update the Status table (stage 3 first order done; tabling not started).
- [ ] **Step 3:** CLAUDE.md: add `src/logic/analysis/` to Layout, and the invariant "A predicate is callable only if the analysis proves it terminates; when in doubt it is not."
- [ ] **Step 4:** `ruff check . && ruff format --check . && mypy && python -m pytest` all pass.
- [ ] **Step 5:** Commit: `Document prioritized resolution`.
