import io

import pytest

from logic import cli

PROGRAM = "p a\np b\nloop if loop.\n"


@pytest.fixture
def session(tmp_path):
    path = tmp_path / "p.clp"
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
    assert "yes\n[2 resolutions, 1 solution]" in out
    assert "no\n[2 resolutions, 0 solutions]" in out


def test_search_order_can_still_be_chosen(session):
    _, out = session("p a.\n", "--search", "depth")
    assert "yes\n[1 resolution, 1 solution]" in out


def test_stuck(session):
    _, out = session("not (p X).\n")
    assert "stuck" in out and "# :- no" not in out


def test_syntax_error_then_carry_on(session):
    _, out = session("p (.\np a.\n")
    assert "line 1" in out and "yes" in out


def test_a_cycle_is_no(session):
    _, out = session("loop.\n")
    assert "no\n" in out


def test_all_proofs_follows_a_cycle(session):
    _, out = session("loop.\n", "--all-proofs", "--limit", "100")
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
    path = tmp_path / "bad.clp"
    if contents is not None:
        path.write_text(contents)
    out = io.StringIO()
    assert cli.main([str(path)], io.StringIO(""), out) == 1
    assert "bad.clp" in out.getvalue()


def test_prioritized_strategy(tmp_path):
    path = tmp_path / "a.clp"
    path.write_text("join nil Y Y\njoin (A:X) Y (A:Z) if join X Y Z\n")
    out = io.StringIO()
    typed = io.StringIO("join X Y [a].\n.\n")
    assert cli.main([str(path), "--strategy", "prioritized"], typed, out) == 0
    assert "X = []" in out.getvalue()


CALLS = """\
join nil Y Y
join (A:X) Y (A:Z) if join X Y Z
spin X if spin X
apply R X if R X
both X Y if apply spin X, join X nil Y
"""


@pytest.fixture
def analysed(tmp_path):
    path = tmp_path / "c.clp"
    path.write_text(CALLS)

    def run(typed, *options):
        out = io.StringIO()
        options = ["--no-prelude", "--strategy", "prioritized", *options]
        status = cli.main([str(path), *options], io.StringIO(typed), out)
        return status, out.getvalue()

    return run


def test_show_calls_lists_what_must_be_known(analysed):
    _, out = analysed("join X Y [a].\n.\n", "--show-calls")
    assert "join/3: proved when argument 1 is known, or argument 3" in out


def test_show_calls_reports_never_and_what_was_depended_on(analysed):
    _, out = analysed("both [a] Y.\n.\n", "--show-calls", "--limit", "50")
    assert "spin/1: never proved" in out
    assert "both/2: never proved" in out
    assert "apply spin/1: never proved" in out
    assert "join/3:" in out


def test_show_calls_says_what_was_tabled(analysed):
    _, out = analysed("spin a.\n", "--show-calls")
    assert "spin/1: never proved; tabled when argument 1 is known\n" in out
    _, out = analysed("join X Y [a], spin a.\n", "--show-calls")
    assert "join/3: proved when argument 1 is known, or argument 3\n" in out


def test_show_calls_says_when_something_without_arguments_is_tabled(tmp_path):
    path = tmp_path / "w.clp"
    path.write_text("loop if loop\n")
    out = io.StringIO()
    cli.main([str(path), "--no-prelude", "--show-calls"], io.StringIO("loop.\n"), out)
    assert "loop/0: never proved; tabled\n" in out.getvalue()


def test_show_calls_after_giving_up(analysed):
    _, out = analysed("spin a.\n", "--show-calls", "--all-proofs", "--limit", "20")
    assert out.index("gave up after 20 resolutions") < out.index("spin/1: never proved")


def test_show_calls_after_an_interrupt(analysed, monkeypatch):
    real = cli.Search.__iter__

    def interrupted(search):
        next(real(search))
        raise KeyboardInterrupt

    monkeypatch.setattr(cli.Search, "__iter__", interrupted)
    _, out = analysed("join X Y [a].\n", "--show-calls")
    assert out.index("interrupted") < out.index("join/3: proved")


def test_show_calls_wording_for_always_and_together(tmp_path):
    path = tmp_path / "w.clp"
    path.write_text("p a\nq X Y if e X, e Y, loop X Y\nloop X Y if loop Y X\ne z\n")
    out = io.StringIO()
    options = ["--no-prelude", "--strategy", "prioritized", "--show-calls"]
    cli.main([str(path), *options], io.StringIO("p X.\n.\n"), out)
    assert "p/1: always proved" in out.getvalue()


def test_trace_shows_which_goal_is_taken_and_why(analysed):
    _, out = analysed("spin a, join X nil [a].\n.\n", "--trace", "--limit", "20")
    assert "goals: spin a, join X [] [a]\n" in out
    assert "take: join X [] [a]  (proved to terminate)\n" in out
    assert "take: spin a  (from its table)\n" in out
    _, out = analysed("spin A.\n", "--trace", "--limit", "20")
    assert "take: spin A  (fair step)\n" in out


def test_trace_tells_a_last_goal_from_one_with_a_table(tmp_path):
    path = tmp_path / "w.clp"
    path.write_text("e a b\np X Y if e X Z, p Z Y\np X Y if p X Z, e Z Y\np X X\n")
    out = io.StringIO()
    cli.main([str(path), "--no-prelude", "--trace"], io.StringIO("p a b.\n"), out)
    assert "    take: p b b  (last goal, in the same table)\n" in out.getvalue()
    assert "    take: p a b  (from its table)\n" not in out.getvalue()


def test_trace_indents_the_inside_of_a_negation(analysed):
    _, out = analysed("not (join [a] nil []).\n", "--trace")
    assert "\n  take: not (join [a] [] [])  (proved to terminate)\n" in out
    assert "\n    take: join [a] [] []  (proved to terminate)\n" in out


def test_trace_says_when_it_is_stuck(analysed):
    _, out = analysed("R a.\n", "--trace")
    assert "  goals: R a\n  stuck: no goal can be run\n" in out


@pytest.mark.parametrize("flag", ["--show-calls", "--trace"])
def test_tracing_needs_the_prioritized_strategy(session, capsys, flag):
    with pytest.raises(SystemExit):
        session("p a.\n", "--strategy", "fair", flag)
    assert "--strategy prioritized" in capsys.readouterr().err


def test_prioritized_is_the_default_strategy(session):
    status, out = session("p a.\n", "--trace")
    assert status == 0 and "take: p a" in out


def test_the_british_spelling_is_an_alias(session):
    status, out = session("p a.\n", "--strategy", "prioritised", "--trace")
    assert status == 0 and "take: p a" in out


def test_show_calls_names_instances():
    out = io.StringIO()
    typed = "geq 1 N.\n.\nfilter (leq 2) [3] Y.\n.\n"
    cli.main(["--strategy", "prioritized", "--show-calls"], io.StringIO(typed), out)
    assert "conv leq/2: proved when argument 1 is known, or argument 2" in out.getvalue()
    assert "filter (leq _)/3: " in out.getvalue()


def test_show_calls_names_the_parts_of_a_tuple():
    out = io.StringIO()
    typed = "add (2,N) K.\n.\nappend ([1],Y) Z.\n.\n"
    cli.main(["--strategy", "prioritized", "--show-calls"], io.StringIO(typed), out)
    assert "add/2: proved when argument 1.1 is known, or argument 2\n" in out.getvalue()
