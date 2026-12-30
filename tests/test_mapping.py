from analysis_support import F, T, db

from logic.analysis.mapping import Mapping, Relation
from logic.analysis.norm import Norm, term_size
from logic.analysis.program import clauses_for
from logic.parser import parse_query
from logic.terms import spine


def terms(query):  # the arguments of each goal
    return [spine(goal)[1] for goal in parse_query(query)]


def test_term_size():
    ((s, nil, cell),) = terms("p 2 nil (A:X).")
    assert term_size(s) == Norm(2, frozenset())
    assert term_size(nil) == Norm(0, frozenset())
    assert term_size(cell).constant == 2


def test_difference_has_one_direction():
    ((cell, tail),) = terms("p (A:X) X.")
    assert (term_size(cell) - term_size(tail)).is_positive
    assert not (term_size(tail) - term_size(cell)).is_natural


def test_tail_is_smaller_and_becomes_ground():
    m = Mapping.of(terms("p (A:X), q X."))
    m.blacken(m.nodes(0), (T,))
    assert m.propagate()
    assert m.pattern(m.nodes(1)) == (T,)
    assert Relation(0, 1, ">") in m.relations([0, 1])


def test_contradiction_is_inconsistent():
    m = Mapping.of(terms("p (s X), q X."))
    m.relate([1, 0], [Relation(0, 1, ">")])
    assert not m.propagate()


def test_equalities_chain():
    m = Mapping.of(terms("p X Z, q X Z."))
    m.relate(m.nodes(1), [Relation(0, 1, "=")])
    assert m.propagate()
    assert m.relations(m.nodes(0)) == {Relation(0, 1, "=")}


def test_exact_and_relational_bounds_add():
    m = Mapping.of(terms("p (s (s X)) (s Y), q X Y."))
    m.relate(m.nodes(1), [Relation(0, 1, "=")])
    assert m.propagate()
    assert Relation(0, 1, ">") in m.relations(m.nodes(0))


def test_a_copy_is_independent():
    m = Mapping.of(terms("p X, q Y."))
    copy = m.copy()
    copy.blacken(copy.nodes(0), (T,))
    assert copy.propagate() and m.propagate()
    assert m.pattern(m.nodes(0)) != copy.pattern(copy.nodes(0))


def test_a_new_mapping_knows_nothing():
    m = Mapping(2)
    assert m.propagate()
    assert m.pattern(range(2)) == (F, F)


def test_an_empty_bound_does_not_block_a_useful_one():
    """``x - s >= x - s`` says nothing; ``x - s >= 0`` must still get in."""
    program = db("p (A:X) (A:S) if r A, q X S")
    ((head, (first, second)),) = clauses_for(program, ("p", 2))
    mapping = Mapping.of([head, first.args, second.args])  # through A: exactly x - s
    mapping.relate(mapping.nodes(2), [Relation(0, 1, "=")])
    assert mapping.propagate()
    assert mapping.relations(mapping.nodes(0)) == {Relation(0, 1, "=")}
