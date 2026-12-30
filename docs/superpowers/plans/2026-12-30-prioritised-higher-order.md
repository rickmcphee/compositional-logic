# Prioritised Resolution (Higher-Order and Tuples) Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Prove termination of goals that use combinators and tuples, so `qsort`, `map succ` and `reverse` can be proved.

**Architecture:** Both changes happen where clauses are handed to the analysis. A goal with predicate arguments becomes a first-order *instance* (`conv leq`), and a tuple argument gets its parts added beside it. The analyses of chapter 5 run unchanged on the result.

**Tech Stack:** Python 3.12+, pytest. No new dependencies.

**Spec:** ../specs/2026-12-30-prioritised-resolution-design.md

## Global Constraints

- Programs, the prelude, resolution and resolution counts do not change. Only which goal is preferred changes.
- A false "terminates" is the worst failure. When in doubt, answer "not proved".
- **The analysis and the engine must agree on what a goal is.** A goal the analysis cannot name makes its clause untrusted, and every limit that applies in one applies in the other.
- Never recurse over terms, proofs or the predicate graph.
- Analysis never raises for a limit and never counts as a resolution.
- Coverage floor stays at 95%. Before each commit: `ruff check . && ruff format --check . && mypy && python -m pytest`.

## Review Focus

- A predicate argument unbound at run time, or bound only by an earlier goal: not preferred; the answers or "stuck" are as under `fair` (Task 3).
- A very deep predicate value (`map (~ ~ ~ ... succ)`): no `RecursionError`, query still answered (Task 2).
- Instances that grow (`p R X :- p (R . R) X`): analysis ends promptly, not proved (Task 3).
- A variable passed where the callee expects a tuple, and bound to something that is not one: no false proof (Task 4).
- The same predicate with two different predicate arguments: each proved on its own (Task 3).

## Shared vocabulary

A key stays a tuple whose second item is the number of **data** arguments:

```python
("append", 2)  # no predicate arguments: as now
("map", 2, (("succ", (None, None)), None, None))  # (name, data count, shape)
```

A shape has one entry per argument of the goal: `None` for data, or the predicate value `(name, shape)` given there. The data arguments of an instance are every `None` position in reading order, including those inside predicate values: `filter (leq 5) X Y` has data `5, X, Y`.

Tests ask about goals, not keys:

```python
def callable_(program, goal, prelude=True):  # in tests/analysis_support.py
    database = load_text(program, prelude)
    return database.call_set().is_callable(parse_query(goal)[0])
```

`load_text(program, prelude)` is a `Database` of the prelude's clauses (when asked) followed by `parse_program(program)`.

---

### Task 1: Which arguments are predicates

**Files:**
- Create: `src/logic/analysis/predicates.py`
- Modify: `src/logic/engine.py`
- Test: `tests/test_predicate_arguments.py`, `tests/analysis_support.py`

**Interfaces:**
- Produces: `predicate_positions(database) -> dict[str, frozenset[int]]`; `Database.predicate_positions()`, computed once.

**Decisions:** a least fixed point over all clauses. Position `i` of `name` is a predicate position if the variable at that head position is, in some body goal (looking inside `not`):
- the head of the goal, or
- a whole argument at a predicate position, or the head or such an argument of a predicate value standing at one.

For a definition `f p1..pn = B`, position `i >= n` of `f` is one if position `m + i - n` of `B`'s head is, where `B` already has `m` arguments; only `i < MAX_ARITY`.

- [ ] **Step 1: Write the failing tests**

```python
def test_prelude():
    positions = load([]).predicate_positions()
    assert positions["map"] == {0}
    assert positions["comp"] == {0, 1}
    assert positions["foldr"] == {0}
    assert positions["par"] == {0, 1}
    assert positions.get("append", frozenset()) == frozenset()


def test_passed_on_and_through_a_definition():
    program = "call R X :- map R X Y\nother = call\nwrapped R :- call (neg R) a"
    positions = load_text(program, prelude=True).predicate_positions()
    assert positions["call"] == positions["other"] == positions["wrapped"] == {0}
```

- [ ] **Step 2:** `python -m pytest tests/test_predicate_arguments.py --no-cov` fails: `Database` has no `predicate_positions`.
- [ ] **Step 3:** Implement.
- [ ] **Step 4:** The command passes.
- [ ] **Step 5:** Commit: `Find which arguments are predicates`.

---

### Task 2: Instances

**Files:**
- Modify: `src/logic/analysis/program.py`
- Test: `tests/test_analysis_program.py`

**Interfaces:**
- Consumes: `predicate_positions`.
- Produces: `literal(goal, positions) -> Literal` (`key` None if the goal cannot be named; `args` are the data arguments); `clauses_for(database, key)` and `components(database, key)` accept instance keys; `components` raises `TooMany`; `MAX_SHAPE = 32` (predicate names in one shape), `MAX_INSTANCES = 200`.

**Decisions:**
- A goal cannot be named if its head is a variable, a predicate position holds something whose head is not a constant, or the shape passes `MAX_SHAPE`. Walk with a stack and stop as soon as the limit is passed.
- `clauses_for`: rebuild the predicate values with a fresh variable for each data hole, unify them with the clause head's arguments at the predicate positions (skip the clause if that fails), and apply the result to the head and body. The head's data arguments are the holes' variables and the other head arguments, in shape order. Fresh variables must not clash with the clause's (`Var(name, -2)`).
- `MAX_ARITY` applies to the number of data arguments, as now.

- [ ] **Step 1: Write the failing tests**

```python
def key_of(database, goal):
    return literal(parse_query(goal)[0], database.predicate_positions()).key


def test_instance_clauses_are_first_order():
    database = load([])
    key = key_of(database, "geq A B.")
    assert components(database, key)[-1] == [key]
    ((head, (body,)),) = clauses_for(database, key_of(database, "conv leq A B."))
    assert body.key == ("leq", 2) and body.args == (head[1], head[0])


def test_data_inside_a_predicate_argument():
    database = load([])
    found = literal(parse_query("filter (leq 5) X Y.")[0], database.predicate_positions())
    assert found.key[1] == 3 and len(found.args) == 3


def test_the_same_instance_is_one_node():
    database = load([])
    key = key_of(database, "star succ A B.")
    assert any(key in part for part in components(database, key))


@pytest.mark.parametrize("goal", ["R a.", "map R X Y.", "map (R . succ) X Y."])
def test_an_unknown_predicate_has_no_name(goal):
    assert key_of(load([]), goal) is None


def test_a_deep_predicate_value_has_no_name():
    assert key_of(load([]), f"map ({'~' * 3000}succ) X Y.") is None


def test_growing_instances_are_cut_off():
    database = load_text("p R X :- p (R . R) X", prelude=True)
    components(database, key_of(database, "p succ a."))  # returns
```

- [ ] **Step 2:** `python -m pytest tests/test_analysis_program.py --no-cov` fails.
- [ ] **Step 3:** Implement. Existing tests change only by passing `positions` to `literal`.
- [ ] **Step 4:** The command passes.
- [ ] **Step 5:** Commit: `Specialise higher-order goals into first-order instances`.

---

### Task 3: Prove instances

**Files:**
- Modify: `src/logic/analysis/callset.py`, `src/logic/engine.py`
- Test: `tests/test_higher_order.py`, `tests/analysis_support.py`, `tests/test_termination.py`

**Interfaces:**
- Consumes: `literal`, `components`, `TooMany`.
- Produces: `CallSet.is_callable(goal)` for higher-order goals; `Search.asked` holds instance keys.

**Decisions:**
- `is_callable` names the goal with `literal`; no name means False.
- `TooMany` leaves the root unproved (and recorded, so it is not tried again).
- The rule that a clause with an unnamed goal is untrusted stays.
- `test_higher_order_is_not_proved_yet` is replaced: `map R` with `R` unbound is still not proved.

- [ ] **Step 1: Write the failing tests**

```python
QSORT = (PROGRAMS / "sorting" / "sorting.log").read_text()


@pytest.mark.parametrize(
    "program, goal",
    [
        ("", "geq 3 N."),
        ("", "map succ [1,2] Y."),
        ("", "map succ X [1,2]."),
        ("", "foldr add 0 [1,2,3] N."),
        ("", "filter (leq 2) [1,2,3] Y."),
        (QSORT, "qsort [3,1,2] Y."),
    ],
)
def test_proved(program, goal):
    assert callable_(program, goal)


@pytest.mark.parametrize(
    "program, goal",
    [
        ("", "map R [1] Y."),
        ("", "map succ X Y."),
        ("par a b", "star par a X."),
        ("p R X :- p (R . R) X", "p succ a."),
        ("q succ\np X :- q R, R X, nothing Z", "p a."),
    ],
)
def test_not_proved(program, goal):
    assert not callable_(program, goal)


def test_each_predicate_argument_is_proved_on_its_own():
    program = "spin A B :- spin A B"
    assert callable_(program, "map succ [1] Y.")
    assert not callable_(program, "map spin [1] Y.")
```

In `tests/test_prioritised.py`, extend `test_every_proved_call_finishes` to run each goal of `test_proved` with `limit=20_000`, and check `map R [1] Y` has the same answers and `stuck` under both strategies.

- [ ] **Step 2:** `python -m pytest tests/test_higher_order.py --no-cov` fails on the `test_proved` cases.
- [ ] **Step 3:** Implement.
- [ ] **Step 4:** The command passes, and the agreement and thesis-count tests pass unchanged. **If a `test_proved` case fails, find which goal of which instance stops it and report that; do not loosen the termination test to get it through.** `foldr add` and `filter (leq 2)` rely on reasoning not yet run.
- [ ] **Step 5:** Commit: `Prove higher-order goals through their instances`.

---

### Task 4: The parts of a tuple

**Files:**
- Create: `src/logic/analysis/tuples.py`
- Modify: `src/logic/analysis/program.py`, `callset.py`
- Test: `tests/test_tuples.py`

**Interfaces:**
- Produces: `layout(database, key)`: for each data argument, `None` or a pair of layouts; `expand_terms(layout, args, parts) -> tuple` and `expand_pattern(layout, args) -> Pattern`, both listing each argument followed by its parts.

**Decisions:**
- An argument has parts where **every** clause head of the key has `pair _ _` there (at least one clause), again for the parts themselves.
- The whole argument is kept and the parts are added after it. It is never replaced: a caller may pass a variable that turns out not to be a tuple.
- In a clause, a part of a variable `W` is a fresh variable, the same one wherever `W` is split in that clause. A part of a term that is neither a tuple nor a variable is a fresh variable.
- At run time the parts of a term that is not a tuple are as ground as the term.
- A key splits only if it then has at most `MAX_ARITY` leaves (parts that are not split further); otherwise no argument of it is split.
- The call set claims patterns over leaves; a whole argument is ground exactly when its parts are.

- [ ] **Step 1: Write the failing tests**

```python
@pytest.mark.parametrize(
    "goal",
    ["add (2,N) K.", "add (M,2) K.", "append ([1],Y) Z.", "reverse [1,2,3] Y."],
)
def test_proved_from_part_of_a_tuple(goal):
    assert callable_("", goal)


@pytest.mark.parametrize("goal", ["add (M,N) K.", "add P K.", "reverse X Y."])
def test_still_not_proved(goal):
    assert not callable_("", goal)


def test_a_variable_is_not_assumed_to_be_a_tuple():
    # p (s (s z)) calls itself: W is s z, and q W fails only afterwards.
    program = "q (A,B)\np (s W) :- p (s (s z)), q W"
    assert not callable_(program, "p (s z).", prelude=False)


def test_parts_survive_being_passed_through_a_variable():
    program = "dup N (N,N)\nfirst (z,B)\nfirst (s A,B) :- first (A,B)\nrun N :- dup N P, first P"
    assert callable_(program, "run 3.", prelude=False)
```

Add each proved goal to `test_every_proved_call_finishes`.

- [ ] **Step 2:** `python -m pytest tests/test_tuples.py --no-cov` fails on the proved cases.
- [ ] **Step 3:** Implement; `clauses_for` expands heads and body arguments by the callee's layout.
- [ ] **Step 4:** The command passes, with the same rule as Task 3 for a case that does not.
- [ ] **Step 5:** Commit: `Let the analysis see the parts of a tuple`.

---

### Task 5: Reporting and documentation

**Files:**
- Modify: `src/logic/cli.py`, `README.md`, `programs/prelude/prelude.test`
- Test: `tests/test_cli.py`

**Decisions:**
- `--show-calls` names an instance as written, with `_` for data inside it (`conv leq/2`, `filter (leq _)/3`), and a part of argument 1 as `argument 1.1`. It lists only the outermost known parts.

- [ ] **Step 1: Write the failing tests**

```python
def test_show_calls_names_instances_and_parts():
    out = run_prelude("geq 1 N.\n.\nadd (2,N) K.\n.\n")  # --strategy prioritised --show-calls
    assert "conv leq/2: proved when argument 1 is known, or argument 2" in out
    assert "add/2: proved when argument 1.1 is known, or argument 2" in out
```

- [ ] **Step 2:** `python -m pytest tests/test_cli.py --no-cov` fails.
- [ ] **Step 3:** Implement. Add to `programs/prelude/prelude.test` one described query with `%! --strategy prioritised` that `fair` does not finish within its limit, with answers worked out by hand. Update the README limits (combinators and tuples are now analysed; unbound predicates, predicates held in data and growing instances are not).
- [ ] **Step 4:** All four checks pass. Time `--show-calls` on each program in `programs/`; report any query whose analysis takes over 5 seconds.
- [ ] **Step 5:** Commit: `Report instances and tuple parts`.
