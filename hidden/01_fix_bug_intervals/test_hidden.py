from intervals import merge_intervals


def test_touching():
    assert merge_intervals([(1, 3), (3, 5)]) == [(1, 5)]


def test_touching_chain_unsorted():
    assert merge_intervals([(5, 7), (1, 3), (3, 5)]) == [(1, 7)]


def test_contained():
    assert merge_intervals([(1, 10), (2, 3)]) == [(1, 10)]


def test_negative_touching():
    assert merge_intervals([(-5, -3), (-3, 0)]) == [(-5, 0)]


def test_point_intervals():
    assert merge_intervals([(2, 2), (2, 4)]) == [(2, 4)]


def test_does_not_mutate_input():
    data = [(3, 5), (1, 3)]
    copy = list(data)
    merge_intervals(data)
    assert data == copy


def test_returns_tuples():
    out = merge_intervals([[1, 2], [2, 3]])
    assert out == [(1, 3)]
    assert all(isinstance(iv, tuple) for iv in out)


def test_empty_and_single():
    assert merge_intervals([]) == []
    assert merge_intervals([(4, 9)]) == [(4, 9)]
