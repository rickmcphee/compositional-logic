import io

import pytest

from logic import cli
from logic.engine import Search
from logic.loader import LoadError, load
from logic.parser import parse_query
from logic.printer import show


def test_prelude_is_loaded_by_default():
    assert "append" in load().predicates


def test_prelude_can_be_skipped():
    assert load(prelude=False).predicates == {}


def test_redefining_the_prelude_is_an_error(tmp_path):
    path = tmp_path / "mine.log"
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
    path = tmp_path / "three.log"
    path.write_text("one a b c :- .\ntwo a b d :- .\n")
    search = Search(load([path]), parse_query("(one | two) a b X"))
    assert [show(answer["X"]) for answer in search] == ["c", "d"]
