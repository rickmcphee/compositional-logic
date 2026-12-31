# The semantics paper

`paper.tex` describes the language, translates it to clauses over one predicate,
and states what is proved. Every answer it states is a test in
`tests/test_paper.py`, and the translation is `tests/translation.py`.

## Build

```bash
sudo apt-get install texlive-latex-recommended latexmk
cd docs/paper && latexmk -pdf paper.tex
```

The PDF is not committed, and CI does not build it.
