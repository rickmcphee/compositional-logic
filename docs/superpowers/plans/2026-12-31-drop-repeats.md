# Dropping Repeats Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** A search never explores the same query twice, so queries over cycles finish. `--all-proofs` keeps the old behaviour.

**Architecture:** A new module turns a query into a key that is the same for any renaming of its variables. Each search, and each search inside a `not`, keeps the keys it has met and skips a query whose key is there. Nothing else in the engine changes.

**Tech Stack:** Python 3.12+, pytest, LaTeX for the paper's note.

**Spec:** `docs/superpowers/specs/2026-12-31-tabling-design.md`, part 1

## Global Constraints

- Lark is the only runtime dependency allowed. Python 3.12 or later.
- Never recurse over terms or proofs; use an explicit stack.
- Resolutions are counted per clause tried. `tests/test_thesis.py` keeps its pinned counts, run with `all_proofs=True`.
- The record compares whole queries, never only their hashes.
- Its cost must not grow with the size of ground data carried along.
- It applies to every strategy and both search orders.
- `--all-proofs` gives the old behaviour exactly.
- Never weaken a test, the coverage floor or a check to get CI green.
- Before each commit: `ruff check . && ruff format --check . && mypy && python -m pytest`.

## Review Focus

- `p X Y` and `p X X`, or `X = 1` and `Y = 1` for different variables: different queries, both explored (Task 1).
- Two ground terms built separately but equal: the same query (Task 1).
- A `not` inside a search that has already met the same goal: decided afresh, not dropped (Task 2).
- A repeated query that is stuck: still reported as "stuck", not "no" (Task 2).
- `p if not p`: still never finishes, and never gives an answer (Task 2).

---

### Task 1: A key for each query

**Files:**
- Create: `src/logic/repeats.py`
- Test: `tests/test_repeats.py`

**Interfaces:**
- Consumes: `Const`, `Var`, `App` from `logic.terms`.
- Produces: `class Keys` with `key(self, terms) -> tuple`. Two sequences of the same number of terms get equal keys from one `Keys` exactly when one is a renaming of the other.

- [ ] **Step 1: Write the failing tests** in `tests/test_repeats.py`

```python
def key(keys, text):
    return keys.key(parse_query(text))


@pytest.mark.parametrize(
    "one, other, same",
    [
        ("p X Y", "p A B", True),
        ("p X Y", "p X X", False),
        ("p X Y", "p Y X", True),
        ("p X, q X", "p X, q Y", False),
        ("p [1,2]", "p [1,2]", True),  # parsed twice, so different objects
        ("p [1,2]", "p [1,3]", False),
        ("p (f X) a", "p f (X a)", False),
        ("p X, q a", "q a, p X", False),  # the order of goals counts
    ],
)
def test_keys_are_equal_up_to_renaming(one, other, same):
    keys = Keys()
    assert (key(keys, one) == key(keys, other)) is same


def test_a_key_does_not_grow_with_ground_data():
    keys = Keys()
    short, long = (key(keys, f"p X {lst(n)}") for n in (1, 5000))
    assert len(short) == len(long)


def test_deep_terms_do_not_recurse():
    keys = Keys()
    ground, partial = lst(50_000), lst(50_000).replace("nil", "X")
    assert key(keys, f"p {ground}") == key(keys, f"p {ground}")
    assert key(keys, f"p {partial}") == key(keys, f"p {partial}")
```

`lst(n)` gives `(a:a:...:nil)` with `n` elements. If the parser is slow at
50,000 elements, build the terms with `app` instead and keep the size.

- [ ] **Step 2: Run them to see them fail**

Run: `python -m pytest tests/test_repeats.py -q --no-cov`
Expected: FAIL with `No module named 'logic.repeats'`

- [ ] **Step 3: Implement `Keys` in `src/logic/repeats.py`**

Walk each term in prefix order with an explicit stack:

- a constant gives itself;
- a variable gives `-1 - n`, where `n` counts variables in order of first appearance across the whole call;
- a ground application gives a number, the same for equal terms. Keep one table from `(part of fun, part of arg)` to its number, and one from `id(term)` to its number so that a shared tail is not walked again. Hold a reference to every term in the second table, since Python reuses the `id` of a freed object;
- any other application gives a marker string, then its function and argument.

The numbers are never negative, so the four kinds cannot be confused.

- [ ] **Step 4: Run them to see them pass**

Run: `python -m pytest tests/test_repeats.py -q --no-cov`
Expected: PASS

- [ ] **Step 5: Commit** with the message `Add keys that are equal for renamed queries`

### Task 2: The engine drops repeats

**Files:**
- Modify: `src/logic/engine.py` (module docstring, `_Frame`, `Search.__init__`, `Search.__iter__`)
- Modify: `tests/translation.py`, `tests/test_thesis.py`, `tests/test_translation.py`, `tests/test_paper.py`, `tests/test_engine.py`, `tests/test_cli.py`
- Modify: `programs/graph/graph.test`, `programs/graph/graph.clp`
- Test: `tests/test_repeats.py`

**Interfaces:**
- Consumes: `Keys.key` from Task 1.
- Produces: `Search(database, goals, strategy, order, limit, trace, all_proofs=False)`, with `self.all_proofs`. `TargetSearch` always passes `all_proofs=True`. `random_program(rng) -> str` in `tests/test_repeats.py`.

- [ ] **Step 1: Write the failing tests** in `tests/test_repeats.py`

`run(program, query, **options)` returns `(answers, end)`: the answers as
strings in order, and `"no"`, `"stuck"` or `"gave up"`. It loads no prelude and
uses `limit=2000`.

```python
GRAPH = (
    "edge a b\nedge b c\nedge c a\nedge c d\npath X Y if edge X Y\npath X Y if path X Z, edge Z Y\n"
)


@pytest.mark.parametrize("order", ["depth", "breadth"])
@pytest.mark.parametrize("strategy", ["fair", "prioritized"])
@pytest.mark.parametrize(
    "query, answers", [("path a Y", ["a", "b", "c", "d"]), ("path d Y", []), ("path d a", [])]
)
def test_a_cycle_ends(query, answers, strategy, order):
    found, end = run(GRAPH, query, strategy=strategy, order=order)
    assert (sorted(found), end) == ([f"Y = {a}" for a in answers], "no")


def test_an_answer_is_given_once():
    program = "p a\np b\np a"
    assert run(program, "p X") == (["X = a", "X = b"], "no")
    assert run(program, "p X", all_proofs=True) == (["X = a", "X = b", "X = a"], "no")


@pytest.mark.parametrize("strategy", ["fair", "prioritized", "prolog"])
def test_what_only_a_cycle_supports_is_false(strategy):
    assert run("loop if loop", "not loop", strategy=strategy) == (["yes"], "no")
    assert run("loop if loop", "not loop", strategy=strategy, all_proofs=True) == ([], "gave up")


def test_a_not_is_decided_afresh_inside_a_search_that_met_its_goal():
    assert run("p if q\nq if p\nr if p\nr if not q", "r") == (["yes"], "no")


def test_a_repeated_stuck_query_is_still_stuck():
    assert run("p if q X, not (r X)\np if q X, not (r X)\nq X\nr a", "p") == ([], "stuck")


def test_not_through_itself_never_answers():
    assert run("p if not p", "p") == ([], "gave up")


def test_random_programs_keep_their_answers():
    """Where every proof can be found, dropping repeats gives the same set."""


def test_random_programs_agree_with_the_well_founded_model():
    """An answer is true in the model, and a "no" is false in it."""
```

The two random tests use `random.Random(n)` for `n` in a fixed range, chosen so
that each test takes under 10 seconds.

- `random_program` gives 2 to 8 clauses over the predicates `p`, `q`, `r` with
  no arguments, each with 0 to 3 goals, a goal being negated one time in four.
- The first test runs each of the queries `p`, `q` and `r` both ways under
  `fair` and `prioritized`. Where the run with `all_proofs=True` finishes, the
  other must finish with the same set of answers and the same end. Assert that
  at least 500 comparisons were made.
- The second finds the well-founded model by the alternating fixed point,
  written in the test over sets of names. Where the default run finishes, a
  "yes" must be true in the model and a "no" false. Assert that at least 500
  queries were decided, and that some of them did not finish with
  `all_proofs=True`.

- [ ] **Step 2: Run them to see them fail**

Run: `python -m pytest tests/test_repeats.py -q --no-cov`
Expected: FAIL. The tests with `all_proofs` give a `TypeError`, and `test_a_cycle_ends` ends with `gave up`.

- [ ] **Step 3: Implement it in `src/logic/engine.py`**

- `Search.__init__` takes `all_proofs=False` last and stores it.
- `_Frame` gets `self.seen = set()`. Each `not` has its own frame, so its own record.
- `Search.__iter__` makes one `Keys` for the whole search. After taking a node whose `clause` is 0, and before testing whether its goals are empty, skip it if the key of `(*node.goals, *node.answer)` is in `frame.seen`; otherwise add it. Do neither when `all_proofs` is set.
- Every query in one frame has the same number of answer terms, so the key separates goals from answers without a marker. Say so in a comment.
- The module docstring gains a paragraph: repeats are dropped, why that loses no answer and no "stuck", and that `not` then means false in the well-founded model.

- [ ] **Step 4: Run them to see them pass**

Run: `python -m pytest tests/test_repeats.py -q --no-cov`
Expected: PASS

- [ ] **Step 5: Run the whole suite to see which old tests now fail**

Run the test files in parallel.
Expected: exactly the 14 failures in the table. Any other is a bug in Step 3.

| Test | Change | Reason |
|---|---|---|
| `test_thesis.py::test_fair_reverse_resolutions` (3) | `all_proofs=True` | The thesis counts every proof |
| `test_translation.py` (5) | `all_proofs=True` on each source `Search`; `TargetSearch` passes it too | The paper compares how often each answer is found |
| `test_paper.py` (1) | `all_proofs=True` on each `Search` | The paper describes that engine |
| `test_engine.py::test_fair_terminates_where_prolog_loops` | The clause becomes `loop X if loop (s X)` | It needs a goal that never repeats |
| `test_cli.py::test_limit`, `::test_show_calls_after_giving_up` | Task 3 | They need the option |
| `test_programs.py` `path d a` (2) | Step 6 | It now finishes |

- [ ] **Step 6: Update the graph program**

In `graph.test`: drop `--limit 2000` from `path d a` and expect `no`; add
`%= no` after the four answers of `reaches a = Y`; give `path a = Y` all four
answers, `b`, `c`, `a`, `d`, then `no`; add `not (path d a)` with `yes` then
`no`. Rewrite the comments that say answers repeat, or that a query never
finishes, there and in `graph.clp`. Check each answer against the edges: `a`
reaches `b`, `c`, back to `a`, and `d`, and nothing leaves `d`.

- [ ] **Step 7: Run the whole suite**

Expected: PASS, apart from the two in `test_cli.py`

- [ ] **Step 8: Do not commit yet.** Task 3 makes the suite green, and the two are committed together.

### Task 3: The option

**Files:**
- Modify: `src/logic/cli.py` (`main`, `_query`)
- Test: `tests/test_cli.py`

**Interfaces:**
- Consumes: `Search(..., all_proofs=...)` from Task 2.
- Produces: the command-line flag `--all-proofs`.

- [ ] **Step 1: Write the failing tests** in `tests/test_cli.py`

```python
def test_a_cycle_is_no(session):
    _, out = session("loop.\n")
    assert "no\n" in out


def test_all_proofs_follows_a_cycle(session):
    _, out = session("loop.\n", "--all-proofs", "--limit", "100")
    assert "gave up after 100 resolutions" in out
```

`test_limit` is replaced by the second of these. `test_show_calls_after_giving_up`
gains `"--all-proofs"`.

- [ ] **Step 2: Run them to see them fail**

Run: `python -m pytest tests/test_cli.py -q --no-cov`
Expected: FAIL with `unrecognized arguments: --all-proofs`

- [ ] **Step 3: Add the flag** with the help text `give an answer once for each proof, and follow cycles for ever`, and pass it to `Search`.

- [ ] **Step 4: Run the four checks**

Run: `ruff check . && ruff format --check . && mypy && python -m pytest`
Expected: all pass

- [ ] **Step 5: Commit** Tasks 2 and 3 with the message `Never explore the same query twice`

### Task 4: Speed and documents

**Files:**
- Modify: `README.md`, `CLAUDE.md`, `docs/paper/paper.tex`

- [ ] **Step 1: Measure the cost.** Time `length` of 1000, 2000 and 4000 elements with and without `all_proofs`, three runs each, and take the least.
Expected: the ratio between the two does not grow with the length. If it does, find what is walked again before going on. Put the figures in the pull request.

- [ ] **Step 2: README.** Add this row to the table of options:

```
| `--all-proofs` | give an answer once for each proof, as the thesis does |
```

After the paragraph on `prioritized`, say in a few sentences: a search drops a
query it has already explored, so cycles end and each answer is printed once;
`not` then succeeds for what only a cycle supports; and this goes beyond the
thesis. In the status table, `Dropping repeated queries` is done, and tabling
stays "not started", with a link to the design.

- [ ] **Step 3: CLAUDE.md.** Add `src/logic/repeats.py` to the layout, and this invariant:

```
- A search drops a query it has already explored, up to renaming. Each `not` has
  its own record. `--all-proofs` turns this off, and pinned counts from the
  thesis use it.
```

- [ ] **Step 4: The paper.** At the end of the first paragraph of "Testing the translation", add:

```latex
By default the implementation also drops a query that it has already explored, so
that a search round a cycle can end. That gives each answer once, and lets
\code{not} succeed where the search for its goal would go round a cycle for ever,
which Theorem~\ref{thm:negation} does not cover. The results here are for the
option \code{--all-proofs}, which turns this off, and so are the tests.
```

Build it as `docs/paper/README.md` says. Expected: no errors or warnings, and
the dashes of `--all-proofs` print as two dashes, not one long one.

- [ ] **Step 5: Run the four checks, then commit** with the message `Describe dropped repeats`

---

## Done when

- `path d a`, `not (path d a)` and `reaches a = Y` finish under `prioritized` and `fair`.
- The thesis counts are unchanged under `--all-proofs`.
- The four checks pass, and the pull request lists each changed test with its reason.
