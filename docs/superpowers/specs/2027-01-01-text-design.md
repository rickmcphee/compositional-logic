# Text: design

Status: proposed

## Intent

Programs should read and print ordinary text. The paragraph program shows what
is missing. It formats words, yet it must be given them one by one, and it
answers `[[['T',h,e],[l,a,0,y]]]` where a reader wants `"The lazy"`.

## Goals

- A string prints as a string, and reads back as the same term.
- A character is never mistaken for a name or a number. Today `'z'` is the
  constant `z`, which is zero, so `"jazz"` holds two zeros.
- Any character can be written in a string, quotes and line breaks included.
- Text can be split into words, and words joined into text, in the language.

## Non-goals

- **Long texts.** A string stays a list, with one cell for each character.
- **A faster `paragraph`.** Its work grows about fourfold with each word, which
  has nothing to do with strings. It comes next, with a design of its own.
- Reading files, character classes, changing case, and turning numbers to text.
- A string that runs over several lines of source. Write `\n`.

## Anti-goals

- Operations on strings written in Python. They would not run backwards.
- Changing how many resolutions anything takes.

## Approaches

1. **Strings as lists of distinct characters (picked).** `'a'` stops being the
   name `a`. Every list predicate still works on strings, in every direction it
   did, and the printer can tell text from a list of names. The cost is that
   `'a' = a` changes from yes to no.
2. **Change only the printer.** `[a,b]` and `"ab"` stay one term, so the printer
   has to guess which was meant, and `'z'` is still zero.
3. **Strings as single constants.** Compact and quick to compare, but `append`
   and matching on `C:X` stop working, and need replacing by operations in Python.

## Characters

`'a'` is a constant of its own, different from every name, number and operator.

| Query | Today | After |
|---|---|---|
| `id 'a' = a` | yes | no |
| `id 'z' = 0` | yes | no |
| `id "ab" = ['a','b']` | yes | yes |
| `id "ab" = [a,b]` | yes | no |
| `id "" = []` | yes | yes |

The constant's name keeps its opening and closing quotes: `'a'` is
`Const("'a'")`. No name in source can contain a quote, so no new kind of term is
needed, and unification, the engine and the analysis do not change.

A character is a value, so it cannot head a clause. It joins numbers, tuples and
lists in that error. Today `'+' X Y` may head one, though no program here does.

This changes what a program means if it uses `a` for `'a'`, or `[a,b]` for
`"ab"`. The README promises the first, and that line changes too. Whether the
thesis ever relies on it has not been checked.

## Escapes

In strings and characters alike:

| Written | Is |
|---|---|
| `\n`, `\t` | a line break, a tab |
| `\"`, `\'`, `\\` | `"`, `'`, `\` |

A backslash before anything else is an error that lists these five. So a lone
backslash, as in `'\'` or `"a\b"`, is no longer accepted: write `\\`. The quote
that does not end the literal needs no backslash, as in `"isn't"`, and `'''` is
still accepted.

## Printing

| Term | Prints |
|---|---|
| a complete list of one or more characters | `"abc"` |
| a character anywhere else | `'a'` |
| a list of characters and other things | `['a',X]`, `['a',b]` |
| a list of characters with an unknown tail | `'a':'b':Y` |
| the empty list | `[]`, as `""` is the same term |

Line breaks, tabs, backslashes and the enclosing quote print as escapes; the
other quote prints as it is. Printing any of these and reading it back gives the
same term.

## Splitting and joining

Two predicates join the lists in `builtin.clp`, as each has several clauses. The
separator is a setting, so it comes first.

```
% The lists of Ws in a row, with C between each two.
joinby C [] = []
joinby C [W] = W
joinby C (V:W:Ws) = X if joinby C (W:Ws) = Y, append (V,C:Y) = X

% The parts of X between one C and the next (X and C known).
splitby C [] = [[]]
splitby C (C:X) = []:Ws if splitby C X = Ws
splitby C (A:X) = (A:W):Ws if not (id A C), splitby C X = W:Ws
```

`joinby ' '` makes a line of words, and `joinby '\n'` a text of lines. So

```
?- splitby ' ' "the quick brown fox" = Ws, paragraph 10 Ws = P,
   (joinby '\n' . map (joinby ' ')) P = T
```

ends with `T = "the quick\nbrown fox"`.

What to know about them:

- Two spaces together have an empty word between them, and `splitby C ""` is
  `[""]`, which prints as `[[]]`. Nothing is dropped, so joining gives back the
  text that was split.
- `splitby` takes steps in proportion to the length of its text: 79 resolutions
  for the 19 characters above. Finding words with `append` takes 208.
- `joinby C W = "a b"` gives every `W`, `["a b"]` included. It finishes under
  `prioritized` and `fair`. Under `prolog` it finds the answers and then goes on
  for ever, which its comment must say.
- They are not named `join` and `split`. `split` is a prelude combinator, and
  `programs/cata` defines `join`.

## Trial

A throwaway build of this design ran the whole test suite. The only failures
were tests that state the old form:

- `test_parser.py`: how strings print (9 cases).
- `test_sugar.py`: `'+'` as the name `+`.
- `test_tables.py`: one answer of a grammar, printed as `['+',n]`.
- Answers in `parser.test` and `paragraph.test`.

Each answer was the same but for its characters. No program's clauses had to
change, and the counts pinned in `test_thesis.py` held. The trial did not include
the error for unknown escapes or for a character heading a clause, and it loaded
`joinby` and `splitby` as a program, not from the prelude.

## What changes

- `grammar.lark`: `STRING` and `CHAR` allow escapes.
- `parser.py`: makes the characters, undoes escapes, and has the two new errors.
- `printer.py`: the table above.
- `builtin.clp`: `joinby` and `splitby`.
- `README.md`, `CLAUDE.md`, the comments in `parser.test`, and the
  [syntax design](2026-12-29-syntax-design.md)'s note on how characters print.

## Tests

- The queries in the table of characters, and each escape.
- Printing and reading back: every character alone, in a string, in a mixed list
  and in an open one.
- An unknown escape, and a character heading a clause, are errors that name the
  line.
- A string of 50,000 characters parses and prints.
- `joinby` and `splitby` under all three strategies and backwards, with empty
  texts, and separators at the start, at the end and side by side.
- In `paragraph.test`, the query above, from text to text.
- The tests listed under the trial get their new answers, each worked out by
  hand. None is removed.

## Left to the builder

The names of helper functions, and the exact wording of the errors.
