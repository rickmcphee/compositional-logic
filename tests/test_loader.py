import io

import pytest

from logic import cli
from logic.engine import Search
from logic.loader import PRELUDE, LoadError, load
from logic.parser import parse_query
from logic.printer import show


def test_prelude_is_loaded_by_default():
    assert "append" in load().predicates


def test_prelude_can_be_skipped():
    assert load(prelude=False).predicates == {}


def test_redefining_the_prelude_is_an_error(tmp_path):
    path = tmp_path / "mine.clp"
    path.write_text("append a b c :- .\n")
    with pytest.raises(LoadError, match="append"):
        load([path])
    assert len(load([path], prelude=False).predicates["append"]) == 1


@pytest.mark.parametrize("options, expected", [([], "N = 3"), (["--no-prelude"], "no")])
def test_command_line_option(options, expected):
    out = io.StringIO()
    cli.main(options, io.StringIO("add (1,2) N.\n.\n"), out)
    assert expected in out.getvalue()


def test_union_works_at_any_arity(tmp_path):
    path = tmp_path / "three.clp"
    path.write_text("one a b c :- .\ntwo a b d :- .\n")
    search = Search(load([path]), parse_query("(one | two) a b X"))
    assert [show(answer["X"]) for answer in search] == ["c", "d"]


def test_programs_and_the_prelude_are_clp_files():
    programs = PRELUDE.parents[2] / "programs"
    assert PRELUDE.name == "prelude.clp" and PRELUDE.is_file()
    with_queries = [path for path in programs.glob("*/*.test") if path.stem != "prelude"]
    assert with_queries and all(path.with_suffix(".clp").is_file() for path in with_queries)
    assert not list(programs.glob("*/*.log"))
