import io

import pytest

from logic import cli

PROGRAM = "p a :- .\np b :- .\nloop :- loop.\n"


@pytest.fixture
def session(tmp_path):
    path = tmp_path / "p.log"
    path.write_text(PROGRAM)

    def run(typed, *options):
        out = io.StringIO()
        status = cli.main([str(path), "--no-prelude", *options], io.StringIO(typed), out)
        return status, out.getvalue()

    return run


def test_enter_shows_the_next_answer(session):
    status, out = session("p X.\n\n\n")
    assert status == 0
    assert "X = a ? " in out and "X = b ? " in out and "? no\n" in out


def test_dot_stops(session):
    _, out = session("p X.\n.\n")
    assert "X = b" not in out and "yes" in out


def test_ground_query(session):
    _, out = session("p a.\np c.\n")
    assert "yes\n[1 resolution, 1 solution]" in out
    assert "no\n[2 resolutions, 0 solutions]" in out


def test_stuck(session):
    _, out = session("not (p X).\n")
    assert "stuck" in out and "# :- no" not in out


def test_syntax_error_then_carry_on(session):
    _, out = session("p (.\np a.\n")
    assert "line 1" in out and "yes" in out


def test_limit(session):
    _, out = session("loop.\n", "--limit", "100")
    assert "gave up after 100 resolutions" in out


def test_interrupt_returns_to_the_prompt(session, monkeypatch):
    real = cli.Search.__iter__

    def interrupted(search):
        if search.goals == (cli.parse_query("loop.")[0],):
            raise KeyboardInterrupt
        return real(search)

    monkeypatch.setattr(cli.Search, "__iter__", interrupted)
    _, out = session("loop.\np a.\n")
    assert "interrupted" in out and "yes" in out


@pytest.mark.parametrize("contents", ["p (.", None])
def test_bad_file(tmp_path, contents):
    path = tmp_path / "bad.log"
    if contents is not None:
        path.write_text(contents)
    out = io.StringIO()
    assert cli.main([str(path)], io.StringIO(""), out) == 1
    assert "bad.log" in out.getvalue()


def test_prioritised_strategy(tmp_path):
    path = tmp_path / "a.log"
    path.write_text("join nil Y Y\njoin (A:X) Y (A:Z) :- join X Y Z\n")
    out = io.StringIO()
    typed = io.StringIO("join X Y [a].\n.\n")
    assert cli.main([str(path), "--strategy", "prioritised"], typed, out) == 0
    assert "X = []" in out.getvalue()
