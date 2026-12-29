from logic.terms import Const, Var, app, equal, substitute, unify

X, Y = Var("X"), Var("Y")


def test_binds_variable():
    s = unify(app(Const("f"), X), app(Const("f"), Const("a")))
    assert s == {X: Const("a")}


def test_clash():
    assert unify(Const("a"), Const("b")) is None


def test_occurs_check():
    assert unify(X, app(Const("f"), X)) is None
    assert unify(app(Const("p"), X, Y), app(Const("p"), app(Const("f"), Y), X)) is None


def test_bindings_are_followed():
    s = unify(app(Const("p"), X, Y), app(Const("p"), Y, Const("a")))
    assert substitute(X, s) == Const("a")


def test_very_long_list():
    def build(tail):
        for _ in range(100_000):
            tail = app(Const("cons"), Const("a"), tail)
        return tail

    left, right = build(X), build(Const("nil"))
    s = unify(left, right)
    assert equal(substitute(left, s), right)
