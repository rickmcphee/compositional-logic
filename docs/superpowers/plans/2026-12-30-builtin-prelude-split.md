# Builtin and prelude split Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Split the standard prelude into `builtin.clp` (primitive syntax) and `prelude.clp` (single definitions), and add `test`, `dom`, `ran`, `either`, `under` and `segment`.

**Architecture:** The loader reads both files and treats them as one prelude. A pure move comes first; then each change of meaning, with its queries.

**Tech Stack:** Python 3.12+, Lark, pytest. The language of the `.clp` files.

**Spec:** `docs/superpowers/specs/2026-12-30-builtin-prelude-split-design.md`

## Global Constraints

- `prelude.clp` holds only predicates that are a single `==` definition.
- `builtin.clp` uses no name from `prelude.clp`.
- Both files always load together, and `--no-prelude` skips both.
- A query must not lose answers, or stop finishing, unless the spec says so.
- No change to the engine or the termination analysis.
- `tests/data/prelude_meaning.txt` is never regenerated.
- Pinned resolution counts in `tests/test_thesis.py` do not change.
- Before each commit: `ruff check . && ruff format --check . && mypy && python -m pytest`.
- Write each `.test` answer from the reasoning in its comment, not from engine output.

## Review Focus

- A program that defines a newly reserved name (`test`, `top`) gets the "already defined" error, not merged clauses (Task 3).
- `--no-prelude` loads neither file (Task 1).
- An installed package is missing `builtin.clp` (Task 1).
- `under` with an unknown argument is stuck, never `no` (Task 3).
- `perm` and `reverse` run backwards still finish under `prolog` (Task 2).

---

### Task 1: Two files, one prelude

**Files:**
- Create: `src/logic/builtin.clp`, `tests/test_builtin.py`
- Modify: `src/logic/prelude.clp`, `src/logic/loader.py`, `pyproject.toml:21`, `tests/analysis_support.py:59`, `tests/test_engine.py:97`, `tests/test_prelude_meaning.py`

**Interfaces:**
- Produces, in `logic.loader`: `BUILTIN: Path`, `PRELUDE: Path`, `standard_clauses() -> list` (the clauses of both files, builtin first).

- [ ] **Step 1: Write the failing tests** in `tests/test_builtin.py`

```python
def clauses(path):
    return parse_program(path.read_text(encoding="utf-8"))


def test_the_prelude_is_single_definitions():
    counts = Counter(spine(c.head)[0].name for c in clauses(PRELUDE))
    assert all(c.definition and counts[spine(c.head)[0].name] == 1 for c in clauses(PRELUDE))


def test_builtin_stands_alone():
    prelude = {spine(c.head)[0].name for c in clauses(PRELUDE)}
    assert constants(clauses(BUILTIN)) & prelude == set()


def test_no_prelude_skips_both_files():
    assert load(prelude=False).predicates == {}


def test_both_files_are_packaged():
    data = tomllib.loads(PYPROJECT.read_text(encoding="utf-8"))
    assert {"builtin.clp", "prelude.clp"} <= set(
        data["tool"]["setuptools"]["package-data"]["logic"]
    )
```

`constants(clauses) -> set[str]`: the names of all `Const` in heads and bodies, walked with a stack.

- [ ] **Step 2: Run** `python -m pytest tests/test_builtin.py --no-cov`. Expected: FAIL, cannot import `BUILTIN`.
- [ ] **Step 3: Implement.** Move every predicate that is not a single definition to `builtin.clp`, keeping clause order and comments. That includes `||` and `R*`, which have two clauses each. In `min` and `max`, replace `N < M` with `N+1 <= M`. Add `BUILTIN` and `standard_clauses`; `load` uses it. Add `builtin.clp` to the package data.
- [ ] **Step 4: Make the three test readers use both files** (`standard_clauses()`, or both texts where source text is wanted). In `test_prelude_meaning.py`, leave out `min` and `max` by name, with a comment pointing to the spec. They are covered by the queries in `programs/prelude/prelude.test`.
- [ ] **Step 5: Add `.test` queries** for `min (5,3) = M`, `min (3,5) = M`, `max (5,3) = M` and `max (3,3) = M` (answers 3, 3, 5, 3, each then `no`).
- [ ] **Step 6: Run all four checks.** Expected: PASS, thesis counts unchanged.
- [ ] **Step 7: Commit** `Split the prelude into builtin and prelude`.

### Task 2: `map top` for `samelength`, and `zipwith`

**Files:**
- Modify: `src/logic/builtin.clp`, `src/logic/prelude.clp` (`zip`), `tests/test_prelude_meaning.py`, `programs/prelude/prelude.test`, `tests/test_builtin.py`

**Interfaces:**
- Produces: `top A = B`; `zipwith R (X,Y) = Z`. `samelength` and `zipWith` no longer exist.

- [ ] **Step 1: Write the failing tests.** In `prelude.test`, rename the `zipWith` query to `zipwith`, and add `top 1 = 2` (`yes`, `no`). In `test_builtin.py`:

```python
@pytest.mark.parametrize("query", ["reverse X = [1,2,3].", "perm X = [1,2,3]."])
def test_still_finishes_backwards_under_prolog(query):
    assert len(list(Search(load(), parse_query(query), strategy="prolog", limit=10_000))) in (1, 6)


def test_samelength_is_gone():
    assert not {"samelength", "zipWith"} & set(load().predicates)
```

- [ ] **Step 2: Run** them. Expected: `zipwith`, `top` and `test_samelength_is_gone` FAIL.
- [ ] **Step 3: Implement** as the spec's `builtin.clp` section gives it. Move the `perm` comment's claim with it, and re-measure the two resolution figures it quotes.
- [ ] **Step 4: Update the snapshot test:** add `"zipWith": "zipwith"` to `RENAMED`; leave out `samelength`, `reverse` and `perm` by name.
- [ ] **Step 5: Run all four checks.** Expected: PASS.
- [ ] **Step 6: Commit** `Guard with map top, and rename zipWith to zipwith`.

### Task 3: The new combinators

**Files:**
- Modify: `src/logic/builtin.clp`, `src/logic/prelude.clp`, `programs/prelude/prelude.test`, `tests/test_builtin.py`

**Interfaces:**
- Produces: `test P X = X`, `inl A = inl A`, `inr A = inr A` (builtin); `dom R`, `ran R`, `either R S`, `under R S`, `segment` (prelude), as the spec writes them.

- [ ] **Step 1: Write the failing queries** in `prelude.test`, each with a comment:

| Query | Answers |
|---|---|
| `test (leq 2) 3 = Y` | `Y = 3`, `no` |
| `test (leq 2) 1 = Y` | `no` |
| `dom ~succ 3 = Y` | `Y = 3`, `no` |
| `dom ~succ 0 = Y` | `no` |
| `ran succ 3 = Y` | `Y = 3`, `no` |
| `ran succ 0 = Y` | `no` |
| `either succ id (inl 1) = Y` | `Y = 2`, `no` |
| `either succ id X = 3` | `X = inl 2`, `X = inr 3`, `no` |
| `under member member [1,2] = [2,1,3]` | `yes`, `no` |
| `under member member [1,4] = [2,1,3]` | `no` |
| `under member member X [1,2]` | `stuck` |
| `segment [2] = [1,2,3]` | `yes`, `no` |
| `segment [3,2] = [1,2,3]` | `no` |

- [ ] **Step 2: Add the failing tests** to `test_builtin.py`

```python
def test_segment_backwards():
    found = {show(a["P"]) for a in Search(load(), parse_query("segment P = [1,2]."))}
    assert found == {"[]", "[1]", "[2]", "[1,2]"}


@pytest.mark.parametrize("name", ["test", "top"])
def test_new_names_are_reserved(tmp_path, name):
    path = tmp_path / "p.clp"
    path.write_text(f"{name} a b\n")
    with pytest.raises(LoadError, match="already defined"):
        load([path])
```

- [ ] **Step 3: Run** them. Expected: FAIL (all but the `top` case).
- [ ] **Step 4: Implement** the definitions from the spec. `segment == suffix . prefix`.
- [ ] **Step 5: Run each new query under `fair` and `prolog` too.** Where one differs, say so in its comment.
- [ ] **Step 6: Run all four checks.** Expected: PASS.
- [ ] **Step 7: Commit** `Add test, dom, ran, either, under and segment`.

### Task 4: Rewrite with combinators, move `shorter` and `longer`, and document

**Files:**
- Modify: `src/logic/builtin.clp`, `src/logic/prelude.clp`, `programs/lup/lup.clp`, `tests/test_prelude_meaning.py`, `tests/test_builtin.py`, `README.md`, `CLAUDE.md`

**Interfaces:**
- Consumes: `test` from Task 3.

- [ ] **Step 1: Write the failing test**

```python
def test_rewritten_with_combinators():
    defined = {spine(c.head)[0].name for c in clauses(PRELUDE)}
    assert {"member", "prefix", "suffix", "ordered", "star"} <= defined
    assert not {"shorter", "longer"} & set(load().predicates)
```

- [ ] **Step 2: Run** it. Expected: FAIL.
- [ ] **Step 3: Implement** `member`, `prefix`, `suffix`, `ordered` and `R*` as the spec writes them in `prelude.clp`. Move `shorter` and `longer` to `lup.clp` and correct its header comment.
- [ ] **Step 4: Update the snapshot test:** leave out `member`, `prefix`, `suffix`, `ordered` and `star` by name. Check `shorter` and `longer` against the snapshot from `lup.clp`, so they stay covered.
- [ ] **Step 5: Run all four checks.** Expected: PASS, with every existing `.test` answer unchanged. If one changes, stop and report it.
- [ ] **Step 6: Update** `README.md` (The prelude, the reserved names, `--no-prelude`) and `CLAUDE.md` (Layout, and the rule for which file a predicate goes in).
- [ ] **Step 7: Run all four checks, then commit** `Define member, prefix, suffix, ordered and star with combinators`.
